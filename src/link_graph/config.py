"""Environment-backed application settings with safe production defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    environment: str = "development"
    database_path: str = "data/link_graph.sqlite3"
    api_key: str | None = None
    allowed_origins: tuple[str, ...] = ()
    seed_demo: bool = True
    max_graph_nodes: int = 250
    max_graph_edges: int = 1_000

    @classmethod
    def from_env(cls) -> "Settings":
        environment = os.getenv("LINK_APP_ENV", "development").strip().lower()
        origins = tuple(
            origin.strip()
            for origin in os.getenv("LINK_ALLOWED_ORIGINS", "").split(",")
            if origin.strip()
        )
        seed_default = environment != "production"
        seed_demo = os.getenv("LINK_SEED_DEMO", str(seed_default)).strip().lower() in {
            "1", "true", "yes", "on"
        }
        settings = cls(
            environment=environment,
            database_path=os.getenv("LINK_DATABASE_PATH", "data/link_graph.sqlite3"),
            api_key=os.getenv("LINK_API_KEY") or None,
            allowed_origins=origins,
            seed_demo=seed_demo,
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("LINK_APP_ENV must be development, test, or production")
        if not self.database_path.strip() or self.database_path == ":memory:":
            raise ValueError("LINK_DATABASE_PATH must be a persistent file path")
        if self.environment == "production":
            if not self.api_key or len(self.api_key) < 32:
                raise ValueError("Production requires LINK_API_KEY with at least 32 characters")
            if any(marker in self.api_key.lower() for marker in ("replace-with", "change-me", "placeholder", "your-secret", "example")):
                raise ValueError("Production LINK_API_KEY must not be an example or placeholder value")
            if self.seed_demo:
                raise ValueError("Demo seeding must be disabled in production")

    @property
    def resolved_database_path(self) -> str:
        if self.database_path == ":memory:":
            return self.database_path
        return str(Path(self.database_path).expanduser())
