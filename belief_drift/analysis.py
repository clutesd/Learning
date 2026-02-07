"""Analysis utilities for belief drift."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from . import db


@dataclass
class DriftSummary:
    drift: pd.DataFrame
    volatility: pd.DataFrame
    calibration: pd.DataFrame


def responses_dataframe(experiment_id: int, user_id: Optional[int] = None) -> pd.DataFrame:
    rows = db.list_responses(experiment_id=experiment_id, user_id=user_id)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["answered_at"] = pd.to_datetime(df["answered_at"])
    df["shown_at"] = pd.to_datetime(df["shown_at"])
    return df


def drift_metrics(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    df_sorted = df.sort_values("answered_at")
    first = df_sorted.groupby("claim_id").first().reset_index()
    last = df_sorted.groupby("claim_id").last().reset_index()
    merged = first.merge(last, on="claim_id", suffixes=("_first", "_last"))
    merged["belief_drift"] = merged["belief_last"] - merged["belief_first"]
    merged["confidence_drift"] = merged["confidence_last"] - merged["confidence_first"]
    return merged[["claim_id", "claim_text_first", "topic_first", "belief_drift", "confidence_drift"]]


def volatility_metrics(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    grouped = df.groupby(["claim_id", "claim_text", "topic"])["belief"].std().reset_index()
    grouped.rename(columns={"belief": "belief_volatility"}, inplace=True)
    return grouped


def rolling_drift(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    df_sorted = df.sort_values("answered_at")
    df_sorted.set_index("answered_at", inplace=True)
    rolling = (
        df_sorted.groupby("claim_id")
        .rolling("7D")["belief"]
        .mean()
        .reset_index()
        .rename(columns={"belief": "belief_rolling"})
    )
    return rolling


def calibration_gap(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    volatility = volatility_metrics(df)
    confidence = df.groupby(["claim_id", "claim_text", "topic"])["confidence"].mean().reset_index()
    merged = confidence.merge(volatility, on=["claim_id", "claim_text", "topic"], how="left")
    merged["stability_proxy"] = 100 - merged["belief_volatility"].fillna(0)
    merged["calibration_gap"] = merged["confidence"] - merged["stability_proxy"]
    return merged


def summarize(df: pd.DataFrame) -> DriftSummary:
    return DriftSummary(
        drift=drift_metrics(df),
        volatility=volatility_metrics(df),
        calibration=calibration_gap(df),
    )
