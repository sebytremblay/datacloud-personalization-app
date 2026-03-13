"""Tests for HeadlessBroker — the headless 12-step pipeline orchestrator."""

import pytest

from modules.state_store import StateStore
from headless_broker import HeadlessBroker, NullSlackClient, PipelineConfig, PipelineResult


# ---------------------------------------------------------------------------
# Fixture: prevent StateStore from reading/writing data/*.json files
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _isolate_state(monkeypatch):
    """Prevent StateStore from reading/writing data/*.json files."""
    monkeypatch.setattr("modules.state_store._load", lambda name: {})
    monkeypatch.setattr("modules.state_store._save", lambda name, data: None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run_default_pipeline():
    """Create a broker with no external APIs and run the default pipeline."""
    state = StateStore()
    broker = HeadlessBroker(state=state, llm=None)
    config = PipelineConfig(brief="Win back high-value at-risk customers")
    result = broker.run_pipeline(config)
    return state, result


# ---------------------------------------------------------------------------
# TestFullPipeline
# ---------------------------------------------------------------------------

class TestFullPipeline:

    def test_pipeline_completes_with_correct_status(self):
        _state, result = _run_default_pipeline()
        assert result.status == "Active \u2014 Orchestrated"

    def test_state_ids_cross_referenced(self):
        state, result = _run_default_pipeline()

        # Current pointers match result
        assert state.get_current("campaign_id") == result.campaign_id
        assert state.get_current("segment_id") == result.segment_id
        assert state.get_current("activation_id") == result.activation_id

        # Segment references the campaign
        segment = state.get_segment(result.segment_id)
        assert segment is not None
        assert segment["campaign_id"] == result.campaign_id

        # Activation references the segment
        activation = state.get_activation(result.activation_id)
        assert activation is not None
        assert activation["segment_id"] == result.segment_id

    def test_audit_trail_contains_auto_approval_entries(self):
        state, result = _run_default_pipeline()

        # Segment approval is recorded on the segment
        segment = state.get_segment(result.segment_id)
        seg_actions = [e["action"] for e in segment.get("audit_trail", [])]
        assert "Auto-approved by Agent Broker" in seg_actions

        # Content and orchestration approvals are recorded on the activation
        activation = state.get_activation(result.activation_id)
        act_actions = [e["action"] for e in activation.get("audit_trail", [])]
        assert "Content auto-approved by Agent Broker" in act_actions
        assert "Orchestration auto-approved by Agent Broker" in act_actions

    def test_audit_trail_contains_sent_for_approval(self):
        state, result = _run_default_pipeline()
        segment = state.get_segment(result.segment_id)
        actions = [entry["action"] for entry in segment.get("audit_trail", [])]

        assert "Sent for approval to Marketing Manager" in actions

    def test_no_pending_action_after_pipeline(self):
        state, result = _run_default_pipeline()
        pending = state.get_current("pending_action")
        assert pending is None or pending == ""

    def test_custom_config_values_flow_through(self):
        state = StateStore()
        broker = HeadlessBroker(state=state, llm=None)
        config = PipelineConfig(
            brief="Black Friday doorbusters",
            budget="$50,000",
            occasion="Black Friday",
            frequency="Weekly",
        )
        result = broker.run_pipeline(config)

        campaign = state.get_campaign(result.campaign_id)
        assert campaign["budget"] == "$50,000"
        assert campaign["occasion"] == "Black Friday"
        assert campaign["frequency"] == "Weekly"

    def test_custom_orchestration_strategy(self):
        state = StateStore()
        broker = HeadlessBroker(state=state, llm=None)
        config = PipelineConfig(
            brief="SMS flash sale",
            orchestration_strategy="Activate all to Marketing Cloud SMS",
        )
        result = broker.run_pipeline(config)

        orch = state.get_orchestration(result.activation_id)
        assert orch is not None
        assert orch.get("steps") is not None
        assert len(orch["steps"]) > 0
        assert orch["strategy_prompt"] == "Activate all to Marketing Cloud SMS"


# ---------------------------------------------------------------------------
# TestNullSlackClient
# ---------------------------------------------------------------------------

class TestNullSlackClient:

    def test_chat_post_message_returns_ok(self):
        resp = NullSlackClient().chat_postMessage(channel="C1", text="hi")
        assert resp["ok"] is True

    def test_users_info_returns_agent_broker(self):
        resp = NullSlackClient().users_info(user="U1")
        assert resp["user"]["real_name"] == "Agent Broker"


# ---------------------------------------------------------------------------
# TestPipelineConfig
# ---------------------------------------------------------------------------

class TestPipelineConfig:

    def test_defaults(self):
        config = PipelineConfig(brief="test")
        assert config.brief == "test"
        assert config.budget == "$10,000"
        assert config.occasion == "None"
        assert config.frequency == "On-demand"
        assert config.orchestration_strategy == ""
        assert config.created_by == "Agent Broker"
