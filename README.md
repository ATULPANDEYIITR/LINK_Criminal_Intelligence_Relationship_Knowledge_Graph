# LINK — Criminal Intelligence Relationship Knowledge Graph

LINK is a local-first, provenance-first workspace for recording entities and exploring explicitly documented relationships. It combines FastAPI, SQLite, a responsive browser interface, bounded graph traversal, source management, and an append-only audit trail.

> **Responsible interpretation:** A graph connection is a recorded association, not proof of wrongdoing, guilt, intent, causation, or threat. LINK does not predict criminality, score people, rank suspects, or recommend enforcement actions. Bundled demonstration records are fictional.

## Features

- Register source records with type, optional reference URI, collection notes, and analyst-entered reliability.
- Create typed entities. Every entity must reference a source.
- Create explicit relationships between distinct entities. Every relationship must reference a supporting source.
- Record confidence and verification status: unverified, corroborated, or disputed.
- Search and filter entities, inspect provenance, view graph snapshots, and explore bounded shortest paths.
- Review dashboard metrics and an append-only audit trail.
- Archive superseded records without deleting source records or audit history.
- Use a responsive browser experience with keyboard navigation and SVG graph exploration.

## Stack

Python 3.11+, FastAPI, Uvicorn, SQLite, semantic HTML, CSS, browser-native JavaScript, and SVG. No external graph database, paid service, or frontend build system is required.

## Local setup

1. Create a virtual environment: `python -m venv .venv`
2. Activate it: `source .venv/bin/activate` on Linux/macOS; `.venv\\Scripts\\Activate.ps1` in Windows PowerShell.
3. Install: `python -m pip install -e ".[dev]"`
4. Start: `python main.py`
5. Open `http://127.0.0.1:8000`.

Development mode uses `data/link_graph.sqlite3` and loads a synthetic demo graph by default. Do not expose unauthenticated development mode to an untrusted network.

Run checks:

```bash
python -m pytest -q
python -m compileall -q main.py src/link_graph tests
ruff check .
node --check src/link_graph/static/app.js
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `LINK_APP_ENV` | `development` | development, test, or production |
| `LINK_DATABASE_PATH` | `data/link_graph.sqlite3` | Persistent SQLite path |
| `LINK_API_KEY` | unset | Bearer token for protected API routes |
| `LINK_ALLOWED_ORIGINS` | empty | Comma-separated CORS allowlist |
| `LINK_SEED_DEMO` | enabled outside production | Load fictional demo records |
| `LINK_HOST` | `127.0.0.1` | Server bind address |
| `LINK_PORT` | `8000` | Server port |

Production mode requires a non-placeholder API key of at least 32 characters and rejects demo seeding. Provide credentials through a protected environment or secret manager, never source control. The browser token field is held in page memory and is not persisted by the app.

## Analyst workflow

1. Add a source before creating entities.
2. Use neutral, descriptive labels and record only necessary context.
3. Create a relationship only when a source documents the association.
4. Record verification status and confidence as review metadata, not as a person's propensity or risk.
5. Review provenance and source limitations before relying on an entry.
6. Archive superseded entries to retain an audit history.

Source reliability and record confidence are analyst-entered assessments, not model-generated probabilities.

## API overview

Interactive documentation: `/api/docs`. OpenAPI schema: `/api/openapi.json`.

| Route | Methods | Purpose |
|---|---|---|
| `/api/health`, `/api/health/ready` | GET | Liveness and readiness |
| `/api/dashboard` | GET | Metrics |
| `/api/sources` | GET, POST | Source catalogue |
| `/api/nodes` | GET, POST | Search and create entities |
| `/api/nodes/{id}` | GET, PATCH | Read and update entity |
| `/api/nodes/{id}/archive` | POST | Archive entity |
| `/api/relationships` | GET, POST | Relationships |
| `/api/relationships/{id}` | GET, PATCH | Read and update relationship |
| `/api/relationships/{id}/archive` | POST | Archive relationship |
| `/api/graph` | GET | Bounded graph snapshot |
| `/api/paths` | GET | Bounded shortest documented path |
| `/api/audit` | GET | Recent audit events |

Protected routes require `Authorization: Bearer <token>` when `LINK_API_KEY` is configured. Health and API documentation endpoints remain public.

## Architecture and deployment

The HTTP layer uses strict schemas and delegates persistence to a graph service. SQLite stores sources, entities, relationships, and audit events. Foreign keys enforce provenance and endpoint integrity. The service uses parameterized SQL, bounded list and graph queries, and bounded breadth-first traversal.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/SECURITY.md](docs/SECURITY.md).

For containers, copy `.env.example` to `.env`, replace `LINK_API_KEY` with a strong random secret, keep `LINK_SEED_DEMO=false`, then run:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f link
```

Compose binds to `127.0.0.1:8000` by default, runs a non-root container with a read-only root filesystem, and persists the database in the `link-data` volume. Use a TLS reverse proxy and approved access layer before remote access. Back up and test recovery of the SQLite volume.

## Troubleshooting

- **401 Unauthorized:** provide a valid bearer token if configured.
- **Production startup failure:** use a non-placeholder key of 32+ characters and disable demo seeding.
- **Database readiness failure:** ensure the configured directory exists and is writable by the application user.
- **Empty graph:** add a source, create entities, then record sourced relationships.
- **No path found:** increase depth within the allowed bound and review archived entries. No path does not prove that no relationship exists.
- **CORS failure:** list trusted origins in `LINK_ALLOWED_ORIGINS`.
- **Port conflict:** choose another `LINK_PORT`.

## Limitations and governance

LINK is a local-first starter application, not a certified intelligence or case-management platform. It does not yet provide individual accounts, role-based access, MFA, field-level permissions, multi-tenant isolation, key rotation, encrypted database files, or tamper-proof remote audit storage. A shared API key is not a user identity system.

Only process data you are legally authorized to use. Apply purpose limitation, data minimization, access control, retention and correction procedures, and appropriate legal review. Do not mix synthetic demo data into production data. An audit log does not replace formal records governance or independent oversight.

No license is added by this update. Repository visibility and existing license state remain unchanged.
