"""
Structured JSON logging for Heroku deployments.

Usage in app.py:
    from modules.logging_config import configure_logging, RequestLogger
    configure_logging()
    RequestLogger(flask_app)

Usage in any module:
    from modules.logging_config import get_logger
    logger = get_logger(__name__)
"""

import json
import logging
import os
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone

import flask


# ---------------------------------------------------------------------------
# JSON Formatter
# ---------------------------------------------------------------------------

class JSONFormatter(logging.Formatter):
    """Emits one JSON object per log line for structured log drain ingestion."""

    def format(self, record):
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Correlation ID injected by CorrelationFilter
        correlation_id = getattr(record, "correlation_id", None)
        if correlation_id:
            entry["correlation_id"] = correlation_id

        # Merge any extra fields passed via `extra={}`
        reserved = {
            "name", "msg", "args", "created", "relativeCreated", "exc_info",
            "exc_text", "stack_info", "lineno", "funcName", "pathname",
            "filename", "module", "levelno", "levelname", "msecs",
            "processName", "process", "threadName", "thread", "message",
            "taskName", "correlation_id",
        }
        for key, value in record.__dict__.items():
            if key not in reserved and not key.startswith("_"):
                entry[key] = value

        if record.exc_info and record.exc_info[0] is not None:
            entry["exception"] = "".join(traceback.format_exception(*record.exc_info))

        return json.dumps(entry, default=str)


# ---------------------------------------------------------------------------
# Correlation-ID filter (attached to root logger so every handler gets it)
# ---------------------------------------------------------------------------

class CorrelationFilter(logging.Filter):
    """Injects the current request's correlation_id into every log record."""

    def filter(self, record):
        try:
            record.correlation_id = flask.g.get("correlation_id", None)
        except RuntimeError:
            # Outside Flask request context
            record.correlation_id = None
        return True


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def configure_logging():
    """Set up structured JSON logging on stdout with env-configurable level."""
    level = os.environ.get("LOG_LEVEL", "INFO").upper()

    root = logging.getLogger()
    root.setLevel(level)

    # Remove any existing handlers (e.g. from basicConfig) to avoid duplicates
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    handler.addFilter(CorrelationFilter())
    root.addHandler(handler)

    # Suppress noisy loggers
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def get_logger(name):
    """Convenience wrapper around logging.getLogger."""
    return logging.getLogger(name)


# ---------------------------------------------------------------------------
# Flask request middleware
# ---------------------------------------------------------------------------

class RequestLogger:
    """Logs incoming requests and outgoing responses with timing and correlation IDs."""

    def __init__(self, app):
        self.logger = logging.getLogger("request")
        app.before_request(self._before)
        app.after_request(self._after)

    def _before(self):
        correlation_id = uuid.uuid4().hex[:8]
        flask.g.correlation_id = correlation_id
        flask.g.request_start = time.monotonic()
        self.logger.info(
            "request_started",
            extra={
                "method": flask.request.method,
                "path": flask.request.path,
                "remote_addr": flask.request.remote_addr,
            },
        )

    def _after(self, response):
        duration_ms = round((time.monotonic() - flask.g.request_start) * 1000, 2)
        self.logger.info(
            "request_finished",
            extra={
                "method": flask.request.method,
                "path": flask.request.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response
