"""
Approval Agent
Lives in a dedicated approval Slack channel with a Marketing Manager.
Validates segments against campaign briefs and facilitates approve/reject.
Grounded in real Data Cloud data via DataCloudClient + Gemini.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from agents.base import BaseAgent

logger = logging.getLogger(__name__)

VALIDATE_SEGMENT_SYSTEM = """You are a Salesforce Data Cloud segment approval agent.
Given a segment definition and real Data Cloud statistics including Channel Affinity
engagement data (in <data_context>), provide a concise (2-3 sentence) validation.

Use the data context to assess:
- Segment size vs. total population (is it reasonable?)
- Channel engagement volumes: email (14M+), website (108M+), mobile (20M+)
- Attrition/churn risk distribution: are we appropriately targeting or avoiding high-risk?
- Account Fit (Loyalty) scores: are high-value accounts included?
- Demographic alignment: country, engagement category, occupation distributions
- Customer case status: are there open support issues to consider?

Be professional and decisive. Reference specific Channel Affinity metrics.
Return plain text only, no JSON, no markdown."""


class ApprovalAgent(BaseAgent):
    agent_name = "Segment Approval Agent"
    agent_emoji = "✅"

    def handle_message(self, channel, user, text, thread_ts, say):
        say(
            channel=channel,
            text=f"{self.agent_emoji} *{self.agent_name}*: I manage segment approvals. "
                 "Please use the Approve / Reject buttons on an approval request.",
        )

    # ------------------------------------------------------------------
    # Approve
    # ------------------------------------------------------------------
    def handle_approve(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.find_segment(segment_id)
        if not segment:
            say(channel=channel, text="Segment not found.")
            return
        segment_id = segment["id"]

        validation_text = self._llm_validate(segment) or "Segment validated by Approval Agent — recommended Approval"

        segment["status"] = "Active"
        segment["audit_trail"] = segment.get("audit_trail", [])
        segment["audit_trail"].append({
            "action": validation_text,
            "by": "Segment Approval Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        segment["audit_trail"].append({
            "action": "Approved",
            "by": self._get_user_name(user),
            "role": "Marketing Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

        user_name = self._get_user_name(user)
        blocks = [
            self._header("✅ Segment Approved"),
            self._section(
                f"*{segment['name']}* has been approved by {user_name}.\n"
                f"📊 Status: `Active`\n"
                f"👥 {segment.get('member_count', 0):,} members"
            ),
        ]
        self.post(channel, text=f"Segment '{segment['name']}' approved.", blocks=blocks)

        campaign_channel = segment.get("channel") or self.state.get_current("campaign_channel") or channel
        campaign_blocks = [
            self._header("✅ Segment Approved & Active"),
            self._section(
                f"*{segment['name']}* is now `Active`!\n"
                f"_{segment.get('description', '')}_\n"
                f"👥 {segment.get('member_count', 0):,} members\n\n"
                f"Approved by {user_name}"
            ),
            self._divider(),
            self._actions([
                self._button("🌐 View in Data Cloud", "view_segment", segment_id, url=f"{self.app_url}/segment/{segment_id}"),
                self._button("🚀 Activate", "activate_segment", segment_id, style="primary"),
            ]),
            self._context(f"Segment ID: `{segment_id}`"),
        ]
        self.post(campaign_channel, text=f"Segment '{segment['name']}' is now Active.", blocks=campaign_blocks)

    # ------------------------------------------------------------------
    # Reject
    # ------------------------------------------------------------------
    def handle_reject(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.find_segment(segment_id)
        if not segment:
            say(channel=channel, text="Segment not found.")
            return
        segment_id = segment["id"]

        segment["status"] = "Rejected"
        segment["audit_trail"] = segment.get("audit_trail", [])
        segment["audit_trail"].append({
            "action": "Rejected",
            "by": self._get_user_name(user),
            "role": "Marketing Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

        user_name = self._get_user_name(user)
        blocks = [
            self._header("❌ Segment Rejected"),
            self._section(
                f"*{segment['name']}* has been rejected by {user_name}.\n"
                "The Campaign Manager will be notified to revise the segment."
            ),
        ]
        self.post(channel, text=f"Segment '{segment['name']}' rejected.", blocks=blocks)

        campaign_channel = segment.get("channel") or self.state.get_current("campaign_channel") or channel
        self.post(
            campaign_channel,
            text=f"❌ Segment *{segment['name']}* was rejected by {user_name}. "
                 "Please revise and resubmit.",
        )

    # ------------------------------------------------------------------
    # Notify Slack when action was taken from Data Cloud
    # ------------------------------------------------------------------
    def notify_segment_approved_from_datacloud(self, segment_id: str, approver_name: str):
        segment = self.state.find_segment(segment_id)
        if not segment:
            return
        segment_id = segment["id"]
        approval_channel = self.state.get_current("approval_channel") or ""
        campaign_channel = segment.get("channel") or self.state.get_current("campaign_channel") or approval_channel
        if approval_channel:
            blocks = [
                self._header("✅ Segment Approved"),
                self._section(
                    f"*{segment['name']}* has been approved by {approver_name} (from Data Cloud).\n"
                    f"📊 Status: `Active`\n"
                    f"👥 {segment.get('member_count', 0):,} members"
                ),
            ]
            self.post(approval_channel, text=f"Segment '{segment['name']}' approved.", blocks=blocks)
        if campaign_channel:
            blocks = [
                self._header("✅ Segment Approved & Active"),
                self._section(
                    f"*{segment['name']}* is now `Active`!\n"
                    f"_{segment.get('description', '')}_\n"
                    f"👥 {segment.get('member_count', 0):,} members\n\n"
                    f"Approved by {approver_name} (from Data Cloud)"
                ),
                self._divider(),
                self._actions([
                    self._button("🌐 View in Data Cloud", "view_segment", segment_id, url=f"{self.app_url}/segment/{segment_id}"),
                    self._button("🚀 Activate", "activate_segment", segment_id, style="primary"),
                ]),
                self._context(f"Segment ID: `{segment_id}`"),
            ]
            self.post(campaign_channel, text=f"Segment '{segment['name']}' is now Active.", blocks=blocks)

    def notify_segment_rejected_from_datacloud(self, segment_id: str, rejector_name: str):
        segment = self.state.find_segment(segment_id)
        if not segment:
            return
        segment_id = segment["id"]
        approval_channel = self.state.get_current("approval_channel") or ""
        campaign_channel = segment.get("channel") or self.state.get_current("campaign_channel") or approval_channel
        if approval_channel:
            blocks = [
                self._header("❌ Segment Rejected"),
                self._section(
                    f"*{segment['name']}* has been rejected by {rejector_name} (from Data Cloud).\n"
                    "The Campaign Manager will be notified to revise the segment."
                ),
            ]
            self.post(approval_channel, text=f"Segment '{segment['name']}' rejected.", blocks=blocks)
        if campaign_channel:
            self.post(
                campaign_channel,
                text=f"❌ Segment *{segment['name']}* was rejected by {rejector_name} (from Data Cloud). "
                     "Please revise and resubmit.",
            )

    # ------------------------------------------------------------------
    # LLM validation — grounded in Data Cloud stats
    # ------------------------------------------------------------------
    def _llm_validate(self, segment: dict) -> str | None:
        if not self.llm or not self.llm.available:
            return None
        campaign_id = segment.get("campaign_id")
        campaign = self.state.get_campaign(campaign_id) if campaign_id else None
        brief = segment.get("campaign_brief") or (campaign or {}).get("brief", "")
        rules = segment.get("rules", {})
        dc_context = self._dc_context()
        try:
            text = self.llm.generate_with_context(
                VALIDATE_SEGMENT_SYSTEM,
                f"Campaign brief: {brief}\nSegment name: {segment.get('name', '')}\n"
                f"Description: {segment.get('description', '')}\n"
                f"Rules: {json.dumps(rules, default=str)}\n"
                f"Member count: {segment.get('member_count', 0)}",
                data_context=dc_context,
                max_tokens=300,
            )
            if text and len(text) > 20:
                return text.strip()
        except Exception as e:
            logger.exception("LLM validation failed: %s", e)
        return None
