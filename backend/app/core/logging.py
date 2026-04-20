from __future__ import annotations

# Single-line JSON logs on stdout — fine for local dev and for any future
# container runtime that ingests stdout (Loki, Cloud Logging, etc.). No file
# handlers, no rotation: those are deployment concerns, not app concerns.
import json
import logging
import sys
from datetime import UTC, datetime

from app.core.config import Settings


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created, tz=UTC).isoformat()
        return json.dumps(
            {
                "ts": ts,
                "level": record.levelname,
                "logger": record.name,
                "msg": record.getMessage(),
            }
        )


def configure_logging(settings: Settings) -> None:
    """Configure root logger once. Safe to call multiple times (idempotent)."""
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter())
    root.addHandler(handler)
    root.setLevel(settings.LOG_LEVEL.upper())
