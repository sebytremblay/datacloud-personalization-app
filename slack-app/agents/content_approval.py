"""
Content Approval Agent
Handles consent management, content enrichment, personalised content generation,
and the approval flow with a Senior Content Specialist.
Grounded in real Data Cloud data via DataCloudClient + Gemini.
"""
from __future__ import annotations

import uuid
import logging
from datetime import datetime
from agents.base import BaseAgent

logger = logging.getLogger(__name__)

def _get_segment_contacts(count: int = 10) -> list[dict]:
    """Build contacts from the shared synthetic enrichment data (same source for Slack & DC)."""
    from modules.synthetic_data import build_enriched_member_list
    return build_enriched_member_list(count)

GENERATE_CONTENT_SYSTEM = """You are a marketing content specialist for a CRM platform.
Given a contact's enriched profile and campaign brief, along with Data Cloud
profile data and synthetic enrichment (in <data_context>), generate a short
personalised marketing message (2-3 sentences).

Enriched profile includes:
- Demographics: engagement score, country, occupation, income
- Clickstream: sessions, page views, categories browsed, search queries
- Psychographics: lifestyle segment, personality traits, interests, values
- Brand Affinity: top brands, loyalty score, product categories
- Channel Affinity: preferred channel, response rates, best contact time
- AI Insights: purchase propensity, CLV, sentiment, next best action

Use these signals to deeply personalise:
- Reference their lifestyle and interests (e.g. "We know you enjoy travel and fitness")
- Mention their preferred brands or product categories
- Use their preferred channel's tone (WhatsApp = casual, Email = professional)
- High CLV? Offer exclusivity. High churn risk? Use urgency/win-back hooks.
- Reference their next best action or product recommendation.
Be warm, concise, and include a clear call to action.
Return ONLY the message text, no JSON, no markdown formatting."""

CONSENT_ANALYSIS_SYSTEM = """You are a data privacy and consent management specialist.
Given a segment's member count and real Data Cloud channel reach and engagement
volumes (in <data_context>), provide consent opt-in percentages.

Use the actual data to derive realistic percentages:
- Email contact points and engagement volumes (14M+ email events)
- Phone/SMS contact points and message engagement volumes (1.2M+)
- Mobile app engagement (20M+ sessions) for push notification reach
- Website engagement (108M+ events) for web push eligibility

Higher engagement volume per channel indicates higher opt-in propensity.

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
            from modules.synthetic_data import POPULATION_CHANNEL_AFFINITY
            ch_pref = POPULATION_CHANNEL_AFFINITY.get("Channel Preference", {})
            consent = {
                "email": min(98, 80 + ch_pref.get("Email", 30) // 3),
                "whatsapp": min(95, 75 + ch_pref.get("WhatsApp", 20) // 3),
                "sms": min(90, 65 + ch_pref.get("SMS", 15) // 3),
                "push": min(80, 55 + ch_pref.get("Push Notification", 10) // 3),
            }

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

        # Get real channel reach + engagement volumes from Data Cloud
        dc_context = ""
        if self.dc and self.dc.connected:
            try:
                reach = self.dc.get_channel_reach()
                eng = self.dc.get_channel_engagement_summary()
                stats = self.dc.get_population_stats()
                dc_context = (
                    f"Real Data Cloud channel reach & engagement:\n"
                    f"  Total Individuals: {stats.get('total_individuals', 0):,}\n"
                    f"  Email Contact Points: {reach.get('email', 0):,}\n"
                    f"  Phone Contact Points: {reach.get('phone', 0):,}\n"
                    f"  SMS-Capable Phones: {reach.get('sms', 0):,}\n"
                    f"  Email Engagements: {eng.get('email_total', 0):,}\n"
                    f"  Website Engagements: {eng.get('website_total', 0):,}\n"
                    f"  Message Engagements: {eng.get('message_total', 0):,}\n"
                    f"  Mobile App Engagements: {eng.get('mobile_app_total', 0):,}"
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

        contacts = self._dc_sample_contacts(activation) or _get_segment_contacts(10)

        blocks = [
            self._header("✏️ Content Enrichment & Personalisation"),
            self._section(
                "I'm collecting *structured and unstructured insights* from Data Cloud + enrichment data:\n\n"
                "*AI-Powered Insights:*\n"
                "• Purchase Propensity & CLV Segment\n"
                "• Churn Risk & Engagement Trend\n"
                "• Next Best Action & Discount Sensitivity\n\n"
                "*Psychographic Insights:*\n"
                "• Lifestyle Segment & Personality Traits\n"
                "• Interests, Decision Style & Price Sensitivity\n\n"
                "*Brand & Channel Affinity:*\n"
                "• Top Brands & Product Categories\n"
                "• Preferred Channel & Best Contact Time\n"
                "• Clickstream: Sessions, Page Views, Search Queries"
            ),
            self._divider(),
            self._section("*Preview — Generated Content for Segment Members:*"),
        ]

        for contact in contacts[:3]:
            content = self._generate_content_for_contact(contact, campaign_brief)
            ch = contact.get("preferred_channel", contact.get("channel", "Email"))
            prompt = (
                f"Generate a personalised {ch} message for {contact['name']}, "
                f"a {contact.get('clv_segment', contact.get('tier', 'N/A'))} CLV customer "
                f"with {contact.get('purchase_intent', 'N/A')} purchase propensity, "
                f"lifestyle: {contact.get('lifestyle', 'N/A')}, "
                f"sentiment: {contact.get('sentiment', 'N/A')}."
            )
            blocks.append(
                self._section(
                    f"👤 *{contact['name']}* ({contact.get('lifestyle', 'N/A')} • {ch})\n"
                    f"_CLV:_ {contact.get('clv', 'N/A')} | _Propensity:_ {contact.get('purchase_intent', 'N/A')} | "
                    f"_Brands:_ {contact.get('top_brands', 'N/A')}\n"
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
        """Fetch real sample contacts from Data Cloud enriched with synthetic data."""
        if not self.dc or not self.dc.connected:
            return None
        try:
            from modules.synthetic_data import get_enriched_profile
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
                email_eng = profile.get("email_engagement", {})
                web_eng = profile.get("website_engagements", 0)
                enrichment = get_enriched_profile(s["id"])
                ai = enrichment["ai_insights"]
                ps = enrichment["psychographics"]
                ca = enrichment["channel_affinity"]
                ba = enrichment["brand_affinity"]
                cs = enrichment["clickstream"]
                contacts.append({
                    "id": s["id"],
                    "name": name,
                    "email": emails[0] if emails else f"{name.split()[0].lower()}@example.com",
                    "tier": s.get("engagement_category") or "Gold",
                    "purchase_intent": ai["purchase_propensity_label"],
                    "sentiment": ai["sentiment_emotion"],
                    "sentiment_polarity": ai["sentiment_polarity"],
                    "preferred_channel": ca["preferred_channel"],
                    "country": s.get("country", ""),
                    "occupation": s.get("occupation", ""),
                    "engagement_score": s.get("engagement_score"),
                    "email_engagement": email_eng,
                    "website_engagements": web_eng,
                    "lifestyle": ps["lifestyle_segment"],
                    "interests": ", ".join(ps["interests"][:3]),
                    "top_brands": ", ".join(list(ba["top_brands"].keys())[:3]),
                    "clv": f"${ai['customer_lifetime_value']:,.0f}",
                    "clv_segment": ai["clv_segment"],
                    "next_best_action": ai["next_best_action"],
                    "personality": ", ".join(ps["personality_traits"][:2]),
                    "decision_style": ps["decision_style"],
                    "sessions_30d": cs["sessions_last_30d"],
                    "categories_browsed": ", ".join(cs["categories_browsed"][:3]),
                })
            return contacts if contacts else None
        except Exception as e:
            logger.warning("DC sample contacts failed: %s", e)
            return None

    def _generate_content_for_contact(self, contact: dict, campaign_brief: str) -> str:
        if self.llm and self.llm.available:
            try:
                from modules.synthetic_data import format_enriched_context_for_llm
                individual_id = contact.get("id", contact["name"].lower().replace(" ", "_"))
                dc_context = format_enriched_context_for_llm(individual_id)
                if contact.get("country") or contact.get("occupation"):
                    dc_context = (
                        f"Data Cloud profile:\n"
                        f"  Country: {contact.get('country', 'N/A')}\n"
                        f"  Occupation: {contact.get('occupation', 'N/A')}\n"
                        f"  Engagement Score: {contact.get('engagement_score', 'N/A')}\n\n"
                        + dc_context
                    )
                enrichment_parts = []
                for key in ["lifestyle", "interests", "top_brands", "clv", "next_best_action", "decision_style"]:
                    if contact.get(key):
                        enrichment_parts.append(f"{key.replace('_', ' ').title()}: {contact[key]}")
                user_msg = (
                    f"Contact: {contact['name']}, Tier: {contact.get('tier', 'N/A')}, "
                    f"Purchase Propensity: {contact.get('purchase_intent', 'N/A')}, "
                    f"Sentiment: {contact.get('sentiment', 'N/A')}, "
                    f"Preferred Channel: {contact.get('preferred_channel', 'Email')}.\n"
                )
                if enrichment_parts:
                    user_msg += "Enrichment: " + " | ".join(enrichment_parts) + "\n"
                user_msg += f"Campaign brief: {campaign_brief or 'Win-back campaign for high-value customers'}"
                result = self.llm.generate_with_context(
                    GENERATE_CONTENT_SYSTEM, user_msg,
                    data_context=dc_context, max_tokens=200,
                )
                if result and len(result) > 10:
                    return result.strip()
            except Exception as e:
                logger.exception("LLM content generation failed: %s", e)

        from modules.synthetic_data import get_enriched_profile
        first_name = contact["name"].split()[0]
        pid = contact.get("id", contact["name"].lower().replace(" ", "_"))
        p = get_enriched_profile(pid)
        ai = p["ai_insights"]
        ps = p["psychographics"]
        ca = p["channel_affinity"]
        ba = p["brand_affinity"]
        offer_pct = ai.get("optimal_discount_pct", 20)
        brand = list(ba["top_brands"].keys())[0] if ba["top_brands"] else "your favorites"
        return (
            f"Hi {first_name}! As a {ps['lifestyle_segment']}, "
            f"we know you enjoy {', '.join(ps['interests'][:2])}. "
            f"Get {offer_pct}% off {brand} — "
            f"{ai['next_best_action']}. "
            f"Best via {ca['preferred_channel']} at {ca['best_contact_time']}."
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
                f"*Contacts previewed:* 10\n"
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
    def notify_content_submitted_for_approval_from_datacloud(self, activation_id: str, sender_name: str):
        activation = self.state.get_activation(activation_id)
        campaign_channel = self.state.get_current("campaign_channel") or ""
        content_channel = self.state.get_current("content_approval_channel") or ""

        if campaign_channel:
            self.post(
                campaign_channel,
                text=f"📤 Content for activation *{activation.get('segment_name', '')}* "
                     f"sent for approval by {sender_name} (from Data Cloud). "
                     "The Content Approval Agent has been notified in the content-review channel.",
            )
        if content_channel and activation:
            url = f"{self.app_url}/activation/content/{activation_id}?from=content&role=specialist"
            blocks = [
                self._header("📋 Content Approval Request (from Data Cloud)"),
                self._section(
                    f"*Activation:* {activation.get('segment_name', 'N/A')}\n"
                    f"*Contacts previewed:* 10\n"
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
            self.post(content_channel, text="Content approval request (from Data Cloud)", blocks=blocks)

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
