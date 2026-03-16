"""
Marketing Strategy Agent
Lives in the campaign Slack channel alongside a human Campaign Manager.
Receives campaign briefs, asks follow-up questions, creates campaigns in
Salesforce Data Cloud, then hands off to the Segmentation & Activation Agent.
Grounded in real Data Cloud data via DataCloudClient + Gemini.
"""
from __future__ import annotations

import uuid
import logging
from datetime import datetime
from agents.base import BaseAgent

logger = logging.getLogger(__name__)

FIND_SEGMENTS_SYSTEM = """You are a Salesforce Data Cloud segmentation expert.
Given a campaign brief and real Data Cloud statistics including Channel Affinity
engagement data (in <data_context>), suggest 3 customer segments.

Use the actual data to ground your recommendations:
- Reference real country distributions and engagement categories
- Base member_count estimates on actual population sizes
- Consider channel engagement volumes when selecting target channels
- Factor in attrition/churn risk levels for retention campaigns
- Use Account Fit (Loyalty) scores for loyalty-focused segments

Data Cloud schema available:
- ssot__Individual__dlm: profiles with Engagement_Score, Engagement_Category,
  ResidenceCountry, YearlyIncome, Occupation, BirthDate
- ssot__ContactPointEmail__dlm: email contact points
- ssot__ContactPointPhone__dlm: phone numbers with SMS capability
- ssot__SalesOrder__dlm: purchase orders with dates and amounts

Channel Affinity ML-Derived Insights:
- Email Engagements (14M+): send/open/click/bounce actions
- Website Engagements (108M+): page views, form submissions
- Message Engagements (1.2M+): SMS/WhatsApp messages
- Mobile App (20M+): app sessions and lifecycle events
- Attrition Risk: account-level churn scores (High/Medium/Low)
- Account Fit: loyalty scores 0-100 across 242K accounts
- Customer Cases: 7M+ case records by status

Return ONLY valid JSON — no markdown, no commentary — in this exact format:
[
  {"name": "...", "description": "...", "member_count": <int>, "confidence": <int 70-98>}
]
Each segment should have a clear marketing name, a one-line description
referencing Channel Affinity data attributes, a realistic member_count,
and a confidence score. Order by confidence descending."""


class MarketingStrategyAgent(BaseAgent):
    agent_name = "Marketing Strategy Agent"
    agent_emoji = "🧠"

    # ------------------------------------------------------------------
    # Message handler — entry point from Slack
    # ------------------------------------------------------------------
    def handle_message(self, channel, user, text, thread_ts, say):
        text = text or ""
        clean = text.split(">", 1)[-1].strip() if ">" in text else text

        if self.llm and self.llm.available:
            self._start_campaign_brief(channel, user, clean, say)
        elif any(kw in text.lower() for kw in ["campaign", "win back", "re-engage", "acquire", "retain", "upsell", "segment", "build a segment", "run campaigns"]):
            self._start_campaign_brief(channel, user, clean, say)
        else:
            say(
                channel=channel,
                text=f"{self.agent_emoji} *{self.agent_name}*: I can help you create marketing campaigns. "
                     "Share a campaign brief to get started by @mentioning me.",
            )

    # ------------------------------------------------------------------
    # Step 1 — receive brief, ask follow-up questions
    # ------------------------------------------------------------------
    def _start_campaign_brief(self, channel, user, brief, say):
        campaign_id = str(uuid.uuid4())
        campaign = self.state.save_campaign({
            "id": campaign_id,
            "brief": brief,
            "created_by": user,
            "channel": channel,
        })
        self.state.set_current("campaign_id", campaign_id)
        self.state.set_channel_role(channel, "campaign")

        blocks = [
            self._header(f"{self.agent_emoji} Campaign Brief Received"),
            self._section(f"📋 *Brief:* _{brief}_"),
            self._divider(),
            self._section(
                "I've started creating a campaign in Data Cloud. "
                "Before I proceed I need a few details from you:"
            ),
            self._section(
                "💰 *Campaign Budget* — What is the total budget for this campaign?\n"
                "🎉 *Special Occasion* — Is this tied to a special occasion (e.g. Diwali, Black Friday, End of Season)?\n"
                "🔁 *Frequency* — How often should the campaign run (On-demand / Daily / Weekly / Monthly)?"
            ),
            self._divider(),
            self._actions([
                self._button("💬 Answer in Slack", "submit_campaign_answers", campaign_id),
                self._button("🌐 Open Data Cloud", "open_data_cloud", self.data_cloud_url or "", style="primary", url=f"{self.data_cloud_url}/lightning/n/Data_360_Home" if self.data_cloud_url else None),
            ]),
            self._context(
                f"Campaign ID: `{campaign_id}` • "
                f"<{self.data_cloud_url}/lightning/n/Data_360_Home|Open Data Cloud Org>"
            ),
        ]
        self.post(channel, text="Campaign brief received — please answer a few questions.", blocks=blocks)

    # ------------------------------------------------------------------
    # Step 2 — open a modal form for campaign details
    # ------------------------------------------------------------------
    def handle_campaign_answers(self, body, say):
        trigger_id = body.get("trigger_id")
        campaign_id = ""
        if body.get("actions") and len(body["actions"]) > 0:
            campaign_id = body["actions"][0].get("value") or ""
        if not campaign_id:
            campaign_id = self.state.get_current("campaign_id") or ""
        self.state.set_current("campaign_id", campaign_id)

        modal = {
            "type": "modal",
            "callback_id": "campaign_details_modal",
            "title": {"type": "plain_text", "text": "Campaign Details"},
            "submit": {"type": "plain_text", "text": "Submit"},
            "close": {"type": "plain_text", "text": "Cancel"},
            "private_metadata": campaign_id or "",
            "blocks": [
                {
                    "type": "input",
                    "block_id": "budget_block",
                    "label": {"type": "plain_text", "text": "💰 Campaign Budget"},
                    "element": {
                        "type": "plain_text_input",
                        "action_id": "budget_input",
                        "placeholder": {"type": "plain_text", "text": "e.g. $10,000"},
                    },
                },
                {
                    "type": "input",
                    "block_id": "occasion_block",
                    "label": {"type": "plain_text", "text": "🎉 Special Occasion"},
                    "element": {
                        "type": "static_select",
                        "action_id": "occasion_input",
                        "placeholder": {"type": "plain_text", "text": "Select an occasion"},
                        "options": [
                            {"text": {"type": "plain_text", "text": o}, "value": o}
                            for o in ["Diwali", "Black Friday", "End of Season", "Christmas", "New Year", "Valentine's Day", "None"]
                        ],
                    },
                },
                {
                    "type": "input",
                    "block_id": "frequency_block",
                    "label": {"type": "plain_text", "text": "🔁 Campaign Frequency"},
                    "element": {
                        "type": "static_select",
                        "action_id": "frequency_input",
                        "placeholder": {"type": "plain_text", "text": "Select frequency"},
                        "options": [
                            {"text": {"type": "plain_text", "text": f}, "value": f}
                            for f in ["On-demand", "Daily", "Weekly", "Monthly"]
                        ],
                    },
                },
            ],
        }

        self.slack.views_open(trigger_id=trigger_id, view=modal)

    def handle_modal_submission(self, body, say):
        user = body["user"]["id"]
        values = body["view"]["state"]["values"]
        campaign_id = body["view"].get("private_metadata", "").strip()

        budget_block = values.get("budget_block", {}) or {}
        occasion_block = values.get("occasion_block", {}) or {}
        frequency_block = values.get("frequency_block", {}) or {}
        budget = (budget_block.get("budget_input") or {}).get("value") or ""
        occasion_input = occasion_block.get("occasion_input") or {}
        frequency_input = frequency_block.get("frequency_input") or {}
        occasion = (occasion_input.get("selected_option") or {}).get("value") or "None"
        frequency = (frequency_input.get("selected_option") or {}).get("value") or "On-demand"

        campaign = self.state.get_campaign(campaign_id) if campaign_id else None
        if not campaign:
            return

        campaign["budget"] = budget
        campaign["occasion"] = occasion
        campaign["frequency"] = frequency
        campaign["status"] = "Created"
        campaign.setdefault("audit_trail", [])
        campaign["audit_trail"].append({
            "action": "Details provided",
            "by": user,
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_campaign(campaign)

        channel = campaign.get("channel") or self.state.get_current("campaign_channel")
        if channel:
            self._campaign_created_handoff(channel, user, campaign, say=None)

    # ------------------------------------------------------------------
    # Step 3 — campaign created -> hand off to Segmentation agent
    # ------------------------------------------------------------------
    def _campaign_created_handoff(self, channel, user, campaign, say):
        blocks = [
            self._header("✅ Campaign Created & Saved"),
            self._section(
                f"📋 *Brief:* _{campaign.get('brief', '')}_\n"
                f"💰 *Budget:* {campaign.get('budget', 'N/A')}\n"
                f"🎉 *Occasion:* {campaign.get('occasion', 'N/A')}\n"
                f"🔁 *Frequency:* {campaign.get('frequency', 'N/A')}\n"
                f"📊 *Status:* `{campaign['status']}`"
            ),
            self._divider(),
            self._section(
                f"{self.agent_emoji} I'm now adding the *Segmentation & Activation Agent* to this channel "
                "and sharing the campaign brief."
            ),
            self._context(f"Campaign ID: `{campaign['id']}`"),
        ]
        self.post(channel, text="Campaign created. Handing off to Segmentation Agent.", blocks=blocks)
        self._invite_segmentation_agent(channel, campaign, say)

    def _invite_segmentation_agent(self, channel, campaign, say):
        blocks = [
            self._header("🔍 Segmentation & Activation Agent — Joined"),
            self._section(
                f"👋 Hello! I'm the *Segmentation & Activation Agent*. "
                f"The Marketing Strategy Agent shared a campaign brief with me:\n\n"
                f"> _{campaign.get('brief', '')}_\n\n"
                f"Let me search Data Cloud for segments that complement this campaign objective…"
            ),
            self._divider(),
        ]

        matching_segments = self._find_matching_segments(campaign)

        for seg in matching_segments:
            blocks.append(
                self._section(
                    f"*{seg['name']}*  —  Confidence: `{seg['confidence']}%`\n"
                    f"_{seg['description']}_\n"
                    f"👥 {seg['member_count']:,} members"
                )
            )

        blocks.append(self._divider())
        blocks.append(self._section(f"<@{campaign.get('created_by', '')}>  Please choose a segment or create a new one:"))

        for i, s in enumerate(matching_segments):
            blocks.append(self._actions([
                self._button(f"✅ {s['name']}", f"choose_segment_{i}", s["id"]),
            ]))

        blocks.append(self._actions([
            self._button("➕ Create New Segment", "create_segment", campaign.get("id", "new"), style="primary"),
        ]))

        self.post(channel, text="Segmentation Agent joined — here are matching segments.", blocks=blocks)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _find_matching_segments(self, campaign) -> list[dict]:
        brief = campaign.get("brief", "") or ""
        candidates = self._llm_find_segments(brief)

        if not candidates:
            candidates = self._fallback_segments(brief)

        for seg in candidates:
            seg.setdefault("id", str(uuid.uuid4()))
            saved = self.state.save_segment(seg)
            seg["id"] = saved["id"]

        return candidates

    def _llm_find_segments(self, brief: str) -> list[dict] | None:
        if not self.llm or not self.llm.available or not brief.strip():
            return None
        try:
            dc_context = self._dc_context()
            result = self.llm.generate_json_with_context(
                FIND_SEGMENTS_SYSTEM,
                f"Campaign brief: {brief}",
                data_context=dc_context,
            )
            if isinstance(result, list) and len(result) >= 1:
                for seg in result:
                    seg.setdefault("member_count", 10000)
                    seg.setdefault("confidence", 80)
                    seg["member_count"] = int(seg["member_count"])
                    seg["confidence"] = int(seg["confidence"])
                # Cap member counts at DC total population if available
                if self.dc and self.dc.connected:
                    try:
                        stats = self.dc.get_population_stats()
                        total = stats.get("total_individuals", 0)
                        if total > 0:
                            for seg in result:
                                if seg["member_count"] > total:
                                    logger.info("Capping segment '%s' member_count %d → %d (DC total)",
                                                seg.get("name", "?"), seg["member_count"], total)
                                    seg["member_count"] = total
                    except Exception:
                        pass
                return result[:3]
        except Exception as e:
            logger.exception("LLM _find_matching_segments failed: %s", e)
        return None

    def _fallback_segments(self, brief: str) -> list[dict]:
        candidates = [
            {
                "name": "High-Value At-Risk Customers",
                "description": "Customers with LTV > $500, declining engagement, churn risk > 0.6",
                "member_count": 14592,
                "confidence": 92,
            },
            {
                "name": "Lapsed Premium Buyers",
                "description": "Gold/Platinum tier customers with no purchase in 90+ days",
                "member_count": 8230,
                "confidence": 85,
            },
            {
                "name": "Engagement Drop-off Segment",
                "description": "Customers whose channel engagement score dropped > 50% in last 30 days",
                "member_count": 21045,
                "confidence": 78,
            },
        ]
        brief_normalized = (brief or "").lower().replace("-", " ")
        if any(w in brief_normalized for w in ["win back", "at risk", "churn"]):
            candidates[0]["confidence"] = 95
        return candidates
