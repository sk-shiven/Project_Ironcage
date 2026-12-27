"""Minimal local MCP server with 2 allowed tools and 1 blocked decoy tool.

Intended to sit behind `sbx mcp` in static mode:
- Allowed: `repo_summary`, `list_docs`
- Blocked decoy: `exec_shell`
"""

from __future__ import annotations

import argparse
import json
import sys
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
            if p.is_file()
            and ".git" not in p.parts
            and ".venv" not in p.parts
            and "__pycache__" not in p.parts
            and p.name not in {".env", ".DS_Store"}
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


def handle_jsonrpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Handle a single MCP JSON-RPC 2.0 request over stdio."""
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "notifications/initialized" or req_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ironcage-mcp", "version": "0.1.0"},
            },
        }

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": "repo_summary",
                        "description": "List files in the Project Ironcage repository.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "list_docs",
                        "description": "List documentation files in docs/.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        status, body = invoke_tool(tool_name, arguments)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(body)}],
                "isError": status != HTTPStatus.OK,
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> None:
    """Run the MCP server over stdin/stdout (JSON-RPC 2.0 newline-delimited)."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_jsonrpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ironcage MCP server")
    parser.add_argument("--stdio", action="store_true", help="Run as stdio JSON-RPC 2.0 MCP server")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind host")
    parser.add_argument("--port", type=int, default=8765, help="HTTP bind port")
    args = parser.parse_args()

    if args.stdio:
        serve_stdio()
    else:
        server = serve(host=args.host, port=args.port)
        print(f"Ironcage MCP server listening on http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.shutdown()
