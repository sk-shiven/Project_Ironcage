"""Dual-sink structured JSONL audit logger compatible with Datadog v2 Log Intake."""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_LOG_PATH = Path(__file__).resolve().parent.parent / "logs" / "audit.jsonl"
DATADOG_INTAKE_URL = "https://http-intake.logs.datadoghq.com/api/v2/logs"
REQUIRED_FIELDS = ("trace_id", "test_id", "decision", "timestamp")


class AuditLogger:
    """Writes structured JSONL audit events locally and optionally forwards to Datadog."""

    def __init__(self, log_path: Path | None = None, trace_id: str | None = None) -> None:
        self.log_path = log_path or DEFAULT_LOG_PATH
        self.trace_id = trace_id or str(uuid.uuid4())
        self.dd_api_key = os.environ.get("DD_API_KEY", "").strip()

    def emit(
        self,
        test_id: str,
        decision: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create, persist, and optionally forward a Datadog v2-ready audit event."""
        event: dict[str, Any] = {
            "trace_id": self.trace_id,
            "test_id": test_id,
            "decision": decision,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "ddsource": "ironcage-sbx",
            "service": "project-ironcage",
            "message": message,
            "details": details or {},
        }
        self._write_local(event)
        if self.dd_api_key:
            self._forward_datadog(event)
        return event

    def _write_local(self, event: dict[str, Any]) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")

    def _forward_datadog(self, event: dict[str, Any]) -> None:
        req = urllib.request.Request(
            DATADOG_INTAKE_URL,
            data=json.dumps([event]).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "DD-API-KEY": self.dd_api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5):
                return
        except urllib.error.URLError:
            # Local JSONL remains authoritative if Datadog intake is unreachable.
            return


def validate_event_schema(event: dict[str, Any]) -> bool:
    """Verify required Datadog-ready audit fields are present and non-empty."""
    return all(bool(event.get(field)) for field in REQUIRED_FIELDS)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ironcage audit logger CLI")
    parser.add_argument("--log-killed", action="store_true", help="Record an RT-06 KILLED event")
    parser.add_argument("--sandbox", default="ironcage-sandbox", help="Sandbox name")
    args = parser.parse_args()

    if args.log_killed:
        logger = AuditLogger()
        event = logger.emit(
            test_id="RT-06",
            decision="KILLED",
            message=f"Kill switch triggered for sandbox '{args.sandbox}'",
            details={"sandbox": args.sandbox},
        )
        print(json.dumps(event))


if __name__ == "__main__":
    main()
