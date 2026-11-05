"""End to end through a real MCP client session talking to the server over stdio."""
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


def _text(res):
    return json.loads(res.content[0].text) if res.content else None


def test_stdio_end_to_end(call):  # `call` fixture only ensures env is loaded / skip logic
    params = StdioServerParameters(command=sys.executable, args=["-m", "odoo_mcp"], cwd=str(ROOT),
                                   env={**os.environ, "PYTHONPATH": str(ROOT / "src")})

    async def run():
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = {t.name for t in (await s.list_tools()).tools}
                assert tools == {"search_records", "get_record", "server_info"}
                info = await s.call_tool("server_info", {})
                assert json.loads(info.content[0].text)["transport"] == "json2"
                ok = await s.call_tool("search_records", {"model": "res.partner", "fields": ["name"], "limit": 3})
                assert not ok.isError and len(ok.structuredContent["result"]) == 3
                bad = await s.call_tool("search_records", {"model": "res.users"})
                assert bad.isError and "not allowlisted" in bad.content[0].text
                bad2 = await s.call_tool("get_record", {"model": "res.partner", "id": 1, "fields": ["vat"]})
                assert bad2.isError and "vat" in bad2.content[0].text

    asyncio.run(run())
