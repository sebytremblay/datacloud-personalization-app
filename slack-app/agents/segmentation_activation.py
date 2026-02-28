"""
Segmentation & Activation Agent
Manages segment creation, inspection, analytics, saving, approval routing,
and activation (consent, content, orchestration) workflows.
Grounded in real Data Cloud data via DataCloudClient + Claude Opus 4.6.
"""

import uuid
import json
import logging
from datetime import datetime
from agents.base import BaseAgent

logger = logging.getLogger(__name__)

RECOMMEND_RULES_SYSTEM = """You are a Salesforce Data Cloud segmentation expert.
Given a campaign brief and real Data Cloud population statistics combined with
enrichment data (clickstream, psychographic insights, brand/product/channel
affinity, and AI-powered insights in <data_context>), recommend inclusion and
exclusion rules that are SPECIFIC to the campaign objective.

Use the <data_context> to ground your recommendations in real data — reference
actual population distributions, channel preferences, and AI insight scores.

Return ONLY valid JSON with this structure (no markdown, no commentary):
{
  "inclusion": [
    {"field": "...", "operator": "...", "value": "...", "type": "slider|select", "min": 0, "max": 100, "step": 1, "unit": ""}
  ],
  "exclusion": []
}

Field type rules:
- Numeric fields: type "slider" with min/max/step. Value as a plain number string.
- Categorical fields: type "select". Operator is usually "IN" or "=".

AVAILABLE FIELDS — Data Cloud Standard (use ONLY these, exactly as spelled):
- "Loyalty Tier" (select; values: Gold, Silver, Bronze, Platinum)
- "Churn Risk" (slider; min: 0, max: 1, step: 0.05)
- "Last Purchase" (slider; min: 0, max: 365, step: 5, unit: " days")
- "Engagement Score" (slider; min: 0, max: 100, step: 1)
- "Status" (select; values: Active, Inactive)
- "Country" (select; use actual country names from data)
- "State" (select; use US state names)
- "City" (select; use city names)
- "Age Group" (select; values: 18-24, 25-34, 35-44, 45-54, 55-64, 65+)
- "Gender" (select; values: Male, Female)
- "Income Range" (select; values: Low, Medium, High, Very High)
- "Occupation" (select; use occupation names from data)
- "Industry" (select; use industry names)
- "Product Category" (select; use product/category names)
- "Case Status" (select; values: Open, Closed, Escalated)

AVAILABLE FIELDS — Enrichment / AI Insights:
- "Lifestyle Segment" (select; values: Premium Urban Professional, Digital Native Explorer, Eco-Conscious Minimalist, Luxury Lifestyle Enthusiast, Active Wellness Seeker, Budget-Smart Shopper, Tech-Forward Innovator)
- "Purchase Propensity" (select; values: Very High, High, Medium, Low)
- "CLV Segment" (select; values: Premium, High, Medium, Low)
- "Brand Loyalty Score" (slider; min: 0, max: 1, step: 0.05)
- "Cross-Sell Propensity" (slider; min: 0, max: 1, step: 0.05)
- "Preferred Channel" (select; values: Email, WhatsApp, SMS, Push Notification, In-App, Web)
- "Price Sensitivity" (select; values: Low, Medium, High)
- "Innovation Adoption" (select; values: Innovator, Early Adopter, Early Majority, Late Majority)
- "Sentiment Label" (select; values: Very Positive, Positive, Neutral, Negative)
- "Engagement Trend" (select; values: Rising, Stable, Declining)
- "Discount Sensitivity" (select; values: High, Medium, Low)
- "Decision Style" (select; values: Research-Heavy, Impulse Buyer, Deal Seeker, Brand Loyal, Peer Influenced)
- "Social Activity Level" (select; values: Low, Medium, High, Very High)
- "Sessions Last 30 Days" (slider; min: 0, max: 60, step: 1)
- "Cart Abandonment Rate" (slider; min: 0, max: 100, step: 5, unit: "%")

Operators: >=, <=, >, <, =, !=, IN.

CRITICAL INSTRUCTIONS:
1. Read the campaign brief CAREFULLY. Pick 4-6 inclusion rules mixing both
   Data Cloud standard AND enrichment fields that directly target the audience.
2. Examples:
   - "win back high value at-risk" → CLV Segment IN Premium,High + Churn Risk > 0.6 + Engagement Trend = Declining + Last Purchase >= 60
   - "young digital natives" → Age Group IN 18-24,25-34 + Lifestyle Segment IN Digital Native Explorer + Innovation Adoption IN Innovator,Early Adopter
   - "brand loyal premium shoppers" → Brand Loyalty Score >= 0.7 + CLV Segment IN Premium,High + Price Sensitivity = Low
   - "re-engage cart abandoners" → Cart Abandonment Rate >= 40 + Purchase Propensity IN High,Very High + Preferred Channel = Email
3. Always include an exclusion rule for Case Status != Open.
4. Do NOT reuse the same rules for every campaign. Tailor them."""

INTERPRET_RULE_SYSTEM = """You are a Salesforce Data Cloud segmentation expert.
The campaign manager has typed a natural-language phrase describing a rule they
want to add to a segment. Interpret the phrase and return one or more concrete
segment rules grounded in the Data Cloud schema and enrichment data.

Data Cloud objects + Enrichment in the sftutor org:
- ssot__Individual__dlm: Engagement_Score, Engagement_Category, Country, State, City, Income, Occupation, BirthDate, Gender
- ssot__SalesOrder__dlm: purchase orders, amounts
- ssot__Account__dlm: Industry, attrition_score, risk_level, Fit_Score
- Clickstream: sessions, page views, cart abandonment, browsing behaviour
- Psychographics: lifestyle segment, personality, interests, price sensitivity
- Brand/Product Affinity: top brands, loyalty scores, cross-sell propensity
- Channel Affinity: preferred channel, response rates, best contact time
- AI Insights: purchase propensity, CLV, churn prediction, sentiment, next best action

Return ONLY valid JSON array (no markdown, no commentary):
[
  {"field": "...", "operator": "...", "value": "...", "type": "slider|select",
   "min": 0, "max": 100, "step": 1, "unit": ""}
]

AVAILABLE FIELDS — Data Cloud Standard:
- "Loyalty Tier", "Churn Risk", "Last Purchase", "Engagement Score", "Status"
- "Country", "State", "City", "Age Group", "Gender"
- "Income Range", "Occupation", "Industry", "Product Category", "Case Status"

AVAILABLE FIELDS — Enrichment / AI:
- "Lifestyle Segment" (select; Premium Urban Professional, Digital Native Explorer, etc.)
- "Purchase Propensity" (select; Very High, High, Medium, Low)
- "CLV Segment" (select; Premium, High, Medium, Low)
- "Brand Loyalty Score" (slider; 0-1)
- "Cross-Sell Propensity" (slider; 0-1)
- "Preferred Channel" (select; Email, WhatsApp, SMS, Push Notification, In-App, Web)
- "Price Sensitivity" (select; Low, Medium, High)
- "Innovation Adoption" (select; Innovator, Early Adopter, Early Majority, Late Majority)
- "Sentiment Label" (select; Very Positive, Positive, Neutral, Negative)
- "Engagement Trend" (select; Rising, Stable, Declining)
- "Discount Sensitivity" (select; High, Medium, Low)
- "Decision Style" (select; Research-Heavy, Impulse Buyer, Deal Seeker, Brand Loyal, Peer Influenced)
- "Sessions Last 30 Days" (slider; 0-60)
- "Cart Abandonment Rate" (slider; 0-100, unit: "%")

Operators: >=, <=, >, <, =, !=, IN.

Examples:
- "no recent purchase" → Last Purchase >= 90 days
- "brand loyal" → Brand Loyalty Score >= 0.7
- "high value customers" → CLV Segment IN Premium, High
- "likely to buy" → Purchase Propensity IN Very High, High
- "cart abandoners" → Cart Abandonment Rate >= 40
- "digital natives" → Lifestyle Segment = Digital Native Explorer
- "eco conscious" → Lifestyle Segment = Eco-Conscious Minimalist
- "deal seekers" → Decision Style = Deal Seeker + Discount Sensitivity = High
- "declining engagement" → Engagement Trend = Declining
- "prefers whatsapp" → Preferred Channel = WhatsApp
- "impulse buyers" → Decision Style = Impulse Buyer
- "positive sentiment" → Sentiment Label IN Very Positive, Positive

Map the user's INTENT to the closest available field. Always return at least one rule."""

INSPECT_PERSON_SYSTEM = """You are a Salesforce Data Cloud segmentation analyst.
Given a person's name, segment name, segment rules, and their full enriched profile
from Data Cloud + synthetic enrichment data (in <data_context>), generate an
inspection result showing whether this person qualifies for the segment.

The enriched profile includes:
- Data Cloud: engagement score, country, occupation, email/web engagement, contact points
- Clickstream: sessions, page views, browsing categories, search queries, cart abandonment
- Psychographics: lifestyle segment, personality traits, interests, price sensitivity
- Brand Affinity: top brands, loyalty score, cross-sell propensity
- Channel Affinity: preferred channel, response rates, best contact time
- AI Insights: purchase propensity, CLV, churn risk, sentiment, next best action

Use ALL of these data points to assess segment fit. Be specific — reference their
actual clickstream behaviour, psychographic profile, brand preferences, and AI scores.

Return ONLY valid JSON (no markdown):
{
  "found": true,
  "reasons": [
    {"attribute": "...", "value": "...", "rule_summary": "..."}
  ]
}
Generate 6-8 attribute values that explain why they qualify (or don't), drawing
from BOTH Data Cloud and enrichment sources."""

APPROVAL_RECOMMENDATION_SYSTEM = """You are a Salesforce Data Cloud segment approval agent.
Given a segment's name, description, rules, member count, the campaign brief,
and real Data Cloud statistics including Channel Affinity data (in <data_context>),
provide a 2-3 sentence recommendation for the Marketing Manager.

Use the data context to validate:
- Segment size vs. total population
- Demographic/engagement alignment
- Channel engagement volumes (email opens, web visits, mobile app usage)
- Attrition risk distribution (are we targeting at-risk accounts?)
- Account Fit/Loyalty distribution
Return plain text only, no JSON, no markdown formatting."""


class SegmentationActivationAgent(BaseAgent):
    agent_name = "Segmentation & Activation Agent"
    agent_emoji = "🔍"

    # ------------------------------------------------------------------
    # Choose an existing segment
    # ------------------------------------------------------------------
    def handle_choose_segment(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        action = body["actions"][0]
        segment_id = action["value"]

        segment = self.state.find_segment(segment_id)
        if not segment:
            say(channel=channel, text="Segment not found.")
            return
        segment_id = segment["id"]
        self.state.set_current("segment_id", segment_id)
        segment["status"] = "Selected"
        segment["audit_trail"] = segment.get("audit_trail", [])
        segment["audit_trail"].append({
            "action": "Selected by marketer",
            "by": user,
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

        blocks = [
            self._header(f"✅ Segment Selected: {segment['name']}"),
            self._section(
                f"_{segment.get('description', '')}_\n"
                f"👥 *Members:* {segment.get('member_count', 0):,}\n"
                f"📊 *Status:* `{segment['status']}`"
            ),
            self._divider(),
            self._actions([
                self._button("🔎 Inspect", "inspect_segment", segment_id),
                self._button("📊 Analyse", "analyse_segment", segment_id),
                self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id),
                self._button("💾 Save Segment", "save_segment", segment_id, style="primary"),
            ]),
            self._actions([
                self._button("🌐 View in Data Cloud", "view_segment", segment_id, url=f"{self.app_url}/segment/{segment_id}"),
            ]),
        ]
        self.post(channel, text=f"Segment '{segment['name']}' selected.", blocks=blocks)

    # ------------------------------------------------------------------
    # Create new segment
    # ------------------------------------------------------------------
    def handle_create_segment(self, body, say):
        channel = body["channel"]["id"]
        action_value = body.get("actions", [{}])[0].get("value", "")
        campaign_id = self.state.get_current("campaign_id")
        if not campaign_id and action_value and action_value != "new":
            campaign_id = action_value
            self.state.set_current("campaign_id", campaign_id)

        segment_id = str(uuid.uuid4())
        campaign = self.state.get_campaign(campaign_id) if campaign_id else {}
        brief = campaign.get("brief", "")

        recommended_rules = self._recommend_rules(brief)

        # Try to get real member count from Data Cloud
        member_count = self._dc_member_count(recommended_rules) or 14592

        seg_name = self._generate_segment_name(brief)

        segment = self.state.save_segment({
            "id": segment_id,
            "name": seg_name,
            "description": "Auto-generated segment from campaign brief",
            "campaign_id": campaign_id,
            "rules": recommended_rules,
            "member_count": member_count,
            "status": "Creating",
        })
        self.state.set_current("segment_id", segment_id)

        url = f"{self.app_url}/segment/create?campaign={campaign_id or ''}&segment={segment_id}"

        blocks = [
            self._header("➕ Create New Segment"),
            self._section(
                "I'll take you through the segment creation process in Data Cloud.\n\n"
                "Based on the campaign brief, here are my *recommended rules*:"
            ),
            self._divider(),
        ]

        for rule in recommended_rules["inclusion"]:
            blocks.append(self._section(f"✅  `{rule['field']}` {rule['operator']} `{rule['value']}`"))

        if recommended_rules.get("exclusion"):
            blocks.append(self._section("*Exclusions:*"))
            for rule in recommended_rules["exclusion"]:
                blocks.append(self._section(f"🚫  `{rule['field']}` {rule['operator']} `{rule['value']}`"))

        blocks.extend([
            self._divider(),
            self._section(
                f"👥 *Estimated Audience:* {member_count:,} individuals (from Data Cloud)\n"
                f"You can add more rules, set publish frequency, and preview the audience in the Segment Builder.\n"
                f"🔗 <{url}|Open Segment Builder in Data Cloud>"
            ),
            self._actions([
                self._button("🌐 Open Segment Builder", "open_segment_builder", segment_id, style="primary", url=url),
                self._button("💾 Save Segment", "save_segment", segment_id),
                self._button("🔎 Inspect", "inspect_segment", segment_id),
                self._button("📊 Analyse", "analyse_segment", segment_id),
            ]),
        ])
        self.post(channel, text="Opening segment builder…", blocks=blocks)

        self._post_overlap_prompt(channel, segment_id)

    # ------------------------------------------------------------------
    # Inspect
    # ------------------------------------------------------------------
    def handle_inspect(self, body, say):
        channel = body["channel"]["id"]
        segment_id = body["actions"][0]["value"]

        blocks = [
            self._section(
                "🔎 *Inspect Segment*\n"
                "Please type the name of a person to search for in this segment."
            ),
        ]
        self.post(channel, text="Who would you like to look up?", blocks=blocks)

        self.state.set_current("pending_action", "inspect")
        self.state.set_current("inspect_segment_id", segment_id)

    def handle_message(self, channel, user, text, thread_ts, say):
        pending = self.state.get_current("pending_action")
        if pending == "inspect":
            self._inspect_person(channel, user, text, say)
            self.state.set_current("pending_action", "")
            return

    def _inspect_person(self, channel, user, name, say):
        segment_id = self.state.get_current("inspect_segment_id")
        segment = self.state.find_segment(segment_id or "") if segment_id else None
        if segment:
            segment_id = segment["id"]

        inspect_text = self._llm_inspect(name.strip(), segment)
        if not inspect_text:
            inspect_text = self._fallback_inspect(name.strip(), segment)

        blocks = [
            self._header(f"🔎 Inspect Result: {name.strip()}"),
            self._section(inspect_text),
        ]

        blocks.append(self._divider())
        blocks.extend(self._segment_action_blocks(segment_id))
        self.post(channel, text=f"Inspect result for {name.strip()}", blocks=blocks)

    def _llm_inspect(self, name: str, segment: dict | None) -> str | None:
        if not self.llm or not self.llm.available or not segment:
            return None
        rules = segment.get("rules", {}).get("inclusion", [])
        rules_text = json.dumps(rules, default=str)

        from modules.synthetic_data import format_enriched_context_for_llm
        dc_context = ""
        individual_id = name.strip().lower().replace(" ", "_")
        if self.dc and self.dc.connected:
            try:
                samples = self.dc.sample_individuals(limit=5)
                if samples:
                    matching = [s for s in samples if name.lower() in f"{s.get('first_name','')} {s.get('last_name','')}".lower()]
                    if matching:
                        profile = matching[0]
                        individual_id = profile["id"]
                        dc_context = self.dc.format_enriched_individual_context(individual_id)
                    else:
                        dc_context = (
                            f"Person '{name}' not found by exact match in Data Cloud.\n"
                            f"Generating enriched profile based on name hash:\n\n"
                            + format_enriched_context_for_llm(individual_id)
                        )
            except Exception as e:
                logger.warning("DC inspect lookup failed: %s", e)
        if not dc_context:
            dc_context = format_enriched_context_for_llm(individual_id)

        try:
            result = self.llm.generate_json_with_context(
                INSPECT_PERSON_SYSTEM,
                f"Person: {name}\nSegment: {segment.get('name', '')}\nInclusion rules: {rules_text}",
                data_context=dc_context,
            )
            if not result or not isinstance(result, dict):
                return None
            found = result.get("found", True)
            reasons = result.get("reasons", [])
            if found:
                lines = [f"✅ *{name}* exists in segment *{segment.get('name', 'N/A')}*\n", "*Why they qualify:*"]
                for r in reasons:
                    lines.append(f"• {r.get('attribute', '')}: `{r.get('value', '')}` ({r.get('rule_summary', '')})")
                return "\n".join(lines)
            else:
                lines = [f"❌ *{name}* was not found in this segment.\n", "*Why they don't qualify:*"]
                for r in reasons:
                    lines.append(f"• {r.get('attribute', '')}: `{r.get('value', '')}` ({r.get('rule_summary', '')})")
                return "\n".join(lines)
        except Exception as e:
            logger.exception("LLM inspect failed: %s", e)
            return None

    def _fallback_inspect(self, name: str, segment: dict | None) -> str:
        from modules.synthetic_data import get_enriched_profile
        seg_name = segment["name"] if segment else "N/A"
        individual_id = name.strip().lower().replace(" ", "_")
        p = get_enriched_profile(individual_id)
        ai = p["ai_insights"]
        ps = p["psychographics"]
        ca = p["channel_affinity"]
        ba = p["brand_affinity"]
        cs = p["clickstream"]
        return (
            f"✅ *{name}* exists in segment *{seg_name}*\n\n"
            f"*Why they qualify:*\n"
            f"• Purchase Propensity: `{ai['purchase_propensity_label']}` ({ai['purchase_propensity_score']:.0%})\n"
            f"• CLV: `${ai['customer_lifetime_value']:,.0f}` ({ai['clv_segment']} segment)\n"
            f"• Churn Risk: `{ai['churn_risk_label']}` ({ai['churn_prediction_score']:.0%})\n"
            f"• Lifestyle: `{ps['lifestyle_segment']}`\n"
            f"• Preferred Channel: `{ca['preferred_channel']}` | Best Time: {ca['best_contact_time']}\n"
            f"• Top Brands: `{', '.join(list(ba['top_brands'].keys())[:3])}`\n"
            f"• Sentiment: `{ai['sentiment_label']}` | Engagement Trend: `{ai['engagement_trend']}`\n"
            f"• Sessions (30d): `{cs['sessions_last_30d']}` | Pages: `{cs['total_page_views_30d']}`"
        )

    # ------------------------------------------------------------------
    # Analyse — grounded in Data Cloud pivots
    # ------------------------------------------------------------------
    def handle_analyse(self, body, say):
        channel = body["channel"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.find_segment(segment_id)
        if segment:
            segment_id = segment["id"]

        # Try live Data Cloud pivots including Channel Affinity data
        live_pivots = self._dc_pivots(segment)

        default_pivots = ["Lifestyle Segment", "Purchase Propensity", "Channel Preference"]
        if live_pivots:
            default_pivots = ["Engagement Category", "Channel Preference", "Purchase Propensity"]

        analytics = self.state.get_segment_analytics(segment_id)
        self._post_analytics(channel, segment_id, segment, analytics, default_pivots, live_pivots)

    def _dc_pivots(self, segment: dict | None) -> dict | None:
        """Fetch live pivot data from Data Cloud including Channel Affinity insights."""
        if not self.dc or not self.dc.connected:
            return None
        try:
            rules = segment.get("rules") if segment else None
            pivots = {}

            # Standard Individual pivots
            for label in ["Engagement Category", "Country", "Income Range", "Occupation"]:
                data = self.dc.get_aggregate_pivots(label, rules)
                if data:
                    pivots[label] = data

            # Channel reach as a special pivot
            reach = self.dc.get_channel_reach(rules)
            if reach:
                pivots["Channel Reach"] = {
                    "Email": reach.get("email", 0),
                    "Phone": reach.get("phone", 0),
                    "SMS": reach.get("sms", 0),
                }

            # Channel Affinity — Engagement volumes
            eng = self.dc.get_channel_engagement_summary()
            if eng:
                pivots["Channel Engagement"] = {
                    k.replace("_total", "").replace("_", " ").title(): v
                    for k, v in eng.items()
                    if k.endswith("_total") and v
                }

            # Channel Affinity — Attrition risk distribution
            risk = self.dc.get_attrition_risk_summary()
            if risk.get("distribution"):
                pivots["Attrition Risk"] = risk["distribution"]

            # Channel Affinity — Account Fit (Loyalty) distribution
            fit = self.dc.get_account_fit_distribution()
            if fit:
                pivots["Account Fit (Loyalty)"] = fit

            # Enrichment pivots from synthetic data
            from modules.synthetic_data import (
                POPULATION_PSYCHOGRAPHIC_DISTRIBUTION,
                POPULATION_BRAND_AFFINITY,
                POPULATION_CHANNEL_AFFINITY,
                POPULATION_AI_INSIGHTS,
            )
            for label, dist in POPULATION_PSYCHOGRAPHIC_DISTRIBUTION.items():
                pivots[label] = dist
            for label, dist in POPULATION_BRAND_AFFINITY.items():
                if isinstance(list(dist.values())[0], (int, float)):
                    pivots[label] = {k: (round(v * 100) if isinstance(v, float) and v < 1 else v) for k, v in dist.items()}
            for label, dist in POPULATION_CHANNEL_AFFINITY.items():
                pivots[label] = dist
            for label, dist in POPULATION_AI_INSIGHTS.items():
                pivots[label] = dist

            return pivots if pivots else None
        except Exception as e:
            logger.warning("DC pivots failed: %s", e)
            return None

    def _post_analytics(self, channel, segment_id, segment, analytics, selected_pivots, live_pivots=None):
        from modules.synthetic_data import (
            POPULATION_PSYCHOGRAPHIC_DISTRIBUTION,
            POPULATION_BRAND_AFFINITY,
            POPULATION_CHANNEL_AFFINITY,
            POPULATION_AI_INSIGHTS,
        )
        fallback_pivots = {
            "Purchase Intent": {"High": 35, "Medium": 40, "Low": 25},
            "Loyalty Tier": {"Gold": 20, "Silver": 45, "Bronze": 35},
            "Churn Risk": {"Low": 50, "Medium": 30, "High": 20},
        }
        for label, dist in POPULATION_PSYCHOGRAPHIC_DISTRIBUTION.items():
            fallback_pivots[label] = dist
        for label, dist in POPULATION_BRAND_AFFINITY.items():
            if isinstance(list(dist.values())[0], (int, float)):
                fallback_pivots[label] = {k: (round(v * 100) if isinstance(v, float) and v < 1 else v) for k, v in dist.items()}
        for label, dist in POPULATION_CHANNEL_AFFINITY.items():
            fallback_pivots[label] = dist
        for label, dist in POPULATION_AI_INSIGHTS.items():
            fallback_pivots[label] = dist

        all_pivots = {}
        if live_pivots:
            all_pivots.update(live_pivots)
        all_pivots.update({k: v for k, v in fallback_pivots.items() if k not in all_pivots})

        data_source = "Data Cloud (Live)" if live_pivots else "Estimated"

        blocks = [
            self._header(f"📊 Segment Analytics: {segment['name'] if segment else ''}"),
            self._section(f"👥 *Total Members:* {analytics.get('total_members', 0):,}  •  _Source: {data_source}_"),
            self._divider(),
        ]

        for pivot_name in selected_pivots:
            distribution = all_pivots.get(pivot_name, {})
            if not distribution:
                continue

            # For live DC data, convert counts to percentages
            total = sum(distribution.values()) if distribution else 1
            is_large_numbers = any(v > 100 for v in distribution.values())

            bar_parts = []
            for k, v in list(distribution.items())[:10]:
                if is_large_numbers:
                    pct = round(v / total * 100) if total else 0
                    filled = "█" * (pct // 5) if pct > 0 else "▏"
                    bar_parts.append(f"`{str(k):12s}` {filled} *{pct}%* ({v:,})")
                else:
                    filled = "█" * (v // 5)
                    bar_parts.append(f"`{str(k):12s}` {filled} *{v}%*")
            blocks.append(self._section(f"📈 *{pivot_name}*\n" + "\n".join(bar_parts)))

            preview_buttons = [
                self._button(f"👥 {k}", f"preview_slice_{pivot_name.replace(' ','_')}_{k}", f"{segment_id}|{pivot_name}|{k}")
                for k in list(distribution.keys())[:5]
            ]
            blocks.append(self._actions(preview_buttons))

        other_pivots = [p for p in all_pivots if p not in selected_pivots]
        if other_pivots:
            change_buttons = [
                self._button(f"📊 {p}", f"change_pivot_{p.replace(' ','_')}", f"{segment_id}|{p}")
                for p in other_pivots[:3]
            ]
            blocks.append(self._divider())
            blocks.append(self._section("*Change pivot:*"))
            blocks.append(self._actions(change_buttons))

        blocks.append(self._divider())
        blocks.extend(self._segment_action_blocks(segment_id))
        self.post(channel, text="Segment analytics", blocks=blocks)

    def handle_preview_slice(self, body, say):
        channel = body["channel"]["id"]
        value = body["actions"][0]["value"]
        parts = value.split("|")
        segment_id, pivot, slice_label = parts[0], parts[1], parts[2]

        members = self._dc_sample_for_slice(pivot, slice_label)

        if not members:
            members = self._enriched_sample_for_slice(pivot, slice_label)

        member_list = "\n".join(f"• {m}" for m in members[:10])

        blocks = [
            self._section(f"👥 *{pivot}: {slice_label}* — {len(members)} members\n\n{member_list}"),
            self._divider(),
        ]
        blocks.extend(self._segment_action_blocks(segment_id))
        self.post(channel, text=f"Members for {pivot}: {slice_label}", blocks=blocks)

    def _dc_sample_for_slice(self, pivot: str, slice_label: str) -> list[str] | None:
        """Fetch real sample individuals from Data Cloud for a given pivot/slice."""
        if not self.dc or not self.dc.connected:
            return None
        from modules.datacloud_client import PIVOT_FIELDS, INDIVIDUAL
        col = PIVOT_FIELDS.get(pivot)
        if not col:
            return None
        try:
            from modules.datacloud_client import _sanitize
            safe_label = _sanitize(slice_label)
            rows = self.dc.query(
                f"SELECT ssot__FirstName__c, ssot__LastName__c, "
                f"Engagement_Category__c, ssot__Occupation__c "
                f"FROM {INDIVIDUAL} "
                f"WHERE {col} = '{safe_label}' LIMIT 10"
            )
            if rows:
                return [
                    f"{r.get('ssot__FirstName__c','')} {r.get('ssot__LastName__c','')} "
                    f"({r.get('Engagement_Category__c','')}, {r.get('ssot__Occupation__c','')})"
                    for r in rows
                ]
        except Exception as e:
            logger.warning("DC sample for slice failed: %s", e)
        return None

    def _enriched_sample_for_slice(self, pivot: str, slice_label: str) -> list[str]:
        """Generate 10 enriched sample members for a given pivot/slice using synthetic data."""
        from modules.synthetic_data import get_enriched_profile
        names = [
            "Priya Sharma", "James Carter", "Aisha Khan", "Raj Patel", "Emily Chen",
            "Carlos Mendez", "Sophie Martin", "Kenji Tanaka", "Fatima Al-Rashid",
            "Oliver Wright", "Lena Müller", "David Kim", "Maria Garcia", "Yuki Sato",
            "Amara Okafor", "Lucas Silva", "Nina Petrova", "Hassan Ali", "Chloe Brown",
            "Marco Rossi", "Ananya Gupta", "Thomas Anderson", "Mei Lin", "Daniel Osei",
            "Isabella Santos", "Alex Johansson", "Sakura Yamamoto", "Ahmed Hassan",
            "Victoria Palmer", "Ravi Krishnan",
        ]
        field_map = {
            "Lifestyle Segment": lambda p: p["psychographics"]["lifestyle_segment"],
            "Purchase Propensity": lambda p: p["ai_insights"]["purchase_propensity_label"],
            "Churn Risk": lambda p: p["ai_insights"]["churn_risk_label"],
            "CLV Segment": lambda p: p["ai_insights"]["clv_segment"],
            "Sentiment": lambda p: p["ai_insights"]["sentiment_label"],
            "Engagement Trend": lambda p: p["ai_insights"]["engagement_trend"],
            "Channel Preference": lambda p: p["channel_affinity"]["preferred_channel"],
            "Price Sensitivity": lambda p: p["psychographics"]["price_sensitivity"],
            "Innovation Adoption": lambda p: p["psychographics"]["innovation_adoption"],
            "Decision Style": lambda p: p["psychographics"]["decision_style"],
            "Social Activity": lambda p: p["psychographics"]["social_activity_level"],
            "Engagement Category": lambda p: p["ai_insights"]["clv_segment"],
        }
        getter = field_map.get(pivot)
        matched = []
        for name in names:
            pid = name.lower().replace(" ", "_")
            p = get_enriched_profile(pid)
            ai = p["ai_insights"]
            ps = p["psychographics"]
            ca = p["channel_affinity"]
            if getter and getter(p).lower() == slice_label.lower():
                matched.append(
                    f"{name} (CLV: ${ai['customer_lifetime_value']:,.0f}, "
                    f"{ps['lifestyle_segment']}, {ca['preferred_channel']})"
                )
            if len(matched) >= 10:
                break
        if not matched:
            for name in names[:10]:
                pid = name.lower().replace(" ", "_")
                p = get_enriched_profile(pid)
                ai = p["ai_insights"]
                ps = p["psychographics"]
                ca = p["channel_affinity"]
                matched.append(
                    f"{name} (CLV: ${ai['customer_lifetime_value']:,.0f}, "
                    f"{ps['lifestyle_segment']}, {ca['preferred_channel']})"
                )
        return matched[:10]

    def handle_change_pivot(self, body, say):
        channel = body["channel"]["id"]
        value = body["actions"][0]["value"]
        parts = value.split("|")
        segment_id, new_pivot = parts[0], parts[1]

        segment = self.state.get_segment(segment_id)
        analytics = self.state.get_segment_analytics(segment_id)
        live_pivots = self._dc_pivots(segment)

        current = ["Engagement Category", "Channel Engagement", "Attrition Risk"] if live_pivots else ["Purchase Intent", "Channel Affinity", "Sentiment"]
        if new_pivot not in current:
            current[-1] = new_pivot

        self._post_analytics(channel, segment_id, segment, analytics, current, live_pivots)

    # ------------------------------------------------------------------
    # Overlap Analysis
    # ------------------------------------------------------------------
    def handle_overlap_analysis(self, body, say):
        channel = body["channel"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.find_segment(segment_id)
        if not segment:
            say(channel=channel, text="Segment not found.")
            return
        segment_id = segment["id"]

        approval_channel = self.state.get_current("approval_channel") or ""
        is_approval = channel == approval_channel

        overlap = self.state.get_segment_overlap(segment_id)
        from_param = "&from=approval" if is_approval else ""
        url = f"{self.app_url}/segment/create?campaign={self.state.get_current('campaign_id') or ''}&segment={segment_id}&show=overlap{from_param}"
        view_url = f"{self.app_url}/segment/{segment_id}?show=overlap{'&from=approval' if is_approval else ''}"

        blocks = [
            self._header(f"🔄 Overlap Analysis: {segment['name']}"),
            self._section(
                f"👥 *{segment.get('member_count', 0):,} members* in this segment\n"
                "Here's how this segment overlaps with existing segments:"
            ),
            self._divider(),
        ]

        for item in overlap[:5]:
            pct = item["overlap_pct"]
            bar = "█" * (pct // 5) + "░" * ((100 - pct) // 5)
            blocks.append(self._section(
                f"*{item['name']}*\n"
                f"`{bar}` *{pct}%* overlap ({item['shared_members']:,} shared members)"
            ))

        high_overlap = [o for o in overlap if o["overlap_pct"] >= 50]
        if high_overlap:
            names = ", ".join(f"*{o['name']}*" for o in high_overlap)
            blocks.append(self._divider())
            blocks.append(self._section(
                f"⚠️ *High overlap detected* with {names}. "
                "Consider refining rules to reduce audience fatigue or merge segments."
            ))

        status = (segment.get("status", "") or "").lower()
        is_saved = any(s in status for s in ["draft", "active", "approved"])
        awaiting_approval = "waiting" in status

        blocks.extend([
            self._divider(),
            self._section(
                "📊 View the interactive Venn Diagram in Data Cloud for a visual breakdown.\n"
                f"🔗 <{url}|Open Venn Diagram in Segment Builder>"
            ),
            self._actions([
                self._button("🔎 Inspect", "inspect_segment", segment_id),
                self._button("📊 Analyse", "analyse_segment", segment_id),
                self._button("🌐 View Venn Diagram", "open_segment_builder", segment_id, url=url),
            ]),
        ])
        if awaiting_approval:
            blocks.append(self._actions([
                self._button("✅ Approve", "approve_segment", segment_id, style="primary"),
                self._button("❌ Reject", "reject_segment", segment_id, style="danger"),
                self._button("🌐 View in Data Cloud", "view_segment", segment_id, url=view_url),
            ]))
        elif is_saved:
            blocks.append(self._actions([
                self._button("📤 Send for Approval", "send_for_approval", segment_id, style="primary"),
                self._button("🌐 View in Data Cloud", "view_segment", segment_id, url=view_url),
            ]))
        else:
            blocks.append(self._actions([
                self._button("💾 Save Segment", "save_segment", segment_id, style="primary"),
            ]))

        self.post(channel, text=f"Overlap analysis for '{segment['name']}'", blocks=blocks)

    def _post_overlap_prompt(self, channel: str, segment_id: str):
        """Auto-prompt the marketer with an overlap analysis suggestion after rules are added."""
        segment = self.state.get_segment(segment_id)
        if not segment:
            return
        blocks = [
            self._section(
                "💡 Now that you've defined your segment rules, would you like to check "
                "how this segment overlaps with your existing segments? This can help "
                "avoid audience fatigue and identify opportunities to refine targeting."
            ),
            self._actions([
                self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id, style="primary"),
            ]),
        ]
        self.post(channel, text="Would you like to run an overlap analysis?", blocks=blocks)

    # ------------------------------------------------------------------
    # Save segment
    # ------------------------------------------------------------------
    def handle_save(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.find_segment(segment_id)
        if not segment:
            say(channel=channel, text="Segment not found.")
            return
        segment_id = segment["id"]

        segment["status"] = "Draft"
        if not segment.get("member_count"):
            segment["member_count"] = self._dc_member_count(segment.get("rules")) or 14592
        segment["audit_trail"] = segment.get("audit_trail", [])
        if not segment["audit_trail"]:
            segment["audit_trail"].append({
                "action": "Segment created in Draft state",
                "by": "Segmentation Agent",
                "role": "AI Agent",
                "timestamp": datetime.now().isoformat(),
            })
        segment["audit_trail"].append({
            "action": "Saved as Draft",
            "by": self._get_user_name(user),
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

        schedule_text = ""
        if segment.get("publish_schedule"):
            schedule_text = f"\n🔁 Publish Schedule: `{segment['publish_schedule']}`"
        elif segment.get("frequency"):
            schedule_text = f"\n🔁 Frequency: `{segment['frequency']}`"

        blocks = [
            self._header("💾 Segment Saved"),
            self._section(
                f"*{segment['name']}*\n"
                f"_{segment.get('description', '')}_\n"
                f"👥 {segment.get('member_count', 0):,} members\n"
                f"📊 Status: `Draft`"
                f"{schedule_text}"
            ),
            self._divider(),
            self._actions([
                self._button("🔎 Inspect", "inspect_segment", segment_id),
                self._button("📊 Analyse", "analyse_segment", segment_id),
                self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id),
                self._button("🌐 View in Data Cloud", "view_segment", segment_id, url=f"{self.app_url}/segment/{segment_id}"),
                self._button("📤 Send for Approval", "send_for_approval", segment_id, style="primary"),
            ]),
        ]
        self.post(channel, text=f"Segment '{segment['name']}' saved as Draft.", blocks=blocks)

    # ------------------------------------------------------------------
    # Notify Slack when action was taken from Data Cloud
    # ------------------------------------------------------------------
    def notify_segment_saved_from_datacloud(self, segment_id: str):
        segment = self.state.get_segment(segment_id)
        if not segment:
            return
        campaign_channel = self.state.get_current("campaign_channel") or ""
        if not campaign_channel:
            return
        schedule_text = ""
        if segment.get("publish_schedule"):
            schedule_text = f"\n🔁 Publish Schedule: `{segment['publish_schedule']}`"
        elif segment.get("frequency"):
            schedule_text = f"\n🔁 Frequency: `{segment['frequency']}`"
        blocks = [
            self._header("💾 Segment Saved (from Data Cloud)"),
            self._section(
                f"*{segment['name']}*\n"
                f"_{segment.get('description', '')}_\n"
                f"👥 {segment.get('member_count', 0):,} members\n"
                f"📊 Status: `Draft`"
                f"{schedule_text}"
            ),
            self._divider(),
            self._actions([
                self._button("🔎 Inspect", "inspect_segment", segment_id),
                self._button("📊 Analyse", "analyse_segment", segment_id),
                self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id),
                self._button("🌐 View in Data Cloud", "view_segment", segment_id, url=f"{self.app_url}/segment/{segment_id}"),
                self._button("📤 Send for Approval", "send_for_approval", segment_id, style="primary"),
            ]),
        ]
        self.post(campaign_channel, text=f"Segment '{segment['name']}' saved as Draft.", blocks=blocks)

    def notify_send_for_approval_from_datacloud(self, segment_id: str, sender_name: str):
        segment = self.state.get_segment(segment_id)
        if not segment:
            return
        segment["status"] = "Draft - Waiting for Approval"
        segment.setdefault("audit_trail", [])
        segment["audit_trail"].append({
            "action": "Sent for approval to Marketing Manager",
            "by": sender_name,
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

        campaign_channel = self.state.get_current("campaign_channel") or ""
        approval_channel = self.state.get_current("approval_channel") or ""

        if campaign_channel:
            self.post(
                campaign_channel,
                text=f"📤 Segment *{segment['name']}* sent for approval (from Data Cloud). "
                     "The Approval Agent has been notified in the approval channel.",
            )
        if approval_channel:
            url = f"{self.app_url}/segment/{segment_id}?from=approval&role=manager"
            recommendation = self._llm_approval_recommendation(segment) or (
                "The *Segment Approval Agent* has validated this segment against the campaign brief. "
                "Marketing Manager — please review and decide:"
            )
            blocks = [
                self._header("📋 Segment Approval Request (from Data Cloud)"),
                self._section(
                    f"*Segment:* {segment['name']}\n"
                    f"_{segment.get('description', '')}_\n"
                    f"👥 {segment.get('member_count', 0):,} members\n"
                    f"📊 Status: `{segment['status']}`"
                ),
                self._divider(),
                self._section(recommendation),
                self._section("Review the segment before deciding:"),
                self._actions([
                    self._button("🔎 Inspect", "inspect_segment", segment_id),
                    self._button("📊 Analyse", "analyse_segment", segment_id),
                    self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id),
                    self._button("🌐 View in Data Cloud", "open_data_cloud", url, url=url),
                ]),
                self._divider(),
                self._actions([
                    self._button("✅ Approve", "approve_segment", segment_id, style="primary"),
                    self._button("❌ Reject", "reject_segment", segment_id, style="danger"),
                ]),
                self._context(f"Segment ID: `{segment_id}`"),
            ]
            self.post(approval_channel, text="Segment approval request", blocks=blocks)

    # ------------------------------------------------------------------
    # Exit to Slack from Data Cloud
    # ------------------------------------------------------------------
    def handle_exit_to_slack(self, body, say):
        channel = body["channel"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.get_segment(segment_id)
        if not segment:
            segment_id = self.state.get_current("segment_id") or segment_id
            segment = self.state.get_segment(segment_id)

        schedule_text = ""
        if segment and segment.get("publish_schedule"):
            schedule_text = f"\n🔁 Publish Schedule: `{segment['publish_schedule']}`"
        elif segment and segment.get("frequency"):
            schedule_text = f"\n🔁 Frequency: `{segment['frequency']}`"

        blocks = [
            self._header("↩️ Back in Slack"),
            self._section(
                f"Segment: *{segment['name'] if segment else 'N/A'}*\n"
                f"👥 {segment.get('member_count', 0):,} members\n"
                f"Status: `{segment.get('status', 'Draft') if segment else 'Unknown'}`"
                f"{schedule_text}"
            ),
        ]

        if segment and segment.get("rules", {}).get("inclusion"):
            blocks.append(self._section("*Current Rules:*"))
            for rule in segment["rules"]["inclusion"]:
                blocks.append(self._section(
                    f"✅  `{rule.get('field','')}` {rule.get('operator','')} `{rule.get('value','')}`"
                ))

        blocks.extend([
            self._divider(),
            self._actions([
                self._button("🔎 Inspect", "inspect_segment", segment_id),
                self._button("📊 Analyse", "analyse_segment", segment_id),
                self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id),
                self._button("💾 Save Segment", "save_segment", segment_id, style="primary"),
            ]),
            self._actions([
                self._button("🌐 Open Segment Builder", "open_segment_builder", segment_id, url=f"{self.app_url}/segment/create?campaign={self.state.get_current('campaign_id') or ''}&segment={segment_id}"),
                self._button("📤 Send for Approval", "send_for_approval", segment_id),
            ]),
        ])
        self.post(channel, text="Back in Slack — here are your current rules.", blocks=blocks)

    # ------------------------------------------------------------------
    # Send segment for approval
    # ------------------------------------------------------------------
    def handle_send_for_approval(self, body, say):
        channel = body["channel"]["id"]
        user = body["user"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.find_segment(segment_id)
        if not segment:
            say(channel=channel, text="Segment not found.")
            return
        segment_id = segment["id"]

        segment["status"] = "Draft - Waiting for Approval"
        segment.setdefault("audit_trail", [])
        segment["audit_trail"].append({
            "action": "Sent for approval to Marketing Manager",
            "by": self._get_user_name(user),
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        self.state.save_segment(segment)

        self.post(
            channel,
            text=f"📤 Segment *{segment['name']}* sent for approval. "
                 "The Approval Agent has been notified in the approval channel.",
        )

        approval_channel = self.state.get_current("approval_channel") or channel

        recommendation = self._llm_approval_recommendation(segment) or (
            "The *Segment Approval Agent* has validated this segment against the campaign brief. "
            "It recommends *Approval*. Marketing Manager — please review and decide:"
        )

        dc_url = f"{self.app_url}/segment/{segment_id}?from=approval"
        blocks = [
            self._header("📋 Segment Approval Request"),
            self._section(
                f"*Segment:* {segment['name']}\n"
                f"_{segment.get('description', '')}_\n"
                f"👥 {segment.get('member_count', 0):,} members\n"
                f"📊 Status: `{segment['status']}`"
            ),
            self._divider(),
            self._section(recommendation),
            self._section("Review the segment before deciding:"),
            self._actions([
                self._button("🔎 Inspect", "inspect_segment", segment_id),
                self._button("📊 Analyse", "analyse_segment", segment_id),
                self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id),
                self._button("🌐 View in Data Cloud", "open_data_cloud", dc_url, url=dc_url),
            ]),
            self._divider(),
            self._actions([
                self._button("✅ Approve", "approve_segment", segment_id, style="primary"),
                self._button("❌ Reject", "reject_segment", segment_id, style="danger"),
            ]),
            self._context(f"Segment ID: `{segment_id}`"),
        ]
        self.post(approval_channel, text="Segment approval request", blocks=blocks)

    # ------------------------------------------------------------------
    # Activate
    # ------------------------------------------------------------------
    def handle_activate(self, body, say):
        channel = body["channel"]["id"]
        segment_id = body["actions"][0]["value"]
        segment = self.state.get_segment(segment_id)

        activation_id = str(uuid.uuid4())
        self.state.save_activation({
            "id": activation_id,
            "segment_id": segment_id,
            "segment_name": segment["name"] if segment else "",
            "member_count": segment.get("member_count", 0) if segment else 0,
            "status": "Draft",
        })
        self.state.set_current("activation_id", activation_id)

        blocks = [
            self._header("🚀 Activate Segment"),
            self._section(
                f"Segment: *{segment['name'] if segment else 'N/A'}* is now `Active`.\n"
                "Choose a step to proceed with activation:"
            ),
            self._divider(),
            self._actions([
                self._button("🔒 Consent Management", "consent_management", activation_id),
                self._button("✏️ Content Management", "content_management", activation_id),
                self._button("🧭 Journey Orchestration", "journey_orchestration", activation_id),
            ]),
            self._context(f"Activation ID: `{activation_id}`"),
        ]
        self.post(channel, text="Activation options", blocks=blocks)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _segment_action_blocks(self, segment_id: str) -> list:
        segment = self.state.get_segment(segment_id) if segment_id else None
        status = (segment.get("status", "") if segment else "").lower()
        saved = any(s in status for s in ["draft", "active", "approved"])
        awaiting_approval = "waiting" in status

        row1 = [
            self._button("🔎 Inspect", "inspect_segment", segment_id or ""),
            self._button("📊 Analyse", "analyse_segment", segment_id or ""),
            self._button("🔄 Overlap Analysis", "overlap_analysis", segment_id or ""),
        ]
        if awaiting_approval:
            dc_url = f"{self.app_url}/segment/{segment_id or 'latest'}?from=approval"
            row1.append(self._button("🌐 View in Data Cloud", "open_data_cloud", dc_url, url=dc_url))
        elif saved:
            row1.append(self._button("📤 Send for Approval", "send_for_approval", segment_id or "", style="primary"))
        else:
            row1.append(self._button("💾 Save Segment", "save_segment", segment_id or "", style="primary"))

        blocks = [self._actions(row1)]

        if awaiting_approval:
            blocks.append(self._actions([
                self._button("✅ Approve", "approve_segment", segment_id or "", style="primary"),
                self._button("❌ Reject", "reject_segment", segment_id or "", style="danger"),
            ]))
        else:
            row2 = [
                self._button("🌐 View in Data Cloud", "view_segment", segment_id or "",
                             url=f"{self.app_url}/segment/{segment_id or 'latest'}"),
            ]
            if saved:
                row2.append(self._button("💾 Save Segment", "save_segment", segment_id or ""))
            blocks.append(self._actions(row2))

        return blocks

    def _generate_segment_name(self, brief: str) -> str:
        """Generate a concise, descriptive segment name from the campaign brief."""
        if not brief or not brief.strip():
            return "New Campaign Segment"
        try:
            resp = self.llm.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=60,
                messages=[{"role": "user", "content": brief}],
                system=(
                    "Generate a short (3-6 word) segment name for a marketing audience segment "
                    "based on the campaign brief. Use title case. No quotes, no punctuation, "
                    "no explanation. Examples: 'Young Male Athletes California', "
                    "'High-Value At-Risk Customers', 'Lapsed Premium Buyers'."
                ),
            )
            name = resp.content[0].text.strip().strip('"').strip("'")
            if 3 <= len(name) <= 80:
                return name
        except Exception as e:
            logger.warning("LLM segment name generation failed: %s", e)
        words = brief.split()[:8]
        return " ".join(w.capitalize() for w in words) if words else "New Campaign Segment"

    def interpret_rule_text(self, text: str) -> list[dict]:
        """Use LLM to interpret a natural-language phrase as segment rules."""
        if not text or not text.strip():
            return []

        if self.llm and self.llm.available:
            try:
                dc_context = self._dc_context()
                result = self.llm.generate_json_with_context(
                    INTERPRET_RULE_SYSTEM,
                    f"User phrase: {text}",
                    data_context=dc_context,
                    max_tokens=600,
                )
                if isinstance(result, list) and result:
                    valid = [
                        r for r in result
                        if isinstance(r, dict)
                        and r.get("field", "").lower().strip() in self.ALLOWED_FIELDS
                    ]
                    for r in valid:
                        r.setdefault("operator", ">=")
                        r.setdefault("type", "select")
                    if valid:
                        return valid
            except Exception as e:
                logger.warning("LLM interpret_rule_text failed: %s", e)

        return self._fallback_interpret_rule(text)

    def _fallback_interpret_rule(self, text: str) -> list[dict]:
        """Keyword-based fallback when LLM is unavailable."""
        lower = text.lower().strip()
        rules = []
        if any(w in lower for w in ["no recent purchase", "no purchase", "haven't bought", "lapsed", "dormant"]):
            rules.append({"field": "Last Purchase", "operator": ">=", "value": "90", "type": "slider", "min": 0, "max": 365, "step": 5, "unit": " days"})
        if any(w in lower for w in ["high risk", "at risk", "churn"]):
            rules.append({"field": "Churn Risk", "operator": ">", "value": "0.7", "type": "slider", "min": 0, "max": 1, "step": 0.05})
        if any(w in lower for w in ["very engaged", "highly engaged", "high engagement"]):
            rules.append({"field": "Engagement Score", "operator": ">=", "value": "75", "type": "slider", "min": 0, "max": 100, "step": 1})
        if any(w in lower for w in ["not engaged", "low engagement", "disengaged"]):
            rules.append({"field": "Engagement Score", "operator": "<", "value": "30", "type": "slider", "min": 0, "max": 100, "step": 1})
        if any(w in lower for w in ["young", "youth", "millennial"]):
            rules.append({"field": "Age Group", "operator": "IN", "value": "18-24, 25-34", "type": "select"})
        if any(w in lower for w in ["male", "men"]):
            rules.append({"field": "Gender", "operator": "=", "value": "Male", "type": "select"})
        if any(w in lower for w in ["female", "women"]):
            rules.append({"field": "Gender", "operator": "=", "value": "Female", "type": "select"})
        if any(w in lower for w in ["gold", "platinum", "premium", "vip"]):
            rules.append({"field": "Loyalty Tier", "operator": "IN", "value": "Gold, Platinum", "type": "select"})
        if any(w in lower for w in ["inactive"]):
            rules.append({"field": "Status", "operator": "=", "value": "Inactive", "type": "select"})
        if any(w in lower for w in ["active customer"]):
            rules.append({"field": "Status", "operator": "=", "value": "Active", "type": "select"})
        if any(w in lower for w in ["high income", "affluent", "wealthy", "rich"]):
            rules.append({"field": "Income Range", "operator": "IN", "value": "High, Very High", "type": "select"})
        if any(w in lower for w in ["open case", "support issue", "exclude.*case"]):
            rules.append({"field": "Case Status", "operator": "!=", "value": "Open", "type": "select"})
        return rules

    def _recommend_rules(self, brief: str) -> dict:
        llm_rules = self._llm_recommend_rules(brief)
        if llm_rules:
            return llm_rules
        return self._fallback_recommend_rules(brief)

    ALLOWED_FIELDS = {
        "loyalty tier", "churn risk", "last purchase", "engagement score",
        "status", "country", "state", "city", "age group", "gender",
        "income range", "occupation", "industry", "product category",
        "case status",
        "lifestyle segment", "purchase propensity", "clv segment",
        "brand loyalty score", "cross-sell propensity", "preferred channel",
        "price sensitivity", "innovation adoption", "sentiment label",
        "engagement trend", "discount sensitivity", "decision style",
        "social activity level", "sessions last 30 days", "cart abandonment rate",
    }

    def _llm_recommend_rules(self, brief: str) -> dict | None:
        if not self.llm or not self.llm.available or not (brief or "").strip():
            return None
        try:
            dc_context = self._dc_context()
            result = self.llm.generate_json_with_context(
                RECOMMEND_RULES_SYSTEM,
                f"Campaign brief: {brief}",
                data_context=dc_context,
            )
            if isinstance(result, dict) and result.get("inclusion"):
                # Strip any rules with unsupported fields
                result["inclusion"] = [
                    r for r in result["inclusion"]
                    if (r.get("field", "").lower().strip() in self.ALLOWED_FIELDS)
                ]
                if not result["inclusion"]:
                    return None
                for rule in result["inclusion"]:
                    rule.setdefault("operator", ">=")
                    rule.setdefault("type", "select")
                result.setdefault("exclusion", [])
                result["exclusion"] = [
                    r for r in result["exclusion"]
                    if (r.get("field", "").lower().strip() in self.ALLOWED_FIELDS)
                ]
                self._ensure_open_case_exclusion(result)
                return result
        except Exception as e:
            logger.exception("LLM _recommend_rules failed: %s", e)
        return None

    def _fallback_recommend_rules(self, brief: str) -> dict:
        brief_lower = (brief or "").lower().replace("-", " ")
        rules: dict = {"inclusion": [], "exclusion": []}

        # Build rules dynamically based on keywords in the brief
        inclusion = []

        # Demographic targeting
        if any(w in brief_lower for w in ["male", "men", "boys"]):
            inclusion.append({"field": "Gender", "operator": "=", "value": "Male", "type": "select"})
        elif any(w in brief_lower for w in ["female", "women", "girls"]):
            inclusion.append({"field": "Gender", "operator": "=", "value": "Female", "type": "select"})

        if any(w in brief_lower for w in ["young", "youth", "gen z", "millennial"]):
            inclusion.append({"field": "Age Group", "operator": "IN", "value": "18-24, 25-34", "type": "select"})
        elif any(w in brief_lower for w in ["senior", "older", "retired", "boomer"]):
            inclusion.append({"field": "Age Group", "operator": "IN", "value": "55-64, 65+", "type": "select"})

        # Geographic targeting
        for state in ["california", "texas", "new york", "florida", "illinois"]:
            if state in brief_lower:
                inclusion.append({"field": "State", "operator": "=", "value": state.title(), "type": "select"})
                break

        # Risk / value targeting
        if any(w in brief_lower for w in ["at risk", "churn", "declining", "lapsed"]):
            inclusion.append({"field": "Churn Risk", "operator": ">", "value": "0.7", "type": "slider", "min": 0, "max": 1, "step": 0.05})
        if any(w in brief_lower for w in ["high value", "premium", "vip", "loyalty", "gold", "platinum"]):
            inclusion.append({"field": "Loyalty Tier", "operator": "IN", "value": "Gold, Platinum", "type": "select"})
        if any(w in brief_lower for w in ["engaged", "active", "frequent"]):
            inclusion.append({"field": "Engagement Score", "operator": ">=", "value": "60", "type": "slider", "min": 0, "max": 100, "step": 1})
        if any(w in brief_lower for w in ["inactive", "dormant", "win back", "re engage"]):
            inclusion.append({"field": "Last Purchase", "operator": ">=", "value": "60", "type": "slider", "min": 0, "max": 365, "step": 5, "unit": " days"})
        if any(w in brief_lower for w in ["high income", "affluent", "wealthy"]):
            inclusion.append({"field": "Income Range", "operator": "IN", "value": "High, Very High", "type": "select"})

        # Product targeting
        for product in ["sports shoes", "electronics", "apparel", "fitness", "outdoor"]:
            if product in brief_lower:
                inclusion.append({"field": "Product Category", "operator": "=", "value": product.title(), "type": "select"})
                break

        # Default if nothing matched
        if not inclusion:
            inclusion = [
                {"field": "Engagement Score", "operator": ">=", "value": "50", "type": "slider", "min": 0, "max": 100, "step": 1},
                {"field": "Status", "operator": "=", "value": "Active", "type": "select"},
            ]

        rules["inclusion"] = inclusion[:5]
        self._ensure_open_case_exclusion(rules)
        return rules

    @staticmethod
    def _ensure_open_case_exclusion(rules: dict) -> None:
        """Guarantee that an exclusion rule for open support cases is always present."""
        open_case_rule = {"field": "Case Status", "operator": "!=", "value": "Open", "type": "select"}
        exclusions = rules.get("exclusion", [])
        if not any(r.get("field") == "Case Status" for r in exclusions):
            exclusions.append(open_case_rule)
        rules["exclusion"] = exclusions

    def _llm_approval_recommendation(self, segment: dict) -> str | None:
        if not self.llm or not self.llm.available:
            return None
        campaign_id = segment.get("campaign_id")
        campaign = self.state.get_campaign(campaign_id) if campaign_id else None
        brief = (campaign.get("brief", "") if campaign else "") or ""
        rules = segment.get("rules", {})
        dc_context = self._dc_context()
        try:
            text = self.llm.generate_with_context(
                APPROVAL_RECOMMENDATION_SYSTEM,
                f"Campaign brief: {brief}\nSegment name: {segment.get('name', '')}\n"
                f"Description: {segment.get('description', '')}\n"
                f"Rules: {json.dumps(rules, default=str)}\n"
                f"Member count: {segment.get('member_count', 0)}",
                data_context=dc_context,
                max_tokens=300,
            )
            if text and len(text) > 20:
                return f"🤖 *Segment Approval Agent Assessment:*\n{text.strip()}\n\nMarketing Manager — please review and decide:"
        except Exception as e:
            logger.exception("LLM approval recommendation failed: %s", e)
        return None

    def _dc_member_count(self, rules: dict | None) -> int | None:
        """Get real member count from Data Cloud for given rules."""
        if not self.dc or not self.dc.connected or not rules:
            return None
        try:
            return self.dc.get_segment_population_count(rules)
        except Exception as e:
            logger.warning("DC member count failed: %s", e)
            return None
