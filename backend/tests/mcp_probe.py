"""Probe Alumnx Jobs MCP: list tools and schemas, call both read-only search tools. No secrets printed."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.mcp_client import MCPClient, tool_text  # noqa: E402


def main() -> int:
    with MCPClient() as mcp:
        tools = mcp.list_tools()
        print("TOOLS:")
        for t in tools:
            print(" -", t.get("name"), "::", (t.get("description") or "")[:160])
            print("   schema:", json.dumps(t.get("inputSchema") or {})[:600])
        kw = next((t for t in tools if t.get("name") == "search_jobs_by_keyword"), None)
        if kw:
            props = (kw.get("inputSchema") or {}).get("properties", {})
            args = {}
            for k, spec in props.items():
                if spec.get("type") in ("integer", "number"):
                    args[k] = int(spec.get("default", 5) or 5)
                elif spec.get("type") == "boolean":
                    args[k] = False
                elif "location" in k.lower():
                    args[k] = "Hyderabad"
                else:
                    args[k] = "python backend developer"
            print("\nCALL search_jobs_by_keyword args:", args)
            res = mcp.call_tool("search_jobs_by_keyword", args)
            txt = tool_text(res)
            print("result keys:", list(res.keys()), "| text len:", len(txt))
            print("text head:", txt[:1200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
