"""Matplotlib charts for belief drift insights."""
from __future__ import annotations

from typing import Optional

import matplotlib.pyplot as plt
import pandas as pd


def line_chart_for_claim(df: pd.DataFrame, claim_id: int, metric: str, title: str) -> plt.Figure:
    fig, ax = plt.subplots()
    claim_df = df[df["claim_id"] == claim_id].sort_values("answered_at")
    ax.plot(claim_df["answered_at"], claim_df[metric], marker="o")
    ax.set_title(title)
    ax.set_xlabel("Date")
    ax.set_ylabel(metric.capitalize())
    fig.autofmt_xdate()
    return fig


def bar_chart(df: pd.DataFrame, value_col: str, label_col: str, title: str) -> plt.Figure:
    fig, ax = plt.subplots()
    ax.bar(df[label_col], df[value_col])
    ax.set_title(title)
    ax.set_ylabel(value_col.replace("_", " ").title())
    ax.set_xticklabels(df[label_col], rotation=45, ha="right")
    return fig
