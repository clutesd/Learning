"""SQLite helpers and CRUD for Belief Drift Lab."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

DB_PATH = Path("belief_drift.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL,
    schedule_days INTEGER NOT NULL DEFAULT 1,
    framing_plan TEXT NOT NULL DEFAULT 'rotate',
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_id INTEGER NOT NULL,
    claim_text TEXT NOT NULL,
    topic TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (experiment_id) REFERENCES experiments(id)
);

CREATE TABLE IF NOT EXISTS exposures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id INTEGER NOT NULL,
    framing TEXT NOT NULL,
    shown_at TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    FOREIGN KEY (claim_id) REFERENCES claims(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exposure_id INTEGER NOT NULL,
    belief INTEGER NOT NULL,
    confidence INTEGER NOT NULL,
    note TEXT,
    answered_at TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    FOREIGN KEY (exposure_id) REFERENCES exposures(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""


def _connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_connection(db_path: Path = DB_PATH) -> Iterable[sqlite3.Connection]:
    conn = _connect(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA)


def ensure_default_user(db_path: Path = DB_PATH) -> int:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()
        if row:
            return int(row["id"])
        created_at = datetime.now().isoformat()
        cursor = conn.execute(
            "INSERT INTO users(display_name, created_at) VALUES (?, ?)",
            ("Local Researcher", created_at),
        )
        return int(cursor.lastrowid)


def list_users(db_path: Path = DB_PATH) -> List[sqlite3.Row]:
    with get_connection(db_path) as conn:
        return list(conn.execute("SELECT * FROM users ORDER BY display_name"))


def create_user(display_name: str, db_path: Path = DB_PATH) -> int:
    with get_connection(db_path) as conn:
        created_at = datetime.now().isoformat()
        cursor = conn.execute(
            "INSERT INTO users(display_name, created_at) VALUES (?, ?)",
            (display_name.strip(), created_at),
        )
        return int(cursor.lastrowid)


def list_experiments(db_path: Path = DB_PATH) -> List[sqlite3.Row]:
    with get_connection(db_path) as conn:
        return list(conn.execute("SELECT * FROM experiments ORDER BY created_at DESC"))


def create_experiment(
    name: str,
    description: str,
    schedule_days: int,
    framing_plan: str,
    active: bool = True,
    db_path: Path = DB_PATH,
) -> int:
    with get_connection(db_path) as conn:
        created_at = datetime.now().isoformat()
        cursor = conn.execute(
            """
            INSERT INTO experiments(name, description, created_at, schedule_days, framing_plan, active)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name.strip(), description.strip(), created_at, schedule_days, framing_plan, int(active)),
        )
        return int(cursor.lastrowid)


def update_experiment_active(experiment_id: int, active: bool, db_path: Path = DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE experiments SET active = ? WHERE id = ?",
            (int(active), experiment_id),
        )


def add_claims(
    experiment_id: int,
    claims: Iterable[Tuple[str, str]],
    db_path: Path = DB_PATH,
) -> None:
    with get_connection(db_path) as conn:
        created_at = datetime.now().isoformat()
        conn.executemany(
            "INSERT INTO claims(experiment_id, claim_text, topic, created_at) VALUES (?, ?, ?, ?)",
            [(experiment_id, text.strip(), topic.strip(), created_at) for text, topic in claims],
        )


def list_claims(experiment_id: int, db_path: Path = DB_PATH) -> List[sqlite3.Row]:
    with get_connection(db_path) as conn:
        return list(
            conn.execute(
                "SELECT * FROM claims WHERE experiment_id = ? ORDER BY created_at",
                (experiment_id,),
            )
        )


def get_claim(claim_id: int, db_path: Path = DB_PATH) -> Optional[sqlite3.Row]:
    with get_connection(db_path) as conn:
        return conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()


def create_exposure(
    claim_id: int,
    framing: str,
    shown_at: str,
    user_id: int,
    db_path: Path = DB_PATH,
) -> int:
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO exposures(claim_id, framing, shown_at, user_id)
            VALUES (?, ?, ?, ?)
            """,
            (claim_id, framing, shown_at, user_id),
        )
        return int(cursor.lastrowid)


def list_exposures_for_day(
    experiment_id: int,
    day_start_iso: str,
    day_end_iso: str,
    user_id: int,
    db_path: Path = DB_PATH,
) -> List[sqlite3.Row]:
    with get_connection(db_path) as conn:
        return list(
            conn.execute(
                """
                SELECT exposures.*, claims.claim_text, claims.topic
                FROM exposures
                JOIN claims ON claims.id = exposures.claim_id
                WHERE claims.experiment_id = ?
                  AND exposures.user_id = ?
                  AND exposures.shown_at >= ?
                  AND exposures.shown_at <= ?
                ORDER BY exposures.shown_at
                """,
                (experiment_id, user_id, day_start_iso, day_end_iso),
            )
        )


def list_latest_exposures(
    experiment_id: int,
    user_id: int,
    db_path: Path = DB_PATH,
) -> List[sqlite3.Row]:
    with get_connection(db_path) as conn:
        return list(
            conn.execute(
                """
                SELECT exposures.*, claims.claim_text, claims.topic
                FROM exposures
                JOIN claims ON claims.id = exposures.claim_id
                WHERE claims.experiment_id = ? AND exposures.user_id = ?
                ORDER BY exposures.shown_at DESC
                """,
                (experiment_id, user_id),
            )
        )


def list_responses_for_exposure(exposure_id: int, db_path: Path = DB_PATH) -> List[sqlite3.Row]:
    with get_connection(db_path) as conn:
        return list(
            conn.execute(
                "SELECT * FROM responses WHERE exposure_id = ?",
                (exposure_id,),
            )
        )


def create_response(
    exposure_id: int,
    belief: int,
    confidence: int,
    note: Optional[str],
    user_id: int,
    answered_at: str,
    db_path: Path = DB_PATH,
) -> int:
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO responses(exposure_id, belief, confidence, note, answered_at, user_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (exposure_id, belief, confidence, note, answered_at, user_id),
        )
        return int(cursor.lastrowid)


def list_responses(
    experiment_id: int,
    user_id: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> List[sqlite3.Row]:
    params: List[Any] = [experiment_id]
    user_clause = ""
    if user_id is not None:
        user_clause = "AND responses.user_id = ?"
        params.append(user_id)
    with get_connection(db_path) as conn:
        return list(
            conn.execute(
                f"""
                SELECT responses.*, exposures.claim_id, exposures.framing, exposures.shown_at,
                       claims.claim_text, claims.topic
                FROM responses
                JOIN exposures ON exposures.id = responses.exposure_id
                JOIN claims ON claims.id = exposures.claim_id
                WHERE claims.experiment_id = ? {user_clause}
                ORDER BY responses.answered_at
                """,
                params,
            )
        )


def responses_exist_for_exposure(exposure_id: int, db_path: Path = DB_PATH) -> bool:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM responses WHERE exposure_id = ? LIMIT 1", (exposure_id,)
        ).fetchone()
        return row is not None


def list_distinct_response_dates(
    user_id: int,
    experiment_id: int,
    db_path: Path = DB_PATH,
) -> List[str]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT DISTINCT date(responses.answered_at) AS answered_date
            FROM responses
            JOIN exposures ON exposures.id = responses.exposure_id
            JOIN claims ON claims.id = exposures.claim_id
            WHERE responses.user_id = ? AND claims.experiment_id = ?
            ORDER BY answered_date
            """,
            (user_id, experiment_id),
        ).fetchall()
        return [row["answered_date"] for row in rows]


def seed_from_json(path: Path, db_path: Path = DB_PATH) -> int:
    data = json.loads(path.read_text())
    inserted = 0
    with get_connection(db_path) as conn:
        exp_row = conn.execute("SELECT id FROM experiments LIMIT 1").fetchone()
        if exp_row:
            return inserted
        for exp in data.get("experiments", []):
            created_at = datetime.now().isoformat()
            cursor = conn.execute(
                """
                INSERT INTO experiments(name, description, created_at, schedule_days, framing_plan, active)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    exp["name"],
                    exp.get("description", ""),
                    created_at,
                    exp.get("schedule_days", 1),
                    exp.get("framing_plan", "rotate"),
                    1,
                ),
            )
            experiment_id = int(cursor.lastrowid)
            claims = exp.get("claims", [])
            for claim in claims:
                conn.execute(
                    """
                    INSERT INTO claims(experiment_id, claim_text, topic, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        experiment_id,
                        claim["claim_text"],
                        claim.get("topic", "General"),
                        created_at,
                    ),
                )
                inserted += 1
    return inserted


def export_responses_csv(
    path: Path, experiment_id: int, user_id: Optional[int] = None, db_path: Path = DB_PATH
) -> None:
    rows = list_responses(experiment_id=experiment_id, user_id=user_id, db_path=db_path)
    if not rows:
        path.write_text("")
        return
    header = list(rows[0].keys())
    lines = [",".join(header)]
    for row in rows:
        values = [str(row[col]).replace("\n", " ") for col in header]
        lines.append(",".join(values))
    path.write_text("\n".join(lines))
