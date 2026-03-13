"""Tests for structured JSON logging configuration."""

import json
import logging
import os
from unittest.mock import patch

import pytest
from flask import Flask

from modules.logging_config import (
    JSONFormatter,
    CorrelationFilter,
    RequestLogger,
    configure_logging,
    get_logger,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_root_logger():
    """Restore root logger state after each test."""
    root = logging.getLogger()
    original_handlers = root.handlers[:]
    original_filters = root.filters[:]
    original_level = root.level
    yield
    root.handlers = original_handlers
    root.filters = original_filters
    root.level = original_level


@pytest.fixture
def app():
    flask_app = Flask(__name__)
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture
def formatter():
    return JSONFormatter()


# ---------------------------------------------------------------------------
# JSONFormatter
# ---------------------------------------------------------------------------

class TestJSONFormatter:
    def test_output_is_valid_json(self, formatter):
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="hello world", args=(), exc_info=None,
        )
        line = formatter.format(record)
        data = json.loads(line)
        assert data["message"] == "hello world"
        assert data["level"] == "INFO"
        assert data["logger"] == "test"
        assert "timestamp" in data

    def test_extra_fields_included(self, formatter):
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="with extras", args=(), exc_info=None,
        )
        record.user_id = "u123"
        record.action = "login"
        line = formatter.format(record)
        data = json.loads(line)
        assert data["user_id"] == "u123"
        assert data["action"] == "login"

    def test_exception_included(self, formatter):
        try:
            raise ValueError("boom")
        except ValueError:
            import sys
            exc_info = sys.exc_info()

        record = logging.LogRecord(
            name="test", level=logging.ERROR, pathname="", lineno=0,
            msg="error occurred", args=(), exc_info=exc_info,
        )
        line = formatter.format(record)
        data = json.loads(line)
        assert "exception" in data
        assert "ValueError: boom" in data["exception"]

    def test_no_exception_field_when_none(self, formatter):
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="ok", args=(), exc_info=None,
        )
        line = formatter.format(record)
        data = json.loads(line)
        assert "exception" not in data

    def test_correlation_id_included_when_set(self, formatter):
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="req", args=(), exc_info=None,
        )
        record.correlation_id = "abc123"
        line = formatter.format(record)
        data = json.loads(line)
        assert data["correlation_id"] == "abc123"


# ---------------------------------------------------------------------------
# configure_logging
# ---------------------------------------------------------------------------

class TestConfigureLogging:
    def test_sets_json_handler_on_root(self):
        configure_logging()
        root = logging.getLogger()
        assert len(root.handlers) == 1
        assert isinstance(root.handlers[0].formatter, JSONFormatter)

    def test_reads_log_level_from_env(self):
        with patch.dict(os.environ, {"LOG_LEVEL": "DEBUG"}):
            configure_logging()
        assert logging.getLogger().level == logging.DEBUG

    def test_defaults_to_info(self):
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("LOG_LEVEL", None)
            configure_logging()
        assert logging.getLogger().level == logging.INFO

    def test_suppresses_noisy_loggers(self):
        configure_logging()
        assert logging.getLogger("werkzeug").level == logging.WARNING
        assert logging.getLogger("urllib3").level == logging.WARNING

    def test_clears_existing_handlers(self):
        logging.basicConfig(level=logging.INFO)
        configure_logging()
        root = logging.getLogger()
        assert len(root.handlers) == 1


# ---------------------------------------------------------------------------
# get_logger
# ---------------------------------------------------------------------------

class TestGetLogger:
    def test_returns_named_logger(self):
        logger = get_logger("mymodule")
        assert logger.name == "mymodule"
        assert isinstance(logger, logging.Logger)


# ---------------------------------------------------------------------------
# RequestLogger middleware
# ---------------------------------------------------------------------------

class TestRequestLogger:
    def test_logs_request_and_response(self, app):
        configure_logging()
        RequestLogger(app)

        with app.test_client() as client:
            @app.route("/ping")
            def ping():
                return "pong"

            resp = client.get("/ping")
            assert resp.status_code == 200

    def test_correlation_id_on_flask_g(self, app):
        configure_logging()
        RequestLogger(app)
        captured = {}

        @app.route("/check")
        def check():
            import flask
            captured["cid"] = flask.g.get("correlation_id")
            return "ok"

        with app.test_client() as client:
            client.get("/check")

        assert captured["cid"] is not None
        assert len(captured["cid"]) == 8

    def test_json_log_contains_request_fields(self, app, capsys):
        configure_logging()
        RequestLogger(app)

        @app.route("/test")
        def test_route():
            return "ok"

        with app.test_client() as client:
            client.get("/test")

        output = capsys.readouterr().out
        lines = [json.loads(line) for line in output.strip().split("\n") if line.strip()]

        started = [l for l in lines if l["message"] == "request_started"]
        finished = [l for l in lines if l["message"] == "request_finished"]

        assert len(started) == 1
        assert started[0]["method"] == "GET"
        assert started[0]["path"] == "/test"

        assert len(finished) == 1
        assert finished[0]["status"] == 200
        assert "duration_ms" in finished[0]
        assert finished[0]["correlation_id"] == started[0]["correlation_id"]
