"""Tests for A2A protocol endpoints."""

import json
import uuid
from unittest.mock import MagicMock

import pytest
from flask import Flask

from a2a import a2a_bp, init_a2a, _extract_text


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_state():
    state = MagicMock()
    state.save_campaign.side_effect = lambda d: {**d, "id": d.get("id") or str(uuid.uuid4())}
    state.get_current.return_value = None
    state.find_segment.return_value = {
        "id": "seg-1",
        "name": "High-Value At-Risk",
        "description": "Customers with high LTV and churn risk",
        "member_count": 14592,
        "confidence": 92,
        "rules": {"inclusion": [], "exclusion": []},
    }
    state.get_campaign.return_value = {"brief": "Win back lapsed customers"}
    return state


@pytest.fixture
def mock_agents():
    marketing = MagicMock()
    marketing._find_matching_segments.return_value = [
        {"id": "seg-1", "name": "High-Value At-Risk", "member_count": 14592, "confidence": 92},
        {"id": "seg-2", "name": "Lapsed Buyers", "member_count": 8230, "confidence": 85},
    ]

    seg = MagicMock()
    seg._recommend_rules.return_value = {
        "inclusion": [{"field": "Churn Risk", "operator": ">=", "value": "0.6", "type": "slider"}],
        "exclusion": [],
    }

    approval = MagicMock()
    approval._llm_validate.return_value = "Segment looks well-targeted for the campaign objective."

    content = MagicMock()
    content._generate_content_for_contact.return_value = "Hi there! We miss you."

    orch = MagicMock()
    orch._parse_strategy.return_value = {
        "steps": [
            {"type": "dispatch", "label": "Dispatch to Email", "detail": "Send email", "members": 14592}
        ],
        "status": "Draft",
    }

    return {
        "marketing_strategy": marketing,
        "segmentation_activation": seg,
        "approval": approval,
        "content_approval": content,
        "orchestration_strategy": orch,
    }


@pytest.fixture
def app(mock_agents, mock_state):
    flask_app = Flask(__name__)
    flask_app.config["TESTING"] = True
    flask_app.register_blueprint(a2a_bp)
    init_a2a(mock_agents, mock_state, MagicMock(), MagicMock())
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


def _a2a_message(text, task_id=None):
    body = {
        "message": {
            "role": "user",
            "parts": [{"type": "text", "text": text}],
        }
    }
    if task_id:
        body["id"] = task_id
    return body


# ---------------------------------------------------------------------------
# _extract_text unit tests
# ---------------------------------------------------------------------------

class TestExtractText:
    def test_single_text_part(self):
        assert _extract_text(_a2a_message("hello")) == "hello"

    def test_multiple_text_parts(self):
        data = {
            "message": {
                "parts": [
                    {"type": "text", "text": "hello"},
                    {"type": "text", "text": "world"},
                ],
            }
        }
        assert _extract_text(data) == "hello world"

    def test_skips_non_text_parts(self):
        data = {
            "message": {
                "parts": [
                    {"type": "image", "url": "http://example.com/img.png"},
                    {"type": "text", "text": "only this"},
                ],
            }
        }
        assert _extract_text(data) == "only this"

    def test_missing_message(self):
        assert _extract_text({}) == ""

    def test_missing_parts(self):
        assert _extract_text({"message": {}}) == ""

    def test_empty_parts(self):
        assert _extract_text({"message": {"parts": []}}) == ""


# ---------------------------------------------------------------------------
# Agent card
# ---------------------------------------------------------------------------

class TestAgentCard:
    def test_returns_card(self, client):
        resp = client.get("/.well-known/agent.json")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["name"] == "Multi-Agent Marketing Platform"
        assert data["version"] == "1.0.0"
        assert len(data["skills"]) == 5
        assert data["capabilities"]["streaming"] is False

    def test_agent_card_json_alias(self, client):
        resp = client.get("/.well-known/agent-card.json")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["name"] == "Multi-Agent Marketing Platform"
        assert len(data["skills"]) == 5

    def test_skill_ids(self, client):
        data = client.get("/.well-known/agent.json").get_json()
        ids = [s["id"] for s in data["skills"]]
        assert ids == ["marketing-strategy", "segmentation-activation", "segment-approval", "content-approval", "orchestration-strategy"]

    def test_per_agent_card(self, client):
        resp = client.get("/a2a/orchestration-strategy/.well-known/agent-card.json")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["name"] == "Orchestration Strategy Agent"
        assert len(data["skills"]) == 1
        assert data["skills"][0]["id"] == "orchestration-strategy"

    def test_per_agent_card_agent_json(self, client):
        resp = client.get("/a2a/marketing-strategy/.well-known/agent.json")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["name"] == "Marketing Strategy Agent"

    def test_per_agent_card_unknown(self, client):
        resp = client.get("/a2a/nonexistent/.well-known/agent-card.json")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Marketing strategy endpoint
# ---------------------------------------------------------------------------

class TestMarketingStrategy:
    def test_success(self, client, mock_agents, mock_state):
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("Win back lapsed customers"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "completed"
        assert "2 matching segment" in data["result"]["parts"][0]["text"]
        assert len(data["artifacts"]) == 2
        mock_state.save_campaign.assert_called_once()
        mock_agents["marketing_strategy"]._find_matching_segments.assert_called_once()

    def test_custom_task_id(self, client):
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("test", task_id="my-id-123"))
        assert resp.get_json()["id"] == "my-id-123"

    def test_generates_id_if_missing(self, client):
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("test"))
        assert resp.get_json()["id"]  # non-empty

    def test_bad_request_no_text(self, client):
        resp = client.post("/a2a/marketing-strategy", json={"id": "t1"})
        assert resp.status_code == 400
        assert resp.get_json()["status"] == "failed"

    def test_agent_exception(self, client, mock_agents):
        mock_agents["marketing_strategy"]._find_matching_segments.side_effect = RuntimeError("boom")
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("test"))
        assert resp.status_code == 500
        assert "boom" in resp.get_json()["error"]["message"]


# ---------------------------------------------------------------------------
# Segmentation-activation endpoint
# ---------------------------------------------------------------------------

class TestSegmentation:
    def test_success(self, client, mock_agents):
        resp = client.post("/a2a/segmentation-activation", json=_a2a_message("Win back lapsed customers"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "completed"
        assert "Churn Risk" in data["result"]["parts"][0]["text"]
        assert data["artifacts"][0]["title"] == "Recommended Rules"

    def test_bad_request(self, client):
        resp = client.post("/a2a/segmentation-activation", json={})
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Segment-approval endpoint
# ---------------------------------------------------------------------------

class TestApproval:
    def test_success(self, client, mock_agents):
        resp = client.post("/a2a/segment-approval", json=_a2a_message("seg-1"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert "well-targeted" in data["result"]["parts"][0]["text"]

    def test_no_segment_found(self, client, mock_state):
        mock_state.find_segment.return_value = None
        resp = client.post("/a2a/segment-approval", json=_a2a_message("nonexistent-id"))
        assert resp.status_code == 404

    def test_fallback_validation(self, client, mock_agents):
        mock_agents["approval"]._llm_validate.return_value = None
        resp = client.post("/a2a/segment-approval", json=_a2a_message("seg-1"))
        data = resp.get_json()
        assert "recommended Approval" in data["result"]["parts"][0]["text"]


# ---------------------------------------------------------------------------
# Content-approval endpoint
# ---------------------------------------------------------------------------

class TestContent:
    def test_success(self, client, mock_agents, monkeypatch):
        fake_contacts = [
            {"name": "Alice Smith", "id": "alice_smith"},
            {"name": "Bob Jones", "id": "bob_jones"},
            {"name": "Carol Lee", "id": "carol_lee"},
        ]
        import types
        fake_module = types.ModuleType("modules.synthetic_data")
        fake_module.build_enriched_member_list = lambda count=10: fake_contacts[:count]
        monkeypatch.setitem(__import__("sys").modules, "modules.synthetic_data", fake_module)

        resp = client.post("/a2a/content-approval", json=_a2a_message("Win back campaign"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["artifacts"]) == 3
        assert "Alice Smith" in data["result"]["parts"][0]["text"]
        assert mock_agents["content_approval"]._generate_content_for_contact.call_count == 3

    def test_bad_request(self, client):
        resp = client.post("/a2a/content-approval", json={"message": {"parts": []}})
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Orchestration-strategy endpoint
# ---------------------------------------------------------------------------

class TestOrchestration:
    def test_success(self, client, mock_agents):
        resp = client.post("/a2a/orchestration-strategy", json=_a2a_message("Split on engagement, send email"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "completed"
        assert "1 step" in data["result"]["parts"][0]["text"]
        assert data["artifacts"][0]["title"] == "Orchestration Flow"
        mock_agents["orchestration_strategy"]._parse_strategy.assert_called_once_with(
            "Split on engagement, send email", 14592
        )

    def test_uses_segment_member_count(self, client, mock_state, mock_agents):
        mock_state.get_current.return_value = "seg-1"
        mock_state.find_segment.return_value = {"id": "seg-1", "member_count": 5000}
        resp = client.post("/a2a/orchestration-strategy", json=_a2a_message("send email"))
        assert resp.status_code == 200
        mock_agents["orchestration_strategy"]._parse_strategy.assert_called_with("send email", 5000)

    def test_bad_request(self, client):
        resp = client.post("/a2a/orchestration-strategy", json={"id": "t1"})
        assert resp.status_code == 400
