"""Standpoint: Model Context Protocol (MCP) surface.

A thin adapter that exposes the FastAPI app from :mod:`standpoint.api` as MCP tools,
so any MCP-aware host (an agent runtime, an IDE integration, a custom shell) can call
``position`` (turn a comparison table into a labelled 2D positioning map plus a
written analysis) as a first-class tool. It uses `fastmcp`
(https://github.com/tadata-org/fastmcp): one wrapper publishes the whole existing
HTTP surface, so the routes are never duplicated.

Install the extra to pull in ``fastmcp``::

    pip install "standpoint[mcp]"

Then run the server (HTTP API + MCP endpoint at ``/mcp``)::

    standpoint-mcp                 # console entry point
    python -m standpoint.mcp       # equivalent

Author
------
Warith Harchaoui, https://www.linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

try:
    from fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover - exercised only without the extra
    _msg = 'The MCP surface needs the [mcp] extra: pip install "standpoint[mcp]"'
    # Run as the console script, a traceback would bury this one useful line;
    # a library import keeps the ImportError its callers catch.
    if os.path.basename(sys.argv[0]).startswith("standpoint-mcp"):
        raise SystemExit(_msg) from None
    raise ImportError(_msg) from exc

# Reuse the exact same FastAPI app: MCP is a thin wrapper on top, no new routes.
from standpoint.api import app

# Publish the HTTP endpoints (position / example / upload / download) as MCP tools.
mcp = FastMCP.from_fastapi(
    app=app,
    name="standpoint",
    instructions=(
        "Standpoint MCP tools: turn a comparison table (options x criteria) into a "
        "labelled 2D positioning map (a quadrant / perceptual map) plus a written "
        "analysis, entirely on the local machine."
    ),
)
_mcp_app = mcp.http_app(path="/mcp", json_response=True)
_orig_lifespan = app.router.lifespan_context


@asynccontextmanager
async def _mcp_lifespan(target_app: Any) -> AsyncIterator[None]:
    """Run the API's own lifespan and FastMCP's together, the MCP one inside.

    FastMCP's session manager only starts in its app's lifespan, which a mounted
    sub-app never gets: without this wrapper ``/mcp`` has no session manager
    to serve its requests.
    """
    async with _orig_lifespan(target_app), _mcp_app.lifespan(target_app):
        yield


app.router.lifespan_context = _mcp_lifespan
for _route in _mcp_app.routes:
    app.router.routes.append(_route)


def main(argv: list[str] | None = None) -> None:
    """Console entry point (``standpoint-mcp``): serve the API + MCP endpoint.

    Boots the FastAPI app (now serving both the ``/api/...`` routes and the ``/mcp``
    MCP endpoint) with uvicorn in a single worker. Local-first: binds to loopback by
    default (override with ``--host`` / ``--port`` or ``STANDPOINT_HOST`` /
    ``STANDPOINT_PORT``). A click command, so ``--help`` answers instead of
    starting the server.
    """
    import click

    @click.command(context_settings={"help_option_names": ["-h", "--help"]})
    @click.option("--host", envvar="STANDPOINT_HOST", default="127.0.0.1", show_default=True)
    @click.option("--port", envvar="STANDPOINT_PORT", default=8000, type=int, show_default=True)
    def serve(host: str, port: int) -> None:
        """Serve the Standpoint API and its MCP endpoint (/mcp)."""
        import uvicorn

        click.echo(f"Standpoint API + MCP -> http://{host}:{port}  (MCP at /mcp)")
        uvicorn.run(app, host=host, port=port, workers=1)

    serve.main(args=argv, prog_name="standpoint-mcp")


if __name__ == "__main__":  # pragma: no cover
    main()
