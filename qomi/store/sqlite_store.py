"""SQLite storage for generated search-space graphs."""

from __future__ import annotations

import json
from pathlib import Path as FilePath
import sqlite3

from qomi.core.generator import GeneratedSpace

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS plans (
    plan_hash TEXT PRIMARY KEY,
    plan_json TEXT NOT NULL,
    cost REAL NOT NULL,
    depth INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS transitions (
    source_hash TEXT NOT NULL,
    destination_hash TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    tree_path_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_transitions_source
ON transitions (source_hash);
"""


def save_generated_space(database_path: str | FilePath, space: GeneratedSpace) -> None:
    """Persist all plans and transitions from a GeneratedSpace into SQLite."""
    plan_rows = [
        (plan.content_hash(), plan.canonical_json(), cost, space.depths[plan])
        for plan, cost in space.costs.items()
    ]
    transition_rows = [
        (
            transition.source.content_hash(),
            transition.destination.content_hash(),
            transition.rule_id,
            json.dumps(list(transition.tree_path)),
        )
        for transition in space.transitions
    ]

    connection = sqlite3.connect(database_path)
    try:
        with connection:
            connection.executescript(_SCHEMA_SQL)
            connection.executemany(
                "INSERT OR REPLACE INTO plans (plan_hash, plan_json, cost, depth) "
                "VALUES (?, ?, ?, ?)",
                plan_rows,
            )
            connection.executemany(
                "INSERT INTO transitions "
                "(source_hash, destination_hash, rule_id, tree_path_json) "
                "VALUES (?, ?, ?, ?)",
                transition_rows,
            )
    finally:
        connection.close()
