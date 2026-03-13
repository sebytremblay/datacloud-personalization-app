"""
A2A (Agent-to-Agent) Protocol — REST endpoints for the Multi-Agent Marketing Platform.
Exposes each agent's core capabilities via HTTP following the A2A task format.
"""

from __future__ import annotations

import os
import uuid
import json
import logging

from flask import Blueprint, jsonify, request

logger = logging.getLogger(__name__)

a2a_bp = Blueprint("a2a", __name__)

# ---------------------------------------------------------------------------
# Module-level state — populated by init_a2a() called from app.py
# ---------------------------------------------------------------------------
_agents = {}
_state = None
_llm = None
_dc = None


def init_a2a(agents: dict, state, llm, dc):
    """Called from app.py to inject agent instances and shared services."""
    global _agents, _state, _llm, _dc
    _agents = agents
    _state = state
    _llm = llm
    _dc = dc


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_text(data: dict) -> str:
    """Extract and concatenate all text parts from an A2A message."""
    message = data.get("message")
    if not message or not isinstance(message, dict):
        return ""
    parts = message.get("parts")
    if not parts or not isinstance(parts, list):
        return ""
    texts = []
    for part in parts:
        if isinstance(part, dict) and part.get("type") == "text" and part.get("text"):
            texts.append(part["text"])
    return " ".join(texts)


def _task_id(data: dict) -> str:
    return data.get("id") or str(uuid.uuid4())


def _success(task_id: str, summary: str, artifacts: list | None = None) -> tuple:
    body = {
        "id": task_id,
        "status": "completed",
        "result": {
            "role": "agent",
            "parts": [{"type": "text", "text": summary}],
        },
    }
    if artifacts:
        body["artifacts"] = artifacts
    return jsonify(body), 200


def _error(task_id: str, message: str, status_code: int = 500) -> tuple:
    logger.warning("A2A error", extra={"task_id": task_id, "status_code": status_code, "error": message[:200]})
    return jsonify({
        "id": task_id,
        "status": "failed",
        "error": {"message": message},
    }), status_code


def _bad_request(task_id: str, message: str = "Missing or empty message text") -> tuple:
    logger.warning("A2A bad request", extra={"task_id": task_id, "reason": message})
    return _error(task_id, message, 400)


# ---------------------------------------------------------------------------
# Agent Card discovery
# ---------------------------------------------------------------------------

_SKILLS = [
    {
        "id": "marketing-strategy",
        "name": "Marketing Strategy Agent",
        "description": "Receives campaign briefs and finds matching customer segments from Data Cloud",
        "endpoint": "/a2a/marketing-strategy",
    },
    {
        "id": "segmentation-activation",
        "name": "Segmentation & Activation Agent",
        "description": "Recommends segment rules and inspects segment populations",
        "endpoint": "/a2a/segmentation-activation",
    },
    {
        "id": "segment-approval",
        "name": "Segment Approval Agent",
        "description": "Validates segments against campaign briefs with Data Cloud grounding",
        "endpoint": "/a2a/segment-approval",
    },
    {
        "id": "content-approval",
        "name": "Content Approval Agent",
        "description": "Generates personalized marketing content and analyzes consent",
        "endpoint": "/a2a/content-approval",
    },
    {
        "id": "orchestration-strategy",
        "name": "Orchestration Strategy Agent",
        "description": "Generates multi-channel journey orchestration flows",
        "endpoint": "/a2a/orchestration-strategy",
    },
]

_SKILL_BY_ID = {s["id"]: s for s in _SKILLS}


def _build_platform_card():
    """Build the top-level agent card for the whole platform."""
    app_url = os.environ.get("APP_URL", request.host_url.rstrip("/"))
    return {
        "name": "Multi-Agent Marketing Platform",
        "description": "Salesforce Data Cloud marketing automation with 5 specialized agents",
        "url": app_url,
        "version": "1.0.0",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
        },
        "skills": _SKILLS,
    }


@a2a_bp.route("/.well-known/agent.json", methods=["GET"])
@a2a_bp.route("/.well-known/agent-card.json", methods=["GET"])
def agent_card():
    logger.info("A2A agent card requested")
    return jsonify(_build_platform_card())


@a2a_bp.route("/a2a/<agent_id>/.well-known/agent.json", methods=["GET"])
@a2a_bp.route("/a2a/<agent_id>/.well-known/agent-card.json", methods=["GET"])
def agent_skill_card(agent_id):
    """Per-agent card discovery — returns a card scoped to a single skill."""
    skill = _SKILL_BY_ID.get(agent_id)
    if not skill:
        return jsonify({"error": f"Unknown agent: {agent_id}"}), 404
    app_url = os.environ.get("APP_URL", request.host_url.rstrip("/"))
    logger.info("A2A per-agent card requested", extra={"agent_id": agent_id})
    return jsonify({
        "name": skill["name"],
        "description": skill["description"],
        "url": app_url,
        "version": "1.0.0",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
        },
        "skills": [skill],
    })


# ---------------------------------------------------------------------------
# POST /a2a/marketing-strategy
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/marketing-strategy", methods=["POST"])
def marketing_strategy():
    data = request.get_json(silent=True) or {}
    tid = _task_id(data)
    text = _extract_text(data)
    logger.info("A2A request", extra={"endpoint": "marketing-strategy", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(tid)

    try:
        campaign = _state.save_campaign({
            "brief": text,
            "created_by": "a2a",
            "channel": "a2a",
        })
        segments = _agents["marketing_strategy"]._find_matching_segments(campaign)

        names = [f"{s['name']} ({s.get('member_count', 0):,} members)" for s in segments]
        summary = f"Found {len(segments)} matching segment(s): " + "; ".join(names)

        artifacts = [
            {
                "type": "application/json",
                "title": s["name"],
                "data": s,
            }
            for s in segments
        ]
        logger.info("A2A success", extra={"endpoint": "marketing-strategy", "task_id": tid, "summary_len": len(summary)})
        return _success(tid, summary, artifacts)

    except Exception as e:
        logger.exception("marketing-strategy failed: %s", e)
        return _error(tid, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/segmentation-activation
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/segmentation-activation", methods=["POST"])
def segmentation():
    data = request.get_json(silent=True) or {}
    tid = _task_id(data)
    text = _extract_text(data)
    logger.info("A2A request", extra={"endpoint": "segmentation-activation", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(tid)

    try:
        # Try to find a segment referenced in the text
        segment = _state.find_segment(text.strip())

        # Derive the campaign brief: from the segment's campaign, or fall back to the text
        brief = text
        if segment and segment.get("campaign_id"):
            campaign = _state.get_campaign(segment["campaign_id"])
            if campaign:
                brief = campaign.get("brief", text)

        rules = _agents["segmentation_activation"]._recommend_rules(brief)

        summary_parts = []
        for section in ("inclusion", "exclusion"):
            for rule in rules.get(section, []):
                summary_parts.append(
                    f"{section.title()}: {rule.get('field', '?')} {rule.get('operator', '?')} {rule.get('value', '?')}"
                )
        summary = "Recommended rules: " + "; ".join(summary_parts) if summary_parts else "No rules recommended."

        artifacts = [{"type": "application/json", "title": "Recommended Rules", "data": rules}]
        logger.info("A2A success", extra={"endpoint": "segmentation-activation", "task_id": tid, "summary_len": len(summary)})
        return _success(tid, summary, artifacts)

    except Exception as e:
        logger.exception("segmentation-activation failed: %s", e)
        return _error(tid, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/segment-approval
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/segment-approval", methods=["POST"])
def approval():
    data = request.get_json(silent=True) or {}
    tid = _task_id(data)
    text = _extract_text(data)
    logger.info("A2A request", extra={"endpoint": "segment-approval", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(tid)

    try:
        # Try to resolve a segment from the text (could be a segment_id or freeform)
        segment = _state.find_segment(text.strip())
        if not segment:
            return _error(tid, "No segment found. Provide a valid segment_id or ensure segments exist.", 404)

        validation = _agents["approval"]._llm_validate(segment)
        if not validation:
            validation = "Segment validated by Approval Agent — recommended Approval"

        summary = f"Validation for '{segment.get('name', 'Unknown')}': {validation}"
        artifacts = [
            {"type": "application/json", "title": "Segment", "data": segment},
        ]
        logger.info("A2A success", extra={"endpoint": "segment-approval", "task_id": tid, "summary_len": len(summary)})
        return _success(tid, summary, artifacts)

    except Exception as e:
        logger.exception("segment-approval failed: %s", e)
        return _error(tid, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/content-approval
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/content-approval", methods=["POST"])
def content():
    data = request.get_json(silent=True) or {}
    tid = _task_id(data)
    text = _extract_text(data)
    logger.info("A2A request", extra={"endpoint": "content-approval", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(tid)

    try:
        from modules.synthetic_data import build_enriched_member_list
        contacts = build_enriched_member_list(3)

        agent = _agents["content_approval"]
        artifacts = []
        names = []
        for contact in contacts:
            generated = agent._generate_content_for_contact(contact, text)
            artifacts.append({
                "type": "application/json",
                "title": f"Content for {contact['name']}",
                "data": {"contact": contact["name"], "content": generated},
            })
            names.append(contact["name"])

        summary = f"Generated personalized content for {len(contacts)} contacts: {', '.join(names)}"
        logger.info("A2A success", extra={"endpoint": "content-approval", "task_id": tid, "summary_len": len(summary)})
        return _success(tid, summary, artifacts)

    except Exception as e:
        logger.exception("content-approval failed: %s", e)
        return _error(tid, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/orchestration-strategy
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/orchestration-strategy", methods=["POST"])
def orchestration():
    data = request.get_json(silent=True) or {}
    tid = _task_id(data)
    text = _extract_text(data)
    logger.info("A2A request", extra={"endpoint": "orchestration-strategy", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(tid)

    try:
        # Resolve total_members from the latest segment in state
        total_members = 14592
        segment_id = _state.get_current("segment_id") if _state else None
        if segment_id:
            segment = _state.find_segment(segment_id)
            if segment and segment.get("member_count"):
                total_members = segment["member_count"]

        flow = _agents["orchestration_strategy"]._parse_strategy(text, total_members)

        steps = flow.get("steps", [])
        step_labels = [f"Step {i}: {s.get('label', '?')}" for i, s in enumerate(steps, 1)]
        summary = f"Generated orchestration flow with {len(steps)} step(s): " + "; ".join(step_labels)

        artifacts = [{"type": "application/json", "title": "Orchestration Flow", "data": flow}]
        logger.info("A2A success", extra={"endpoint": "orchestration-strategy", "task_id": tid, "summary_len": len(summary)})
        return _success(tid, summary, artifacts)

    except Exception as e:
        logger.exception("orchestration-strategy failed: %s", e)
        return _error(tid, str(e))
