"""Configuration guardrail tests."""
import pytest
from link_graph.config import Settings

def test_production_requires_long_api_key():
    with pytest.raises(ValueError):
        Settings(environment="production", api_key=None, seed_demo=False).validate()
    with pytest.raises(ValueError):
        Settings(environment="production", api_key="short", seed_demo=False).validate()

def test_production_rejects_demo_seeding():
    with pytest.raises(ValueError):
        Settings(environment="production", api_key="x"*40, seed_demo=True).validate()

def test_database_must_be_file_backed():
    with pytest.raises(ValueError):
        Settings(database_path=":memory:").validate()
