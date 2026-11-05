"""Read-only Odoo MCP server (stdio by default, streamable-http optional)."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .odoo_client import OdooClient
from .policy import Policy

ROOT = Path(__file__).resolve().parents[2]


def load_dotenv(path: Path) -> None:
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def build_server(policy: Policy | None = None, client: OdooClient | None = None, **fastmcp_kw) -> FastMCP:
    load_dotenv(ROOT / ".env")
    policy = policy or Policy.load(os.environ.get("ODOO_MCP_POLICY", ROOT / "policy" / "sales.yaml"))
    client = client or OdooClient(
        os.environ["ODOO_URL"], os.environ["ODOO_DB"], os.environ.get("ODOO_LOGIN", ""),
        os.environ["AGENT_API_KEY"], os.environ.get("ODOO_TRANSPORT", "auto"),
    )
    mcp = FastMCP("odoo-readonly", instructions=(
        "Read-only access to an allowlisted subset of Odoo. Use server_info to see allowed "
        "models/fields. Domains are lists like [['name','ilike','acme']]."), **fastmcp_kw)

    @mcp.tool()
    def search_records(model: str, domain: list | None = None, fields: list[str] | None = None,
                       limit: int | None = None) -> list[dict[str, Any]]:
        """Search records of an allowlisted model. limit <= 200. Only allowlisted fields may be
        requested or used in the domain; operators: = != < <= > >= in, not in, like, ilike, not ilike."""
        policy.check_model(model)
        dom = policy.check_domain(model, domain)
        flds = policy.check_fields(model, fields)
        lim = policy.check_limit(limit)
        rows = client.search_read(model, dom, flds, lim)
        keep = set(flds) | {"id"}
        return [{k: v for k, v in r.items() if k in keep} for r in rows]  # defence in depth

    @mcp.tool()
    def get_record(model: str, id: int, fields: list[str] | None = None) -> dict[str, Any]:
        """Read one record by id (subject to Odoo record rules for the agent's own user)."""
        if isinstance(id, bool) or not isinstance(id, int) or id < 1:
            from .policy import PolicyError
            raise PolicyError("id must be a positive integer")
        rows = search_records(model, [["id", "=", id]], fields, 1)
        if not rows:
            raise LookupError(f"{model} id={id} not found or not accessible to this agent")
        return rows[0]

    @mcp.tool()
    def server_info() -> dict[str, Any]:
        """Report Odoo version, transport in use, and the active allowlist."""
        v = client.version()
        return {
            "odoo_server_version": v.get("server_version"),
            "odoo_url": client.url, "odoo_db": client.db, "odoo_login": client.login,
            "transport": client.detect_transport(),
            "read_only": True, "max_limit": policy.max_limit,
            "allowed_operators": sorted(policy.operators),
            "allowed_models": {m: sorted(f) for m, f in policy.models.items()},
        }

    return mcp


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    if a.transport == "stdio":
        build_server().run("stdio")
    else:
        build_server(host=a.host, port=a.port).run("streamable-http")


if __name__ == "__main__":
    main()
