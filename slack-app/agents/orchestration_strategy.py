"""
Orchestration Strategy Agent
Receives a journey strategy prompt from the Campaign Manager, generates a
multi-channel orchestration flow, and navigates to the Data Cloud UI for
review and approval.
Grounded in real Data Cloud data via DataCloudClient + Claude Opus 4.6.
"""

import uuid
import json
import logging
from datetime import datetime
from agents.base import BaseAgent

logger = logging.getLogger(__name__)

PARSE_STRATEGY_SYSTEM = """You are a Salesforce Marketing Cloud journey orchestration expert.
Given a strategy, total segment members, and real Data Cloud channel reach &
Channel Affinity engagement data (in <data_context>), generate a multi-channel flow.

Use the Channel Affinity data to set realistic channel allocations:
- Email Engagements (14M+): highest volume channel — prioritize for broad reach
- Website (108M+): use for web personalization and retargeting triggers
- Message/SMS (1.2M+): secondary channel for SMS-capable contacts
- Mobile App (20M+): push notifications for app-installed users
- Attrition risk: route high-risk accounts to retention/nurture paths
- Decision splits should reference real engagement categories, countries, or risk levels

Return ONLY valid JSON (no markdown):
{
  "steps": [
    {
      "type": "decision_split|dispatch|event_trigger|time_delay",
      "label": "Short step title",
      "detail": "One-line description",
      "members": <int or null>,
      "channel": "Marketing Cloud WhatsApp|Marketing Cloud Email|Advertising - TTD|Adtech - Meta|Marketing Cloud SMS|null",
      "field": "field name for splits or null",
      "wait_days": <int or null>
    }
  ]
}
Step types:
- decision_split: splits audience by an attribute (set field, members = total)
- dispatch: sends to a channel connector (set channel, members = subset)
- event_trigger: waits for an event (set wait_days)
- time_delay: waits a fixed period (set wait_days)
Generate 4-7 steps forming a logical journey. Use channel engagement volumes
to proportionally allocate members. Be specific with channel names."""


class OrchestrationStrategyAgent(BaseAgent):
    agent_name = "Orchestration Strategy Agent"
    agent_emoji = "🧭"

    # ------------------------------------------------------------------
    # Start
    # ------------------------------------------------------------------
    def handle_start(self, body, say):
        channel = body["channel"]["id"]
        activation_id = body["actions"][0]["value"]
        self.state.set_current("activation_id", activation_id)

        blocks = [
            self._header(f"{self.agent_emoji} Journey Orchestration"),
            self._section(
                "Please type your multi-channel journey orchestration strategy below."
            ),
            self._context(f"Activation ID: `{activation_id}`"),
        ]
        self.post(channel, text="Describe your orchestration strategy.", blocks=blocks)
        self.state.set_current("pending_action", "orchestration_prompt")

    # ------------------------------------------------------------------
    # Message handler
    # ------------------------------------------------------------------
    def handle_message(self, channel, user, text, thread_ts, say):
        pending = self.state.get_current("pending_action")
        if pending == "orchestration_prompt":
            self._generate_flow(channel, user, text, say)
            self.state.set_current("pending_action", "")

    # ------------------------------------------------------------------
    # Generate orchestration flow — grounded in Data Cloud channel reach
    # ------------------------------------------------------------------
    def _generate_flow(self, channel, user, strategy, say):
        activation_id = self.state.get_current("activation_id")
        activation = self.state.get_activation(activation_id) if activation_id else None
        total_members = (activation or {}).get("member_count") or 0
        if not total_members and activation and activation.get("segment_id"):
            seg = self.state.get_segment(activation["segment_id"])
            total_members = seg.get("member_count", 0) if seg else 0
        total_members = total_members or 24320

        flow = self._parse_strategy(strategy, total_members)
        flow["activation_id"] = activation_id
        flow["strategy_prompt"] = strategy
        flow["created_by"] = user
        self.state.save_orchestration(flow)

        url = f"{self.app_url}/orchestration/{activation_id}"

        blocks = [
            self._header("🧭 Orchestration Flow Generated"),
            self._section("Based on your strategy, here is the journey flow:\n"),
            self._divider(),
        ]

        for i, step in enumerate(flow.get("steps", []), 1):
            icon = self._step_icon(step["type"])
            members_text = f"  •  {step.get('members', 0):,} members" if step.get("members") else ""
            blocks.append(
                self._section(f"{icon}  *Step {i}: {step['label']}*{members_text}\n_{step.get('detail', '')}_")
            )
            if i < len(flow.get("steps", [])):
                blocks.append(self._context("⬇️"))

        blocks.extend([
            self._divider(),
            self._section(
                f"🔗 <{url}|View & Edit Flow in Data Cloud>\n\n"
                "Review the flow above. When ready, approve to activate."
            ),
            self._actions([
                self._button("✅ Approve Flow", "approve_orchestration", activation_id or "", style="primary"),
                self._button("🌐 View in Data Cloud", "open_data_cloud", url, url=url),
            ]),
            self._context(f"Activation ID: `{activation_id}`"),
        ])
        self.post(channel, text="Orchestration flow generated.", blocks=blocks)

    # ------------------------------------------------------------------
    # Approve orchestration
    # ------------------------------------------------------------------
    def handle_approve(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        activation_id = body["actions"][0]["value"]

        orch = self.state.get_orchestration(activation_id)
        if orch:
            orch["status"] = "Approved"
            self.state.save_orchestration(orch)

        activation = self.state.get_activation(activation_id)
        if activation:
            activation["status"] = "Active — Orchestrated"
            activation["orchestration"] = orch
            activation["audit_trail"] = activation.get("audit_trail", [])
            activation["audit_trail"].append({
                "action": "Orchestration flow validated by Orchestration Agent",
                "by": "Orchestration Strategy Agent",
                "role": "AI Agent",
                "timestamp": datetime.now().isoformat(),
            })
            activation["audit_trail"].append({
                "action": "Orchestration approved",
                "by": self._get_user_name(user),
                "role": "Campaign Manager",
                "timestamp": datetime.now().isoformat(),
            })
            self.state.save_activation(activation)

        url = f"{self.app_url}/activation/{activation_id}"
        segment_name = activation.get("segment_name", "") if activation else ""

        user_name = self._get_user_name(user)
        blocks = [
            self._header("🎉 Activation Complete!"),
            self._section(
                f"*Segment:* {segment_name}\n"
                f"*Orchestration:* Approved by {user_name}\n"
                f"*Status:* `Active — Orchestrated`\n\n"
                "The journey is now live across all activation channels."
            ),
            self._divider(),
            self._actions([
                self._button("🌐 View Activation", "view_activation", activation_id, url=url),
            ]),
            self._context(f"Activation ID: `{activation_id}`"),
        ]

        self.post(channel, text="Activation complete!", blocks=blocks)

        for ch_key in ["approval_channel", "content_approval_channel"]:
            other = self.state.get_current(ch_key)
            if other and other != channel:
                self.post(other, text=f"🎉 Activation *{segment_name}* is now live!", blocks=blocks)

    # ------------------------------------------------------------------
    # Notify Slack when flow approved from Data Cloud
    # ------------------------------------------------------------------
    def notify_flow_approved_from_datacloud(self, activation_id: str, approver_name: str):
        activation = self.state.get_activation(activation_id)
        segment_name = activation.get("segment_name", "") if activation else ""
        campaign_channel = self.state.get_current("campaign_channel") or ""
        if campaign_channel:
            blocks = [
                self._header("🎉 Activation Complete! (from Data Cloud)"),
                self._section(
                    f"*Segment:* {segment_name}\n"
                    f"*Orchestration:* Approved by {approver_name}\n"
                    f"*Status:* `Active — Orchestrated`\n\n"
                    "The journey is now live across all activation channels."
                ),
                self._divider(),
                self._actions([
                    self._button("🌐 View Activation", "view_activation", activation_id, url=f"{self.app_url}/activation/{activation_id}"),
                ]),
                self._context(f"Activation ID: `{activation_id}`"),
            ]
            self.post(campaign_channel, text="Activation complete!", blocks=blocks)
        for ch_key in ["approval_channel", "content_approval_channel"]:
            other = self.state.get_current(ch_key)
            if other and other != campaign_channel:
                self.post(other, text=f"🎉 Activation *{segment_name}* is now live! (approved from Data Cloud)")

    # ------------------------------------------------------------------
    # Parse strategy — grounded in Data Cloud channel reach
    # ------------------------------------------------------------------
    def _parse_strategy(self, strategy: str, total_members: int = 24320) -> dict:
        llm_flow = self._llm_parse_strategy(strategy, total_members)
        if llm_flow:
            return llm_flow
        return self._fallback_parse_strategy(strategy, total_members)

    def _llm_parse_strategy(self, strategy: str, total_members: int) -> dict | None:
        if not self.llm or not self.llm.available:
            return None

        # Get Data Cloud channel reach + Channel Affinity engagement for grounding
        dc_context = ""
        if self.dc and self.dc.connected:
            try:
                reach = self.dc.get_channel_reach()
                stats = self.dc.get_population_stats()
                eng = self.dc.get_channel_engagement_summary()
                dc_context = (
                    f"Data Cloud Channel Reach & Affinity:\n"
                    f"  Total Individuals: {stats.get('total_individuals', 0):,}\n"
                    f"  Email Contact Points: {reach.get('email', 0):,}\n"
                    f"  Phone Contact Points: {reach.get('phone', 0):,}\n"
                    f"  SMS-Capable Phones: {reach.get('sms', 0):,}\n"
                    f"Channel Engagement Volumes:\n"
                    f"  Email Engagements: {eng.get('email_total', 0):,}\n"
                    f"  Website Engagements: {eng.get('website_total', 0):,}\n"
                    f"  Message Engagements: {eng.get('message_total', 0):,}\n"
                    f"  Mobile App Engagements: {eng.get('mobile_app_total', 0):,}\n"
                    f"  Product Browse: {eng.get('product_browse_total', 0):,}\n"
                    f"  Shopping Cart: {eng.get('shopping_cart_total', 0):,}\n"
                )
                if eng.get("email_actions"):
                    dc_context += "Email Actions: " + ", ".join(
                        f"{a}={c:,}" for a, c in list(eng["email_actions"].items())[:5]
                    ) + "\n"
                eng_dist = stats.get("engagement_distribution", [])
                if eng_dist:
                    dc_context += "Engagement Categories: " + ", ".join(
                        f"{e['category']}={e['count']:,}" for e in eng_dist[:5]
                    ) + "\n"
                countries = stats.get("top_countries", [])
                if countries:
                    dc_context += "Top Countries: " + ", ".join(
                        f"{c['country']}={c['count']:,}" for c in countries[:5]
                    )

                # Include attrition risk for journey optimization
                risk = self.dc.get_attrition_risk_summary()
                if risk.get("distribution"):
                    dc_context += "\nAttrition/Churn Risk: " + ", ".join(
                        f"{level}={cnt:,}" for level, cnt in risk["distribution"].items()
                    )
            except Exception as e:
                logger.warning("DC reach for orchestration failed: %s", e)

        try:
            result = self.llm.generate_json_with_context(
                PARSE_STRATEGY_SYSTEM,
                f"Strategy: {strategy}\nTotal segment members: {total_members}",
                data_context=dc_context,
            )
            if isinstance(result, dict) and result.get("steps"):
                for step in result["steps"]:
                    step.setdefault("type", "dispatch")
                    step.setdefault("label", "Step")
                    step.setdefault("detail", "")
                    if step.get("members"):
                        step["members"] = int(step["members"])
                result.setdefault("status", "Draft")
                return result
        except Exception as e:
            logger.exception("LLM _parse_strategy failed: %s", e)
        return None

    def _fallback_parse_strategy(self, strategy: str, total_members: int = 24320) -> dict:
        strategy_lower = strategy.lower()
        steps = []
        scale = total_members / 24320.0 if total_members and total_members > 0 else 1.0

        def _m(v: int) -> int:
            return max(0, round(v * scale))

        if "decision split" in strategy_lower or "split" in strategy_lower:
            split_field = "Purchase Intent"
            if "engagement" in strategy_lower:
                split_field = "Engagement Score"
            elif "loyalty" in strategy_lower:
                split_field = "Loyalty Tier"
            steps.append({
                "type": "decision_split",
                "label": f"Decision Split on {split_field}",
                "detail": f"Split audience into groups based on {split_field}",
                "members": _m(24320),
                "field": split_field,
            })

        if "whatsapp" in strategy_lower:
            steps.append({
                "type": "dispatch",
                "label": "Dispatch → Marketing Cloud WhatsApp",
                "detail": "Group 1 (Higher Purchase Intent) dispatched to WhatsApp connector",
                "members": _m(14592),
                "channel": "Marketing Cloud WhatsApp",
            })

        if "wait" in strategy_lower:
            wait_days = "2"
            if "3 days" in strategy_lower:
                wait_days = "3"
            steps.append({
                "type": "event_trigger",
                "label": "Wait for WhatsApp Click Event",
                "detail": f"Wait up to {wait_days} days for click event",
                "wait_days": int(wait_days),
            })

        if "meta" in strategy_lower or "adtech" in strategy_lower:
            steps.append({
                "type": "dispatch",
                "label": "No Event → Dispatch to Adtech - Meta",
                "detail": "If no click event within wait period, activate via Meta Ads",
                "members": _m(4866),
                "channel": "Adtech - Meta",
            })

        if "email" in strategy_lower:
            steps.append({
                "type": "dispatch",
                "label": "Event Received → Dispatch to Marketing Cloud Email",
                "detail": "If click event received, follow up via Email",
                "members": _m(9726),
                "channel": "Marketing Cloud Email",
            })

        if "ttd" in strategy_lower or "trade desk" in strategy_lower:
            steps.append({
                "type": "dispatch",
                "label": "Dispatch → Advertising - TTD",
                "detail": "Group 2 (Lower Purchase Intent) dispatched to The Trade Desk",
                "members": _m(9728),
                "channel": "Advertising - TTD",
            })

        if not steps:
            steps.append({
                "type": "dispatch",
                "label": "Dispatch to Default Channel",
                "detail": strategy[:120],
                "members": _m(24320),
                "channel": "Marketing Cloud",
            })

        return {"steps": steps, "status": "Draft"}

    def _step_icon(self, step_type: str) -> str:
        return {
            "decision_split": "◇",
            "dispatch": "📤",
            "event_trigger": "⏳",
            "time_delay": "⏱️",
            "destination": "🎯",
        }.get(step_type, "▪️")
