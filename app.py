"""Streamlit entrypoint for Belief Drift Lab."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import streamlit as st

from belief_drift import analysis, charts, db, framings, scheduler

st.set_page_config(page_title="Belief Drift Lab", layout="wide")

DB_PATH = Path("belief_drift.db")
SEED_PATH = Path("data/seed_experiments.json")


def initialize() -> None:
    db.init_db(DB_PATH)
    db.ensure_default_user(DB_PATH)


def sidebar_user_selection() -> int:
    st.sidebar.header("User")
    users = db.list_users(DB_PATH)
    user_options = {row["display_name"]: row["id"] for row in users}
    selected_name = st.sidebar.selectbox("Select user", list(user_options.keys()))
    new_name = st.sidebar.text_input("Add new user")
    if st.sidebar.button("Create user") and new_name.strip():
        user_id = db.create_user(new_name, DB_PATH)
        st.sidebar.success("User created")
        return user_id
    return user_options[selected_name]


def sidebar_experiment_selection() -> Optional[int]:
    st.sidebar.header("Experiment")
    experiments = db.list_experiments(DB_PATH)
    if not experiments:
        st.sidebar.info("No experiments yet. Create one in the Experiments tab.")
        return None
    options = {f"{row['name']} (id {row['id']})": row["id"] for row in experiments}
    selected = st.sidebar.selectbox("Select experiment", list(options.keys()))
    return options[selected]


def show_home(user_id: int, experiment_id: Optional[int]) -> None:
    st.title("Belief Drift Lab")
    st.subheader("Today")
    if experiment_id is None:
        st.info("Create or seed an experiment to begin.")
        return

    prompts = scheduler.schedule_today_prompts(experiment_id, user_id)
    if not prompts:
        st.warning("No prompts scheduled for today. Check scheduling settings.")
        return

    st.markdown("### Today's Prompts")
    for prompt in prompts:
        exposure_id = int(prompt["exposure_id"])
        already_answered = db.responses_exist_for_exposure(exposure_id, DB_PATH)
        framed_text = framings.get_framed_statement(prompt["claim_text"], prompt["framing"])
        with st.container():
            st.markdown(f"**Topic:** {prompt['topic']}")
            st.markdown(f"**Framing:** {prompt['framing']}")
            st.markdown(f"> {framed_text}")
            if already_answered:
                st.success("Response recorded for this prompt.")
                st.divider()
                continue
            belief = st.slider(
                "Belief rating (0-100)",
                min_value=0,
                max_value=100,
                value=50,
                key=f"belief_{exposure_id}",
            )
            confidence = st.slider(
                "Confidence rating (0-100)",
                min_value=0,
                max_value=100,
                value=50,
                key=f"confidence_{exposure_id}",
            )
            note = st.text_area("Why? (optional)", key=f"note_{exposure_id}")
            if st.button("Submit", key=f"submit_{exposure_id}"):
                db.create_response(
                    exposure_id=exposure_id,
                    belief=belief,
                    confidence=confidence,
                    note=note.strip() if note else None,
                    user_id=user_id,
                    answered_at=datetime.now().isoformat(),
                    db_path=DB_PATH,
                )
                st.success("Response saved.")
            st.divider()

    streak_dates = db.list_distinct_response_dates(user_id=user_id, experiment_id=experiment_id)
    streak = compute_streak(streak_dates)
    st.markdown(f"**Session streak:** {streak} day(s)")
    if streak == 0:
        st.info("Start a streak by answering prompts today.")
    else:
        st.info("Keep the streak going by checking in tomorrow!")


def compute_streak(dates: List[str]) -> int:
    if not dates:
        return 0
    streak = 1
    sorted_dates = [datetime.fromisoformat(d).date() for d in dates]
    sorted_dates.sort(reverse=True)
    for idx in range(1, len(sorted_dates)):
        if (sorted_dates[idx - 1] - sorted_dates[idx]).days == 1:
            streak += 1
        else:
            break
    if sorted_dates[0] != date.today():
        streak = 0
    return streak


def show_experiments() -> None:
    st.header("Experiments")
    with st.expander("Create experiment", expanded=True):
        name = st.text_input("Experiment name")
        description = st.text_area("Description")
        schedule_days = st.number_input("Schedule every N days", min_value=1, value=1)
        framing_plan = st.selectbox("Framing plan", ["rotate", "random"])
        if st.button("Create experiment") and name.strip():
            db.create_experiment(
                name=name,
                description=description,
                schedule_days=int(schedule_days),
                framing_plan=framing_plan,
                db_path=DB_PATH,
            )
            st.success("Experiment created.")

    st.subheader("Add claims")
    experiments = db.list_experiments(DB_PATH)
    if not experiments:
        st.info("Create an experiment first.")
        return
    exp_options = {f"{row['name']} (id {row['id']})": row["id"] for row in experiments}
    exp_selected = st.selectbox("Experiment for claims", list(exp_options.keys()))
    exp_id = exp_options[exp_selected]

    claim_text = st.text_input("Single claim")
    topic = st.text_input("Topic", value="General")
    bulk_claims = st.text_area("Bulk claims (one per line, prefix with topic: claim)")
    if st.button("Add claims"):
        claims_to_add: List[tuple[str, str]] = []
        if claim_text.strip():
            claims_to_add.append((claim_text, topic))
        if bulk_claims.strip():
            for line in bulk_claims.splitlines():
                if not line.strip():
                    continue
                if ":" in line:
                    topic_part, claim_part = line.split(":", 1)
                    claims_to_add.append((claim_part.strip(), topic_part.strip()))
                else:
                    claims_to_add.append((line.strip(), "General"))
        if claims_to_add:
            db.add_claims(exp_id, claims_to_add, DB_PATH)
            st.success(f"Added {len(claims_to_add)} claim(s).")


def show_insights(user_id: int, experiment_id: Optional[int]) -> None:
    st.header("Insights")
    if experiment_id is None:
        st.info("Select an experiment to view insights.")
        return

    st.subheader("Compare users")
    compare_all = st.checkbox("Compare across all users")
    df = analysis.responses_dataframe(
        experiment_id=experiment_id, user_id=None if compare_all else user_id
    )
    if df.empty:
        st.warning("No responses yet.")
        return

    summary = analysis.summarize(df)

    st.markdown("### Drift over time")
    for claim_id in df["claim_id"].unique():
        claim_rows = df[df["claim_id"] == claim_id]
        claim_text = claim_rows["claim_text"].iloc[0]
        st.markdown(f"**{claim_text}**")
        belief_fig = charts.line_chart_for_claim(df, claim_id, "belief", "Belief over time")
        confidence_fig = charts.line_chart_for_claim(
            df, claim_id, "confidence", "Confidence over time"
        )
        st.pyplot(belief_fig)
        st.pyplot(confidence_fig)

    st.markdown("### Top drift and volatility")
    drift_df = summary.drift.sort_values("belief_drift", ascending=False).head(5)
    if not drift_df.empty:
        drift_fig = charts.bar_chart(drift_df, "belief_drift", "claim_text_first", "Top Drift")
        st.pyplot(drift_fig)

    volatility_df = summary.volatility.sort_values("belief_volatility", ascending=False).head(5)
    if not volatility_df.empty:
        volatility_fig = charts.bar_chart(
            volatility_df, "belief_volatility", "claim_text", "Top Volatility"
        )
        st.pyplot(volatility_fig)

    st.markdown("### Calibration gap")
    calibration = summary.calibration.sort_values("calibration_gap", ascending=False)
    st.dataframe(calibration)

    csv_path = Path("export_responses.csv")
    if st.button("Export responses CSV"):
        db.export_responses_csv(
            csv_path,
            experiment_id=experiment_id,
            user_id=None if compare_all else user_id,
            db_path=DB_PATH,
        )
        st.success(f"Exported to {csv_path}")
        st.download_button("Download CSV", csv_path.read_bytes(), file_name=csv_path.name)


def show_admin() -> None:
    st.header("Admin / Seed")
    if st.button("Load seed experiments"):
        inserted = db.seed_from_json(SEED_PATH, DB_PATH)
        if inserted:
            st.success(f"Loaded {inserted} claim(s) from seed data.")
        else:
            st.info("Seed data already loaded or no data found.")


def main() -> None:
    initialize()
    user_id = sidebar_user_selection()
    experiment_id = sidebar_experiment_selection()

    tab_home, tab_experiments, tab_insights, tab_admin = st.tabs(
        ["Home", "Experiments", "Insights", "Admin/Seed"]
    )

    with tab_home:
        show_home(user_id, experiment_id)
    with tab_experiments:
        show_experiments()
    with tab_insights:
        show_insights(user_id, experiment_id)
    with tab_admin:
        show_admin()


if __name__ == "__main__":
    main()
