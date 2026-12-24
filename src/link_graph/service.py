"""Domain operations for the provenance-aware graph store."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .schemas import NodeCreate, NodePatch, RelationshipCreate, RelationshipPatch, SourceCreate


class MissingRecord(LookupError):
    """Raised when a referenced record does not exist or is archived."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def _node(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    result = dict(row)
    result["attributes"] = json.loads(result.pop("attributes_json", "{}"))
    return result


def _source(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    return dict(row)


def _relationship(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    return dict(row)


def add_audit(
    connection: sqlite3.Connection,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str,
    source_id: str | None = None,
) -> None:
    """Append an audit event without copying labels, descriptions, or raw data."""
    metadata = {"source_id": source_id} if source_id else {}
    connection.execute(
        """INSERT INTO audit_log (id, action, entity_type, entity_id, actor, metadata_json, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (str(uuid4()), action, entity_type, entity_id, actor, _json(metadata), utc_now()),
    )


def create_source(connection: sqlite3.Connection, payload: SourceCreate, actor: str) -> dict[str, Any]:
    source_id = str(uuid4())
    created_at = utc_now()
    connection.execute(
        """INSERT INTO sources
           (id, title, source_type, reference_uri, collected_at, reliability, notes, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            source_id,
            payload.title,
            payload.source_type.value,
            str(payload.reference_uri) if payload.reference_uri else None,
            payload.collected_at.isoformat() if payload.collected_at else None,
            payload.reliability,
            payload.notes,
            created_at,
        ),
    )
    add_audit(
        connection,
        actor=actor,
        action="created",
        entity_type="source",
        entity_id=source_id,
    )
    row = connection.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    return _source(row)


def list_sources(connection: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
    rows = connection.execute(
        "SELECT * FROM sources ORDER BY created_at DESC, id LIMIT ?", (limit,)
    ).fetchall()
    return [_source(row) for row in rows]


def get_source(connection: sqlite3.Connection, source_id: str) -> dict[str, Any] | None:
    row = connection.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    return _source(row) if row else None


def create_node(connection: sqlite3.Connection, payload: NodeCreate, actor: str) -> dict[str, Any]:
    source_id = str(payload.source_id)
    if not get_source(connection, source_id):
        raise MissingRecord("source record not found")
    node_id = str(uuid4())
    created_at = utc_now()
    connection.execute(
        """INSERT INTO nodes
           (id, kind, label, summary, attributes_json, source_id, confidence,
            verification_status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            node_id,
            payload.kind.value,
            payload.label,
            payload.summary,
            _json(payload.attributes),
            source_id,
            payload.confidence,
            payload.verification_status.value,
            created_at,
            created_at,
        ),
    )
    add_audit(
        connection,
        actor=actor,
        action="created",
        entity_type="node",
        entity_id=node_id,
        source_id=source_id,
    )
    return get_node(connection, node_id)  # type: ignore[return-value]


def list_nodes(
    connection: sqlite3.Connection,
    *,
    query: str | None = None,
    kind: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    clauses = ["n.archived_at IS NULL"]
    values: list[Any] = []
    if kind:
        clauses.append("n.kind = ?")
        values.append(kind)
    if query:
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append("(n.label LIKE ? ESCAPE '\\' COLLATE NOCASE OR n.summary LIKE ? ESCAPE '\\' COLLATE NOCASE)")
        values.extend((f"%{escaped}%", f"%{escaped}%"))
    values.append(limit)
    rows = connection.execute(
        f"""SELECT n.*, s.title AS source_title
            FROM nodes n JOIN sources s ON s.id = n.source_id
            WHERE {' AND '.join(clauses)}
            ORDER BY n.updated_at DESC, n.id LIMIT ?""",
        values,
    ).fetchall()
    return [_node(row) for row in rows]


def get_node(connection: sqlite3.Connection, node_id: str) -> dict[str, Any] | None:
    row = connection.execute(
        """SELECT n.*, s.title AS source_title
           FROM nodes n JOIN sources s ON s.id = n.source_id
           WHERE n.id = ? AND n.archived_at IS NULL""",
        (node_id,),
    ).fetchone()
    return _node(row) if row else None


def patch_node(
    connection: sqlite3.Connection, node_id: str, payload: NodePatch, actor: str
) -> dict[str, Any]:
    current = get_node(connection, node_id)
    if not current:
        raise MissingRecord("entity not found")
    fields = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not fields:
        raise ValueError("provide at least one non-null field to update")
    columns: list[str] = []
    values: list[Any] = []
    for field, value in fields.items():
        if field == "attributes":
            field = "attributes_json"
            value = _json(value)
        elif hasattr(value, "value"):
            value = value.value
        columns.append(f"{field} = ?")
        values.append(value)
    columns.append("updated_at = ?")
    values.append(utc_now())
    values.append(node_id)
    connection.execute(f"UPDATE nodes SET {', '.join(columns)} WHERE id = ?", values)
    add_audit(
        connection,
        actor=actor,
        action="updated",
        entity_type="node",
        entity_id=node_id,
        source_id=current["source_id"],
    )
    return get_node(connection, node_id)  # type: ignore[return-value]


def create_relationship(
    connection: sqlite3.Connection, payload: RelationshipCreate, actor: str
) -> dict[str, Any]:
    source_node_id = str(payload.source_node_id)
    target_node_id = str(payload.target_node_id)
    source_id = str(payload.source_id)
    if not get_source(connection, source_id):
        raise MissingRecord("source record not found")
    if not get_node(connection, source_node_id) or not get_node(connection, target_node_id):
        raise MissingRecord("both endpoint entities must exist and be active")
    relationship_id = str(uuid4())
    created_at = utc_now()
    connection.execute(
        """INSERT INTO relationships
           (id, source_node_id, target_node_id, relation_type, description, source_id,
            confidence, verification_status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            relationship_id,
            source_node_id,
            target_node_id,
            payload.relation_type.value,
            payload.description,
            source_id,
            payload.confidence,
            payload.verification_status.value,
            created_at,
        ),
    )
    add_audit(
        connection,
        actor=actor,
        action="created",
        entity_type="relationship",
        entity_id=relationship_id,
        source_id=source_id,
    )
    return get_relationship(connection, relationship_id)  # type: ignore[return-value]


def get_relationship(connection: sqlite3.Connection, relationship_id: str) -> dict[str, Any] | None:
    row = connection.execute(
        """SELECT r.*, a.label AS source_label, b.label AS target_label, s.title AS source_title
           FROM relationships r
           JOIN nodes a ON a.id = r.source_node_id
           JOIN nodes b ON b.id = r.target_node_id
           JOIN sources s ON s.id = r.source_id
           WHERE r.id = ? AND r.archived_at IS NULL
             AND a.archived_at IS NULL AND b.archived_at IS NULL""",
        (relationship_id,),
    ).fetchone()
    return _relationship(row) if row else None


def list_relationships(connection: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
    rows = connection.execute(
        """SELECT r.*, a.label AS source_label, b.label AS target_label, s.title AS source_title
           FROM relationships r
           JOIN nodes a ON a.id = r.source_node_id
           JOIN nodes b ON b.id = r.target_node_id
           JOIN sources s ON s.id = r.source_id
           WHERE r.archived_at IS NULL AND a.archived_at IS NULL AND b.archived_at IS NULL
           ORDER BY r.created_at DESC, r.id LIMIT ?""",
        (limit,),
    ).fetchall()
    return [_relationship(row) for row in rows]


def patch_relationship(
    connection: sqlite3.Connection,
    relationship_id: str,
    payload: RelationshipPatch,
    actor: str,
) -> dict[str, Any]:
    current = get_relationship(connection, relationship_id)
    if not current:
        raise MissingRecord("relationship not found")
    fields = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not fields:
        raise ValueError("provide at least one non-null field to update")
    columns: list[str] = []
    values: list[Any] = []
    for field, value in fields.items():
        if hasattr(value, "value"):
            value = value.value
        columns.append(f"{field} = ?")
        values.append(value)
    values.append(relationship_id)
    connection.execute(f"UPDATE relationships SET {', '.join(columns)} WHERE id = ?", values)
    add_audit(
        connection,
        actor=actor,
        action="updated",
        entity_type="relationship",
        entity_id=relationship_id,
        source_id=current["source_id"],
    )
    return get_relationship(connection, relationship_id)  # type: ignore[return-value]


def dashboard_metrics(connection: sqlite3.Connection) -> dict[str, Any]:
    total_nodes = connection.execute(
        "SELECT COUNT(*) FROM nodes WHERE archived_at IS NULL"
    ).fetchone()[0]
    total_relationships = connection.execute(
        """SELECT COUNT(*) FROM relationships r
           JOIN nodes a ON a.id=r.source_node_id AND a.archived_at IS NULL
           JOIN nodes b ON b.id=r.target_node_id AND b.archived_at IS NULL
           WHERE r.archived_at IS NULL"""
    ).fetchone()[0]
    total_sources = connection.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    unverified = connection.execute(
        """SELECT
             (SELECT COUNT(*) FROM nodes WHERE archived_at IS NULL AND verification_status='unverified') +
             (SELECT COUNT(*) FROM relationships WHERE archived_at IS NULL AND verification_status='unverified')"""
    ).fetchone()[0]
    disputed = connection.execute(
        """SELECT
             (SELECT COUNT(*) FROM nodes WHERE archived_at IS NULL AND verification_status='disputed') +
             (SELECT COUNT(*) FROM relationships WHERE archived_at IS NULL AND verification_status='disputed')"""
    ).fetchone()[0]
    kind_rows = connection.execute(
        "SELECT kind, COUNT(*) AS total FROM nodes WHERE archived_at IS NULL GROUP BY kind ORDER BY kind"
    ).fetchall()
    return {
        "total_nodes": total_nodes,
        "total_relationships": total_relationships,
        "total_sources": total_sources,
        "unverified_records": unverified,
        "disputed_records": disputed,
        "nodes_by_kind": {row["kind"]: row["total"] for row in kind_rows},
    }


def graph_snapshot(
    connection: sqlite3.Connection, *, node_limit: int = 250, edge_limit: int = 1_000
) -> dict[str, Any]:
    nodes = list_nodes(connection, limit=node_limit)
    node_ids = [node["id"] for node in nodes]
    if not node_ids:
        return {"nodes": [], "relationships": [], "truncated": False}
    placeholders = ",".join("?" for _ in node_ids)
    edge_rows = connection.execute(
        f"""SELECT r.*, a.label AS source_label, b.label AS target_label, s.title AS source_title
            FROM relationships r
            JOIN nodes a ON a.id=r.source_node_id
            JOIN nodes b ON b.id=r.target_node_id
            JOIN sources s ON s.id=r.source_id
            WHERE r.archived_at IS NULL AND a.archived_at IS NULL AND b.archived_at IS NULL
              AND r.source_node_id IN ({placeholders}) AND r.target_node_id IN ({placeholders})
            ORDER BY r.created_at DESC, r.id LIMIT ?""",
        [*node_ids, *node_ids, edge_limit],
    ).fetchall()
    total_nodes = connection.execute("SELECT COUNT(*) FROM nodes WHERE archived_at IS NULL").fetchone()[0]
    total_edges = connection.execute(
        "SELECT COUNT(*) FROM relationships WHERE archived_at IS NULL"
    ).fetchone()[0]
    return {
        "nodes": nodes,
        "relationships": [_relationship(row) for row in edge_rows],
        "truncated": total_nodes > len(nodes) or total_edges > len(edge_rows),
    }


def shortest_path(
    connection: sqlite3.Connection,
    *,
    start_id: str,
    end_id: str,
    max_depth: int = 4,
) -> dict[str, Any]:
    start = get_node(connection, start_id)
    end = get_node(connection, end_id)
    if not start or not end:
        raise MissingRecord("both path endpoints must exist and be active")
    if start_id == end_id:
        return {
            "found": True,
            "nodes": [start],
            "relationships": [],
            "interpretation": "A traversable link is a documented association; it does not imply culpability or causation.",
        }
    rows = connection.execute(
        """SELECT r.*, a.label AS source_label, b.label AS target_label, s.title AS source_title
           FROM relationships r
           JOIN nodes a ON a.id=r.source_node_id AND a.archived_at IS NULL
           JOIN nodes b ON b.id=r.target_node_id AND b.archived_at IS NULL
           JOIN sources s ON s.id=r.source_id
           WHERE r.archived_at IS NULL"""
    ).fetchall()
    adjacency: dict[str, list[tuple[str, dict[str, Any], str]]] = defaultdict(list)
    for row in rows:
        edge = _relationship(row)
        adjacency[edge["source_node_id"]].append((edge["target_node_id"], edge, "forward"))
        adjacency[edge["target_node_id"]].append((edge["source_node_id"], edge, "reverse"))
    for neighbours in adjacency.values():
        neighbours.sort(key=lambda item: (item[0], item[1]["id"]))
    queue: deque[tuple[str, int]] = deque([(start_id, 0)])
    parents: dict[str, tuple[str, dict[str, Any], str] | None] = {start_id: None}
    while queue:
        current, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for neighbour, edge, direction in adjacency.get(current, []):
            if neighbour in parents:
                continue
            parents[neighbour] = (current, edge, direction)
            if neighbour == end_id:
                queue.clear()
                break
            queue.append((neighbour, depth + 1))
    if end_id not in parents:
        return {
            "found": False,
            "nodes": [],
            "relationships": [],
            "interpretation": "No documented path was found within the selected depth. This is not evidence that no relationship exists.",
        }
    reverse_nodes = [end_id]
    reverse_edges: list[dict[str, Any]] = []
    cursor = end_id
    while cursor != start_id:
        parent, edge, direction = parents[cursor]  # type: ignore[misc]
        relationship = dict(edge)
        relationship["traversal_direction"] = direction
        reverse_edges.append(relationship)
        reverse_nodes.append(parent)
        cursor = parent
    ordered_ids = list(reversed(reverse_nodes))
    ordered_edges = list(reversed(reverse_edges))
    by_id = {start_id: start, end_id: end}
    for node_id in ordered_ids[1:-1]:
        node = get_node(connection, node_id)
        if node:
            by_id[node_id] = node
    return {
        "found": True,
        "nodes": [by_id[node_id] for node_id in ordered_ids],
        "relationships": ordered_edges,
        "interpretation": "A traversable link is a documented association; it does not imply culpability or causation.",
    }


def list_audit(connection: sqlite3.Connection, limit: int = 50) -> list[dict[str, Any]]:
    rows = connection.execute(
        "SELECT * FROM audit_log ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["metadata"] = json.loads(item.pop("metadata_json"))
        result.append(item)
    return result


def archive_node(connection: sqlite3.Connection, node_id: str, actor: str) -> dict[str, Any]:
    current = get_node(connection, node_id)
    if not current:
        raise MissingRecord("entity not found")
    archived_at = utc_now()
    connection.execute(
        "UPDATE nodes SET archived_at = ?, updated_at = ? WHERE id = ?",
        (archived_at, archived_at, node_id),
    )
    add_audit(
        connection,
        actor=actor,
        action="archived",
        entity_type="node",
        entity_id=node_id,
        source_id=current["source_id"],
    )
    return {"id": node_id, "status": "archived", "archived_at": archived_at}


def archive_relationship(
    connection: sqlite3.Connection, relationship_id: str, actor: str
) -> dict[str, Any]:
    current = get_relationship(connection, relationship_id)
    if not current:
        raise MissingRecord("relationship not found")
    archived_at = utc_now()
    connection.execute(
        "UPDATE relationships SET archived_at = ? WHERE id = ?",
        (archived_at, relationship_id),
    )
    add_audit(
        connection,
        actor=actor,
        action="archived",
        entity_type="relationship",
        entity_id=relationship_id,
        source_id=current["source_id"],
    )
    return {"id": relationship_id, "status": "archived", "archived_at": archived_at}
