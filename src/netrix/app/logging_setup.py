"""Structured (JSON lines) logging to a rotating file in the user's log directory."""

from __future__ import annotations

import json
import logging
import logging.handlers
from datetime import UTC, datetime
from pathlib import Path

import platformdirs

from netrix import APP_ID

_STANDARD_ATTRS = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    """Formats each record as one JSON object; ``extra=`` fields become keys."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _STANDARD_ATTRS:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def default_log_dir() -> Path:
    """Return the per-user log directory for Netrix."""
    return Path(platformdirs.user_log_dir(APP_ID, appauthor=False))


def configure_logging(directory: Path | None = None, level: int = logging.INFO) -> Path:
    """Send ``netrix`` logs to ``netrix.log`` (5 x 1 MB rotation). Returns the log file path."""
    log_dir = directory or default_log_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / "netrix.log"
    handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
    )
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("netrix")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(level)
    return path
