"""FastAPI application for LINK."""

from __future__ import annotations

import hmac
import sqlite3
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import Settings
from .db import connect, initialize_database
from .schemas import (
    ArchiveOut,
    HealthOut,
    NodeCreate,
    NodeOut,
    NodePatch,
    NodeType,
    PathOut,
    RelationshipCreate,
    RelationshipOut,
    RelationshipPatch,
    SourceCreate,
    SourceOut,
)
from .seed import seed_demo_data
from .service import (
    MissingRecord,
    archive_node,
    archive_relationship,
    create_node,
    create_relationship,
    create_source,
    dashboard_metrics,
    get_node,
    get_relationship,
    graph_snapshot,
    list_audit,
    list_nodes,
    list_relationships,
    list_sources,
    patch_node,
    patch_relationship,
    shortest_path,
)


STATIC_DIR = Path(__file__).parent / "static"
PUBLIC_API_PATHS = {"/api/health", "/api/health/ready", "/api/docs", "/api/openapi.json"}


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create an application instance, suitable for production or isolated tests."""
    config = settings or Settings.from_env()
    config.validate()
    initialize_database(config.resolved_database_path)
    if config.seed_demo:
        seed_demo_data(config.resolved_database_path)

    application = FastAPI(
        title="LINK | Criminal Intelligence Relationship Knowledge Graph",
        description=(
            "A provenance-first workspace for documenting and exploring sourced "
            "relationships. Graph connections are not findings of guilt or causation."
        ),
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    application.state.settings = config

    if config.allowed_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=list(config.allowed_origins),
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH"],
            allow_headers=["Authorization", "Content-Type"],
            max_age=600,
        )

    @application.middleware("http")
    async def security_and_auth(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/"):
            content_length = request.headers.get("content-length")
            if content_length and content_length.isdigit() and int(content_length) > 1_048_576:
                return JSONResponse(status_code=413, content={"detail": "Request body exceeds 1 MiB."})
        if path.startswith("/api/") and path not in PUBLIC_API_PATHS and config.api_key:
            authorization = request.headers.get("authorization", "")
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() != "bearer" or not hmac.compare_digest(token, config.api_key):
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"detail": "A valid bearer token is required."},
                    headers={"WWW-Authenticate": "Bearer"},
                )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if path == "/api/docs":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data:; font-src 'self' data: https://cdn.jsdelivr.net; "
                "connect-src 'self'; object-src 'none'; base-uri 'self'; "
                "frame-ancestors 'none'; form-action 'self'"
            )
        else:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
                "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
            )
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(sqlite3.IntegrityError)
    async def database_integrity_error(_request: Request, _exc: sqlite3.IntegrityError):
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "The operation conflicts with existing graph data."},
        )

    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @application.get("/api/health", response_model=HealthOut, tags=["Operations"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/api/health/ready", response_model=HealthOut, tags=["Operations"])
    def readiness() -> dict[str, str]:
        try:
            with connect(config.resolved_database_path) as connection:
                connection.execute("SELECT 1").fetchone()
        except sqlite3.Error as exc:
            raise HTTPException(status_code=503, detail="Database is not ready") from exc
        return {"status": "ready"}

    @application.get("/api/dashboard", tags=["Graph"])
    def dashboard():
        with connect(config.resolved_database_path) as connection:
            return dashboard_metrics(connection)

    @application.get("/api/sources", response_model=list[SourceOut], tags=["Sources"])
    def sources(limit: Annotated[int, Query(ge=1, le=100)] = 100):
        with connect(config.resolved_database_path) as connection:
            return list_sources(connection, limit)

    @application.post(
        "/api/sources", response_model=SourceOut, status_code=status.HTTP_201_CREATED, tags=["Sources"]
    )
    def add_source(payload: SourceCreate, request: Request):
        with connect(config.resolved_database_path) as connection:
            return create_source(connection, payload, actor_for(request, config))

    @application.get("/api/nodes", response_model=list[NodeOut], tags=["Entities"])
    def nodes(
        query: Annotated[str | None, Query(max_length=120)] = None,
        kind: NodeType | None = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 100,
    ):
        with connect(config.resolved_database_path) as connection:
            return list_nodes(
                connection,
                query=query.strip() if query and query.strip() else None,
                kind=kind.value if kind else None,
                limit=limit,
            )

    @application.post(
        "/api/nodes", response_model=NodeOut, status_code=status.HTTP_201_CREATED, tags=["Entities"]
    )
    def add_node(payload: NodeCreate, request: Request):
        try:
            with connect(config.resolved_database_path) as connection:
                return create_node(connection, payload, actor_for(request, config))
        except MissingRecord as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @application.get("/api/nodes/{node_id}", response_model=NodeOut, tags=["Entities"])
    def node_detail(node_id: UUID):
        with connect(config.resolved_database_path) as connection:
            result = get_node(connection, str(node_id))
        if not result:
            raise HTTPException(status_code=404, detail="Entity not found")
        return result

    @application.patch("/api/nodes/{node_id}", response_model=NodeOut, tags=["Entities"])
    def update_node(node_id: UUID, payload: NodePatch, request: Request):
        try:
            with connect(config.resolved_database_path) as connection:
                return patch_node(connection, str(node_id), payload, actor_for(request, config))
        except MissingRecord as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @application.post(
        "/api/nodes/{node_id}/archive", response_model=ArchiveOut, tags=["Entities"]
    )
    def retire_node(node_id: UUID, request: Request):
        try:
            with connect(config.resolved_database_path) as connection:
                return archive_node(connection, str(node_id), actor_for(request, config))
        except MissingRecord as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @application.get(
        "/api/relationships", response_model=list[RelationshipOut], tags=["Relationships"]
    )
    def relationships(limit: Annotated[int, Query(ge=1, le=200)] = 100):
        with connect(config.resolved_database_path) as connection:
            return list_relationships(connection, limit)

    @application.post(
        "/api/relationships",
        response_model=RelationshipOut,
        status_code=status.HTTP_201_CREATED,
        tags=["Relationships"],
    )
    def add_relationship(payload: RelationshipCreate, request: Request):
        try:
            with connect(config.resolved_database_path) as connection:
                return create_relationship(connection, payload, actor_for(request, config))
        except MissingRecord as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @application.post(
        "/api/relationships/{relationship_id}/archive",
        response_model=ArchiveOut,
        tags=["Relationships"],
    )
    def retire_relationship(relationship_id: UUID, request: Request):
        try:
            with connect(config.resolved_database_path) as connection:
                return archive_relationship(
                    connection, str(relationship_id), actor_for(request, config)
                )
        except MissingRecord as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @application.get(
        "/api/relationships/{relationship_id}", response_model=RelationshipOut, tags=["Relationships"]
    )
    def relationship_detail(relationship_id: UUID):
        with connect(config.resolved_database_path) as connection:
            result = get_relationship(connection, str(relationship_id))
        if not result:
            raise HTTPException(status_code=404, detail="Relationship not found")
        return result

    @application.patch(
        "/api/relationships/{relationship_id}",
        response_model=RelationshipOut,
        tags=["Relationships"],
    )
    def update_relationship(relationship_id: UUID, payload: RelationshipPatch, request: Request):
        try:
            with connect(config.resolved_database_path) as connection:
                return patch_relationship(
                    connection, str(relationship_id), payload, actor_for(request, config)
                )
        except MissingRecord as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @application.get("/api/graph", tags=["Graph"])
    def graph(
        node_limit: Annotated[int, Query(ge=1, le=500)] = 250,
        edge_limit: Annotated[int, Query(ge=1, le=1_000)] = 1_000,
    ):
        with connect(config.resolved_database_path) as connection:
            return graph_snapshot(
                connection,
                node_limit=min(node_limit, config.max_graph_nodes),
                edge_limit=min(edge_limit, config.max_graph_edges),
            )

    @application.get("/api/paths", response_model=PathOut, tags=["Graph"])
    def paths(
        start_id: UUID,
        end_id: UUID,
        max_depth: Annotated[int, Query(ge=1, le=6)] = 4,
    ):
        try:
            with connect(config.resolved_database_path) as connection:
                return shortest_path(
                    connection,
                    start_id=str(start_id),
                    end_id=str(end_id),
                    max_depth=max_depth,
                )
        except MissingRecord as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @application.get("/api/audit", tags=["Audit"])
    def audit(limit: Annotated[int, Query(ge=1, le=200)] = 50):
        with connect(config.resolved_database_path) as connection:
            return list_audit(connection, limit)

    return application


def actor_for(request: Request, settings: Settings) -> str:
    """Return a non-identifying audit actor label; never persist credentials."""
    return "api-key" if settings.api_key else "local-development"


app = create_app()
