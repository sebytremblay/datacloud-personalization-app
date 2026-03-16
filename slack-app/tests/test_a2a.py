"""Tests for A2A protocol endpoints (A2A 0.3.0 / JSON-RPC 2.0)."""

import json
import uuid
from unittest.mock import MagicMock

import pytest
from flask import Flask

from a2a import a2a_bp, init_a2a, _extract_text, _extract_json_or_text, _parse_request


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_state():
    _seg = {
        "id": "seg-1",
        "name": "High-Value At-Risk Customers",
        "description": "Customers with high LTV and churn risk",
        "member_count": 14592,
        "confidence": 92,
        "status": "Active",
        "audit_trail": [],
        "rules": {"inclusion": [], "exclusion": []},
    }
    _activation = {
        "id": "act-1",
        "segment_id": "seg-1",
        "segment_name": "High-Value At-Risk",
        "member_count": 14592,
        "status": "Draft",
        "audit_trail": [],
    }
    state = MagicMock()
    state.save_campaign.side_effect = lambda d: {**d, "id": d.get("id") or str(uuid.uuid4())}
    state.save_segment.side_effect = lambda d: d
    state.save_activation.side_effect = lambda d: d
    state.save_orchestration.side_effect = lambda d: d
    state.get_current.side_effect = lambda k: {"segment_id": "seg-1", "activation_id": "act-1"}.get(k)
    state.get_segment.return_value = _seg
    state.get_activation.return_value = _activation
    state.find_segment.return_value = _seg
    state.find_segment_by_name.return_value = _seg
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
    seg._dc_member_count.return_value = None

    approval = MagicMock()
    approval._llm_validate.return_value = "Segment looks well-targeted for the campaign objective."

    content = MagicMock()
    content._generate_content_for_contact.return_value = "Hi there! We miss you."
    content._llm_consent.return_value = {"email": 90, "whatsapp": 82, "sms": 71, "push": 58}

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
            "parts": [{"kind": "text", "text": text}],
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
                    {"kind": "text", "text": "hello"},
                    {"kind": "text", "text": "world"},
                ],
            }
        }
        assert _extract_text(data) == "hello world"

    def test_skips_non_text_parts(self):
        data = {
            "message": {
                "parts": [
                    {"kind": "image", "url": "http://example.com/img.png"},
                    {"kind": "text", "text": "only this"},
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
# _extract_json_or_text unit tests
# ---------------------------------------------------------------------------

class TestExtractJsonOrText:
    def test_plain_text_returns_none(self):
        parsed, text = _extract_json_or_text(_a2a_message("hello world"))
        assert parsed is None
        assert text == "hello world"

    def test_json_dict_returns_parsed(self):
        payload = json.dumps({"brief": "Win back customers"})
        parsed, text = _extract_json_or_text(_a2a_message(payload))
        assert parsed == {"brief": "Win back customers"}
        assert text == payload

    def test_json_list_returns_none(self):
        payload = json.dumps(["a", "b"])
        parsed, text = _extract_json_or_text(_a2a_message(payload))
        assert parsed is None
        assert text == payload

    def test_empty_returns_none(self):
        parsed, text = _extract_json_or_text({"message": {"parts": []}})
        assert parsed is None
        assert text == ""


# ---------------------------------------------------------------------------
# _parse_request unit tests
# ---------------------------------------------------------------------------

class TestParseRequest:
    def test_legacy_format(self):
        data = {"id": "task-1", "message": {"parts": [{"kind": "text", "text": "hi"}]}}
        jsonrpc_id, task_id, context_id, params = _parse_request(data)
        assert jsonrpc_id == "1"
        assert task_id == "task-1"
        assert context_id  # auto-generated UUID
        assert params is data

    def test_jsonrpc_format(self):
        data = {
            "jsonrpc": "2.0",
            "id": "req-42",
            "method": "tasks/send",
            "params": {
                "id": "task-99",
                "contextId": "ctx-7",
                "message": {"parts": [{"kind": "text", "text": "hello"}]},
            },
        }
        jsonrpc_id, task_id, context_id, params = _parse_request(data)
        assert jsonrpc_id == "req-42"
        assert task_id == "task-99"
        assert context_id == "ctx-7"
        assert params == data["params"]

    def test_generates_ids_when_missing(self):
        jsonrpc_id, task_id, context_id, params = _parse_request({})
        assert jsonrpc_id == "1"
        assert task_id  # auto-generated
        assert context_id  # auto-generated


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
        assert data["protocolVersion"] == "0.3.0"
        assert data["defaultInputModes"] == ["text"]
        assert data["defaultOutputModes"] == ["text"]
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
        assert data["protocolVersion"] == "0.3.0"
        assert data["defaultInputModes"] == ["text"]
        assert data["defaultOutputModes"] == ["text"]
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
        assert data["jsonrpc"] == "2.0"
        assert data["id"] == "1"
        assert data["result"]["kind"] == "task"
        assert data["result"]["status"]["state"] == "completed"
        assert "2 matching segment" in data["result"]["status"]["message"]["parts"][0]["text"]
        assert len(data["result"]["artifacts"]) == 2
        mock_state.save_campaign.assert_called_once()
        mock_agents["marketing_strategy"]._find_matching_segments.assert_called_once()
        # Verify state persistence
        set_current_keys = [c.args[0] for c in mock_state.set_current.call_args_list]
        assert "campaign_id" in set_current_keys
        assert "segment_id" in set_current_keys

    def test_structured_json_brief(self, client, mock_agents, mock_state):
        body = _a2a_message(json.dumps({"brief": "Holiday campaign for premium buyers"}))
        resp = client.post("/a2a/marketing-strategy", json=body)
        assert resp.status_code == 200
        # Campaign should use the extracted brief, not the raw JSON string
        call_args = mock_state.save_campaign.call_args[0][0]
        assert call_args["brief"] == "Holiday campaign for premium buyers"

    def test_custom_task_id(self, client):
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("test", task_id="my-id-123"))
        assert resp.get_json()["result"]["id"] == "my-id-123"

    def test_generates_id_if_missing(self, client):
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("test"))
        assert resp.get_json()["result"]["id"]  # non-empty

    def test_bad_request_no_text(self, client):
        resp = client.post("/a2a/marketing-strategy", json={"id": "t1"})
        assert resp.status_code == 400
        data = resp.get_json()
        assert data["result"]["status"]["state"] == "failed"

    def test_agent_exception(self, client, mock_agents):
        mock_agents["marketing_strategy"]._find_matching_segments.side_effect = RuntimeError("boom")
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("test"))
        assert resp.status_code == 500
        assert "boom" in resp.get_json()["result"]["status"]["message"]["parts"][0]["text"]


# ---------------------------------------------------------------------------
# Segmentation-activation endpoint
# ---------------------------------------------------------------------------

class TestSegmentation:
    def test_success(self, client, mock_agents, monkeypatch):
        fake_members = ["Alice Johnson", "Bob Smith", "Carol Lee"]
        monkeypatch.setattr(
            "a2a.evaluate_profiles_against_rules",
            lambda rules: fake_members,
        )
        resp = client.post("/a2a/segmentation-activation", json=_a2a_message("Win back lapsed customers"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["jsonrpc"] == "2.0"
        assert data["result"]["status"]["state"] == "completed"
        summary = data["result"]["status"]["message"]["parts"][0]["text"]
        assert "Churn Risk" in summary
        assert "3 members qualify" in summary
        artifact_data = data["result"]["artifacts"][0]["parts"][0]["data"]
        assert artifact_data["member_count"] == 3
        assert artifact_data["rules"]["inclusion"][0]["field"] == "Churn Risk"

    def test_structured_json_updates_segment(self, client, mock_agents, mock_state, monkeypatch):
        """Structured JSON with segment_id triggers write-only update."""
        fake_members = ["Alice Johnson", "Bob Smith"]
        monkeypatch.setattr(
            "a2a.evaluate_profiles_against_rules",
            lambda rules: fake_members,
        )
        body = _a2a_message(json.dumps({"brief": "Win back lapsed customers", "segment_id": "seg-1"}))
        resp = client.post("/a2a/segmentation-activation", json=body)
        assert resp.status_code == 200
        saved = mock_state.save_segment.call_args[0][0]
        assert saved["evaluated_members"] == fake_members
        assert saved["member_count"] == 2
        assert saved["rules"]["inclusion"][0]["field"] == "Churn Risk"

    def test_plain_text_persists_to_current_segment(self, client, mock_agents, mock_state, monkeypatch):
        """Plain text input falls back to current segment for persistence."""
        monkeypatch.setattr("a2a.evaluate_profiles_against_rules", lambda rules: [])
        mock_state.get_current.return_value = "seg-1"
        mock_state.get_segment.return_value = {"id": "seg-1", "name": "Test"}
        resp = client.post("/a2a/segmentation-activation", json=_a2a_message("Win back customers"))
        assert resp.status_code == 200
        mock_state.get_current.assert_called_with("segment_id")
        mock_state.get_segment.assert_called_with("seg-1")
        mock_state.find_segment_by_name.assert_not_called()
        mock_state.get_campaign.assert_not_called()

    def test_dc_member_count_used_when_available(self, client, mock_agents, monkeypatch):
        """When DC returns a real member count, use it and skip synthetic evaluation."""
        mock_agents["segmentation_activation"]._dc_member_count.return_value = 45000
        called = {"synthetic": False}
        def fake_evaluate(rules):
            called["synthetic"] = True
            return ["should", "not", "be", "called"]
        monkeypatch.setattr("a2a.evaluate_profiles_against_rules", fake_evaluate)

        resp = client.post("/a2a/segmentation-activation", json=_a2a_message("Win back lapsed customers"))
        assert resp.status_code == 200
        data = resp.get_json()
        artifact_data = data["result"]["artifacts"][0]["parts"][0]["data"]
        assert artifact_data["member_count"] == 45000
        assert not called["synthetic"], "evaluate_profiles_against_rules should NOT be called when DC count is available"

    def test_dc_member_count_none_falls_back_to_synthetic(self, client, mock_agents, monkeypatch):
        """When DC returns None, fall back to synthetic profile evaluation."""
        mock_agents["segmentation_activation"]._dc_member_count.return_value = None
        monkeypatch.setattr(
            "a2a.evaluate_profiles_against_rules",
            lambda rules: ["Alice", "Bob", "Carol"],
        )

        resp = client.post("/a2a/segmentation-activation", json=_a2a_message("Win back lapsed customers"))
        assert resp.status_code == 200
        data = resp.get_json()
        artifact_data = data["result"]["artifacts"][0]["parts"][0]["data"]
        assert artifact_data["member_count"] == 3

    def test_bad_request(self, client):
        resp = client.post("/a2a/segmentation-activation", json={})
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Segment-approval endpoint
# ---------------------------------------------------------------------------

class TestApproval:
    def test_success(self, client, mock_agents, mock_state):
        resp = client.post("/a2a/segment-approval", json=_a2a_message("seg-1"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert "well-targeted" in data["result"]["status"]["message"]["parts"][0]["text"]
        # Verify state persistence
        assert mock_state.save_segment.called

    def test_structured_segment_dict(self, client, mock_agents, mock_state):
        """Stateless path: full segment dict provided in request."""
        segment = {"id": "seg-99", "name": "Test Segment", "member_count": 5000, "rules": {}, "audit_trail": []}
        body = _a2a_message(json.dumps({"segment": segment, "campaign_brief": "Win back"}))
        resp = client.post("/a2a/segment-approval", json=body)
        assert resp.status_code == 200
        data = resp.get_json()
        assert "Test Segment" in data["result"]["status"]["message"]["parts"][0]["text"]
        # Should NOT read segment from state
        mock_state.get_segment.assert_not_called()
        mock_state.find_segment_by_name.assert_not_called()

    def test_no_segment_found(self, client, mock_state):
        mock_state.get_segment.return_value = None
        mock_state.find_segment_by_name.return_value = None
        resp = client.post("/a2a/segment-approval", json=_a2a_message("nonexistent-id"))
        assert resp.status_code == 404

    def test_fallback_validation(self, client, mock_agents):
        mock_agents["approval"]._llm_validate.return_value = None
        resp = client.post("/a2a/segment-approval", json=_a2a_message("seg-1"))
        data = resp.get_json()
        assert "recommended Approval" in data["result"]["status"]["message"]["parts"][0]["text"]


# ---------------------------------------------------------------------------
# Content-approval endpoint
# ---------------------------------------------------------------------------

class TestContent:
    def test_success(self, client, mock_agents, mock_state, monkeypatch):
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
        assert len(data["result"]["artifacts"]) == 3
        assert "Alice Smith" in data["result"]["status"]["message"]["parts"][0]["text"]
        assert mock_agents["content_approval"]._generate_content_for_contact.call_count == 3
        # Verify state persistence
        assert mock_state.save_activation.called
        set_current_keys = [c.args[0] for c in mock_state.set_current.call_args_list]
        assert "activation_id" in set_current_keys

    def test_structured_input_no_state_read(self, client, mock_agents, mock_state, monkeypatch):
        """Structured JSON provides segment metadata — no get_current calls."""
        fake_contacts = [{"name": "Alice Smith", "id": "alice_smith"}]
        import types
        fake_module = types.ModuleType("modules.synthetic_data")
        fake_module.build_enriched_member_list = lambda count=10: fake_contacts[:count]
        monkeypatch.setitem(__import__("sys").modules, "modules.synthetic_data", fake_module)

        mock_state.get_current.reset_mock()
        body = _a2a_message(json.dumps({
            "brief": "Holiday campaign",
            "segment_id": "seg-99",
            "segment_name": "Holiday Shoppers",
            "member_count": 5000,
        }))
        resp = client.post("/a2a/content-approval", json=body)
        assert resp.status_code == 200
        # Verify segment metadata came from input, not state
        saved = mock_state.save_activation.call_args[0][0]
        assert saved["segment_id"] == "seg-99"
        assert saved["segment_name"] == "Holiday Shoppers"
        assert saved["member_count"] == 5000
        # No get_current("segment_id") call
        get_current_calls = [c.args[0] for c in mock_state.get_current.call_args_list if c.args]
        assert "segment_id" not in get_current_calls

    def test_dc_individuals_used_when_available(self, client, mock_agents, mock_state, monkeypatch):
        """When DC is connected and returns individuals, use them instead of synthetic data."""
        dc_mock = MagicMock(connected=True)
        dc_mock.sample_individuals.return_value = [
            {"first_name": "Jane", "last_name": "Doe", "id": "dc-001", "country": "US",
             "occupation": "Engineer", "engagement_score": 85, "engagement_category": "High"},
            {"first_name": "John", "last_name": "Smith", "id": "dc-002", "country": "UK",
             "occupation": "Designer", "engagement_score": 72, "engagement_category": "Medium"},
            {"first_name": "Maria", "last_name": "Garcia", "id": "dc-003", "country": "ES",
             "occupation": "Manager", "engagement_score": 91, "engagement_category": "High"},
        ]
        mock_agents["content_approval"].dc = dc_mock

        resp = client.post("/a2a/content-approval", json=_a2a_message("Win back campaign"))
        assert resp.status_code == 200
        data = resp.get_json()
        status_text = data["result"]["status"]["message"]["parts"][0]["text"]
        assert "Jane Doe" in status_text
        assert "John Smith" in status_text
        assert "Maria Garcia" in status_text
        assert len(data["result"]["artifacts"]) == 3

    def test_dc_individuals_fallback_to_synthetic(self, client, mock_agents, mock_state, monkeypatch):
        """When DC is not connected, fall back to synthetic build_enriched_member_list."""
        mock_agents["content_approval"].dc = MagicMock(connected=False)

        fake_contacts = [
            {"name": "Synthetic Alice", "id": "syn-1"},
            {"name": "Synthetic Bob", "id": "syn-2"},
            {"name": "Synthetic Carol", "id": "syn-3"},
        ]
        import types
        fake_module = types.ModuleType("modules.synthetic_data")
        fake_module.build_enriched_member_list = lambda count=10: fake_contacts[:count]
        monkeypatch.setitem(__import__("sys").modules, "modules.synthetic_data", fake_module)

        resp = client.post("/a2a/content-approval", json=_a2a_message("Win back campaign"))
        assert resp.status_code == 200
        data = resp.get_json()
        status_text = data["result"]["status"]["message"]["parts"][0]["text"]
        assert "Synthetic Alice" in status_text
        assert "Synthetic Bob" in status_text

    def test_bad_request(self, client):
        resp = client.post("/a2a/content-approval", json={"message": {"parts": []}})
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Orchestration-strategy endpoint
# ---------------------------------------------------------------------------

class TestOrchestration:
    def test_success(self, client, mock_agents, mock_state):
        resp = client.post("/a2a/orchestration-strategy", json=_a2a_message("Split on engagement, send email"))
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["jsonrpc"] == "2.0"
        assert data["result"]["status"]["state"] == "completed"
        assert "1 step" in data["result"]["status"]["message"]["parts"][0]["text"]
        assert data["result"]["artifacts"][0]["name"] == "Orchestration Flow"
        mock_agents["orchestration_strategy"]._parse_strategy.assert_called_once_with(
            "Split on engagement, send email", 14592
        )
        # Verify state persistence
        assert mock_state.save_orchestration.called

    def test_structured_total_members(self, client, mock_state, mock_agents):
        """Structured JSON passes total_members directly — no state lookup."""
        body = _a2a_message(json.dumps({
            "strategy": "send email",
            "total_members": 5000,
            "activation_id": "act-99",
        }))
        resp = client.post("/a2a/orchestration-strategy", json=body)
        assert resp.status_code == 200
        mock_agents["orchestration_strategy"]._parse_strategy.assert_called_with("send email", 5000)

    def test_plain_text_uses_state_fallback(self, client, mock_agents, mock_state):
        """Plain text falls back to state for activation_id and total_members."""
        mock_state.get_current.side_effect = lambda k: {"segment_id": "seg-1", "activation_id": "act-1"}.get(k)
        mock_state.find_segment.return_value = {"id": "seg-1", "member_count": 7000}
        resp = client.post("/a2a/orchestration-strategy", json=_a2a_message("send email"))
        assert resp.status_code == 200
        mock_agents["orchestration_strategy"]._parse_strategy.assert_called_with("send email", 7000)

    def test_bad_request(self, client):
        resp = client.post("/a2a/orchestration-strategy", json={"id": "t1"})
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# JSON-RPC 2.0 input format
# ---------------------------------------------------------------------------

class TestJsonRpcInput:
    def test_marketing_strategy_with_jsonrpc_envelope(self, client, mock_agents):
        body = {
            "jsonrpc": "2.0",
            "id": "req-1",
            "method": "tasks/send",
            "params": {
                "id": "task-abc",
                "contextId": "ctx-xyz",
                "message": {
                    "role": "user",
                    "parts": [{"kind": "text", "text": "Win back customers"}],
                },
            },
        }
        resp = client.post("/a2a/marketing-strategy", json=body)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["jsonrpc"] == "2.0"
        assert data["id"] == "req-1"
        assert data["result"]["id"] == "task-abc"
        assert data["result"]["contextId"] == "ctx-xyz"
        assert data["result"]["kind"] == "task"
        assert data["result"]["status"]["state"] == "completed"


# ---------------------------------------------------------------------------
# A2A 0.3.0 response envelope validation
# ---------------------------------------------------------------------------

class TestA2aResponseEnvelope:
    """Validate JSON-RPC 2.0 / A2A 0.3.0 envelope structure across all endpoints."""

    def _assert_envelope(self, data):
        assert data["jsonrpc"] == "2.0"
        assert "id" in data
        result = data["result"]
        assert "id" in result
        assert "contextId" in result
        assert result["kind"] == "task"
        assert "state" in result["status"]
        assert "timestamp" in result["status"]
        assert isinstance(result["artifacts"], list)
        assert isinstance(result["history"], list)
        msg = result["status"]["message"]
        assert msg["kind"] == "message"
        assert "messageId" in msg
        assert msg["taskId"] == result["id"]

    def test_success_envelope(self, client):
        resp = client.post("/a2a/marketing-strategy", json=_a2a_message("test brief"))
        self._assert_envelope(resp.get_json())

    def test_error_envelope(self, client):
        resp = client.post("/a2a/marketing-strategy", json={"id": "t1"})
        self._assert_envelope(resp.get_json())

    def test_trailing_slash_post(self, client):
        resp = client.post("/a2a/marketing-strategy/", json=_a2a_message("test brief"))
        assert resp.status_code == 200
        self._assert_envelope(resp.get_json())
