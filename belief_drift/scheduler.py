"""Scheduling logic for daily prompts."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Dict, Iterable, List, Optional

from . import db
from .framings import FRAMINGS


def _day_bounds(target_date: date) -> tuple[str, str]:
    start = datetime.combine(target_date, datetime.min.time())
    end = datetime.combine(target_date, datetime.max.time())
    return start.isoformat(), end.isoformat()


def _next_framing_for_claim(
    claim_id: int,
    framing_plan: str,
    user_id: int,
    experiment_id: int,
) -> str:
    if framing_plan == "random":
        return FRAMINGS[(claim_id + user_id) % len(FRAMINGS)]
    exposures = db.list_latest_exposures(experiment_id=experiment_id, user_id=user_id)
    claim_exposures = [row for row in exposures if row["claim_id"] == claim_id]
    if not claim_exposures:
        return FRAMINGS[0]
    last_framing = claim_exposures[0]["framing"]
    if last_framing in FRAMINGS:
        index = FRAMINGS.index(last_framing)
        return FRAMINGS[(index + 1) % len(FRAMINGS)]
    return FRAMINGS[0]


def schedule_today_prompts(
    experiment_id: int,
    user_id: int,
    max_claims: int = 5,
) -> List[Dict[str, str]]:
    experiment_rows = db.list_experiments()
    experiment = next((row for row in experiment_rows if row["id"] == experiment_id), None)
    if not experiment:
        return []

    schedule_days = int(experiment["schedule_days"])
    framing_plan = experiment["framing_plan"]
    today = date.today()
    day_start, day_end = _day_bounds(today)

    last_dates = db.list_distinct_response_dates(user_id=user_id, experiment_id=experiment_id)
    if last_dates:
        last_date = datetime.fromisoformat(last_dates[-1]).date()
        if (today - last_date).days < schedule_days:
            return _existing_exposures(experiment_id, user_id, day_start, day_end)

    existing_today = db.list_exposures_for_day(
        experiment_id=experiment_id,
        user_id=user_id,
        day_start_iso=day_start,
        day_end_iso=day_end,
    )
    if existing_today:
        return _existing_exposures(experiment_id, user_id, day_start, day_end)

    claims = db.list_claims(experiment_id)
    selected_claims = claims[: max_claims or 5]
    prompts: List[Dict[str, str]] = []
    for claim in selected_claims:
        framing = _next_framing_for_claim(
            claim_id=claim["id"],
            framing_plan=framing_plan,
            user_id=user_id,
            experiment_id=experiment_id,
        )
        shown_at = datetime.now().isoformat()
        exposure_id = db.create_exposure(
            claim_id=claim["id"],
            framing=framing,
            shown_at=shown_at,
            user_id=user_id,
        )
        prompts.append(
            {
                "exposure_id": str(exposure_id),
                "claim_id": str(claim["id"]),
                "claim_text": claim["claim_text"],
                "topic": claim["topic"],
                "framing": framing,
                "shown_at": shown_at,
            }
        )
    return prompts


def _existing_exposures(
    experiment_id: int,
    user_id: int,
    day_start: str,
    day_end: str,
) -> List[Dict[str, str]]:
    rows = db.list_exposures_for_day(
        experiment_id=experiment_id,
        user_id=user_id,
        day_start_iso=day_start,
        day_end_iso=day_end,
    )
    return [
        {
            "exposure_id": str(row["id"]),
            "claim_id": str(row["claim_id"]),
            "claim_text": row["claim_text"],
            "topic": row["topic"],
            "framing": row["framing"],
            "shown_at": row["shown_at"],
        }
        for row in rows
    ]
