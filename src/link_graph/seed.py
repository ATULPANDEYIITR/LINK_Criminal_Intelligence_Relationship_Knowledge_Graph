"""Insert an idempotent, entirely fictional demonstration graph."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid5

from .db import connect, initialize_database
from .service import add_audit, utc_now

NAMESPACE = UUID("e5ef7d16-7b8a-4f8a-8f72-fc70bfc9cc35")


def stable_id(name: str) -> str:
    return str(uuid5(NAMESPACE, name))


def seed_demo_data(database_path: str) -> None:
    """Create fictional records once. Existing records are never overwritten."""
    initialize_database(database_path)
    now = utc_now()
    sources = [
        {
            "key": "source-demo-file",
            "title": "Synthetic case file · DEMO-001",
            "source_type": "case_file",
            "reliability": 0.85,
            "notes": "Fictional training record. No real case or person is represented.",
        },
        {
            "key": "source-demo-interview",
            "title": "Synthetic interview memo · DEMO-002",
            "source_type": "interview",
            "reliability": 0.65,
            "notes": "Fictional training record. Included to demonstrate uncertainty labels.",
        },
        {
            "key": "source-demo-public",
            "title": "Synthetic registry extract · DEMO-003",
            "source_type": "public_record",
            "reliability": 0.75,
            "notes": "Fictional training record. Not an actual public record.",
        },
    ]
    nodes = [
        ("node-person-alpha", "person", "Person Alpha", "Fictional person record used only to demonstrate source-linked graph entries.", '{"record_class":"synthetic"}', "source-demo-file", 0.70, "unverified"),
        ("node-person-beta", "person", "Person Beta", "Fictional person record. This label is not an allegation or identity claim.", '{"record_class":"synthetic"}', "source-demo-interview", 0.45, "disputed"),
        ("node-org-northstar", "organization", "Northstar Freight (synthetic)", "Fictional organization for demonstrating organization relationships.", '{"record_class":"synthetic"}', "source-demo-public", 0.75, "corroborated"),
        ("node-location-07", "location", "Warehouse 07 (synthetic)", "Fictional location. No real address is stored.", '{"record_class":"synthetic"}', "source-demo-file", 0.80, "unverified"),
        ("node-event-01", "event", "Demo Event 01", "Fictional event created for interface and traversal demonstrations.", '{"record_class":"synthetic"}', "source-demo-file", 0.80, "unverified"),
        ("node-case-001", "case", "Case DEMO-001", "Fictional case container with no real case identifiers.", '{"record_class":"synthetic"}', "source-demo-file", 0.90, "corroborated"),
        ("node-evidence-001", "evidence", "Record E-001", "Fictional evidence reference; no evidence content is embedded.", '{"record_class":"synthetic"}', "source-demo-public", 0.75, "unverified"),
    ]
    edges = [
        ("edge-01", "node-person-alpha", "node-case-001", "mentioned_in", "The synthetic case file mentions this fictional entity.", "source-demo-file", 0.70, "unverified"),
        ("edge-02", "node-person-beta", "node-case-001", "mentioned_in", "The synthetic interview memo contains an uncorroborated reference.", "source-demo-interview", 0.45, "disputed"),
        ("edge-03", "node-org-northstar", "node-location-07", "located_at", "Fictional registry entry associates the synthetic organization with this fictional location.", "source-demo-public", 0.75, "corroborated"),
        ("edge-04", "node-event-01", "node-location-07", "observed_at", "Synthetic event record refers to the fictional location.", "source-demo-file", 0.80, "unverified"),
        ("edge-05", "node-evidence-001", "node-case-001", "linked_to", "Synthetic evidence reference is catalogued under the fictional case.", "source-demo-file", 0.85, "unverified"),
    ]
    with connect(database_path) as connection:
        for source in sources:
            source_id = stable_id(source["key"])
            connection.execute(
                """INSERT OR IGNORE INTO sources
                   (id, title, source_type, reference_uri, collected_at, reliability, notes, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    source_id,
                    source["title"],
                    source["source_type"],
                    None,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    source["reliability"],
                    source["notes"],
                    now,
                ),
            )
            if connection.execute("SELECT changes()").fetchone()[0]:
                add_audit(
                    connection,
                    actor="system-seed",
                    action="created",
                    entity_type="source",
                    entity_id=source_id,
                )
        for key, kind, label, summary, attributes, source_key, confidence, verification in nodes:
            node_id = stable_id(key)
            source_id = stable_id(source_key)
            connection.execute(
                """INSERT OR IGNORE INTO nodes
                   (id, kind, label, summary, attributes_json, source_id, confidence,
                    verification_status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (node_id, kind, label, summary, attributes, source_id, confidence, verification, now, now),
            )
            if connection.execute("SELECT changes()").fetchone()[0]:
                add_audit(
                    connection,
                    actor="system-seed",
                    action="created",
                    entity_type="node",
                    entity_id=node_id,
                    source_id=source_id,
                )
        for key, start_key, end_key, relation_type, description, source_key, confidence, verification in edges:
            edge_id = stable_id(key)
            source_id = stable_id(source_key)
            connection.execute(
                """INSERT OR IGNORE INTO relationships
                   (id, source_node_id, target_node_id, relation_type, description, source_id,
                    confidence, verification_status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    edge_id,
                    stable_id(start_key),
                    stable_id(end_key),
                    relation_type,
                    description,
                    source_id,
                    confidence,
                    verification,
                    now,
                ),
            )
            if connection.execute("SELECT changes()").fetchone()[0]:
                add_audit(
                    connection,
                    actor="system-seed",
                    action="created",
                    entity_type="relationship",
                    entity_id=edge_id,
                    source_id=source_id,
                )


if __name__ == "__main__":
    from .config import Settings

    settings = Settings.from_env()
    seed_demo_data(settings.resolved_database_path)
    print("Synthetic LINK demo records are ready.")
