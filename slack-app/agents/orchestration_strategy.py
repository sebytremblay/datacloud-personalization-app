"""
Orchestration Strategy Agent
Receives a journey strategy prompt from the Campaign Manager, generates a
multi-channel orchestration flow, and navigates to the Data Cloud UI for
review and approval.
Grounded in real Data Cloud data via DataCloudClient + Gemini.
"""
from __future__ import annotations

import uuid
import json
import logging
from datetime import datetime
from agents.base import BaseAgent

logger = logging.getLogger(__name__)

PARSE_STRATEGY_SYSTEM = """You are a Salesforce Marketing Cloud journey orchestration expert.
Given a strategy prompt, total segment members, and real Data Cloud channel
reach / enrichment data (in <data_context>), generate a multi-channel journey flow.

CRITICAL: Read the strategy prompt WORD BY WORD. Follow it EXACTLY and COMPLETELY.

Available connectors/destinations (use EXACT names):
- Marketing Cloud WhatsApp, Marketing Cloud Email, Marketing Cloud SMS, Marketing Cloud Push
- Advertising - TTD (The Trade Desk), Adtech - Meta (Facebook/Instagram Ads)
- Marketo, Survey Monkey, Salesforce CRM, Google Ads, LinkedIn Ads
- Any other destination the user names — use it as-is

Return ONLY valid JSON (no markdown):
{
  "steps": [
    {
      "type": "decision_split|dispatch|event_trigger|time_delay|channel_affinity_split",
      "label": "Short step title",
      "detail": "One-line description",
      "members": <int or null>,
      "channel": "<exact destination name>|null",
      "field": "field name for splits or null",
      "wait_days": <int or null>,
      "group": "group 1|group 2|null",
      "condition": "yes|no|null"
    }
  ]
}

Step types:
- decision_split: splits audience by attribute. Set field, members = total. First step if splitting.
- dispatch: sends a group to a specific channel. Set channel, members = group size.
- event_trigger: waits for an engagement event (click, open, etc). Set wait_days and detail.
  IMPORTANT: event_trigger creates TWO branches — a "yes" branch (event occurred) and
  a "no" branch (timeout). Steps following an event_trigger MUST set condition = "yes" or "no".
- time_delay: pauses before next step. Set wait_days.
- channel_affinity_split: routes each member to their PREFERRED Marketing Cloud channel
  (SMS, Email, WhatsApp, Push) based on the Channel Affinity enrichment data.
  This creates dispatch steps for EACH channel. Generate a channel_affinity_split step
  FOLLOWED by one dispatch step per MC channel (SMS, Email, WhatsApp, Push).

RULES:
1. Parse the prompt step by step. Each action described = one step in the output.
2. decision_split members = total segment members.
3. After a split, subsequent dispatch steps MUST specify group.
4. Member counts MUST be proportional. "2 groups" = 60%/40% split unless specified.
5. Use the user's EXACT channel/destination names — do NOT rename them.
6. If the prompt says "preferred channel" or "channel affinity", create a
   channel_affinity_split step followed by dispatch steps for EACH MC channel:
   Marketing Cloud SMS, Marketing Cloud Email, Marketing Cloud WhatsApp, Marketing Cloud Push.
   Distribute members based on the Channel Affinity data in <data_context>.
7. If the prompt says "wait for X event" with a timeout, generate the event_trigger
   step, then generate the YES path steps (condition: "yes") AND the NO/timeout path
   steps (condition: "no"). Both paths must be fully generated.
8. Generate ALL steps the user describes. Do NOT skip, combine, or omit any step.
9. If the user says to CHANGE a destination, generate the entire NEW flow.

EXAMPLE — Complex flow with event + channel affinity:
Prompt: "Split on Purchase Intent into 2 groups. Activate group 1 to MC WhatsApp.
Wait for WhatsApp click 2 days. If click, route to preferred MC channel by channel
affinity. If no click, activate to Adtech - Meta. Group 2 to Marketo."
Total: 10000 members

Output steps:
1. decision_split: "Decision Split", field: "Purchase Intent", members: 10000
2. dispatch: "Dispatch → Marketing Cloud WhatsApp", channel: "Marketing Cloud WhatsApp", members: 6000, group: "group 1"
3. dispatch: "Dispatch → Marketo", channel: "Marketo", members: 4000, group: "group 2"
4. event_trigger: "Wait for WhatsApp Click", detail: "Monitor group 1 for WhatsApp click event within 2-day timeout window", wait_days: 2, group: "group 1"
5. channel_affinity_split: "Channel Affinity", detail: "Route to preferred Marketing Cloud channel based on each profile's channel affinity data", members: 4200, group: "group 1", condition: "yes"
6. dispatch: "Dispatch → Marketing Cloud SMS", channel: "Marketing Cloud SMS", members: 800, group: "group 1", condition: "yes"
7. dispatch: "Dispatch → Marketing Cloud Email", channel: "Marketing Cloud Email", members: 1500, group: "group 1", condition: "yes"
8. dispatch: "Dispatch → Marketing Cloud WhatsApp", channel: "Marketing Cloud WhatsApp", members: 1200, group: "group 1", condition: "yes"
9. dispatch: "Dispatch → Marketing Cloud Push", channel: "Marketing Cloud Push", members: 700, group: "group 1", condition: "yes"
10. dispatch: "Dispatch → Adtech - Meta", channel: "Adtech - Meta", members: 1800, group: "group 1", condition: "no"
"""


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
            seg = self.state.find_segment(activation["segment_id"])
            total_members = seg.get("member_count", 0) if seg else 0
        if not total_members:
            seg_id = self.state.get_current("segment_id")
            seg = self.state.find_segment(seg_id or "") if seg_id else None
            total_members = seg.get("member_count", 0) if seg else 0
        total_members = total_members or 14592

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
            cond = step.get("condition")
            cond_label = ""
            if cond == "yes":
                cond_label = "  ✅ _YES path_"
            elif cond == "no":
                cond_label = "  ❌ _NO / timeout path_"
            group_label = f"  [{step['group']}]" if step.get("group") else ""
            blocks.append(
                self._section(f"{icon}  *Step {i}: {step['label']}*{members_text}{group_label}{cond_label}\n_{step.get('detail', '')}_")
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

    def notify_flow_sent_for_approval_from_datacloud(self, activation_id: str, sender_name: str):
        activation = self.state.get_activation(activation_id)
        segment_name = activation.get("segment_name", "") if activation else ""
        campaign_channel = self.state.get_current("campaign_channel") or ""
        if campaign_channel:
            url = f"{self.app_url}/orchestration/{activation_id}?from=campaign"
            blocks = [
                self._header("📤 Orchestration Sent for Approval (from Data Cloud)"),
                self._section(
                    f"*Segment:* {segment_name}\n"
                    f"*Sent by:* {sender_name}\n\n"
                    "The orchestration flow has been submitted for Campaign Manager approval."
                ),
                self._actions([
                    self._button("✅ Approve Flow", "approve_orchestration", activation_id, style="primary"),
                    self._button("❌ Reject Flow", "reject_orchestration", activation_id, style="danger"),
                    self._button("🌐 View in Data Cloud", "open_data_cloud", url, url=url),
                ]),
                self._context(f"Activation ID: `{activation_id}`"),
            ]
            self.post(campaign_channel, text="Orchestration sent for approval", blocks=blocks)

    def notify_flow_rejected_from_datacloud(self, activation_id: str, rejector_name: str):
        activation = self.state.get_activation(activation_id)
        segment_name = activation.get("segment_name", "") if activation else ""
        campaign_channel = self.state.get_current("campaign_channel") or ""
        if campaign_channel:
            self.post(
                campaign_channel,
                text=f"❌ Orchestration flow for *{segment_name}* was rejected by {rejector_name} (from Data Cloud). Please revise the journey strategy.",
            )

    # ------------------------------------------------------------------
    # Parse strategy — grounded in Data Cloud channel reach
    # ------------------------------------------------------------------
    def _parse_strategy(self, strategy: str, total_members: int = 14592) -> dict:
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
            from modules.synthetic_data import POPULATION_CHANNEL_AFFINITY
            ch_pref = POPULATION_CHANNEL_AFFINITY.get("Channel Preference", {})
            if ch_pref:
                dc_context += "\nChannel Affinity Distribution (% of audience):\n"
                for ch_name, pct in ch_pref.items():
                    dc_context += f"  {ch_name}: {pct}%\n"
        except Exception:
            pass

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

    def _fallback_parse_strategy(self, strategy: str, total_members: int = 14592) -> dict:
        strategy_lower = strategy.lower()
        steps = []
        g1 = max(1, round(total_members * 0.6))
        g2 = total_members - g1

        if "split" in strategy_lower or "decision" in strategy_lower:
            split_field = "Purchase Intent"
            if "engagement" in strategy_lower:
                split_field = "Engagement Score"
            elif "loyalty" in strategy_lower:
                split_field = "Loyalty Tier"
            steps.append({
                "type": "decision_split",
                "label": f"Decision Split on {split_field}",
                "detail": f"Split audience into groups based on {split_field}",
                "members": total_members,
                "field": split_field,
            })

        CHANNEL_MAP = {
            "whatsapp": ("Marketing Cloud WhatsApp", g1),
            "email": ("Marketing Cloud Email", g1),
            "sms": ("Marketing Cloud SMS", g1),
            "meta": ("Adtech - Meta", g2),
            "ttd": ("Advertising - TTD", g2),
            "trade desk": ("Advertising - TTD", g2),
            "marketo": ("Marketo", g2),
            "survey monkey": ("Survey Monkey", g2),
            "surveymonkey": ("Survey Monkey", g2),
            "google ads": ("Google Ads", g2),
            "linkedin": ("LinkedIn Ads", g2),
            "salesforce crm": ("Salesforce CRM", g2),
        }
        dispatched = []
        for keyword, (channel, members) in CHANNEL_MAP.items():
            if keyword in strategy_lower and channel not in dispatched:
                steps.append({
                    "type": "dispatch",
                    "label": f"Dispatch → {channel}",
                    "detail": f"Activate audience to {channel}",
                    "members": members,
                    "channel": channel,
                })
                dispatched.append(channel)

        if "wait" in strategy_lower:
            import re
            d = re.search(r"(\d+)\s*days?", strategy_lower)
            wait_days = int(d.group(1)) if d else 2
            steps.append({
                "type": "event_trigger",
                "label": "Wait for Event",
                "detail": f"Wait up to {wait_days} days for engagement event",
                "wait_days": wait_days,
            })

        if not steps:
            steps.append({
                "type": "dispatch",
                "label": "Dispatch to Default Channel",
                "detail": strategy[:120],
                "members": total_members,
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
            "channel_affinity_split": "🔀",
        }.get(step_type, "▪️")
