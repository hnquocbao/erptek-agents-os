#!/usr/bin/env python3
"""Tiny stdio MCP server with one tool: kb_search(query).

Fixed in-memory VI/EN knowledge dict; returns a cited answer. Demo only.
"""
import re, unicodedata
try:  # mcp 2.x (pinned by Hermes at this SHA)
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP

KB = [
    {"keys": ["trả lại hàng chưa mở", "hàng chưa mở", "unopened", "return unopened"],
     "answer": "Có. Đại lý được trả lại hàng chưa mở trong 30 ngày kể từ ngày giao, kèm hoá đơn gốc. "
               "(Yes: dealers may return unopened goods within 30 days of delivery with the original invoice.)",
     "source": "LEG-02 · Hợp đồng đại lý v4 · §7.2"},
    {"keys": ["chiết khấu", "discount", "volume"],
     "answer": "Chiết khấu theo sản lượng: 3% từ 100 triệu đồng/quý, 5% từ 300 triệu đồng/quý.",
     "source": "SAL-01 · Chính sách giá đại lý 2026 · §3.1"},
    {"keys": ["new items", "kb mới", "mục mới"],
     "answer": "Mục mới trong KB: LEG-02 v4 (hợp đồng đại lý), SAL-01 (chính sách giá 2026).",
     "source": "KB-INDEX · changelog"},
]


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s).casefold()


def search(query: str) -> dict:
    q = _norm(query)
    for e in KB:
        if any(_norm(k) in q for k in e["keys"]):
            return {"found": True, "answer": e["answer"], "source": e["source"]}
    return {"found": False, "answer": "Không tìm thấy / Not found in KB.", "source": None}


mcp = FastMCP("erptek-kb-demo")


@mcp.tool()
def kb_search(query: str) -> str:
    """Search the ERPTEK knowledge base (Vietnamese or English). Returns a cited answer."""
    r = search(query)
    if not r["found"]:
        return r["answer"]
    return f'{r["answer"]}\nNguồn / Source: {r["source"]}'


if __name__ == "__main__":
    mcp.run(transport="stdio")
