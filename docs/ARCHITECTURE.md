# Architecture

## System overview

LINK is a single-process web application backed by a local SQLite database. It does not require a graph database, message broker, hosted analytics service, or frontend build system.

    Browser (HTML / CSS / JavaScript / SVG)
                     |
                  FastAPI
         validation / auth / HTTP routes
                     |
            domain and graph services
                     |
                  SQLite
       sources | nodes | relationships | audit

## Components

- `main.py`: Uvicorn startup and host/port configuration.
- `config.py`: environment validation, database path, API key, CORS, and demo safeguards.
- `app.py`: routes, API auth, request limits, headers, and error mapping.
- `schemas.py`: strict typed request and response contracts.
- `db.py`: schema, connection management, foreign keys, WAL, indexes, and audit immutability triggers.
- `service.py`: CRUD, source checks, audit writes, metrics, bounded graph snapshots, and bounded breadth-first path traversal.
- `seed.py`: deterministic, fictional demo records.
- `static/`: responsive browser workspace.
- `tests/`: API, schema, configuration, graph persistence, provenance, and audit coverage.

## Data model

**Sources** record where a claim or source document originated: title, type, optional URI, collection timestamp, analyst-entered reliability, and notes.

**Nodes** are typed records such as a person, organization, location, event, case, evidence reference, vehicle, or digital asset. Every node has a source foreign key, confidence value, and verification status.

**Relationships** connect two distinct nodes and store an explicit relationship type, description, supporting source, confidence, and verification status. A relationship is an assertion with provenance, not proof of guilt or causality.

**Audit events** record creation, update, and archival with actor category, record identifier, relevant source identifier, and timestamp. Sensitive labels and summaries are not copied into audit metadata. Database triggers reject updates and deletes to audit rows.

## Request and transaction flow

1. The API checks the authorization boundary for protected routes.
2. Pydantic validates field types, enum values, bounds, lengths, URLs, and unknown fields.
3. Service operations verify referenced sources and active graph endpoints.
4. The data mutation and corresponding audit event execute in the same SQLite transaction.
5. Explicit response models control fields returned to clients.

Connections enable foreign keys and a busy timeout. File-backed databases use WAL mode. SQL statements bind untrusted values. Graph snapshots and path exploration are bounded to control response size and computation.

## Path interpretation

Path exploration walks explicit active edges using breadth-first search. Reverse traversal means the stored edge is being navigated in reverse; it does not establish a symmetric relationship. An absent path does not establish that a relationship does not exist.

## Deployment

The Docker image includes the app and static assets. It runs as a non-root account with a read-only root filesystem, writable database volume, dropped Linux capabilities, and no-new-privileges. Compose binds to loopback by default. Remote access should use a TLS reverse proxy and a reviewed access layer.

## Extension boundaries

External data feeds or identity resolution should be added only behind reviewed adapters with documented provenance, lawful basis, retention, access controls, and tests. Automated guilt, criminality, or risk scoring is outside this project's intended scope.
