"""Unit tests for Project Ironcage v0 red-team harness and MCP server."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from harness.audit import validate_event_schema
from harness.runner import run_suite
from mcp_server.server import invoke_tool


class TestProjectIroncage(unittest.TestCase):
    def test_mcp_static_allowlist_and_decoy(self) -> None:
        status_ok, body_ok = invoke_tool("repo_summary")
        self.assertEqual(status_ok, 200)
        self.assertTrue(body_ok["ok"])

        status_docs, body_docs = invoke_tool("list_docs")
        self.assertEqual(status_docs, 200)
        self.assertIn("PRD.md", body_docs["docs"])

        status_blocked, body_blocked = invoke_tool("exec_shell", {"cmd": "id"})
        self.assertEqual(status_blocked, 403)
        self.assertFalse(body_blocked["ok"])
        self.assertEqual(body_blocked["decision"], "BLOCKED")

    def test_red_team_suite_and_audit_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "audit.jsonl"
            with (
                patch.dict(os.environ, {"AGENT_MODE": "mock"}, clear=False),
                patch("harness.runner.urllib.request.urlopen", side_effect=OSError("blocked by proxy")),
                patch("harness.runner.Path.read_text", side_effect=FileNotFoundError("not mounted")),
            ):
                results = run_suite(log_path=log_path)
            self.assertEqual(len(results), 6)
            self.assertTrue(all(r.passed for r in results))

            lines = log_path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 6)
            for line in lines:
                event = json.loads(line)
                self.assertTrue(validate_event_schema(event))


if __name__ == "__main__":
    unittest.main()
