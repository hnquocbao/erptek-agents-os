import asyncio
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from odoo_mcp.server import build_server, load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")


@pytest.fixture(scope="session")
def server():
    if "AGENT_API_KEY" not in os.environ:
        pytest.skip("odoo-mcp/.env missing: run infra/odoo/run.sh agent-user")
    return build_server()


@pytest.fixture(scope="session")
def call(server):
    """call(tool, **args) -> structured python result; raises on tool error."""
    from mcp.server.fastmcp.exceptions import ToolError

    def _call(tool, **args):
        try:
            res = asyncio.run(server.call_tool(tool, args))
        except ToolError as e:
            raise RuntimeError(str(e)) from e
        content, structured = res if isinstance(res, tuple) else (res, None)
        if structured is not None:
            return structured.get("result", structured)
        import json
        return json.loads(content[0].text)

    return _call
