"""API integration tests for validation, provenance, audit, and traversal."""

from __future__ import annotations

from fastapi.testclient import TestClient

from .helpers import make_node, make_source


def test_health_is_public_but_data_api_requires_auth(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/health/ready").status_code == 200
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/dashboard", headers={"Authorization": "Bearer incorrect"}).status_code == 401


def test_create_source_entities_and_sourced_relationship_path(client, auth_headers) -> None:
    source = make_source(client, auth_headers)
    alpha = make_node(client, auth_headers, source["id"], "Person Alpha")
    beta = make_node(client, auth_headers, source["id"], "Person Beta")
    relationship_response = client.post(
        "/api/relationships",
        headers=auth_headers,
        json={
            "source_node_id": alpha["id"],
            "target_node_id": beta["id"],
            "relation_type": "mentioned_in",
            "description": "The fictional source mentions both records.",
            "source_id": source["id"],
            "confidence": 0.7,
            "verification_status": "unverified",
        },
    )
    assert relationship_response.status_code == 201
    assert relationship_response.json()["source_title"] == "Synthetic source"

    path = client.get(
        "/api/paths",
        headers=auth_headers,
        params={"start_id": beta["id"], "end_id": alpha["id"], "max_depth": 2},
    )
    assert path.status_code == 200
    body = path.json()
    assert body["found"] is True
    assert [node["id"] for node in body["nodes"]] == [beta["id"], alpha["id"]]
    assert body["relationships"][0]["traversal_direction"] == "reverse"
    assert "does not imply culpability" in body["interpretation"]

    dashboard = client.get("/api/dashboard", headers=auth_headers).json()
    assert dashboard["total_nodes"] == 2
    assert dashboard["total_relationships"] == 1
    assert dashboard["total_sources"] == 1
    assert dashboard["unverified_records"] == 3

    audit = client.get("/api/audit", headers=auth_headers).json()
    assert len(audit) == 4
    assert all("label" not in item["metadata"] for item in audit)


def test_provenance_is_required_and_missing_references_are_rejected(client, auth_headers) -> None:
    response = client.post(
        "/api/nodes",
        headers=auth_headers,
        json={"kind": "person", "label": "Unreferenced", "source_id": "00000000-0000-0000-0000-000000000001"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "source record not found"


def test_schema_rejects_invalid_confidence_and_self_relationship(client, auth_headers) -> None:
    source = make_source(client, auth_headers)
    invalid = client.post(
        "/api/nodes",
        headers=auth_headers,
        json={"kind": "person", "label": "Bad confidence", "source_id": source["id"], "confidence": 1.2},
    )
    assert invalid.status_code == 422

    entity = make_node(client, auth_headers, source["id"], "Person Gamma")
    self_link = client.post(
        "/api/relationships",
        headers=auth_headers,
        json={
            "source_node_id": entity["id"],
            "target_node_id": entity["id"],
            "relation_type": "linked_to",
            "source_id": source["id"],
        },
    )
    assert self_link.status_code == 422


def test_search_escapes_wildcards_and_patch_creates_audit_event(client, auth_headers) -> None:
    source = make_source(client, auth_headers)
    entity = make_node(client, auth_headers, source["id"], "Alpha Record")
    assert client.get("/api/nodes", headers=auth_headers, params={"query": "%"}).json() == []
    found = client.get("/api/nodes", headers=auth_headers, params={"query": "alpha"})
    assert [item["id"] for item in found.json()] == [entity["id"]]

    changed = client.patch(
        f"/api/nodes/{entity['id']}",
        headers=auth_headers,
        json={"verification_status": "disputed", "summary": "A conflicting synthetic note."},
    )
    assert changed.status_code == 200
    assert changed.json()["verification_status"] == "disputed"
    audit = client.get("/api/audit", headers=auth_headers).json()
    assert any(item["action"] == "updated" and item["entity_id"] == entity["id"] for item in audit)


def test_graph_is_bounded_and_reports_truncation(client, auth_headers) -> None:
    source = make_source(client, auth_headers)
    make_node(client, auth_headers, source["id"], "Record One")
    make_node(client, auth_headers, source["id"], "Record Two")
    graph = client.get("/api/graph", headers=auth_headers, params={"node_limit": 1})
    assert graph.status_code == 200
    assert len(graph.json()["nodes"]) == 1
    assert graph.json()["truncated"] is True


def test_source_url_and_unknown_fields_are_validated(client, auth_headers) -> None:
    invalid_url = client.post(
        "/api/sources",
        headers=auth_headers,
        json={"title": "Bad URI", "source_type": "other", "reference_uri": "javascript:alert(1)"},
    )
    assert invalid_url.status_code == 422
    extra = client.post(
        "/api/sources",
        headers=auth_headers,
        json={"title": "Unknown field", "source_type": "other", "unexpected": "value"},
    )
    assert extra.status_code == 422


def test_browser_shell_and_security_headers(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "LINK | Intelligence Graph" in response.text
    assert "Content-Security-Policy" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    static = client.get("/static/app.js")
    assert static.status_code == 200
    assert "Authorization" in static.text


def test_request_body_size_is_bounded(client, auth_headers) -> None:
    response = client.post(
        "/api/sources",
        headers={**auth_headers, "Content-Type": "application/json"},
        content=b" " * (1_048_576 + 1),
    )
    assert response.status_code == 413


def test_archiving_preserves_records_and_removes_them_from_active_graph(client, auth_headers) -> None:
    source = make_source(client, auth_headers)
    alpha = make_node(client, auth_headers, source["id"], "Archive Alpha")
    beta = make_node(client, auth_headers, source["id"], "Archive Beta")
    relation = client.post(
        "/api/relationships",
        headers=auth_headers,
        json={
            "source_node_id": alpha["id"],
            "target_node_id": beta["id"],
            "relation_type": "linked_to",
            "source_id": source["id"],
        },
    ).json()
    archived = client.post(f"/api/nodes/{alpha['id']}/archive", headers=auth_headers)
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert client.get(f"/api/nodes/{alpha['id']}", headers=auth_headers).status_code == 404
    assert client.get("/api/relationships", headers=auth_headers).json() == []
    assert client.post(f"/api/nodes/{alpha['id']}/archive", headers=auth_headers).status_code == 404
    audit = client.get("/api/audit", headers=auth_headers).json()
    assert any(event["action"] == "archived" and event["entity_id"] == alpha["id"] for event in audit)
    assert relation["id"] not in {event["entity_id"] for event in audit if event["entity_type"] == "node"]


def test_relationship_can_be_archived_without_deleting_its_entities(client, auth_headers) -> None:
    source = make_source(client, auth_headers)
    alpha = make_node(client, auth_headers, source["id"], "Path Alpha")
    beta = make_node(client, auth_headers, source["id"], "Path Beta")
    relation = client.post(
        "/api/relationships",
        headers=auth_headers,
        json={
            "source_node_id": alpha["id"],
            "target_node_id": beta["id"],
            "relation_type": "linked_to",
            "source_id": source["id"],
        },
    ).json()
    retired = client.post(f"/api/relationships/{relation['id']}/archive", headers=auth_headers)
    assert retired.status_code == 200
    assert client.get(f"/api/nodes/{alpha['id']}", headers=auth_headers).status_code == 200
    assert client.get("/api/relationships", headers=auth_headers).json() == []
