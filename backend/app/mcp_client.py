"""Minimal MCP client over Streamable HTTP for the Alumnx Jobs server.

Only tools in ALLOWED_TOOLS can be called. post_job is never allowed.
The personal MCP URL comes from env ALUMNX_MCP_URL and is never logged.
"""

import json

import httpx

from . import config

ALLOWED_TOOLS = {"search_jobs_by_resume", "search_jobs_by_keyword"}
PROTOCOL_VERSION = "2025-03-26"


class MCPError(Exception):
    pass


class MCPClient:
    def __init__(self, url: str | None = None, timeout: float = 30.0):
        self.url = (url if url is not None else config.ALUMNX_MCP_URL).strip()
        self.timeout = timeout
        self.session_id: str | None = None
        self._id = 0
        self._client: httpx.Client | None = None

    def __enter__(self) -> "MCPClient":
        if not self.url:
            raise MCPError("Alumnx Jobs MCP link is not set. Add ALUMNX_MCP_URL to the server env.")
        self._client = httpx.Client(timeout=self.timeout)
        self._post({"jsonrpc": "2.0", "id": self._next(), "method": "initialize", "params": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "alumnx-assistant", "version": "1.0"},
        }})
        self._notify({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return self

    def __exit__(self, *exc) -> None:
        if self._client is not None:
            self._client.close()

    def _next(self) -> int:
        self._id += 1
        return self._id

    def _headers(self) -> dict:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        return h

    @staticmethod
    def _parse(resp: httpx.Response) -> dict | None:
        ctype = resp.headers.get("content-type", "")
        text = resp.text
        if "text/event-stream" in ctype:
            last = None
            for line in text.splitlines():
                if line.startswith("data:"):
                    data = line[5:].strip()
                    if not data:
                        continue
                    try:
                        msg = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(msg, dict) and ("result" in msg or "error" in msg) and "id" in msg:
                        last = msg
            return last
        if not text.strip():
            return None
        return resp.json()

    def _handle(self, resp: httpx.Response) -> dict | None:
        sid = resp.headers.get("mcp-session-id")
        if sid:
            self.session_id = sid
        if resp.status_code >= 400:
            raise MCPError(f"MCP HTTP {resp.status_code}: {resp.text[:200]}")
        msg = self._parse(resp)
        if msg and "error" in msg:
            err = msg["error"]
            raise MCPError(f"MCP error: {str(err.get('message', err))[:200]}")
        return msg

    def _post(self, payload: dict) -> dict | None:
        resp = self._client.post(self.url, json=payload, headers=self._headers())
        return self._handle(resp)

    def _notify(self, payload: dict) -> None:
        # Some servers reject the initialized notification; it is safe to ignore.
        resp = self._client.post(self.url, json=payload, headers=self._headers())
        try:
            self._handle(resp)
        except MCPError:
            pass

    def list_tools(self) -> list[dict]:
        msg = self._post({"jsonrpc": "2.0", "id": self._next(), "method": "tools/list", "params": {}})
        return ((msg or {}).get("result") or {}).get("tools") or []

    def call_tool(self, name: str, arguments: dict) -> dict:
        if name not in ALLOWED_TOOLS:
            raise MCPError(f"Tool '{name}' is blocked by the allow-list.")
        msg = self._post({"jsonrpc": "2.0", "id": self._next(), "method": "tools/call",
                          "params": {"name": name, "arguments": arguments}})
        result = (msg or {}).get("result") or {}
        if result.get("isError"):
            raise MCPError("MCP tool returned an error: " + json.dumps(result)[:200])
        return result

    def tools_by_name(self) -> dict:
        return {t.get("name"): t for t in self.list_tools()}


def tool_text(result: dict) -> str:
    """Get plain text from an MCP tools/call result."""
    parts = []
    for c in result.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "text":
            parts.append(c.get("text", ""))
    if not parts and "structuredContent" in result:
        parts.append(json.dumps(result["structuredContent"]))
    return "\n".join(parts)
