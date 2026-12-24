"""Application contract smoke tests."""
from fastapi.testclient import TestClient
from link_graph.app import app

def test_openapi_contract_is_available():
    with TestClient(app) as client:
        response=client.get("/api/openapi.json")
        assert response.status_code == 200
        schema=response.json()
        assert schema["info"]["title"].startswith("LINK")
        assert "/api/paths" in schema["paths"]
