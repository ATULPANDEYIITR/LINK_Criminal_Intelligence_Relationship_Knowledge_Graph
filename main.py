"""Command-line entry point for the LINK web application."""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    host = os.getenv("LINK_HOST", "127.0.0.1")
    port = int(os.getenv("LINK_PORT", "8000"))
    uvicorn.run("link_graph.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
