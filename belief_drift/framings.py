"""Generate framed variants of claims."""
from __future__ import annotations

from typing import Dict

FRAMINGS = ["neutral", "authoritative", "emotional", "skeptical"]


def generate_framings(claim_text: str) -> Dict[str, str]:
    base = claim_text.strip()
    return {
        "neutral": base,
        "authoritative": f"Experts agree that {base}",
        "emotional": f"It feels important that {base}",
        "skeptical": f"Some argue that {base}, but others disagree",
    }


def get_framed_statement(claim_text: str, framing: str) -> str:
    framings = generate_framings(claim_text)
    return framings.get(framing, claim_text)
