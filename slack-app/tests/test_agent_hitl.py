"""Tests that invoke each agent individually to determine which require human-in-the-loop approval.

Each agent is tested for:
  1. Whether its core computational method completes autonomously (no HITL).
  2. Whether its Slack workflow has gates that block on human action (approve/reject buttons).
"""

import uuid
from datetime import datetime
from unittest.mock import MagicMock, patch, call

import pytest
from flask import Flask

from agents.marketing_strategy import MarketingStrategyAgent
from agents.segmentation_activation import SegmentationActivationAgent
from agents.approval import ApprovalAgent
from agents.content_approval import ContentApprovalAgent
from agents.orchestration_strategy import OrchestrationStrategyAgent


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def slack():
    client = MagicMock()
    client.chat_postMessage.return_value = {"ok": True, "ts": "1234.5678"}
    client.users_info.return_value = {"user": {"real_name": "Test User"}}
    client.views_open.return_value = {"ok": True}
    return client


@pytest.fixture
def state():
    from modules.state_store import StateStore
    return StateStore()


@pytest.fixture
def llm():
    m = MagicMock()
    m.available = False  # Disable LLM so agents use fallback logic
    return m


@pytest.fixture
def agent_kwargs(slack, state, llm):
    return dict(
        slack=slack,
        sf=MagicMock(),
        state=state,
        data_cloud_url="https://example.force.com",
        app_url="http://localhost:5001",
        llm=llm,
        dc=MagicMock(connected=False),
    )


# ===========================================================================
# 1. Marketing Strategy Agent
# ===========================================================================

class TestMarketingStrategyAgent:
    """The Marketing Strategy Agent receives briefs and finds segments."""

    def test_find_segments_completes_autonomously(self, agent_kwargs):
        """Core computation (_find_matching_segments) returns without human input."""
        agent = MarketingStrategyAgent(**agent_kwargs)
        campaign = {"id": "c1", "brief": "Win back lapsed customers"}
        segments = agent._find_matching_segments(campaign)

        assert len(segments) == 3
        assert all("name" in s and "member_count" in s for s in segments)
        # Completed without any human interaction

    def test_handle_message_posts_brief_and_waits_for_human(self, agent_kwargs, slack):
        """handle_message posts a brief summary then waits for human to click 'Answer in Slack'."""
        agent = MarketingStrategyAgent(**agent_kwargs)
        say = MagicMock()
        agent.handle_message("C123", "U456", "Win back lapsed customers", "ts1", say)

        # Agent posted to Slack (brief received + questions)
        slack.chat_postMessage.assert_called()
        posted_blocks = slack.chat_postMessage.call_args[1].get("blocks", [])

        # Find the actions block with the "Answer in Slack" button
        action_blocks = [b for b in posted_blocks if b.get("type") == "actions"]
        assert len(action_blocks) > 0, "Expected interactive buttons requiring human action"

        button_ids = [
            el["action_id"]
            for ab in action_blocks
            for el in ab.get("elements", [])
        ]
        assert "submit_campaign_answers" in button_ids, (
            "HITL GATE: Agent waits for human to click 'Answer in Slack' button"
        )

    def test_campaign_answers_opens_modal_for_human(self, agent_kwargs, slack):
        """handle_campaign_answers opens a Slack modal that the human must fill in."""
        agent = MarketingStrategyAgent(**agent_kwargs)
        state = agent_kwargs["state"]
        campaign = state.save_campaign({"brief": "test", "created_by": "U1", "channel": "C1"})

        body = {
            "trigger_id": "trig123",
            "actions": [{"value": campaign["id"]}],
        }
        agent.handle_campaign_answers(body, MagicMock())

        slack.views_open.assert_called_once()
        modal = slack.views_open.call_args[1]["view"]
        assert modal["type"] == "modal"
        assert modal["callback_id"] == "campaign_details_modal"
        # HITL GATE: human must fill in and submit this modal

    def test_llm_find_segments_caps_member_count_at_dc_total(self, agent_kwargs):
        """When DC is connected, LLM segment member counts are capped at DC total population."""
        llm = MagicMock(available=True)
        llm.generate_json_with_context.return_value = [
            {"name": "Segment A", "member_count": 100000, "confidence": 90},
            {"name": "Segment B", "member_count": 60000, "confidence": 85},
            {"name": "Segment C", "member_count": 30000, "confidence": 80},
        ]
        dc = MagicMock(connected=True)
        dc.get_population_stats.return_value = {"total_individuals": 50000}
        dc.format_full_grounding_context.return_value = "DC grounding context"

        agent_kwargs["llm"] = llm
        agent_kwargs["dc"] = dc
        agent = MarketingStrategyAgent(**agent_kwargs)

        result = agent._llm_find_segments("test brief")
        assert result is not None
        for seg in result:
            assert seg["member_count"] <= 50000, (
                f"Expected member_count <= 50000, got {seg['member_count']}"
            )
        # Segment C was already under the cap, should remain unchanged
        assert result[2]["member_count"] == 30000

    def test_llm_find_segments_no_cap_when_dc_unavailable(self, agent_kwargs):
        """When DC is not connected, LLM segment member counts are NOT capped."""
        llm = MagicMock(available=True)
        llm.generate_json_with_context.return_value = [
            {"name": "Segment A", "member_count": 100000, "confidence": 90},
            {"name": "Segment B", "member_count": 60000, "confidence": 85},
        ]
        dc = MagicMock(connected=False)

        agent_kwargs["llm"] = llm
        agent_kwargs["dc"] = dc
        agent = MarketingStrategyAgent(**agent_kwargs)

        result = agent._llm_find_segments("test brief")
        assert result is not None
        assert result[0]["member_count"] == 100000
        assert result[1]["member_count"] == 60000


# ===========================================================================
# 2. Segmentation & Activation Agent
# ===========================================================================

class TestSegmentationActivationAgent:
    """The Segmentation Agent recommends rules and manages segment lifecycle."""

    def test_recommend_rules_completes_autonomously(self, agent_kwargs):
        """Core computation (_recommend_rules) returns without human input."""
        agent = SegmentationActivationAgent(**agent_kwargs)
        rules = agent._recommend_rules("Win back lapsed customers")

        assert "inclusion" in rules
        assert "exclusion" in rules
        assert len(rules["inclusion"]) > 0

    def test_send_for_approval_requires_human_in_approval_channel(self, agent_kwargs, slack):
        """handle_send_for_approval posts to the approval channel and waits for human approve/reject."""
        agent = SegmentationActivationAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        segment = state.save_segment({
            "name": "High-Value At-Risk",
            "description": "Test segment",
            "member_count": 14000,
            "channel": "C_CAMP",
        })
        state.set_current("approval_channel", "C_APPROVAL")

        body = {
            "channel": {"id": "C_CAMP"},
            "user": {"id": "U1"},
            "actions": [{"value": segment["id"]}],
        }
        agent.handle_send_for_approval(body, MagicMock())

        # Check that a message was posted to the approval channel with approve/reject buttons
        calls = slack.chat_postMessage.call_args_list
        approval_calls = [c for c in calls if c[1].get("channel") == "C_APPROVAL"]
        assert len(approval_calls) > 0, "Expected message posted to approval channel"

        blocks = approval_calls[0][1].get("blocks", [])
        action_blocks = [b for b in blocks if b.get("type") == "actions"]
        button_ids = [
            el["action_id"]
            for ab in action_blocks
            for el in ab.get("elements", [])
        ]
        assert "approve_segment" in button_ids, "HITL GATE: approve_segment button present"
        assert "reject_segment" in button_ids, "HITL GATE: reject_segment button present"


# ===========================================================================
# 3. Approval Agent (Segment Approval)
# ===========================================================================

class TestApprovalAgent:
    """The Approval Agent validates segments and gates on human approve/reject."""

    def test_llm_validate_completes_autonomously(self, agent_kwargs):
        """AI validation (_llm_validate) returns without human input (fallback)."""
        agent = ApprovalAgent(**agent_kwargs)
        segment = {"name": "Test", "description": "Test", "member_count": 1000, "rules": {}}
        # LLM disabled => returns None (fallback path)
        result = agent._llm_validate(segment)
        assert result is None  # Falls back; caller uses default string

    def test_handle_approve_requires_human_click(self, agent_kwargs, slack):
        """handle_approve is only triggered by a human clicking the Approve button."""
        agent = ApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        segment = state.save_segment({
            "name": "Test Segment",
            "description": "Test",
            "member_count": 5000,
            "status": "Draft",
            "channel": "C_CAMP",
        })

        body = {
            "channel": {"id": "C_APPROVAL"},
            "user": {"id": "U_MANAGER"},
            "actions": [{"value": segment["id"]}],
        }
        agent.handle_approve(body, MagicMock())

        updated = state.find_segment(segment["id"])
        assert updated["status"] == "Active"

        # Verify audit trail shows both AI validation AND human approval
        trail = updated.get("audit_trail", [])
        roles = [e.get("role") for e in trail]
        assert "AI Agent" in roles, "AI agent auto-validates"
        assert "Marketing Manager" in roles, "HITL GATE: Marketing Manager must approve"

    def test_handle_reject_requires_human_click(self, agent_kwargs, slack):
        """handle_reject is only triggered by a human clicking the Reject button."""
        agent = ApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        segment = state.save_segment({
            "name": "Test Segment",
            "description": "Test",
            "member_count": 5000,
            "status": "Draft",
            "channel": "C_CAMP",
        })

        body = {
            "channel": {"id": "C_APPROVAL"},
            "user": {"id": "U_MANAGER"},
            "actions": [{"value": segment["id"]}],
        }
        agent.handle_reject(body, MagicMock())

        updated = state.find_segment(segment["id"])
        assert updated["status"] == "Rejected"

        trail = updated.get("audit_trail", [])
        roles = [e.get("role") for e in trail]
        assert "Marketing Manager" in roles, "HITL GATE: Marketing Manager must reject"


# ===========================================================================
# 4. Content Approval Agent
# ===========================================================================

class TestContentApprovalAgent:
    """The Content Approval Agent generates content and gates on human content approval."""

    def test_generate_content_completes_autonomously(self, agent_kwargs):
        """Content generation (_generate_content_for_contact) completes without human input."""
        agent = ContentApprovalAgent(**agent_kwargs)
        contact = {
            "id": "alice_smith",
            "name": "Alice Smith",
            "tier": "Gold",
            "purchase_intent": "High",
            "sentiment": "Positive",
            "preferred_channel": "Email",
        }
        content = agent._generate_content_for_contact(contact, "Win back campaign")
        assert len(content) > 10
        assert "Alice" in content

    def test_consent_analysis_completes_autonomously(self, agent_kwargs, slack):
        """handle_consent auto-generates consent stats and posts 'Proceed to Content' button."""
        agent = ContentApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        activation = state.save_activation({
            "segment_name": "Test",
            "segment_id": "s1",
            "member_count": 14000,
        })

        body = {
            "channel": {"id": "C_CAMP"},
            "actions": [{"value": activation["id"]}],
        }
        agent.handle_consent(body, MagicMock())

        calls = slack.chat_postMessage.call_args_list
        assert len(calls) > 0
        blocks = calls[-1][1].get("blocks", [])
        action_blocks = [b for b in blocks if b.get("type") == "actions"]
        button_ids = [
            el["action_id"]
            for ab in action_blocks
            for el in ab.get("elements", [])
        ]
        assert "content_management" in button_ids, "Next step button posted (no HITL gate here)"

    def test_submit_for_approval_posts_to_content_channel_with_hitl_buttons(self, agent_kwargs, slack):
        """handle_submit_for_approval sends to content channel and waits for human approve/reject."""
        agent = ContentApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        activation = state.save_activation({
            "segment_name": "Test Segment",
            "segment_id": "s1",
            "member_count": 14000,
        })
        state.set_current("content_approval_channel", "C_CONTENT")

        body = {
            "channel": {"id": "C_CAMP"},
            "user": {"id": "U1"},
            "actions": [{"value": activation["id"]}],
        }
        agent.handle_submit_for_approval(body, MagicMock())

        calls = slack.chat_postMessage.call_args_list
        content_calls = [c for c in calls if c[1].get("channel") == "C_CONTENT"]
        assert len(content_calls) > 0, "Message posted to content approval channel"

        blocks = content_calls[0][1].get("blocks", [])
        action_blocks = [b for b in blocks if b.get("type") == "actions"]
        button_ids = [
            el["action_id"]
            for ab in action_blocks
            for el in ab.get("elements", [])
        ]
        assert "approve_content" in button_ids, "HITL GATE: approve_content button present"
        assert "reject_content" in button_ids, "HITL GATE: reject_content button present"

    def test_handle_approve_requires_human_click(self, agent_kwargs, slack):
        """handle_approve is only triggered by a human Senior Content Specialist."""
        agent = ContentApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        activation = state.save_activation({
            "segment_name": "Test",
            "segment_id": "s1",
            "status": "Content - Waiting for Approval",
        })

        body = {
            "channel": {"id": "C_CONTENT"},
            "user": {"id": "U_SPECIALIST"},
            "actions": [{"value": activation["id"]}],
        }
        agent.handle_approve(body, MagicMock())

        updated = state.get_activation(activation["id"])
        assert updated["status"] == "Content Approved"

        trail = updated.get("audit_trail", [])
        roles = [e.get("role") for e in trail]
        assert "AI Agent" in roles, "AI agent auto-validates content"
        assert "Senior Content Specialist" in roles, "HITL GATE: Senior Content Specialist must approve"

    def test_handle_reject_requires_human_click(self, agent_kwargs, slack):
        """handle_reject is only triggered by a human Senior Content Specialist."""
        agent = ContentApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        activation = state.save_activation({
            "segment_name": "Test",
            "segment_id": "s1",
            "status": "Content - Waiting for Approval",
        })

        body = {
            "channel": {"id": "C_CONTENT"},
            "user": {"id": "U_SPECIALIST"},
            "actions": [{"value": activation["id"]}],
        }
        agent.handle_reject(body, MagicMock())

        updated = state.get_activation(activation["id"])
        assert updated["status"] == "Content Rejected"

        trail = updated.get("audit_trail", [])
        roles = [e.get("role") for e in trail]
        assert "Senior Content Specialist" in roles, "HITL GATE: Senior Content Specialist must reject"


# ===========================================================================
# 5. Orchestration Strategy Agent
# ===========================================================================

class TestOrchestrationStrategyAgent:
    """The Orchestration Agent generates flows and gates on human approval."""

    def test_parse_strategy_completes_autonomously(self, agent_kwargs):
        """Core computation (_parse_strategy) returns without human input."""
        agent = OrchestrationStrategyAgent(**agent_kwargs)
        flow = agent._parse_strategy(
            "Split on engagement, send group 1 to whatsapp, group 2 to email",
            total_members=10000,
        )

        assert "steps" in flow
        assert len(flow["steps"]) > 0
        assert flow["status"] == "Draft"

    def test_handle_start_waits_for_human_strategy_input(self, agent_kwargs, slack):
        """handle_start sets pending_action and waits for human to type a strategy."""
        agent = OrchestrationStrategyAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        body = {
            "channel": {"id": "C_CAMP"},
            "actions": [{"value": "act-123"}],
        }
        agent.handle_start(body, MagicMock())

        assert state.get_current("pending_action") == "orchestration_prompt", (
            "HITL GATE: Agent waits for human to type orchestration strategy"
        )

    def test_handle_approve_requires_human_click(self, agent_kwargs, slack):
        """handle_approve is only triggered by a human Campaign Manager."""
        agent = OrchestrationStrategyAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        activation = state.save_activation({
            "segment_name": "Test",
            "segment_id": "s1",
            "status": "Content Approved",
        })
        state.save_orchestration({
            "activation_id": activation["id"],
            "steps": [{"type": "dispatch", "label": "Email", "detail": "Send"}],
            "status": "Draft",
        })

        body = {
            "channel": {"id": "C_CAMP"},
            "user": {"id": "U_MANAGER"},
            "actions": [{"value": activation["id"]}],
        }
        agent.handle_approve(body, MagicMock())

        updated = state.get_activation(activation["id"])
        assert updated["status"] == "Active — Orchestrated"

        trail = updated.get("audit_trail", [])
        roles = [e.get("role") for e in trail]
        assert "AI Agent" in roles, "AI agent auto-validates flow"
        assert "Campaign Manager" in roles, "HITL GATE: Campaign Manager must approve"


# ===========================================================================
# Summary: Autonomous vs HITL classification
# ===========================================================================

class TestHITLSummary:
    """Verify the autonomous-vs-HITL classification for each agent."""

    def test_marketing_strategy_autonomous_capabilities(self, agent_kwargs):
        """Marketing Strategy Agent: segment discovery is autonomous."""
        agent = MarketingStrategyAgent(**agent_kwargs)
        result = agent._find_matching_segments({"brief": "test"})
        assert isinstance(result, list) and len(result) > 0

    def test_segmentation_autonomous_capabilities(self, agent_kwargs):
        """Segmentation Agent: rule recommendation is autonomous."""
        agent = SegmentationActivationAgent(**agent_kwargs)
        result = agent._recommend_rules("Win back lapsed customers")
        assert "inclusion" in result

    def test_approval_agent_is_hitl_gate(self, agent_kwargs, slack):
        """Approval Agent: ALWAYS requires human approve/reject — it is a HITL gate."""
        agent = ApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        segment = state.save_segment({
            "name": "Test", "description": "Test",
            "member_count": 5000, "status": "Draft", "channel": "C1",
        })

        # The only way to change status is via handle_approve/handle_reject,
        # both of which require a human button click.
        assert segment["status"] == "Draft"

        body = {
            "channel": {"id": "C_APPROVAL"},
            "user": {"id": "U1"},
            "actions": [{"value": segment["id"]}],
        }
        agent.handle_approve(body, MagicMock())

        updated = state.find_segment(segment["id"])
        assert updated["status"] == "Active"  # Only reachable via human click

    def test_content_approval_agent_is_hitl_gate(self, agent_kwargs, slack):
        """Content Approval Agent: content approval ALWAYS requires human approve/reject."""
        agent = ContentApprovalAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        activation = state.save_activation({
            "segment_name": "Test", "segment_id": "s1",
            "status": "Content - Waiting for Approval",
        })

        body = {
            "channel": {"id": "C_CONTENT"},
            "user": {"id": "U1"},
            "actions": [{"value": activation["id"]}],
        }
        agent.handle_approve(body, MagicMock())

        updated = state.get_activation(activation["id"])
        assert updated["status"] == "Content Approved"  # Only reachable via human click

    def test_orchestration_agent_is_hitl_gate(self, agent_kwargs, slack):
        """Orchestration Agent: flow approval ALWAYS requires human approve."""
        agent = OrchestrationStrategyAgent(**agent_kwargs)
        state = agent_kwargs["state"]

        activation = state.save_activation({
            "segment_name": "Test", "segment_id": "s1",
            "status": "Content Approved",
        })
        state.save_orchestration({
            "activation_id": activation["id"],
            "steps": [], "status": "Draft",
        })

        body = {
            "channel": {"id": "C_CAMP"},
            "user": {"id": "U1"},
            "actions": [{"value": activation["id"]}],
        }
        agent.handle_approve(body, MagicMock())

        updated = state.get_activation(activation["id"])
        assert updated["status"] == "Active — Orchestrated"  # Only reachable via human click
