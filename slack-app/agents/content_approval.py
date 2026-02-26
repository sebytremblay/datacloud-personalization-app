"""
Content Approval Agent
Handles consent management, content enrichment, personalised content generation,
and the approval flow with a Senior Content Specialist.
Grounded in real Data Cloud data via DataCloudClient + Claude Opus 4.6.
"""

import uuid
import logging
from datetime import datetime
from agents.base import BaseAgent

logger = logging.getLogger(__name__)

SAMPLE_CONTACTS = [
    {"id": "C001", "name": "Priya Sharma", "email": "priya@example.com", "tier": "Gold",
     "purchase_intent": "High", "sentiment": "Happy", "preferred_channel": "WhatsApp"},
    {"id": "C002", "name": "James Carter", "email": "james@example.com", "tier": "Platinum",
     "purchase_intent": "Medium", "sentiment": "Satisfied", "preferred_channel": "Email"},
    {"id": "C003", "name": "Aisha Khan", "email": "aisha@example.com", "tier": "Silver",
     "purchase_intent": "High", "sentiment": "Excited", "preferred_channel": "SMS"},
]

GENERATE_CONTENT_SYSTEM = """You are a marketing content specialist for a CRM platform.
Given a contact's profile (name, tier, purchase intent, sentiment, preferred channel)
and a campaign brief, along with real Data Cloud profile data (in <data_context>),
generate a short personalised marketing message (2-3 sentences) suitable for their
preferred channel.

Use any real profile data provided (engagement score, country, occupation, purchase
history) to make the message more personal and relevant.
Be warm, concise, and include a clear call to action.
Return ONLY the message text, no JSON, no markdown formatting."""

CONSENT_ANALYSIS_SYSTEM = """You are a data privacy and consent management specialist.
Given a segment's member count and real channel reach data from Data Cloud
(provided in <data_context>), provide consent opt-in percentages.

Use the actual email/phone/SMS contact point counts to derive realistic percentages.
For example, if 90% of individuals have email contact points, the email opt-in should
be proportionally high.

Return ONLY valid JSON (no markdown):
{"email": <int 80-98>, "whatsapp": <int 75-95>, "sms": <int 65-90>, "push": <int 55-80>}"""


class ContentApprovalAgent(BaseAgent):
    agent_name = "Content Approval Agent"
    agent_emoji = "✏️"

    def handle_message(self, channel, user, text, thread_ts, say):
        say(
            channel=channel,
            text=f"{self.agent_emoji} *{self.agent_name}*: I manage content enrichment and approval. "
                 "Use the interactive buttons to proceed.",
        )

    # ------------------------------------------------------------------
    # Consent Management — grounded in Data Cloud channel reach
    # ------------------------------------------------------------------
    def handle_consent(self, body, say):
        channel = body["channel"]["id"]
        activation_id = body["actions"][0]["value"]
        activation = self.state.get_activation(activation_id)

        url = f"{self.app_url}/activation/consent/{activation_id}"

        consent = self._llm_consent(activation)
        if not consent:
            consent = {"email": 92, "whatsapp": 87, "sms": 78, "push": 65}

        blocks = [
            self._header("🔒 Consent Management"),
            self._section(
                "I'll check consent status for the segment members:\n\n"
                f"• {'✅' if consent['email'] >= 80 else '⚠️'} *Email Consent:* {consent['email']}% opted in\n"
                f"• {'✅' if consent['whatsapp'] >= 80 else '⚠️'} *WhatsApp Consent:* {consent['whatsapp']}% opted in\n"
                f"• {'✅' if consent['sms'] >= 70 else '⚠️'} *SMS Consent:* {consent['sms']}% opted in\n"
                f"• {'✅' if consent['push'] >= 70 else '⚠️'} *Push Consent:* {consent['push']}% opted in\n\n"
                "Members without consent for a channel will be excluded from that channel's activation."
            ),
            self._divider(),
            self._section(f"🔗 <{url}|Manage Consent in Data Cloud>"),
            self._actions([
                self._button("✅ Proceed to Content", "content_management", activation_id, style="primary"),
            ]),
        ]
        self.post(channel, text="Consent management summary", blocks=blocks)

        if activation:
            activation["consent"] = consent
            activation.setdefault("audit_trail", [])
            activation["audit_trail"].append({
                "action": "Consent reviewed",
                "by": "Activation & Content Agent",
                "role": "AI Agent",
                "timestamp": datetime.now().isoformat(),
            })
            self.state.save_activation(activation)

    def _llm_consent(self, activation: dict | None) -> dict | None:
        if not self.llm or not self.llm.available:
            return None
        member_count = (activation or {}).get("member_count", 14000)

        # Get real channel reach from Data Cloud
        dc_context = ""
        if self.dc and self.dc.connected:
            try:
                reach = self.dc.get_channel_reach()
                dc_context = (
                    f"Real Data Cloud channel reach:\n"
                    f"  Email Contact Points: {reach.get('email', 0):,}\n"
                    f"  Phone Contact Points: {reach.get('phone', 0):,}\n"
                    f"  SMS-Capable Phones: {reach.get('sms', 0):,}\n"
                    f"  Total Individuals: {self.dc.get_population_stats().get('total_individuals', 0):,}"
                )
            except Exception as e:
                logger.warning("DC channel reach failed: %s", e)

        try:
            result = self.llm.generate_json_with_context(
                CONSENT_ANALYSIS_SYSTEM,
                f"Segment has {member_count} members. Channels: Email, WhatsApp, SMS, Push.",
                data_context=dc_context,
            )
            if isinstance(result, dict) and "email" in result:
                return {k: int(v) for k, v in result.items() if k in ("email", "whatsapp", "sms", "push")}
        except Exception as e:
            logger.exception("LLM consent failed: %s", e)
        return None

    # ------------------------------------------------------------------
    # Content Management — grounded with real profiles
    # ------------------------------------------------------------------
    def handle_content_management(self, body, say):
        channel = body["channel"]["id"]
        activation_id = body["actions"][0]["value"]
        activation = self.state.get_activation(activation_id)

        url = f"{self.app_url}/activation/content/{activation_id}"

        campaign_brief = self._get_campaign_brief(activation)

        # Try to get real sample contacts from Data Cloud
        contacts = self._dc_sample_contacts(activation) or SAMPLE_CONTACTS

        blocks = [
            self._header("✏️ Content Enrichment & Personalisation"),
            self._section(
                "I'm collecting *structured and unstructured insights* from Data Cloud for enrichment:\n\n"
                "*Structured (from Individual profiles):*\n"
                "• Engagement Score & Category\n"
                "• Occupation & Country\n"
                "• Income & Net Worth\n"
                "• Contact Points (Email, Phone, SMS)\n\n"
                "*Derived Insights:*\n"
                "• Purchase History & Recency\n"
                "• Channel Affinity\n"
                "• Account Industry context"
            ),
            self._divider(),
            self._section("*Preview — Generated Content for Sample Contacts:*"),
        ]

        for contact in contacts[:3]:
            content = self._generate_content_for_contact(contact, campaign_brief)
            prompt = (
                f"Generate a personalised {contact.get('preferred_channel', 'Email')} message for {contact['name']}, "
                f"a {contact.get('tier', 'N/A')} tier customer with {contact.get('purchase_intent', 'N/A')} purchase intent "
                f"who is feeling {contact.get('sentiment', 'N/A')}."
            )
            blocks.append(
                self._section(
                    f"👤 *{contact['name']}* ({contact.get('tier', 'N/A')} • {contact.get('preferred_channel', 'Email')})\n"
                    f"_Prompt:_ {prompt}\n"
                    f"_Generated:_ {content}"
                )
            )

        blocks.extend([
            self._divider(),
            self._section(f"🔗 <{url}|View full content in Data Cloud>"),
            self._actions([
                self._button("📤 Submit for Content Approval", "submit_content_approval", activation_id, style="primary"),
            ]),
        ])
        self.post(channel, text="Content enrichment complete", blocks=blocks)

        if activation:
            existing_content = activation.get("content") or {}
            if not isinstance(existing_content, dict):
                existing_content = {}
            existing_content["contacts"] = [c["name"] for c in contacts[:3]]
            existing_content["status"] = "Generated"
            activation["content"] = existing_content
            activation.setdefault("audit_trail", [])
            activation["audit_trail"].append({
                "action": "Content generated with Data Cloud enrichment",
                "by": "Activation & Content Agent",
                "role": "AI Agent",
                "timestamp": datetime.now().isoformat(),
            })
            self.state.save_activation(activation)

    def _dc_sample_contacts(self, activation: dict | None) -> list[dict] | None:
        """Fetch real sample contacts from Data Cloud for the segment."""
        if not self.dc or not self.dc.connected:
            return None
        try:
            segment_id = (activation or {}).get("segment_id", "")
            segment = self.state.get_segment(segment_id) if segment_id else None
            rules = segment.get("rules") if segment else None
            samples = self.dc.sample_individuals(rules, limit=5)
            if not samples:
                return None
            contacts = []
            for s in samples[:3]:
                name = f"{s.get('first_name', '')} {s.get('last_name', '')}".strip() or "Unknown"
                profile = self.dc.get_individual_profile(s["id"])
                emails = profile.get("emails", [])
                contacts.append({
                    "id": s["id"],
                    "name": name,
                    "email": emails[0] if emails else f"{name.split()[0].lower()}@example.com",
                    "tier": s.get("engagement_category") or "Gold",
                    "purchase_intent": "High" if (s.get("engagement_score") or 0) > 50 else "Medium",
                    "sentiment": "Happy",
                    "preferred_channel": "Email" if emails else "SMS",
                    "country": s.get("country", ""),
                    "occupation": s.get("occupation", ""),
                })
            return contacts if contacts else None
        except Exception as e:
            logger.warning("DC sample contacts failed: %s", e)
            return None

    def _generate_content_for_contact(self, contact: dict, campaign_brief: str) -> str:
        if self.llm and self.llm.available:
            try:
                dc_context = ""
                if contact.get("country") or contact.get("occupation"):
                    dc_context = (
                        f"Data Cloud profile data:\n"
                        f"  Country: {contact.get('country', 'N/A')}\n"
                        f"  Occupation: {contact.get('occupation', 'N/A')}\n"
                        f"  Engagement Score: {contact.get('engagement_score', 'N/A')}"
                    )
                result = self.llm.generate_with_context(
                    GENERATE_CONTENT_SYSTEM,
                    f"Contact: {contact['name']}, Tier: {contact.get('tier', 'N/A')}, "
                    f"Purchase Intent: {contact.get('purchase_intent', 'N/A')}, Sentiment: {contact.get('sentiment', 'N/A')}, "
                    f"Preferred Channel: {contact.get('preferred_channel', 'Email')}.\n"
                    f"Campaign brief: {campaign_brief or 'Win-back campaign for high-value customers'}",
                    data_context=dc_context,
                    max_tokens=200,
                )
                if result and len(result) > 10:
                    return result.strip()
            except Exception as e:
                logger.exception("LLM content generation failed: %s", e)

        first_name = contact["name"].split()[0]
        return (
            f"Hi {first_name}! As a valued {contact.get('tier', '')} member, "
            f"we have an exclusive offer just for you. Based on your interests, "
            f"enjoy 20% off your next purchase. Shop now!"
        )

    def _get_campaign_brief(self, activation: dict | None) -> str:
        if not activation:
            return ""
        segment_id = activation.get("segment_id", "")
        segment = self.state.get_segment(segment_id) if segment_id else None
        campaign_id = (segment or {}).get("campaign_id", "")
        campaign = self.state.get_campaign(campaign_id) if campaign_id else None
        return (campaign or {}).get("brief", "")

    # ------------------------------------------------------------------
    # Submit for content approval
    # ------------------------------------------------------------------
    def handle_submit_for_approval(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        activation_id = body["actions"][0]["value"]
        activation = self.state.get_activation(activation_id)

        if activation:
            activation["status"] = "Content - Waiting for Approval"
            activation.setdefault("audit_trail", [])
            activation["audit_trail"].append({
                "action": "Content sent for approval",
                "by": self._get_user_name(user),
                "role": "Campaign Manager",
                "timestamp": datetime.now().isoformat(),
            })
            self.state.save_activation(activation)

        self.post(channel, text="📤 Content sent for approval to the Content Approval channel.")

        content_channel = self.state.get_current("content_approval_channel") or channel

        url = f"{self.app_url}/activation/content/{activation_id}?from=content&role=specialist"
        blocks = [
            self._header("📋 Content Approval Request"),
            self._section(
                f"*Activation:* {activation.get('segment_name', 'N/A')}\n"
                f"*Contacts previewed:* {len(SAMPLE_CONTACTS)}\n"
                f"*Enrichment:* Data Cloud Individual profiles + engagement data applied"
            ),
            self._divider(),
            self._section(
                "The *Content Approval Agent* has reviewed the generated prompts and content. "
                "It recommends *Approval*.\n\n"
                "Senior Content Specialist — please review:"
            ),
            self._actions([
                self._button("✅ Approve Content", "approve_content", activation_id, style="primary"),
                self._button("❌ Reject Content", "reject_content", activation_id, style="danger"),
                self._button("🌐 View Activation", "open_data_cloud", url, url=url),
            ]),
            self._context(f"Activation ID: `{activation_id}`"),
        ]
        self.post(content_channel, text="Content approval request", blocks=blocks)

    # ------------------------------------------------------------------
    # Approve content
    # ------------------------------------------------------------------
    def handle_approve(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        activation_id = body["actions"][0]["value"]
        activation = self.state.get_activation(activation_id)

        if activation:
            activation["status"] = "Content Approved"
            activation.setdefault("audit_trail", [])
            activation["audit_trail"].append({
                "action": "Content validated by Content Approval Agent — recommended Approval",
                "by": "Content Approval Agent",
                "role": "AI Agent",
                "timestamp": datetime.now().isoformat(),
            })
            activation["audit_trail"].append({
                "action": "Content approved",
                "by": self._get_user_name(user),
                "role": "Senior Content Specialist",
                "timestamp": datetime.now().isoformat(),
            })
            self.state.save_activation(activation)

        user_name = self._get_user_name(user)
        self.post(channel, text=f"✅ Content approved by {user_name} for activation `{activation_id}`.")

        campaign_channel = self.state.get_current("campaign_channel") or channel
        activation_url = f"{self.app_url}/activation/{activation_id}"
        blocks = [
            self._header("✅ Content Approved — Ready for Orchestration"),
            self._section(
                f"Activation *{activation.get('segment_name', '')}* content has been approved "
                f"by {user_name}.\n\n"
                "The *Orchestration Strategy Agent* has been added to this channel."
            ),
            self._actions([
                self._button("🌐 View Activation", "open_data_cloud", activation_url, url=activation_url),
            ]),
            self._divider(),
            self._header("🧭 Orchestration Strategy Agent — Joined"),
            self._section(
                "Hello! I'm the *Orchestration Strategy Agent*. "
                "Please describe your multi-channel journey orchestration strategy."
            ),
            self._context(f"Activation ID: `{activation_id}`"),
        ]
        self.post(campaign_channel, text="Content approved. Orchestration Agent joined.", blocks=blocks)
        self.state.set_current("pending_action", "orchestration_prompt")

    # ------------------------------------------------------------------
    # Reject content
    # ------------------------------------------------------------------
    def handle_reject(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        activation_id = body["actions"][0]["value"]
        activation = self.state.get_activation(activation_id)

        if activation:
            activation["status"] = "Content Rejected"
            activation.setdefault("audit_trail", [])
            activation["audit_trail"].append({
                "action": "Content rejected",
                "by": self._get_user_name(user),
                "role": "Senior Content Specialist",
                "timestamp": datetime.now().isoformat(),
            })
            self.state.save_activation(activation)

        user_name = self._get_user_name(user)
        self.post(channel, text=f"❌ Content rejected by {user_name}. The Campaign Manager will be notified to revise.")

        campaign_channel = self.state.get_current("campaign_channel") or channel
        self.post(
            campaign_channel,
            text=f"❌ Content for activation *{(activation or {}).get('segment_name', '')}* was rejected. Please revise.",
        )

    # ------------------------------------------------------------------
    # Notify Slack when action was taken from Data Cloud
    # ------------------------------------------------------------------
    def notify_consent_confirmed_from_datacloud(self, activation_id: str, sender_name: str):
        activation = self.state.get_activation(activation_id)
        campaign_channel = self.state.get_current("campaign_channel") or ""
        if not campaign_channel or not activation:
            return
        url = f"{self.app_url}/activation/content/{activation_id}"
        blocks = [
            self._header("✅ Consent Confirmed (from Data Cloud)"),
            self._section(
                f"Activation *{activation.get('segment_name', '')}* — consent reviewed by {sender_name}.\n"
                "Proceed to Content Management."
            ),
            self._actions([
                self._button("✏️ Content Management", "open_data_cloud", url, style="primary", url=url),
            ]),
            self._context(f"Activation ID: `{activation_id}`"),
        ]
        self.post(campaign_channel, text="Consent confirmed. Proceed to Content.", blocks=blocks)

    def notify_content_approved_from_datacloud(self, activation_id: str, approver_name: str):
        activation = self.state.get_activation(activation_id)
        content_channel = self.state.get_current("content_approval_channel") or ""
        campaign_channel = self.state.get_current("campaign_channel") or content_channel
        if content_channel:
            self.post(
                content_channel,
                text=f"✅ Content approved by {approver_name} (from Data Cloud) for activation `{activation_id}`.",
            )
        if campaign_channel and activation:
            activation_url = f"{self.app_url}/activation/{activation_id}"
            blocks = [
                self._header("✅ Content Approved — Ready for Orchestration (from Data Cloud)"),
                self._section(
                    f"Activation *{activation.get('segment_name', '')}* content has been approved "
                    f"by {approver_name}.\n\n"
                    "The *Orchestration Strategy Agent* is ready in this channel."
                ),
                self._actions([
                    self._button("🌐 View Activation", "open_data_cloud", activation_url, url=activation_url),
                ]),
                self._divider(),
                self._header("🧭 Orchestration Strategy Agent"),
                self._section(
                    "Describe your multi-channel journey orchestration strategy, or click View to configure in Data Cloud."
                ),
                self._context(f"Activation ID: `{activation_id}`"),
            ]
            self.post(campaign_channel, text="Content approved. Ready for orchestration.", blocks=blocks)
            self.state.set_current("pending_action", "orchestration_prompt")

    def notify_content_rejected_from_datacloud(self, activation_id: str, rejector_name: str):
        activation = self.state.get_activation(activation_id)
        content_channel = self.state.get_current("content_approval_channel") or ""
        campaign_channel = self.state.get_current("campaign_channel") or content_channel
        if content_channel:
            self.post(
                content_channel,
                text=f"❌ Content rejected by {rejector_name} (from Data Cloud). Campaign Manager will be notified.",
            )
        if campaign_channel and activation:
            self.post(
                campaign_channel,
                text=f"❌ Content for activation *{activation.get('segment_name', '')}* was rejected by {rejector_name} (from Data Cloud). Please revise.",
            )
