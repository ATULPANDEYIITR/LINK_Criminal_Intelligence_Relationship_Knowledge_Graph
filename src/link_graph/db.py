"""SQLite schema and connection helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 160),
    source_type TEXT NOT NULL CHECK(source_type IN (
        'case_file', 'public_record', 'interview', 'open_source', 'user_report', 'other'
    )),
    reference_uri TEXT,
    collected_at TEXT,
    reliability REAL NOT NULL CHECK(reliability >= 0 AND reliability <= 1),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind IN (
        'person', 'organization', 'location', 'event', 'case', 'evidence', 'vehicle', 'digital_asset'
    )),
    label TEXT NOT NULL CHECK(length(label) BETWEEN 1 AND 160),
    summary TEXT NOT NULL DEFAULT '',
    attributes_json TEXT NOT NULL DEFAULT '{}',
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE RESTRICT,
    confidence REAL NOT NULL CHECK(confidence >= 0 AND confidence <= 1),
    verification_status TEXT NOT NULL CHECK(verification_status IN (
        'unverified', 'corroborated', 'disputed'
    )),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    archived_at TEXT
);

CREATE TABLE IF NOT EXISTS relationships (
    id TEXT PRIMARY KEY,
    source_node_id TEXT NOT NULL REFERENCES nodes(id) ON DELETE RESTRICT,
    target_node_id TEXT NOT NULL REFERENCES nodes(id) ON DELETE RESTRICT,
    relation_type TEXT NOT NULL CHECK(relation_type IN (
        'associated_with', 'mentioned_in', 'member_of', 'employed_by', 'located_at',
        'communicated_with', 'financial_link', 'family_link', 'observed_at',
        'participated_in', 'owns', 'reported_by', 'corroborates', 'contradicts', 'linked_to'
    )),
    description TEXT NOT NULL DEFAULT '',
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE RESTRICT,
    confidence REAL NOT NULL CHECK(confidence >= 0 AND confidence <= 1),
    verification_status TEXT NOT NULL CHECK(verification_status IN (
        'unverified', 'corroborated', 'disputed'
    )),
    created_at TEXT NOT NULL,
    archived_at TEXT,
    CHECK(source_node_id <> target_node_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_nodes_kind ON nodes(kind);
CREATE INDEX IF NOT EXISTS idx_nodes_label ON nodes(label COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_nodes_source ON nodes(source_id);
CREATE INDEX IF NOT EXISTS idx_nodes_status ON nodes(verification_status);
CREATE INDEX IF NOT EXISTS idx_relationships_source_node ON relationships(source_node_id);
CREATE INDEX IF NOT EXISTS idx_relationships_target_node ON relationships(target_node_id);
CREATE INDEX IF NOT EXISTS idx_relationships_source ON relationships(source_id);
CREATE INDEX IF NOT EXISTS idx_relationships_status ON relationships(verification_status);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_log(created_at DESC);

CREATE TRIGGER IF NOT EXISTS audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit log is append-only');
END;

CREATE TRIGGER IF NOT EXISTS audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit log is append-only');
END;
"""


@contextmanager
def connect(database_path: str) -> Iterator[sqlite3.Connection]:
    """Open a short-lived SQLite connection with foreign keys enabled."""
    if database_path != ":memory:":
        Path(database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database(database_path: str) -> None:
    with connect(database_path) as connection:
        connection.executescript(SCHEMA)
        if database_path != ":memory:":
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
