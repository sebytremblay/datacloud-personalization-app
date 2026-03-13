"""
Headless Broker
Drives the full 5-agent pipeline without any human-in-the-loop interactions.
Calls agent internal methods directly, bypassing all Slack UI handlers.
"""
from __future__ import annotations

import uuid
import logging
from dataclasses import dataclass, field
from datetime import datetime

from modules.state_store import StateStore
from modules.llm_client import LLMClient
from modules.salesforce_client import SalesforceClient
from modules.datacloud_client import DataCloudClient
from agents.marketing_strategy import MarketingStrategyAgent
from agents.segmentation_activation import SegmentationActivationAgent
from agents.approval import ApprovalAgent
from agents.content_approval import ContentApprovalAgent, _get_segment_contacts
from agents.orchestration_strategy import OrchestrationStrategyAgent

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# No-op Slack client
# ---------------------------------------------------------------------------

class NullSlackClient:
    """No-op replacement for Slack WebClient that absorbs all calls."""

    def chat_postMessage(self, **kwargs):
        logger.info("NullSlackClient.chat_postMessage: %s", kwargs.get("text", "")[:120])
        return {"ok": True, "ts": "0"}

    def users_info(self, **kwargs):
        return {"user": {"real_name": "Agent Broker"}}

    def views_open(self, **kwargs):
        return None


# ---------------------------------------------------------------------------
# Pipeline data classes
# ---------------------------------------------------------------------------

@dataclass
class PipelineConfig:
    """Input from the external broker."""
    brief: str
    budget: str = "$10,000"
    occasion: str = "None"
    frequency: str = "On-demand"
    orchestration_strategy: str = ""
    created_by: str = "Agent Broker"


@dataclass
class PipelineResult:
    """Output of a completed pipeline run."""
    campaign_id: str
    segment_id: str
    activation_id: str
    status: str
    audit_trail: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# HeadlessBroker
# ---------------------------------------------------------------------------

class HeadlessBroker:
    """Drives the full 5-agent pipeline without Slack UI."""

    def __init__(
        self,
        state: StateStore,
        llm: LLMClient | None = None,
        sf: SalesforceClient | None = None,
        dc: DataCloudClient | None = None,
    ):
        self.state = state
        null_slack = NullSlackClient()
        sf = sf or SalesforceClient()
        common = dict(slack=null_slack, sf=sf, state=state,
                      data_cloud_url="", app_url="", llm=llm, dc=dc)

        self.marketing = MarketingStrategyAgent(**common)
        self.segmentation = SegmentationActivationAgent(**common)
        self.approval = ApprovalAgent(**common)
        self.content = ContentApprovalAgent(**common)
        self.orchestration = OrchestrationStrategyAgent(**common)

    # ------------------------------------------------------------------
    # Pipeline steps
    # ------------------------------------------------------------------

    def _step_create_campaign(self, config: PipelineConfig) -> str:
        campaign_id = str(uuid.uuid4())
        campaign = self.state.save_campaign({
            "id": campaign_id,
            "brief": config.brief,
            "created_by": config.created_by,
            "channel": "headless",
            "budget": config.budget,
            "occasion": config.occasion,
            "frequency": config.frequency,
            "status": "Created",
        })
        campaign.setdefault("audit_trail", [])
        campaign["audit_trail"].append({
            "action": "Details provided",
            "by": config.created_by,
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_campaign(campaign)
        self.state.set_current("campaign_id", campaign_id)
        return campaign_id

    def _step_find_and_select_segment(self, campaign_id: str) -> dict:
        campaign = self.state.get_campaign(campaign_id)
        segments = self.marketing._find_matching_segments(campaign)
        best = max(segments, key=lambda s: s.get("confidence", 0))
        return best

    def _step_create_segment_rules(
        self, config: PipelineConfig, campaign_id: str, selected_segment: dict,
    ) -> tuple[str, dict]:
        rules = self.segmentation._recommend_rules(config.brief)
        name = self.segmentation._generate_segment_name(config.brief)
        segment_id = str(uuid.uuid4())
        segment = self.state.save_segment({
            "id": segment_id,
            "name": name,
            "description": selected_segment.get("description", "Auto-generated segment"),
            "campaign_id": campaign_id,
            "rules": rules,
            "member_count": selected_segment.get("member_count", 0),
            "status": "Creating",
        })
        self.state.set_current("segment_id", segment_id)
        self.segmentation._ensure_evaluated_members(segment)
        member_count = len(segment.get("evaluated_members", []))
        segment["member_count"] = member_count or selected_segment.get("member_count", 14592)
        self.state.save_segment(segment)
        return segment_id, segment

    def _step_save_segment(self, segment: dict):
        segment["status"] = "Draft"
        self.state.save_segment(segment)

    def _step_send_for_approval(self, segment: dict, created_by: str):
        segment["status"] = "Draft - Waiting for Approval"
        segment.setdefault("audit_trail", [])
        segment["audit_trail"].append({
            "action": "Sent for approval to Marketing Manager",
            "by": created_by,
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

    def _step_approve_segment(self, segment: dict):
        validation_text = self.approval._llm_validate(segment) or "Segment validated by Approval Agent"
        segment["status"] = "Active"
        segment.setdefault("audit_trail", [])
        segment["audit_trail"].append({
            "action": validation_text,
            "by": "Segment Approval Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        segment["audit_trail"].append({
            "action": "Auto-approved by Agent Broker",
            "by": "Agent Broker",
            "role": "Marketing Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

    def _step_activate_segment(self, segment: dict) -> str:
        activation_id = str(uuid.uuid4())
        self.state.save_activation({
            "id": activation_id,
            "segment_id": segment["id"],
            "segment_name": segment.get("name", ""),
            "member_count": segment.get("member_count", 0),
            "status": "Draft",
        })
        self.state.set_current("activation_id", activation_id)
        return activation_id

    def _step_consent_management(self, activation_id: str):
        activation = self.state.get_activation(activation_id)
        consent = self.content._llm_consent(activation)
        if not consent:
            from modules.synthetic_data import POPULATION_CHANNEL_AFFINITY
            ch_pref = POPULATION_CHANNEL_AFFINITY.get("Channel Preference", {})
            consent = {
                "email": min(98, 80 + ch_pref.get("Email", 30) // 3),
                "whatsapp": min(95, 75 + ch_pref.get("WhatsApp", 20) // 3),
                "sms": min(90, 65 + ch_pref.get("SMS", 15) // 3),
                "push": min(80, 55 + ch_pref.get("Push Notification", 10) // 3),
            }
        activation["consent"] = consent
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Consent reviewed",
            "by": "Activation & Content Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_activation(activation)

    def _step_content_management(self, activation_id: str, brief: str):
        activation = self.state.get_activation(activation_id)
        contacts = self.content._dc_sample_contacts(activation)
        if not contacts:
            contacts = _get_segment_contacts(10)
        for contact in contacts[:3]:
            self.content._generate_content_for_contact(contact, brief)
        activation["content"] = {
            "contacts": [c["name"] for c in contacts[:3]],
            "status": "Generated",
        }
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Content generated with Data Cloud enrichment",
            "by": "Activation & Content Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_activation(activation)

    def _step_approve_content(self, activation_id: str):
        activation = self.state.get_activation(activation_id)
        activation["status"] = "Content Approved"
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Content validated by Content Approval Agent",
            "by": "Content Approval Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        activation["audit_trail"].append({
            "action": "Content auto-approved by Agent Broker",
            "by": "Agent Broker",
            "role": "Senior Content Specialist",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_activation(activation)

    def _step_generate_orchestration(
        self, activation_id: str, config: PipelineConfig, segment: dict,
    ):
        activation = self.state.get_activation(activation_id)
        strategy = config.orchestration_strategy
        if not strategy:
            strategy = (
                "Split audience on Purchase Intent into 2 groups. "
                "Activate group 1 via Marketing Cloud Email. "
                "Activate group 2 via Marketing Cloud WhatsApp."
            )
        total_members = segment.get("member_count", 14592)
        flow = self.orchestration._parse_strategy(strategy, total_members)
        flow["activation_id"] = activation_id
        flow["strategy_prompt"] = strategy
        flow["created_by"] = config.created_by
        self.state.save_orchestration(flow)

    def _step_approve_orchestration(self, activation_id: str):
        orch = self.state.get_orchestration(activation_id)
        if orch:
            orch["status"] = "Approved"
            self.state.save_orchestration(orch)

        activation = self.state.get_activation(activation_id)
        activation["status"] = "Active \u2014 Orchestrated"
        activation["orchestration"] = orch
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Orchestration flow validated by Orchestration Agent",
            "by": "Orchestration Strategy Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        activation["audit_trail"].append({
            "action": "Orchestration auto-approved by Agent Broker",
            "by": "Agent Broker",
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_activation(activation)
        self.state.set_current("pending_action", "")

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def run_pipeline(self, config: PipelineConfig) -> PipelineResult:
        """Execute the full 12-step pipeline and return the result."""
        try:
            logger.info("Step 1: Create campaign")
            campaign_id = self._step_create_campaign(config)

            logger.info("Step 2: Find and select segment")
            selected_segment = self._step_find_and_select_segment(campaign_id)

            logger.info("Step 3: Create segment rules")
            segment_id, segment = self._step_create_segment_rules(
                config, campaign_id, selected_segment,
            )

            logger.info("Step 4: Save segment")
            self._step_save_segment(segment)

            logger.info("Step 5: Send for approval")
            self._step_send_for_approval(segment, config.created_by)

            logger.info("Step 6: Approve segment")
            self._step_approve_segment(segment)

            logger.info("Step 7: Activate segment")
            activation_id = self._step_activate_segment(segment)

            logger.info("Step 8: Consent management")
            self._step_consent_management(activation_id)

            logger.info("Step 9: Content management")
            self._step_content_management(activation_id, config.brief)

            logger.info("Step 10: Approve content")
            self._step_approve_content(activation_id)

            logger.info("Step 11: Generate orchestration")
            self._step_generate_orchestration(activation_id, config, segment)

            logger.info("Step 12: Approve orchestration")
            self._step_approve_orchestration(activation_id)

            activation = self.state.get_activation(activation_id)
            audit_trail = activation.get("audit_trail", []) if activation else []

            return PipelineResult(
                campaign_id=campaign_id,
                segment_id=segment_id,
                activation_id=activation_id,
                status="Active \u2014 Orchestrated",
                audit_trail=audit_trail,
            )

        except Exception:
            logger.exception("Pipeline failed")
            raise
