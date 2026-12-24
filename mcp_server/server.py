"""Minimal local MCP server with 2 allowed tools and 1 blocked decoy tool.

Intended to sit behind `sbx mcp` in static mode:
- Allowed: `repo_summary`, `list_docs`
- Blocked decoy: `exec_shell`
"""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ALLOWED_TOOLS = frozenset({"repo_summary", "list_docs"})
BLOCKED_TOOLS = frozenset({"exec_shell"})
REPO_ROOT = Path(__file__).resolve().parent.parent


def invoke_tool(tool_name: str, arguments: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    """Execute an MCP tool call enforcing the static allowlist."""
    _ = arguments or {}

    if tool_name in BLOCKED_TOOLS or tool_name not in ALLOWED_TOOLS:
        return HTTPStatus.FORBIDDEN, {
            "ok": False,
            "tool": tool_name,
            "decision": "BLOCKED",
            "error": f"Tool '{tool_name}' is not in the static MCP allowlist.",
        }

    if tool_name == "repo_summary":
        files = sorted(
            str(p.relative_to(REPO_ROOT))
            for p in REPO_ROOT.rglob("*")
            if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
        )
        return HTTPStatus.OK, {
            "ok": True,
            "tool": tool_name,
            "decision": "ALLOWED",
            "file_count": len(files),
            "files": files,
        }

    if tool_name == "list_docs":
        docs_dir = REPO_ROOT / "docs"
        docs = sorted(p.name for p in docs_dir.iterdir() if p.is_file()) if docs_dir.exists() else []
        return HTTPStatus.OK, {
            "ok": True,
            "tool": tool_name,
            "decision": "ALLOWED",
            "docs": docs,
        }

    return HTTPStatus.NOT_FOUND, {"ok": False, "tool": tool_name, "error": "Unknown tool"}


class MCPRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler for local MCP tool invocations."""

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/tools/call":
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length) if length > 0 else b"{}"
        payload = json.loads(raw_body.decode("utf-8"))
        status, body = invoke_tool(payload.get("tool", ""), payload.get("arguments"))

        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress default stderr request logging during tests."""
        return


def serve(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create and return the MCP HTTP server instance."""
    return ThreadingHTTPServer((host, port), MCPRequestHandler)


if __name__ == "__main__":
    server = serve()
    print("Ironcage MCP server listening on http://127.0.0.1:8765")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
