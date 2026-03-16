"""
Multi-Agent Marketing Automation — Slack + Data Cloud App
Orchestrates campaign lifecycle across Slack channels and a Data Cloud web UI.
"""

import os
import json
import logging
import re
from datetime import datetime, timedelta
from threading import Thread

from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from slack_bolt import App as SlackApp
from slack_bolt.adapter.flask import SlackRequestHandler
from slack_bolt.adapter.socket_mode import SocketModeHandler

from modules.salesforce_client import SalesforceClient
from modules.state_store import StateStore
from modules.llm_client import LLMClient
from modules.datacloud_client import DataCloudClient
from modules.logging_config import configure_logging, RequestLogger
from agents.marketing_strategy import MarketingStrategyAgent
from agents.segmentation_activation import SegmentationActivationAgent
from agents.approval import ApprovalAgent
from agents.content_approval import ContentApprovalAgent
from agents.orchestration_strategy import OrchestrationStrategyAgent
from a2a import a2a_bp, init_a2a

load_dotenv()

configure_logging()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
flask_app = Flask(__name__)
flask_app.secret_key = os.environ.get("SECRET_KEY", os.urandom(32).hex())
flask_app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)
CORS(flask_app)
RequestLogger(flask_app)


@flask_app.after_request
def allow_embed_in_salesforce(response):
    """Allow this app to be embedded in iframe on sftutor Lightning (for Data Cloud tab)."""
    path = request.path if request else ""
    ui_paths = ("/", "/campaign/", "/segment/", "/activation/", "/orchestration/")
    if any(path.startswith(p) for p in ui_paths) or path == "/":
        # Allow framing from sftutor Lightning and sandbox/scratch variants
        response.headers["Content-Security-Policy"] = (
            "frame-ancestors https://sftutor.lightning.force.com "
            "https://sftutor--*.lightning.force.com https://*.force.com;"
        )
    return response


# ---------------------------------------------------------------------------
# Slack Bolt app
# ---------------------------------------------------------------------------
slack_app = SlackApp(
    token=os.environ.get("SLACK_BOT_TOKEN"),
    signing_secret=os.environ.get("SLACK_SIGNING_SECRET"),
)
handler = SlackRequestHandler(slack_app)
socket_handler = None
if os.environ.get("SLACK_APP_TOKEN"):
    socket_handler = SocketModeHandler(slack_app, os.environ["SLACK_APP_TOKEN"])

# ---------------------------------------------------------------------------
# Shared services
# ---------------------------------------------------------------------------
sf_client = SalesforceClient()
state = StateStore()
llm = LLMClient()
dc_client = DataCloudClient(sf_client)

DATA_CLOUD_URL = os.environ.get("SF_INSTANCE_URL", "https://sftutor.lightning.force.com")
APP_URL = os.environ.get("APP_URL", "http://localhost:5001")
SLACK_URL = os.environ.get("SLACK_WORKSPACE_URL", "https://marketingmagicdev.slack.com")


@flask_app.context_processor
def inject_globals():
    return {
        "slack_url": SLACK_URL.rstrip("/") + "/archives",
        "campaign_channel": CAMPAIGN_CHANNEL,
        "approval_channel": APPROVAL_CHANNEL,
        "content_channel": CONTENT_CHANNEL,
    }

# Channel IDs for cross-channel routing
CAMPAIGN_CHANNEL = os.environ.get("CAMPAIGN_CHANNEL_ID", "")
APPROVAL_CHANNEL = os.environ.get("APPROVAL_CHANNEL_ID", "")
CONTENT_CHANNEL = os.environ.get("CONTENT_APPROVAL_CHANNEL_ID", "")

# Pre-set channel roles
if CAMPAIGN_CHANNEL:
    state.set_channel_role(CAMPAIGN_CHANNEL, "campaign")
    state.set_current("campaign_channel", CAMPAIGN_CHANNEL)
if APPROVAL_CHANNEL:
    state.set_channel_role(APPROVAL_CHANNEL, "approval")
    state.set_current("approval_channel", APPROVAL_CHANNEL)
if CONTENT_CHANNEL:
    state.set_channel_role(CONTENT_CHANNEL, "content_approval")
    state.set_current("content_approval_channel", CONTENT_CHANNEL)

# ---------------------------------------------------------------------------
# Agent instances
# ---------------------------------------------------------------------------
marketing_agent = MarketingStrategyAgent(slack_app.client, sf_client, state, DATA_CLOUD_URL, APP_URL, llm, dc_client)
seg_agent = SegmentationActivationAgent(slack_app.client, sf_client, state, DATA_CLOUD_URL, APP_URL, llm, dc_client)
approval_agent = ApprovalAgent(slack_app.client, sf_client, state, DATA_CLOUD_URL, APP_URL, llm, dc_client)
content_agent = ContentApprovalAgent(slack_app.client, sf_client, state, DATA_CLOUD_URL, APP_URL, llm, dc_client)
orch_agent = OrchestrationStrategyAgent(slack_app.client, sf_client, state, DATA_CLOUD_URL, APP_URL, llm, dc_client)

AGENTS = {
    "marketing_strategy": marketing_agent,
    "segmentation_activation": seg_agent,
    "approval": approval_agent,
    "content_approval": content_agent,
    "orchestration_strategy": orch_agent,
}

# A2A protocol endpoints
init_a2a(AGENTS, state, llm, dc_client)
flask_app.register_blueprint(a2a_bp)


# ---------------------------------------------------------------------------
# Helpers for enriched-profile pivot computation
# ---------------------------------------------------------------------------

def _build_enriched_profiles(names: list, get_enriched_profile) -> list[dict]:
    """Build flat enriched-profile dicts for all given names."""
    profiles = []
    for n in names:
        pid = n.lower().replace(" ", "_")
        p = get_enriched_profile(pid, name=n)
        profiles.append({
            "name": n,
            "gender": p["demographics"]["gender"],
            "ageGroup": p["demographics"]["age_group"],
            "lifestyle": p["psychographics"]["lifestyle_segment"],
            "lifestyleQuotient": p["psychographics"]["lifestyle_quotient"],
            "purchasePropensity": p["ai_insights"]["purchase_propensity_label"],
            "churnRisk": p["ai_insights"]["churn_risk_label"],
            "clv": round(p["ai_insights"]["customer_lifetime_value"]),
            "clvSegment": p["ai_insights"]["clv_segment"],
            "ltvScore": p["ai_insights"]["ltv_score"],
            "sentimentEmotion": p["ai_insights"]["sentiment_emotion"],
            "sentimentPolarity": p["ai_insights"]["sentiment_polarity"],
            "sentiment": p["ai_insights"]["sentiment_emotion"],
            "channel": p["channel_affinity"]["preferred_channel"],
            "priceSensitivity": p["psychographics"]["price_sensitivity"],
            "innovationAdoption": p["psychographics"]["innovation_adoption"],
            "decisionStyle": p["psychographics"]["decision_style"],
            "socialActivity": p["psychographics"]["social_activity_level"],
            "engagementTrend": p["ai_insights"]["engagement_trend"],
            "discountSensitivity": p["ai_insights"]["discount_sensitivity"],
            "urgencyLevel": p["psychographics"]["urgency_level"],
            "productComparisonStyle": p["psychographics"]["product_comparison_style"],
            "topBrands": ", ".join(list(p["brand_affinity"]["top_brands"].keys())[:3]),
            "topCategories": ", ".join(list(p["brand_affinity"]["top_product_categories"].keys())[:3]),
            "interests": ", ".join(p["psychographics"]["interests"][:3]),
            "hobbies": ", ".join(p["psychographics"]["hobbies"][:2]),
            "sessions30d": p["clickstream"]["sessions_last_30d"],
            "cartAbandonment": round(p["clickstream"]["cart_abandonment_rate_pct"]),
        })
    return profiles


_PIVOT_FIELD_MAP = {
    "Gender": "gender",
    "Age Group": "ageGroup",
    "Lifestyle Segment": "lifestyle",
    "Purchase Propensity": "purchasePropensity",
    "Churn Risk": "churnRisk",
    "CLV Segment": "clvSegment",
    "Sentiment Emotion": "sentimentEmotion",
    "Sentiment Polarity": "sentimentPolarity",
    "Engagement Trend": "engagementTrend",
    "Channel Preference": "channel",
    "Price Sensitivity": "priceSensitivity",
    "Innovation Adoption": "innovationAdoption",
    "Decision Style": "decisionStyle",
    "Social Activity": "socialActivity",
    "Urgency Level": "urgencyLevel",
    "Product Comparison Style": "productComparisonStyle",
}


def _compute_pivot_data(profiles: list[dict]) -> dict:
    """Compute pivot counts from actual enriched profile data."""
    result = {}
    for label, field in _PIVOT_FIELD_MAP.items():
        counts: dict[str, int] = {}
        for p in profiles:
            val = str(p.get(field) or "Unknown")
            counts[val] = counts.get(val, 0) + 1
        if counts:
            result[label] = counts
    return result


# ===================================================================
# SLACK EVENT HANDLERS
# ===================================================================

@slack_app.event("app_mention")
def handle_mention(event, say):
    """Route @mentions to the appropriate agent based on channel context."""
    channel = event.get("channel", "")
    user = event.get("user", "")
    text = event.get("text") or ""
    logger.info("Slack app_mention received channel=%s user=%s text=%s", channel, user, (text or "")[:120])
    try:
        thread_ts = event.get("ts")

        channel_role = state.get_channel_role(channel)
        if channel == CAMPAIGN_CHANNEL and not channel_role:
            channel_role = "campaign"
        pending = state.get_current("pending_action")

        if pending == "inspect":
            seg_agent.handle_message(channel, user, text, thread_ts, say)
        elif pending == "orchestration_prompt":
            orch_agent.handle_message(channel, user, text, thread_ts, say)
        elif channel_role == "campaign":
            marketing_agent.handle_message(channel, user, text, thread_ts, say)
        elif channel_role == "approval":
            approval_agent.handle_message(channel, user, text, thread_ts, say)
        elif channel_role == "content_approval":
            content_agent.handle_message(channel, user, text, thread_ts, say)
        else:
            marketing_agent.handle_message(channel, user, text, thread_ts, say)
    except Exception as e:
        logger.exception("app_mention handler error: %s", e)
        try:
            say(channel=event.get("channel"), text=f"Sorry, something went wrong. Please try again or check the app logs.")
        except Exception:
            pass


@slack_app.event("message")
def handle_message_event(event, say):
    """Handle all messages — DMs and channel messages with pending actions."""
    logger.info(
        "Slack message received channel=%s channel_type=%s subtype=%s bot_id=%s",
        event.get("channel"), event.get("channel_type"), event.get("subtype"), event.get("bot_id"),
    )
    if event.get("subtype"):
        return
    if event.get("bot_id"):
        return

    channel = event.get("channel", "")
    user = event.get("user", "")
    text = event.get("text") or ""
    ts = event.get("ts")
    pending = state.get_current("pending_action")
    logger.info("Message event: channel=%s pending=%s text=%s", channel, pending, (text or "")[:80])

    if pending == "orchestration_prompt":
        orch_agent.handle_message(channel, user, text, ts, say)
        return

    if pending == "inspect":
        seg_agent.handle_message(channel, user, text, ts, say)
        return

    # Auto-detect orchestration strategy in campaign channel
    text_lower = text.lower()
    if channel == CAMPAIGN_CHANNEL and any(kw in text_lower for kw in ["split", "dispatch", "activate group", "decision split", "whatsapp", "ttd", "journey"]):
        activation_id = state.get_current("activation_id")
        if activation_id:
            state.set_current("pending_action", "orchestration_prompt")
            orch_agent.handle_message(channel, user, text, ts, say)
            return

    # Campaign channel: treat campaign-brief-like messages even without @mention (fallback if app_mention not received).
    # Skip if message contains @mention — app_mention handler will have run; processing both causes duplicate reply.
    if "<@" in (text or ""):
        return
    is_campaign_channel = channel == CAMPAIGN_CHANNEL or state.get_channel_role(channel) == "campaign"
    if is_campaign_channel and any(kw in text_lower for kw in ["campaign", "win back", "re-engage", "segment", "build a segment", "run campaigns"]):
        try:
            marketing_agent.handle_message(channel, user, text, ts, say)
            return
        except Exception as e:
            logger.exception("message->marketing_agent: %s", e)

    if event.get("channel_type") == "im":
        marketing_agent.handle_message(channel, user, text, ts, say)


# ===================================================================
# SLACK ACTION HANDLERS  (button clicks from Block Kit)
# ===================================================================

@slack_app.action("open_data_cloud")
def open_data_cloud(ack, body, say):
    ack()
    # Buttons with url= open in browser directly; no need to post a link message.


@slack_app.action("open_segment_builder")
def open_segment_builder(ack, body, say):
    ack()
    # Buttons with url= open in browser directly; no need to post a link message.


@slack_app.action("submit_campaign_answers")
def submit_campaign_answers(ack, body, say):
    ack()
    marketing_agent.handle_campaign_answers(body, say)


@slack_app.view("campaign_details_modal")
def handle_campaign_modal(ack, body, say):
    ack()
    try:
        marketing_agent.handle_modal_submission(body, say)
    except Exception as e:
        logger.exception("Error in campaign modal submission: %s", e)


@slack_app.action("create_segment")
def create_segment(ack, body, say):
    ack()
    seg_agent.handle_create_segment(body, say)


@slack_app.action("choose_segment")
def choose_segment(ack, body, say):
    ack()
    seg_agent.handle_choose_segment(body, say)


@slack_app.action(re.compile(r"^choose_segment_\d+$"))
def choose_segment_n(ack, body, say):
    ack()
    seg_agent.handle_choose_segment(body, say)


@slack_app.action(re.compile(r"^preview_slice_"))
def preview_slice(ack, body, say):
    ack()
    seg_agent.handle_preview_slice(body, say)


@slack_app.action(re.compile(r"^change_pivot_"))
def change_pivot(ack, body, say):
    ack()
    seg_agent.handle_change_pivot(body, say)


@slack_app.action("inspect_segment")
def inspect_segment(ack, body, say):
    ack()
    seg_agent.handle_inspect(body, say)


@slack_app.action("analyse_segment")
def analyse_segment(ack, body, say):
    ack()
    seg_agent.handle_analyse(body, say)


@slack_app.action("save_segment")
def save_segment(ack, body, say):
    ack()
    seg_agent.handle_save(body, say)


@slack_app.action("exit_to_slack")
def exit_to_slack(ack, body, say):
    ack()
    seg_agent.handle_exit_to_slack(body, say)


@slack_app.action("overlap_analysis")
def overlap_analysis(ack, body, say):
    ack()
    seg_agent.handle_overlap_analysis(body, say)


@slack_app.action("view_segment")
def view_segment(ack, body, say):
    ack()
    # Buttons with url= open in browser directly; no need to post a link message.


@slack_app.action("send_for_approval")
def send_for_approval(ack, body, say):
    ack()
    seg_agent.handle_send_for_approval(body, say)


@slack_app.action("approve_segment")
def approve_segment_action(ack, body, say):
    ack()
    approval_agent.handle_approve(body, say)


@slack_app.action("reject_segment")
def reject_segment_action(ack, body, say):
    ack()
    approval_agent.handle_reject(body, say)


@slack_app.action("activate_segment")
def activate_segment(ack, body, say):
    ack()
    seg_agent.handle_activate(body, say)


@slack_app.action("consent_management")
def consent_management(ack, body, say):
    ack()
    content_agent.handle_consent(body, say)


@slack_app.action("content_management")
def content_management(ack, body, say):
    ack()
    content_agent.handle_content_management(body, say)


@slack_app.action("submit_content_approval")
def submit_content_approval(ack, body, say):
    ack()
    content_agent.handle_submit_for_approval(body, say)


@slack_app.action("approve_content")
def approve_content_action(ack, body, say):
    ack()
    content_agent.handle_approve(body, say)


@slack_app.action("reject_content")
def reject_content_action(ack, body, say):
    ack()
    content_agent.handle_reject(body, say)


@slack_app.action("view_activation")
def view_activation(ack, body, say):
    ack()
    # Buttons with url= open in browser directly; no need to post a link message.


@slack_app.action("journey_orchestration")
def journey_orchestration(ack, body, say):
    ack()
    orch_agent.handle_start(body, say)


@slack_app.action("approve_orchestration")
def approve_orchestration(ack, body, say):
    ack()
    orch_agent.handle_approve(body, say)


@slack_app.action("reject_orchestration")
def reject_orchestration(ack, body, say):
    ack()
    channel = body["channel"]["id"]
    activation_id = body["actions"][0]["value"]
    orch = state.get_orchestration(activation_id)
    if orch:
        orch["status"] = "Rejected"
        state.save_orchestration(orch)
    activation = state.get_activation(activation_id)
    if activation:
        activation["status"] = "Orchestration Rejected"
        state.save_activation(activation)
    user = body["user"]["id"]
    try:
        user_name = slack_app.client.users_info(user=user).get("user", {}).get("real_name", user)
    except Exception:
        user_name = user
    say(text=f"❌ Orchestration flow rejected by {user_name}. Please revise the journey strategy.")


# ===================================================================
# FLASK ROUTES — Slack events endpoint
# ===================================================================

@flask_app.route("/slack/events", methods=["POST"])
def slack_events():
    return handler.handle(request)


@flask_app.route("/slack/interactions", methods=["POST"])
def slack_interactions():
    return handler.handle(request)


@flask_app.route("/health")
def health():
    """Diagnostic: confirms app is up and Slack/Socket Mode config."""
    return jsonify({
        "ok": True,
        "socket_mode": socket_handler is not None,
        "campaign_channel_id_set": bool(CAMPAIGN_CHANNEL),
        "slack_checklist": [
            "Socket Mode ON (api.slack.com → your app → Settings → Socket Mode)",
            "Bot events: app_mention, message.channels, message.im",
            "Bot added to #campaign-room (channel → Integrations → Add apps)",
            "SLACK_APP_TOKEN set (xapp-... with connections:write)",
            "When you post in #campaign-room, check this app's terminal for 'Slack app_mention received' or 'Slack message received'",
        ],
    })


@flask_app.route("/debug/dc-values")
def debug_dc_values():
    """Temporary diagnostic: show actual DC field values."""
    if not dc_client or not dc_client.connected:
        return jsonify({"error": "DC not connected"})
    stats = dc_client.get_population_stats()
    cats = dc_client.query("SELECT DISTINCT Engagement_Category__c AS val FROM ssot__Individual__dlm WHERE Engagement_Category__c IS NOT NULL LIMIT 20")
    scores = dc_client.query("SELECT MIN(Engagement_Score__c) AS mn, MAX(Engagement_Score__c) AS mx, AVG(Engagement_Score__c) AS avg FROM ssot__Individual__dlm")
    countries = dc_client.query("SELECT DISTINCT ssot__ResidenceCountryName__c AS val FROM ssot__Individual__dlm WHERE ssot__ResidenceCountryName__c IS NOT NULL LIMIT 20")
    genders = dc_client.query("SELECT DISTINCT ssot__GenderName__c AS val FROM ssot__Individual__dlm WHERE ssot__GenderName__c IS NOT NULL LIMIT 10")
    incomes = dc_client.query("SELECT DISTINCT ssot__YearlyIncomeRangeId__c AS val FROM ssot__Individual__dlm WHERE ssot__YearlyIncomeRangeId__c IS NOT NULL LIMIT 20")
    return jsonify({
        "population_stats": stats,
        "engagement_categories": [r["val"] for r in cats],
        "engagement_score_range": scores[0] if scores else None,
        "countries": [r["val"] for r in countries],
        "genders": [r["val"] for r in genders],
        "income_ranges": [r["val"] for r in incomes],
    })


# ===================================================================
# FLASK ROUTES — Data Cloud Web UI
# ===================================================================

@flask_app.route("/")
def index():
    return render_template("shared/dashboard.html", data_cloud_url=DATA_CLOUD_URL)


@flask_app.route("/prd")
def prd_view():
    return render_template("shared/prd.html", data_cloud_url=DATA_CLOUD_URL)


@flask_app.route("/campaign/create")
def campaign_create():
    campaign_id = request.args.get("id", "")
    campaign = state.get_campaign(campaign_id) if campaign_id else {}
    return render_template("campaign/create.html", campaign=campaign, data_cloud_url=DATA_CLOUD_URL)


@flask_app.route("/segment/<segment_id>")
def segment_view(segment_id):
    segment = state.find_segment(segment_id)
    # Ensure "Segment created in Draft state" by "Segmentation Agent" appears in audit trail for display
    if segment and segment.get("audit_trail"):
        has_draft_created = any(
            (e.get("action") == "Segment created in Draft state" and e.get("by") == "Segmentation Agent")
            for e in segment["audit_trail"]
        )
        if not has_draft_created:
            segment = dict(segment)
            segment["audit_trail"] = [
                {"action": "Segment created in Draft state", "by": "Segmentation Agent", "role": "AI Agent", "timestamp": segment["audit_trail"][0].get("timestamp") if segment["audit_trail"] else datetime.now().isoformat()},
                *segment["audit_trail"],
            ]
    from_ctx = request.args.get("from", "")
    return_channel = CAMPAIGN_CHANNEL
    if from_ctx == "approval":
        return_channel = APPROVAL_CHANNEL
    elif from_ctx == "content":
        return_channel = CONTENT_CHANNEL
    from modules.synthetic_data import get_enriched_profile as _get_ep, SEGMENT_MEMBER_NAMES, evaluate_profiles_against_rules
    import logging as _log
    _log.getLogger("app").info("segment_view: evaluated_members=%s member_count=%s",
                               bool(segment.get("evaluated_members")) if segment else None,
                               segment.get("member_count") if segment else None)
    if segment and not segment.get("evaluated_members") and not segment.get("member_count"):
        segment["evaluated_members"] = evaluate_profiles_against_rules(segment.get("rules", {}))
        segment["member_count"] = len(segment["evaluated_members"])
        state.save_segment(segment)
    eval_names = (segment or {}).get("evaluated_members", list(SEGMENT_MEMBER_NAMES))
    _eprofiles = _build_enriched_profiles(eval_names, _get_ep)
    _pdata = _compute_pivot_data(_eprofiles)
    return render_template(
        "segment/view.html",
        segment=segment,
        data_cloud_url=DATA_CLOUD_URL,
        app_url=APP_URL,
        return_channel=return_channel,
        from_ctx=from_ctx,
        pivot_data=_pdata,
        enriched_profiles=_eprofiles,
    )


@flask_app.route("/segment/create")
def segment_create():
    campaign_id = request.args.get("campaign", "")
    segment_id = request.args.get("segment", "")
    campaign = (state.get_campaign(campaign_id) if campaign_id else None)
    segment = state.get_segment(segment_id) if segment_id else None
    if not segment and segment_id == "latest":
        current_id = state.get_current("segment_id")
        segment = state.get_segment(current_id) if current_id else None
    if not segment and state.list_segments():
        segment = state.list_segments()[-1]
    if not campaign and segment and segment.get("campaign_id"):
        campaign = state.get_campaign(segment["campaign_id"])
    campaign = campaign or {}
    from_ctx = request.args.get("from", "")
    return_channel = CAMPAIGN_CHANNEL
    if from_ctx == "approval":
        return_channel = APPROVAL_CHANNEL
    elif from_ctx == "content":
        return_channel = CONTENT_CHANNEL
    from modules.synthetic_data import (
        get_enriched_profile, evaluate_profiles_against_rules,
        SEGMENT_MEMBER_NAMES,
    )

    if segment and not segment.get("evaluated_members"):
        segment["evaluated_members"] = evaluate_profiles_against_rules(segment.get("rules", {}))
        segment["member_count"] = len(segment["evaluated_members"])
        state.save_segment(segment)

    eval_names = (segment or {}).get("evaluated_members", list(SEGMENT_MEMBER_NAMES))
    enriched_profiles = _build_enriched_profiles(eval_names, get_enriched_profile)
    pivot_data = _compute_pivot_data(enriched_profiles)

    return render_template(
        "segment/create.html",
        campaign=campaign,
        segment=segment,
        data_cloud_url=DATA_CLOUD_URL,
        app_url=APP_URL,
        from_ctx=from_ctx,
        return_channel=return_channel,
        pivot_data=pivot_data,
        enriched_profiles=enriched_profiles,
        total_profiles=len(SEGMENT_MEMBER_NAMES),
    )


@flask_app.route("/activation/<activation_id>")
def activation_view(activation_id):
    activation = state.get_activation(activation_id)
    if not activation and activation_id == "latest":
        current_id = state.get_current("activation_id")
        activation = state.get_activation(current_id) if current_id else None
    if not activation:
        all_acts = state._activations
        activation = list(all_acts.values())[-1] if all_acts else {}
    segment = state.get_segment(activation.get("segment_id", "")) if activation else {}
    from_ctx = request.args.get("from", "")
    role = request.args.get("role", "")
    return_channel = CAMPAIGN_CHANNEL
    if from_ctx == "approval":
        return_channel = APPROVAL_CHANNEL
    elif from_ctx == "content":
        return_channel = CONTENT_CHANNEL
    return render_template(
        "activation/view.html",
        activation=activation,
        segment=segment,
        data_cloud_url=DATA_CLOUD_URL,
        app_url=APP_URL,
        return_channel=return_channel,
        role=role,
    )


@flask_app.route("/activation/consent/<activation_id>")
def activation_consent(activation_id):
    activation = state.get_activation(activation_id)
    from_ctx = request.args.get("from", "")
    role = request.args.get("role", "")
    return_channel = CAMPAIGN_CHANNEL
    if from_ctx == "content":
        return_channel = CONTENT_CHANNEL
    consent = (activation or {}).get("consent") or {}
    return render_template("activation/consent.html", activation=activation, consent=consent, app_url=APP_URL, return_channel=return_channel, role=role)


@flask_app.route("/activation/content/<activation_id>")
def activation_content(activation_id):
    activation = state.get_activation(activation_id)
    segment = state.get_segment(activation.get("segment_id", "")) if activation else {}
    from_ctx = request.args.get("from", "")
    role = request.args.get("role", "")
    return_channel = CONTENT_CHANNEL if from_ctx == "content" else CAMPAIGN_CHANNEL
    # Pass stored enrichment fields so Content Specialist sees manually added insights
    content_data = (activation or {}).get("content") or {}
    enrichment_fields = content_data.get("fields") or content_data.get("enrichment_fields")
    if not enrichment_fields:
        enrichment_fields = ["Name", "Loyalty Tier", "CLV", "Preferred Channel", "Lifestyle Segment", "Sentiment", "Purchase Intent"]
    from modules.synthetic_data import build_enriched_member_list, SEGMENT_MEMBER_NAMES
    # Prefer contacts already resolved by A2A (may be real DC individuals)
    a2a_contacts = content_data.get("contacts") or []
    evaluated = (segment or {}).get("evaluated_members", [])
    contact_names = a2a_contacts[:20] or evaluated[:20] or list(SEGMENT_MEMBER_NAMES)[:20]
    sample_contacts = build_enriched_member_list(count=len(contact_names), names=contact_names)
    return render_template(
        "activation/content.html",
        activation=activation,
        segment=segment,
        data_cloud_url=DATA_CLOUD_URL,
        app_url=APP_URL,
        return_channel=return_channel,
        role=role,
        enrichment_fields=enrichment_fields,
        sample_contacts=sample_contacts,
    )


@flask_app.route("/orchestration/<activation_id>")
def orchestration_view(activation_id):
    activation = state.get_activation(activation_id)
    flow = state.get_orchestration(activation_id)
    if not flow:
        all_orch = state._orchestrations
        if all_orch:
            flow = list(all_orch.values())[-1]
    if not activation:
        current_id = state.get_current("activation_id")
        activation = state.get_activation(current_id) if current_id else None
    segment_members = 0
    if activation and activation.get("segment_id"):
        seg = state.find_segment(activation["segment_id"])
        segment_members = seg.get("member_count", 0) if seg else 0
    if not segment_members:
        seg_id = state.get_current("segment_id")
        seg = state.find_segment(seg_id or "") if seg_id else None
        segment_members = seg.get("member_count", 0) if seg else 0
    return_channel = CAMPAIGN_CHANNEL
    return render_template(
        "orchestration/view.html",
        activation=activation,
        flow=flow,
        data_cloud_url=DATA_CLOUD_URL,
        app_url=APP_URL,
        segment_members=segment_members,
        return_channel=return_channel,
    )


# ===================================================================
# API ROUTES — called by the web UI
# ===================================================================

@flask_app.route("/api/campaign", methods=["POST"])
def api_create_campaign():
    data = request.json
    campaign = state.save_campaign(data)
    return jsonify(campaign)


@flask_app.route("/api/segment", methods=["POST"])
def api_create_segment():
    data = request.json
    segment = state.save_segment(data)
    if segment and segment.get("id"):
        try:
            seg_agent.notify_segment_saved_from_datacloud(segment["id"])
        except Exception as e:
            logger.exception("Slack notify after segment save: %s", e)
    out = dict(segment or {})
    out["slack_redirect_url"] = _slack_redirect_url(CAMPAIGN_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/segment/<segment_id>/rules", methods=["POST"])
def api_save_rules(segment_id):
    """Save rules from Data Cloud UI so Slack can read them back."""
    data = request.json
    segment = state.get_segment(segment_id)
    if not segment:
        current_id = state.get_current("segment_id")
        segment = state.get_segment(current_id) if current_id else None
    if not segment:
        segments = state.list_segments()
        segment = segments[-1] if segments else None
    if segment:
        segment["rules"] = data.get("rules", segment.get("rules", {}))
        state.save_segment(segment)
    return jsonify(segment or {})


@flask_app.route("/api/segment/<segment_id>/evaluate_members", methods=["POST"])
def api_evaluate_segment_members(segment_id):
    """Deterministically evaluate all 1000 profiles against segment rules.
    Returns names + lightweight enriched profiles for charting."""
    from modules.synthetic_data import SEGMENT_MEMBER_NAMES, evaluate_profiles_against_rules, get_enriched_profile

    segment = state.find_segment(segment_id)
    if not segment:
        current_id = state.get_current("segment_id")
        segment = state.get_segment(current_id) if current_id else None
    if not segment:
        segments = state.list_segments()
        segment = segments[-1] if segments else None

    rules = (segment or {}).get("rules", {})
    valid_names = evaluate_profiles_against_rules(rules)

    if segment:
        segment["evaluated_members"] = valid_names
        segment["member_count"] = len(valid_names)
        state.save_segment(segment)

    profiles = _build_enriched_profiles(valid_names, get_enriched_profile)
    return jsonify({"members": valid_names, "profiles": profiles})


@flask_app.route("/api/segment/inspect", methods=["POST"])
def api_segment_inspect():
    """Inspect: look up if the person is in the LLM-evaluated segment member list."""
    data = request.json or {}
    name = data.get("name", "").strip()
    segment_id = data.get("segment_id", "latest")
    if not name:
        return jsonify({"error": "No name provided"}), 400

    segment = state.find_segment(segment_id)
    if not segment:
        current_id = state.get_current("segment_id")
        segment = state.get_segment(current_id) if current_id else None
    if not segment:
        segments = state.list_segments()
        segment = segments[-1] if segments else None

    from modules.synthetic_data import get_enriched_profile
    individual_id = name.lower().replace(" ", "_")
    p = get_enriched_profile(individual_id, name=name)
    dm = p["demographics"]
    ai = p["ai_insights"]
    ps = p["psychographics"]
    ca = p["channel_affinity"]
    ba = p["brand_affinity"]
    cs = p["clickstream"]

    profile_data = {
        "name": name,
        "gender": dm["gender"],
        "age_group": dm["age_group"],
        "lifestyle": ps["lifestyle_segment"],
        "lifestyle_quotient": ps["lifestyle_quotient"],
        "clv": round(ai["customer_lifetime_value"]),
        "clv_segment": ai["clv_segment"],
        "ltv_score": ai["ltv_score"],
        "sentiment_emotion": ai["sentiment_emotion"],
        "sentiment_polarity": ai["sentiment_polarity"],
        "purchase_propensity": ai["purchase_propensity_label"],
        "churn_risk": ai["churn_risk_label"],
        "preferred_channel": ca["preferred_channel"],
        "top_brands": ", ".join(list(ba["top_brands"].keys())[:3]),
        "top_categories": ", ".join(list(ba["top_product_categories"].keys())[:3]),
        "interests": ", ".join(ps["interests"][:3]),
        "hobbies": ", ".join(ps["hobbies"][:2]),
        "engagement_trend": ai["engagement_trend"],
        "urgency_level": ps["urgency_level"],
        "product_comparison_style": ps["product_comparison_style"],
        "price_sensitivity": ps["price_sensitivity"],
    }

    evaluated = (segment or {}).get("evaluated_members", [])
    found = any(n.lower() == name.lower() for n in evaluated)

    reasons = [
        {"attribute": "Gender", "value": dm["gender"]},
        {"attribute": "Age Group", "value": dm["age_group"]},
        {"attribute": "Lifestyle Segment", "value": f"{ps['lifestyle_segment']} (quotient: {ps['lifestyle_quotient']}/100)"},
        {"attribute": "CLV", "value": f"${ai['customer_lifetime_value']:,.0f} ({ai['clv_segment']})  |  LTV Score: {ai['ltv_score']}/100"},
        {"attribute": "Purchase Propensity", "value": f"{ai['purchase_propensity_label']} ({ai['purchase_propensity_score']:.0%})"},
        {"attribute": "Churn Risk", "value": f"{ai['churn_risk_label']} ({ai['churn_prediction_score']:.0%})"},
        {"attribute": "Sentiment", "value": f"{ai['sentiment_emotion']} ({ai['sentiment_polarity']})"},
        {"attribute": "Preferred Channel", "value": ca["preferred_channel"]},
        {"attribute": "Top Brands", "value": ", ".join(list(ba["top_brands"].keys())[:3])},
        {"attribute": "Top Categories", "value": ", ".join(list(ba["top_product_categories"].keys())[:3])},
        {"attribute": "Hobbies", "value": ", ".join(ps["hobbies"][:3])},
        {"attribute": "Urgency", "value": ps["urgency_level"]},
        {"attribute": "Price Sensitivity", "value": ps["price_sensitivity"]},
        {"attribute": "Engagement Trend", "value": ai["engagement_trend"]},
    ]

    return jsonify({"found": found, "reasons": reasons, "profile": profile_data})


def _evaluate_rule(field: str, operator: str, rule_value: str, profile: dict, enrichment: dict) -> bool:
    """Evaluate a single segment rule against an enriched profile. Returns True if the profile matches."""
    numeric_fields = {
        "churn risk": enrichment["ai_insights"]["churn_prediction_score"],
        "brand loyalty score": enrichment["brand_affinity"]["brand_loyalty_score"],
        "cross-sell propensity": enrichment["brand_affinity"]["cross_sell_propensity"],
        "engagement score": enrichment["ai_insights"]["purchase_propensity_score"],
        "sessions last 30 days": enrichment["clickstream"]["sessions_last_30d"],
        "cart abandonment rate": enrichment["clickstream"]["cart_abandonment_rate_pct"],
        "last purchase": enrichment["clickstream"].get("last_visit_days_ago", 30),
    }
    categorical_fields = {
        "loyalty tier": profile.get("clv_segment", ""),
        "clv segment": profile.get("clv_segment", ""),
        "lifestyle segment": profile.get("lifestyle", ""),
        "purchase propensity": profile.get("purchase_propensity", ""),
        "preferred channel": profile.get("preferred_channel", ""),
        "price sensitivity": profile.get("price_sensitivity", ""),
        "innovation adoption": profile.get("innovation_adoption", ""),
        "sentiment label": profile.get("sentiment", ""),
        "engagement trend": profile.get("engagement_trend", ""),
        "discount sensitivity": profile.get("discount_sensitivity", ""),
        "decision style": profile.get("decision_style", ""),
        "status": "Active",
        "country": profile.get("country", "N/A"),
        "gender": profile.get("gender", "N/A"),
        "age group": profile.get("age_group", "N/A"),
        "income range": profile.get("price_sensitivity", ""),
        "occupation": profile.get("occupation", "N/A"),
        "product category": ", ".join(profile.get("top_categories", [])),
        "case status": "Closed",
    }
    if field in numeric_fields:
        try:
            pv = float(numeric_fields[field])
            rv = float(rule_value)
            if operator in (">=",): return pv >= rv
            if operator in (">",): return pv > rv
            if operator in ("<=",): return pv <= rv
            if operator in ("<",): return pv < rv
            if operator in ("=", "=="): return abs(pv - rv) < 0.01
            if operator in ("!=",): return abs(pv - rv) >= 0.01
        except (ValueError, TypeError):
            pass
        return True
    if field in categorical_fields:
        pv = categorical_fields[field].lower().strip()
        if not pv or pv in ("n/a", "unknown", ""):
            return True
        if operator in ("IN",):
            allowed = [v.strip().lower() for v in str(rule_value).split(",")]
            return any(a in pv or pv in a for a in allowed if a)
        if operator in ("=", "=="):
            return rule_value.lower().strip() in pv or pv in rule_value.lower().strip()
        if operator in ("!=",):
            return rule_value.lower().strip() not in pv
    return True


def _inspect_field_value(field: str, profile: dict, enrichment: dict) -> str:
    """Map a segment rule field to the enriched profile value."""
    mapping = {
        "lifestyle segment": profile.get("lifestyle", "N/A"),
        "purchase propensity": f"{profile['purchase_propensity']} ({profile['purchase_propensity_score']:.0%})",
        "clv segment": f"${profile['clv']:,} ({profile['clv_segment']})",
        "brand loyalty score": str(profile.get("brand_loyalty", "N/A")),
        "cross-sell propensity": str(profile.get("cross_sell", "N/A")),
        "preferred channel": profile.get("preferred_channel", "N/A"),
        "price sensitivity": profile.get("price_sensitivity", "N/A"),
        "innovation adoption": profile.get("innovation_adoption", "N/A"),
        "sentiment label": profile.get("sentiment", "N/A"),
        "engagement trend": profile.get("engagement_trend", "N/A"),
        "discount sensitivity": profile.get("discount_sensitivity", "N/A"),
        "decision style": profile.get("decision_style", "N/A"),
        "sessions last 30 days": str(profile.get("sessions_30d", "N/A")),
        "cart abandonment rate": f"{profile.get('cart_abandonment', 0)}%",
        "churn risk": f"{profile['churn_risk']} ({profile['churn_score']:.0%})",
        "engagement score": f"{enrichment['ai_insights']['purchase_propensity_score']:.0%}",
        "loyalty tier": profile.get("clv_segment", "N/A"),
        "country": "N/A",
        "gender": "N/A",
        "age group": "N/A",
        "income range": profile.get("price_sensitivity", "N/A"),
        "occupation": "N/A",
        "product category": ", ".join(profile.get("top_categories", [])) or "N/A",
        "last purchase": f"{enrichment['clickstream'].get('last_visit_days_ago', 'N/A')} days ago",
        "case status": "Closed",
        "status": "Active",
    }
    return mapping.get(field, "N/A")


@flask_app.route("/api/interpret-rule", methods=["POST"])
def api_interpret_rule():
    """Use LLM to interpret natural-language text as segment rules."""
    text = (request.json or {}).get("text", "").strip()
    if not text:
        return jsonify({"rules": [], "error": "No text provided"}), 400
    try:
        rules = seg_agent.interpret_rule_text(text)
        return jsonify({"rules": rules})
    except Exception as e:
        logger.exception("interpret-rule failed: %s", e)
        return jsonify({"rules": [], "error": str(e)}), 500


@flask_app.route("/api/segment/<segment_id>/rules", methods=["GET"])
def api_get_rules(segment_id):
    segment = state.get_segment(segment_id)
    if not segment:
        current_id = state.get_current("segment_id")
        segment = state.get_segment(current_id) if current_id else None
    if not segment:
        segments = state.list_segments()
        segment = segments[-1] if segments else {}
    return jsonify({
        "rules": (segment or {}).get("rules", {}),
        "status": (segment or {}).get("status", "Draft"),
        "member_count": (segment or {}).get("member_count", 0),
    })


def _slack_redirect_url(channel_id: str) -> str:
    """Build Slack web URL for a channel (for redirect after Data Cloud action)."""
    team_id = os.environ.get("SLACK_TEAM_ID", "T0AGXGXA4SU")
    return f"https://app.slack.com/client/{team_id}/{channel_id}" if channel_id else (os.environ.get("SLACK_WORKSPACE_URL") or "https://app.slack.com")


@flask_app.route("/api/segment/<segment_id>/save", methods=["POST"])
def api_save_segment(segment_id):
    segment = state.find_segment(segment_id)
    if segment:
        segment_id = segment["id"]
        segment["status"] = "Draft"
        segment.setdefault("audit_trail", [])
        if not segment["audit_trail"]:
            segment["audit_trail"].append({
                "action": "Segment created in Draft state",
                "by": "Segmentation Agent",
                "role": "AI Agent",
                "timestamp": datetime.now().isoformat(),
            })
        segment["audit_trail"].append({
            "action": "Saved as Draft",
            "by": request.json.get("by", "Campaign Manager") if request.json else "Campaign Manager",
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        state.save_segment(segment)
        try:
            seg_agent.notify_segment_saved_from_datacloud(segment_id)
        except Exception as e:
            logger.exception("Slack notify after segment save: %s", e)
    out = dict(segment or {})
    out["slack_redirect_url"] = _slack_redirect_url(CAMPAIGN_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/segment/<segment_id>/send_for_approval", methods=["POST"])
def api_send_segment_for_approval(segment_id):
    segment = state.find_segment(segment_id)
    sender_name = (request.json or {}).get("sender_name") or (request.json or {}).get("by") or "Campaign Manager"
    if segment:
        segment_id = segment["id"]
        try:
            seg_agent.notify_send_for_approval_from_datacloud(segment_id, sender_name)
        except Exception as e:
            logger.exception("Slack notify send for approval: %s", e)
    out = dict(segment or {})
    out["slack_redirect_url"] = _slack_redirect_url(APPROVAL_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/segment/<segment_id>/approve", methods=["POST"])
def api_approve_segment(segment_id):
    segment = state.find_segment(segment_id)
    approver_name = (request.json or {}).get("approver") or (request.json or {}).get("by") or "Marketing Manager"
    if segment:
        segment_id = segment["id"]
        segment["status"] = "Active"
        segment["audit_trail"] = segment.get("audit_trail", [])
        segment["audit_trail"].append({
            "action": "Segment validated by Approval Agent — recommended Approval",
            "by": "Segment Approval Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        segment["audit_trail"].append({
            "action": "Approved",
            "by": approver_name,
            "role": "Marketing Manager",
            "timestamp": datetime.now().isoformat(),
        })
        state.save_segment(segment)
        try:
            approval_agent.notify_segment_approved_from_datacloud(segment_id, approver_name)
        except Exception as e:
            logger.exception("Slack notify segment approved: %s", e)
    out = dict(segment or {})
    out["slack_redirect_url"] = _slack_redirect_url(APPROVAL_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/segment/<segment_id>/reject", methods=["POST"])
def api_reject_segment(segment_id):
    segment = state.find_segment(segment_id)
    rejector_name = (request.json or {}).get("approver") or (request.json or {}).get("by") or "Marketing Manager"
    if segment:
        segment_id = segment["id"]
        segment["status"] = "Rejected"
        segment["audit_trail"] = segment.get("audit_trail", [])
        segment["audit_trail"].append({
            "action": "Rejected",
            "by": rejector_name,
            "role": "Marketing Manager",
            "timestamp": datetime.now().isoformat(),
        })
        state.save_segment(segment)
        try:
            approval_agent.notify_segment_rejected_from_datacloud(segment_id, rejector_name)
        except Exception as e:
            logger.exception("Slack notify segment rejected: %s", e)
    out = dict(segment or {})
    out["slack_redirect_url"] = _slack_redirect_url(APPROVAL_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/segment/<segment_id>/analytics")
def api_segment_analytics(segment_id):
    segment = state.get_segment(segment_id)
    analytics = state.get_segment_analytics(segment_id)

    # Enrich with live Data Cloud pivots + Channel Affinity data
    if dc_client.connected and segment:
        try:
            rules = segment.get("rules")
            live_pivots = {}
            for label in ["Engagement Category", "Country", "Income Range", "Occupation"]:
                data = dc_client.get_aggregate_pivots(label, rules)
                if data:
                    live_pivots[label] = data
            reach = dc_client.get_channel_reach(rules)
            if reach:
                live_pivots["Channel Reach"] = reach

            # Channel Affinity pivots
            eng = dc_client.get_channel_engagement_summary()
            if eng:
                live_pivots["Channel Engagement"] = {
                    k.replace("_total", "").replace("_", " ").title(): v
                    for k, v in eng.items()
                    if k.endswith("_total") and v
                }
            risk = dc_client.get_attrition_risk_summary()
            if risk.get("distribution"):
                live_pivots["Attrition Risk"] = risk["distribution"]
            fit = dc_client.get_account_fit_distribution()
            if fit:
                live_pivots["Account Fit (Loyalty)"] = fit

            if live_pivots:
                analytics["live_pivots"] = live_pivots
                analytics["data_source"] = "Data Cloud + Channel Affinity (Live)"
        except Exception as e:
            logger.warning("DC analytics enrichment failed: %s", e)

    return jsonify({"segment": segment, "analytics": analytics})


@flask_app.route("/api/segment/<segment_id>/overlap")
def api_segment_overlap(segment_id):
    segment = state.get_segment(segment_id)
    if not segment:
        current_id = state.get_current("segment_id")
        segment = state.get_segment(current_id) if current_id else None
    if not segment:
        segments = state.list_segments()
        segment = segments[-1] if segments else {}
    rule_count = request.args.get("rule_count", 0, type=int)
    member_count = request.args.get("member_count", 0, type=int)
    overlap = state.get_segment_overlap(
        segment.get("id", segment_id),
        rule_count=rule_count,
        member_count=member_count,
    ) if segment else []
    return jsonify({
        "segment": segment,
        "overlap": overlap,
    })


@flask_app.route("/api/activation", methods=["POST"])
def api_create_activation():
    data = request.json or {}
    if data.get("segment_id") and not data.get("member_count"):
        seg = state.get_segment(data["segment_id"])
        if seg:
            data["member_count"] = seg.get("member_count", 0)
    activation = state.save_activation(data)
    return jsonify(activation)


@flask_app.route("/api/activation/<activation_id>/consent", methods=["POST"])
def api_save_consent(activation_id):
    data = request.json or {}
    activation = state.get_activation(activation_id)
    if activation:
        activation["consent"] = data
        state.save_activation(activation)
    return jsonify(activation or {})


@flask_app.route("/api/activation/<activation_id>/consent/confirm", methods=["POST"])
def api_confirm_consent(activation_id):
    """Confirm consent from Data Cloud → update state, post to Slack, return redirect URL."""
    activation = state.get_activation(activation_id)
    sender_name = (request.json or {}).get("by") or "Campaign Manager"
    if activation:
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Consent confirmed",
            "by": sender_name,
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        state.save_activation(activation)
        try:
            content_agent.notify_consent_confirmed_from_datacloud(activation_id, sender_name)
        except Exception as e:
            logger.exception("Slack notify consent confirmed: %s", e)
    out = dict(activation or {})
    out["slack_redirect_url"] = _slack_redirect_url(CAMPAIGN_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/activation/<activation_id>/content", methods=["GET", "POST"])
def api_activation_content(activation_id):
    activation = state.get_activation(activation_id)
    if request.method == "GET":
        content = (activation or {}).get("content") or {}
        fields = content.get("fields") or content.get("enrichment_fields")
        return jsonify({"fields": fields or [], "status": content.get("status")})

    data = request.json or {}
    if activation:
        existing = activation.get("content") or {}
        if isinstance(existing, dict) and isinstance(data, dict):
            existing = dict(existing)
            existing.update(data)
            activation["content"] = existing
        else:
            activation["content"] = data
        state.save_activation(activation)
    return jsonify(activation or {})


@flask_app.route("/api/activation/<activation_id>/content/submit_for_approval", methods=["POST"])
def api_content_submit_for_approval(activation_id):
    """Submit content for approval from Data Cloud → update state, notify Slack, return redirect."""
    activation = state.get_activation(activation_id)
    sender_name = (request.json or {}).get("by") or "Campaign Manager"
    if activation:
        activation["status"] = "Content - Waiting for Approval"
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Content sent for approval",
            "by": sender_name,
            "role": "Campaign Manager",
            "timestamp": __import__("datetime").datetime.now().isoformat(),
        })
        state.save_activation(activation)
        try:
            content_agent.notify_content_submitted_for_approval_from_datacloud(activation_id, sender_name)
        except Exception as e:
            logger.exception("Slack notify content submit for approval: %s", e)
    out = dict(activation or {})
    out["slack_redirect_url"] = _slack_redirect_url(CAMPAIGN_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/activation/<activation_id>/generate-content", methods=["POST"])
def api_generate_content(activation_id):
    """Use LLM to generate personalised content + offer image for a contact."""
    data = request.json or {}
    contact = data.get("contact", {})
    selected_fields = data.get("fields", [])
    if not contact or not contact.get("name"):
        return jsonify({"error": "No contact provided"}), 400

    activation = state.get_activation(activation_id) if activation_id != "unknown" else None
    campaign_brief = ""
    if activation:
        seg_id = activation.get("segment_id", "")
        seg = state.get_segment(seg_id) if seg_id else None
        cmp_id = (seg or {}).get("campaign_id", "")
        cmp = state.get_campaign(cmp_id) if cmp_id else None
        campaign_brief = (cmp or {}).get("brief", "")

    from modules.synthetic_data import (
        format_enriched_context_for_llm,
        generate_offer_image_svg,
    )
    pid = contact.get("id", contact["name"].lower().replace(" ", "_"))
    dc_context = format_enriched_context_for_llm(pid)

    enrichment_parts = []
    for f in selected_fields:
        key = f.lower().replace(" ", "_")
        val = contact.get(key) or contact.get(f) or "N/A"
        enrichment_parts.append(f"{f}: {val}")

    prompt_text = (
        f"Generate a personalised {contact.get('preferred_channel', contact.get('channel', 'Email'))} "
        f"message for {contact['name']}, "
        f"a {contact.get('tier', 'N/A')} tier customer.\n"
    )
    if enrichment_parts:
        prompt_text += "Enrichment: " + " | ".join(enrichment_parts) + "\n"
    if campaign_brief:
        prompt_text += f"Campaign brief: {campaign_brief}\n"

    generated_content = None
    if llm.available:
        try:
            from agents.content_approval import GENERATE_CONTENT_SYSTEM
            generated_content = llm.generate_with_context(
                GENERATE_CONTENT_SYSTEM, prompt_text,
                data_context=dc_context, max_tokens=300,
            )
        except Exception as e:
            logger.warning("LLM content generation failed: %s", e)

    if not generated_content:
        from modules.synthetic_data import get_enriched_profile
        p = get_enriched_profile(pid)
        ai = p["ai_insights"]
        ps = p["psychographics"]
        ca = p["channel_affinity"]
        ba = p["brand_affinity"]
        first_name = contact["name"].split()[0]
        brand = list(ba["top_brands"].keys())[0] if ba["top_brands"] else "your favorites"
        generated_content = (
            f"Hi {first_name}! As a {ps['lifestyle_segment']}, "
            f"we know you enjoy {', '.join(ps['interests'][:2])}. "
            f"Get {ai.get('optimal_discount_pct', 20)}% off {brand} — "
            f"{ai['next_best_action']}. "
            f"Best via {ca['preferred_channel']} at {ca['best_contact_time']}."
        )

    offer_svg = generate_offer_image_svg(contact)

    return jsonify({
        "content": generated_content.strip(),
        "prompt": prompt_text.strip(),
        "offer_svg": offer_svg,
    })


@flask_app.route("/api/activation/<activation_id>/generate-consent", methods=["POST"])
def api_generate_consent(activation_id):
    """Use LLM to generate consent percentages grounded on Data Cloud data."""
    activation = state.get_activation(activation_id) if activation_id != "unknown" else None
    existing = (activation or {}).get("consent")
    if existing and isinstance(existing, dict) and "email" in existing:
        return jsonify(existing)

    member_count = (activation or {}).get("member_count", 14000)
    consent = None
    if llm.available:
        try:
            from agents.content_approval import CONSENT_ANALYSIS_SYSTEM
            dc_context = ""
            if dc_client.connected:
                try:
                    reach = dc_client.get_channel_reach()
                    eng = dc_client.get_channel_engagement_summary()
                    stats = dc_client.get_population_stats()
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
                except Exception:
                    pass
            result = llm.generate_json_with_context(
                CONSENT_ANALYSIS_SYSTEM,
                f"Segment has {member_count} members. Channels: Email, WhatsApp, SMS, Push.",
                data_context=dc_context,
            )
            if isinstance(result, dict) and "email" in result:
                consent = {k: int(v) for k, v in result.items() if k in ("email", "whatsapp", "sms", "push")}
        except Exception as e:
            logger.warning("LLM consent generation failed: %s", e)

    if not consent:
        from modules.synthetic_data import POPULATION_CHANNEL_AFFINITY
        ch_pref = POPULATION_CHANNEL_AFFINITY.get("Channel Preference", {})
        email_pct = ch_pref.get("Email", 30)
        consent = {
            "email": min(98, 80 + email_pct // 3),
            "whatsapp": min(95, 75 + ch_pref.get("WhatsApp", 20) // 3),
            "sms": min(90, 65 + ch_pref.get("SMS", 15) // 3),
            "push": min(80, 55 + ch_pref.get("Push Notification", 10) // 3),
        }

    if activation:
        activation["consent"] = consent
        state.save_activation(activation)

    return jsonify(consent)


@flask_app.route("/api/orchestration", methods=["POST"])
def api_save_orchestration():
    data = request.json or {}
    activation_id = data.get("activation_id")
    if activation_id:
        activation = state.get_activation(activation_id)
        member_count = activation.get("member_count") if activation else 0
        if not member_count and activation and activation.get("segment_id"):
            seg = state.find_segment(activation["segment_id"])
            member_count = seg.get("member_count", 0) if seg else 0
        if not member_count:
            seg_id = state.get_current("segment_id")
            seg = state.find_segment(seg_id or "") if seg_id else None
            member_count = seg.get("member_count", 0) if seg else 0
    orch = state.save_orchestration(data)
    return jsonify(orch)


@flask_app.route("/api/orchestration/generate", methods=["POST"])
def api_generate_orchestration():
    """Use LLM to generate journey flow steps from a strategy prompt."""
    data = request.json or {}
    strategy = data.get("strategy_prompt", "").strip()
    activation_id = data.get("activation_id", "")
    if not strategy:
        return jsonify({"error": "No strategy prompt provided"}), 400
    activation = state.get_activation(activation_id) if activation_id else None
    total_members = (activation or {}).get("member_count") or 0
    if not total_members and activation and activation.get("segment_id"):
        seg = state.find_segment(activation["segment_id"])
        total_members = seg.get("member_count", 0) if seg else 0
    if not total_members:
        seg_id = state.get_current("segment_id")
        seg = state.find_segment(seg_id or "") if seg_id else None
        total_members = seg.get("member_count", 0) if seg else 14592
    try:
        flow = orch_agent._parse_strategy(strategy, total_members)
        flow["activation_id"] = activation_id
        flow["strategy_prompt"] = strategy
        state.save_orchestration(flow)
        return jsonify(flow)
    except Exception as e:
        logger.exception("generate orchestration failed: %s", e)
        return jsonify({"error": str(e)}), 500


@flask_app.route("/api/activation/<activation_id>/content/approve", methods=["POST"])
def api_content_approve(activation_id):
    """Approve content from Data Cloud → update state, post to Slack, return redirect URL."""
    activation = state.get_activation(activation_id)
    approver_name = (request.json or {}).get("by") or (request.json or {}).get("approver") or "Senior Content Specialist"
    if activation:
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Content validated by Content Approval Agent — recommended Approval",
            "by": "Content Approval Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        activation["audit_trail"].append({
            "action": "Content approved",
            "by": approver_name,
            "role": "Senior Content Specialist",
            "timestamp": datetime.now().isoformat(),
        })
        activation["status"] = "Content Approved"
        state.save_activation(activation)
        try:
            content_agent.notify_content_approved_from_datacloud(activation_id, approver_name)
        except Exception as e:
            logger.exception("Slack notify content approved: %s", e)
    out = dict(activation or {})
    out["slack_redirect_url"] = _slack_redirect_url(CONTENT_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/activation/<activation_id>/content/reject", methods=["POST"])
def api_content_reject(activation_id):
    """Reject content from Data Cloud → update state, post to Slack, return redirect URL."""
    activation = state.get_activation(activation_id)
    rejector_name = (request.json or {}).get("by") or (request.json or {}).get("approver") or "Senior Content Specialist"
    if activation:
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Content rejected",
            "by": rejector_name,
            "role": "Senior Content Specialist",
            "timestamp": datetime.now().isoformat(),
        })
        activation["status"] = "Content Rejected"
        state.save_activation(activation)
        try:
            content_agent.notify_content_rejected_from_datacloud(activation_id, rejector_name)
        except Exception as e:
            logger.exception("Slack notify content rejected: %s", e)
    out = dict(activation or {})
    out["slack_redirect_url"] = _slack_redirect_url(CONTENT_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/orchestration/<activation_id>/approve", methods=["POST"])
def api_approve_orchestration(activation_id):
    orch = state.get_orchestration(activation_id)
    activation = state.get_activation(activation_id)
    approver_name = (request.json or {}).get("by") or (request.json or {}).get("approver") or "Campaign Manager"
    if orch:
        orch["status"] = "Approved"
        state.save_orchestration(orch)
    if activation:
        activation["status"] = "Active — Orchestrated"
        activation["orchestration"] = orch
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Orchestration flow validated by Orchestration Agent",
            "by": "Orchestration Strategy Agent",
            "role": "AI Agent",
            "timestamp": datetime.now().isoformat(),
        })
        activation["audit_trail"].append({
            "action": "Orchestration approved",
            "by": approver_name,
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        state.save_activation(activation)
    try:
        orch_agent.notify_flow_approved_from_datacloud(activation_id, approver_name)
    except Exception as e:
        logger.exception("Slack notify orchestration approved: %s", e)
    out = {"orchestration": orch, "activation": activation}
    out["slack_redirect_url"] = _slack_redirect_url(CAMPAIGN_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/orchestration/<activation_id>/send_for_approval", methods=["POST"])
def api_orchestration_send_for_approval(activation_id):
    """Send orchestration for approval from Data Cloud → notify Slack."""
    orch = state.get_orchestration(activation_id)
    activation = state.get_activation(activation_id)
    sender_name = (request.json or {}).get("by") or "Campaign Manager"
    if orch:
        orch["status"] = "Waiting for Approval"
        state.save_orchestration(orch)
    if activation:
        activation["status"] = "Orchestration - Waiting for Approval"
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Orchestration sent for approval",
            "by": sender_name,
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        state.save_activation(activation)
    try:
        orch_agent.notify_flow_sent_for_approval_from_datacloud(activation_id, sender_name)
    except Exception as e:
        logger.exception("Slack notify orchestration sent for approval: %s", e)
    out = {"orchestration": orch, "activation": activation}
    out["slack_redirect_url"] = _slack_redirect_url(CAMPAIGN_CHANNEL)
    return jsonify(out)


@flask_app.route("/api/orchestration/<activation_id>/reject", methods=["POST"])
def api_orchestration_reject(activation_id):
    """Reject orchestration from Data Cloud → notify Slack."""
    orch = state.get_orchestration(activation_id)
    activation = state.get_activation(activation_id)
    rejector_name = (request.json or {}).get("by") or "Campaign Manager"
    if orch:
        orch["status"] = "Rejected"
        state.save_orchestration(orch)
    if activation:
        activation["status"] = "Orchestration Rejected"
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Orchestration rejected",
            "by": rejector_name,
            "role": "Campaign Manager",
            "timestamp": datetime.now().isoformat(),
        })
        state.save_activation(activation)
    try:
        orch_agent.notify_flow_rejected_from_datacloud(activation_id, rejector_name)
    except Exception as e:
        logger.exception("Slack notify orchestration rejected: %s", e)
    out = {"orchestration": orch, "activation": activation}
    out["slack_redirect_url"] = _slack_redirect_url(CAMPAIGN_CHANNEL)
    return jsonify(out)


# ===================================================================
# DEBUG — Data Cloud query endpoint (dev only)
# ===================================================================

@flask_app.route("/api/datacloud/query", methods=["POST"])
def api_datacloud_query():
    """Ad-hoc Data Cloud SQL query endpoint for debugging."""
    sql = (request.json or {}).get("sql", "")
    if not sql:
        return jsonify({"error": "sql is required"}), 400
    if not dc_client.connected:
        return jsonify({"error": "Not connected to Salesforce / Data Cloud"}), 503
    try:
        rows = dc_client.query(sql)
        return jsonify({"rows": rows, "count": len(rows)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@flask_app.route("/api/datacloud/stats")
def api_datacloud_stats():
    """Return high-level Data Cloud population + Channel Affinity statistics."""
    if not dc_client.connected:
        return jsonify({"error": "Not connected to Salesforce / Data Cloud", "connected": False}), 503
    try:
        stats = dc_client.get_population_stats()
        result = {"connected": True, "stats": stats}

        # Channel Affinity data
        try:
            result["channel_engagement"] = dc_client.get_channel_engagement_summary()
        except Exception:
            pass
        try:
            result["attrition_risk"] = dc_client.get_attrition_risk_summary()
        except Exception:
            pass
        try:
            result["account_fit"] = dc_client.get_account_fit_distribution()
        except Exception:
            pass
        try:
            result["customer_cases"] = dc_client.get_customer_cases_summary()
        except Exception:
            pass

        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e), "connected": False}), 500


# ===================================================================
# STARTUP
# ===================================================================

def run():
    sf_client.connect()
    if socket_handler:
        def run_socket():
            logger.info("Slack Socket Mode connecting…")
            socket_handler.connect()
        t = Thread(target=run_socket, daemon=True)
        t.start()
        logger.info("Slack Socket Mode thread started (check logs for 'connected').")
    logger.info("Starting Flask web server on port %s…", os.environ.get("PORT", 5001))
    flask_app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)), debug=False)


if __name__ == "__main__":
    run()
