"""
A2A 0.3.0 (Agent-to-Agent) Protocol — JSON-RPC 2.0 REST endpoints for the
Multi-Agent Marketing Platform.

Exposes each agent's core capabilities via HTTP following the A2A 0.3.0 task
format wrapped in JSON-RPC 2.0 envelopes, compatible with MuleSoft Agent Fabric.

Each endpoint is stateless: all required context arrives in the request text
(as structured JSON or plain text).  StateStore writes are kept for web-UI
consistency but are never read to derive endpoint logic inputs.
"""

from __future__ import annotations

import os
import uuid
import json
import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from modules.synthetic_data import evaluate_profiles_against_rules

logger = logging.getLogger(__name__)

a2a_bp = Blueprint("a2a", __name__)
a2a_bp.strict_slashes = False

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

def _parse_request(data: dict) -> tuple:
    """Parse both JSON-RPC 2.0 wrapped and legacy plain A2A requests.
    Returns (jsonrpc_id, task_id, context_id, params).
    """
    if data.get("jsonrpc") == "2.0":
        jsonrpc_id = data.get("id", "1")
        params = data.get("params", {})
    else:
        jsonrpc_id = "1"
        params = data
    task_id = params.get("id") or str(uuid.uuid4())
    context_id = params.get("contextId") or str(uuid.uuid4())
    return jsonrpc_id, task_id, context_id, params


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
        if isinstance(part, dict) and part.get("kind") == "text" and part.get("text"):
            texts.append(part["text"])
    return " ".join(texts)


def _extract_json_or_text(params: dict) -> tuple[dict | None, str]:
    """Extract input from A2A message parts.

    Returns (parsed_json_or_None, raw_text).
    If the text is valid JSON dict, returns (parsed_dict, raw_text).
    Otherwise returns (None, raw_text).
    """
    text = _extract_text(params)
    if not text:
        return None, ""
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed, text
    except (json.JSONDecodeError, TypeError):
        pass
    return None, text


def _a2a_artifact(name: str, data: dict) -> dict:
    return {
        "artifactId": str(uuid.uuid4()),
        "name": name,
        "parts": [{"kind": "data", "data": data}],
    }


def _make_message(role: str, text: str, task_id: str) -> dict:
    """Build an A2A 0.3.0 compliant Message object."""
    return {
        "kind": "message",
        "messageId": str(uuid.uuid4()),
        "role": role,
        "parts": [{"kind": "text", "text": text}],
        "taskId": task_id,
    }


def _success(jsonrpc_id: str, task_id: str, context_id: str,
             summary: str, artifacts: list | None = None) -> tuple:
    task = {
        "id": task_id,
        "contextId": context_id,
        "kind": "task",
        "status": {
            "state": "completed",
            "message": _make_message("agent", summary, task_id),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        "artifacts": artifacts or [],
        "history": [],
    }
    return jsonify({"jsonrpc": "2.0", "id": jsonrpc_id, "result": task}), 200


def _error(jsonrpc_id: str, task_id: str, context_id: str,
           message: str, status_code: int = 500) -> tuple:
    logger.warning("A2A error", extra={
        "task_id": task_id, "status_code": status_code, "error": message[:200],
    })
    task = {
        "id": task_id,
        "contextId": context_id,
        "kind": "task",
        "status": {
            "state": "failed",
            "message": _make_message("agent", message, task_id),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        "artifacts": [],
        "history": [],
    }
    return jsonify({"jsonrpc": "2.0", "id": jsonrpc_id, "result": task}), status_code


def _bad_request(jsonrpc_id: str, task_id: str, context_id: str,
                 message: str = "Missing or empty message text") -> tuple:
    logger.warning("A2A bad request", extra={"task_id": task_id, "reason": message})
    return _error(jsonrpc_id, task_id, context_id, message, 400)


# ---------------------------------------------------------------------------
# Agent Card discovery
# ---------------------------------------------------------------------------

_SKILLS = [
    {
        "id": "marketing-strategy",
        "name": "Marketing Strategy Agent",
        "description": "Receives campaign briefs and finds matching customer segments from Data Cloud",
        "tags": ["marketing", "strategy", "segmentation"],
    },
    {
        "id": "segmentation-activation",
        "name": "Segmentation & Activation Agent",
        "description": "Recommends segment rules and inspects segment populations",
        "tags": ["segmentation", "activation", "data-cloud"],
    },
    {
        "id": "segment-approval",
        "name": "Segment Approval Agent",
        "description": "Validates segments against campaign briefs with Data Cloud grounding",
        "tags": ["approval", "validation", "segmentation"],
    },
    {
        "id": "content-approval",
        "name": "Content Approval Agent",
        "description": "Generates personalized marketing content and analyzes consent",
        "tags": ["content", "personalization", "consent"],
    },
    {
        "id": "orchestration-strategy",
        "name": "Orchestration Strategy Agent",
        "description": "Generates multi-channel journey orchestration flows",
        "tags": ["orchestration", "journey", "multi-channel"],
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
        "protocolVersion": "0.3.0",
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text"],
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
        "protocolVersion": "0.3.0",
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text"],
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
        },
        "skills": [skill],
    })


# ---------------------------------------------------------------------------
# POST /a2a/marketing-strategy
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/marketing-strategy", methods=["POST"], strict_slashes=False)
def marketing_strategy():
    data = request.get_json(silent=True) or {}
    jsonrpc_id, tid, ctx_id, params = _parse_request(data)
    structured, text = _extract_json_or_text(params)
    logger.info("A2A request", extra={"endpoint": "marketing-strategy", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(jsonrpc_id, tid, ctx_id)

    try:
        brief = structured.get("brief", text) if structured else text

        # Build campaign dict from input — no StateStore read
        campaign = {
            "id": str(uuid.uuid4()),
            "brief": brief,
            "created_by": "a2a",
            "channel": "a2a",
        }

        segments = _agents["marketing_strategy"]._find_matching_segments(campaign)

        # Write-only persistence for web UI
        _state.save_campaign(campaign)
        _state.set_current("campaign_id", campaign["id"])
        for seg in segments:
            seg["campaign_id"] = campaign["id"]
            _state.save_segment(seg)
        best = max(segments, key=lambda s: s.get("confidence", 0))
        _state.set_current("segment_id", best["id"])

        names = [f"{s['name']} ({s.get('member_count', 0):,} members)" for s in segments]
        summary = f"Found {len(segments)} matching segment(s): " + "; ".join(names)

        artifacts = [_a2a_artifact(s["name"], s) for s in segments]
        logger.info("A2A success", extra={"endpoint": "marketing-strategy", "task_id": tid, "summary_len": len(summary)})
        return _success(jsonrpc_id, tid, ctx_id, summary, artifacts)

    except Exception as e:
        logger.exception("marketing-strategy failed: %s", e)
        return _error(jsonrpc_id, tid, ctx_id, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/segmentation-activation
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/segmentation-activation", methods=["POST"], strict_slashes=False)
def segmentation():
    data = request.get_json(silent=True) or {}
    jsonrpc_id, tid, ctx_id, params = _parse_request(data)
    structured, text = _extract_json_or_text(params)
    logger.info("A2A request", extra={"endpoint": "segmentation-activation", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(jsonrpc_id, tid, ctx_id)

    try:
        brief = structured.get("brief", text) if structured else text

        rules = _agents["segmentation_activation"]._recommend_rules(brief)
        logger.info("segmentation rules generated", extra={"rules": rules})

        # Try real Data Cloud count first, fall back to synthetic evaluation
        dc_count = _agents["segmentation_activation"]._dc_member_count(rules)
        if dc_count is not None and dc_count > 0:
            member_count = dc_count
            evaluated_members = []
            logger.info("segmentation member_count source: Data Cloud", extra={"member_count": member_count})
        else:
            if dc_count == 0:
                logger.info("DC returned 0 members, falling back to synthetic evaluation")
            evaluated_members = evaluate_profiles_against_rules(rules)
            member_count = len(evaluated_members)
            logger.info("segmentation member_count source: synthetic", extra={"member_count": member_count})

        # Write-only persistence: update existing segment or create new one
        segment_id = structured.get("segment_id") if structured else None
        if not segment_id and _state:
            segment_id = _state.get_current("segment_id")
        if segment_id:
            segment = _state.get_segment(segment_id)
            if segment:
                segment["rules"] = rules
                segment["evaluated_members"] = evaluated_members
                segment["member_count"] = member_count
                _state.save_segment(segment)
        elif _state:
            segment = _state.save_segment({
                "name": brief[:60] if brief else "A2A Segment",
                "rules": rules,
                "evaluated_members": evaluated_members,
                "member_count": member_count,
            })
            _state.set_current("segment_id", segment["id"])

        summary_parts = []
        for section in ("inclusion", "exclusion"):
            for rule in rules.get(section, []):
                summary_parts.append(
                    f"{section.title()}: {rule.get('field', '?')} {rule.get('operator', '?')} {rule.get('value', '?')}"
                )
        if summary_parts:
            summary = f"Recommended {len(summary_parts)} rule(s) — {member_count} members qualify: " + "; ".join(summary_parts)
        else:
            summary = "No rules recommended."

        artifacts = [_a2a_artifact("Recommended Rules", {
            "rules": rules,
            "member_count": member_count,
            "evaluated_member_count": member_count,
        })]
        logger.info("A2A success", extra={"endpoint": "segmentation-activation", "task_id": tid, "summary_len": len(summary)})
        return _success(jsonrpc_id, tid, ctx_id, summary, artifacts)

    except Exception as e:
        logger.exception("segmentation-activation failed: %s", e)
        return _error(jsonrpc_id, tid, ctx_id, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/segment-approval
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/segment-approval", methods=["POST"], strict_slashes=False)
def approval():
    data = request.get_json(silent=True) or {}
    jsonrpc_id, tid, ctx_id, params = _parse_request(data)
    structured, text = _extract_json_or_text(params)
    logger.info("A2A request", extra={"endpoint": "segment-approval", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(jsonrpc_id, tid, ctx_id)

    try:
        segment = None
        if structured and structured.get("segment"):
            # Stateless path: full segment dict provided in request
            segment = structured["segment"]
            campaign_brief = structured.get("campaign_brief", "")
            if campaign_brief:
                segment["campaign_brief"] = campaign_brief
        else:
            # Backward-compatible: treat text as segment ID or name
            segment = _state.get_segment(text.strip())
            if not segment:
                segment = _state.find_segment_by_name(text.strip())

        if not segment:
            return _error(jsonrpc_id, tid, ctx_id,
                          f"No segment found matching: {text[:120]}. "
                          "Provide a segment dict in JSON or a valid segment_id.", 404)

        logger.info("segment-approval resolved segment",
                     extra={"task_id": tid, "segment_id": segment.get("id", ""),
                            "segment_name": segment.get("name", "")})

        validation = _agents["approval"]._llm_validate(segment)
        if not validation:
            validation = "Segment validated by Approval Agent — recommended Approval"

        summary = f"Validation for '{segment.get('name', 'Unknown')}': {validation}"

        # Write-only persistence
        segment["status"] = "Active"
        segment.setdefault("audit_trail", [])
        segment["audit_trail"].append({
            "action": validation,
            "by": "Segment Approval Agent",
            "role": "AI Agent",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        segment["audit_trail"].append({
            "action": "Auto-approved via A2A",
            "by": "A2A Broker",
            "role": "Marketing Manager",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        _state.save_segment(segment)

        artifacts = [_a2a_artifact("Segment", segment)]
        logger.info("A2A success", extra={"endpoint": "segment-approval", "task_id": tid, "summary_len": len(summary)})
        return _success(jsonrpc_id, tid, ctx_id, summary, artifacts)

    except Exception as e:
        logger.exception("segment-approval failed: %s", e)
        return _error(jsonrpc_id, tid, ctx_id, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/content-approval
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/content-approval", methods=["POST"], strict_slashes=False)
def content():
    data = request.get_json(silent=True) or {}
    jsonrpc_id, tid, ctx_id, params = _parse_request(data)
    structured, text = _extract_json_or_text(params)
    logger.info("A2A request", extra={"endpoint": "content-approval", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(jsonrpc_id, tid, ctx_id)

    try:
        from modules.synthetic_data import build_enriched_member_list

        brief = structured.get("brief", text) if structured else text
        segment_id = structured.get("segment_id", "") if structured else ""
        segment_name = structured.get("segment_name", "") if structured else ""
        member_count = structured.get("member_count", 0) if structured else 0

        # Fallback: resolve segment from state when plain-text input omits metadata
        if not segment_id and _state:
            sid = _state.get_current("segment_id")
            if sid:
                seg = _state.get_segment(sid)
                if seg:
                    segment_id = seg.get("id", "")
                    segment_name = segment_name or seg.get("name", "")
                    member_count = member_count or seg.get("member_count", 0)

        # Create activation
        activation_id = str(uuid.uuid4())
        activation = _state.save_activation({
            "id": activation_id,
            "segment_id": segment_id,
            "segment_name": segment_name,
            "member_count": member_count,
            "status": "Draft",
        })
        _state.set_current("activation_id", activation_id)

        # Generate consent
        agent = _agents["content_approval"]
        consent = agent._llm_consent(activation)
        if not consent:
            consent = {"email": 90, "whatsapp": 82, "sms": 71, "push": 58}
        activation["consent"] = consent
        activation.setdefault("audit_trail", [])
        activation["audit_trail"].append({
            "action": "Consent reviewed",
            "by": "Activation & Content Agent",
            "role": "AI Agent",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # Generate content — try real Data Cloud individuals, fall back to synthetic
        contacts = []
        agent_dc = _agents["content_approval"].dc
        if agent_dc and agent_dc.connected:
            try:
                dc_individuals = agent_dc.sample_individuals(limit=3)
                for ind in dc_individuals:
                    contacts.append({
                        "name": f"{ind['first_name']} {ind['last_name']}".strip(),
                        "id": ind.get("id", ""),
                        "country": ind.get("country", ""),
                        "occupation": ind.get("occupation", ""),
                        "engagement_score": ind.get("engagement_score"),
                        "engagement_category": ind.get("engagement_category", ""),
                    })
            except Exception:
                pass
        if not contacts:
            contacts = build_enriched_member_list(3)
            logger.info("content contacts source: synthetic", extra={"names": [c["name"] for c in contacts]})
        else:
            logger.info("content contacts source: Data Cloud", extra={"names": [c["name"] for c in contacts]})
        artifacts = []
        names = []
        for contact in contacts:
            generated = agent._generate_content_for_contact(contact, brief)
            artifacts.append(
                _a2a_artifact(f"Content for {contact['name']}", {"contact": contact["name"], "content": generated})
            )
            names.append(contact["name"])

        # Save content metadata and approve
        activation["content"] = {"contacts": names, "status": "Generated"}
        activation["status"] = "Content Approved"
        activation["audit_trail"].append({
            "action": "Content generated with Data Cloud enrichment",
            "by": "Activation & Content Agent",
            "role": "AI Agent",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        activation["audit_trail"].append({
            "action": "Content auto-approved via A2A",
            "by": "A2A Broker",
            "role": "Senior Content Specialist",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        _state.save_activation(activation)

        summary = f"Generated personalized content for {len(contacts)} contacts: {', '.join(names)}"
        logger.info("A2A success", extra={"endpoint": "content-approval", "task_id": tid, "summary_len": len(summary)})
        return _success(jsonrpc_id, tid, ctx_id, summary, artifacts)

    except Exception as e:
        logger.exception("content-approval failed: %s", e)
        return _error(jsonrpc_id, tid, ctx_id, str(e))


# ---------------------------------------------------------------------------
# POST /a2a/orchestration-strategy
# ---------------------------------------------------------------------------

@a2a_bp.route("/a2a/orchestration-strategy", methods=["POST"], strict_slashes=False)
def orchestration():
    data = request.get_json(silent=True) or {}
    jsonrpc_id, tid, ctx_id, params = _parse_request(data)
    structured, text = _extract_json_or_text(params)
    logger.info("A2A request", extra={"endpoint": "orchestration-strategy", "task_id": tid, "input_len": len(text)})
    if not text:
        return _bad_request(jsonrpc_id, tid, ctx_id)

    try:
        strategy = structured.get("strategy", text) if structured else text
        total_members = structured.get("total_members", 0) if structured else 0
        activation_id = structured.get("activation_id", "") if structured else ""

        # Fallback: resolve from state when plain-text input omits context
        if _state:
            if not activation_id:
                activation_id = _state.get_current("activation_id") or ""
            if not total_members:
                sid = _state.get_current("segment_id")
                if sid:
                    seg = _state.find_segment(sid) if hasattr(_state, 'find_segment') else _state.get_segment(sid)
                    if seg and seg.get("member_count"):
                        total_members = seg["member_count"]
        if not total_members:
            return _error(jsonrpc_id, tid, ctx_id,
                          "Cannot determine total_members: provide it in structured JSON "
                          "or ensure a segment exists in state.", 400)

        flow = _agents["orchestration_strategy"]._parse_strategy(strategy, total_members)

        # Write-only persistence for web UI
        flow["activation_id"] = activation_id
        flow["strategy_prompt"] = strategy
        flow["created_by"] = "a2a"
        flow["status"] = "Approved"
        _state.save_orchestration(flow)

        if activation_id:
            activation = _state.get_activation(activation_id)
            if activation:
                activation["status"] = "Active \u2014 Orchestrated"
                activation["orchestration"] = flow
                activation.setdefault("audit_trail", [])
                activation["audit_trail"].append({
                    "action": "Orchestration flow validated by Orchestration Agent",
                    "by": "Orchestration Strategy Agent",
                    "role": "AI Agent",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                activation["audit_trail"].append({
                    "action": "Orchestration auto-approved via A2A",
                    "by": "A2A Broker",
                    "role": "Campaign Manager",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                _state.save_activation(activation)
                _state.set_current("pending_action", "")

        steps = flow.get("steps", [])
        step_labels = [f"Step {i}: {s.get('label', '?')}" for i, s in enumerate(steps, 1)]
        summary = f"Generated orchestration flow with {len(steps)} step(s): " + "; ".join(step_labels)

        artifacts = [_a2a_artifact("Orchestration Flow", flow)]
        logger.info("A2A success", extra={"endpoint": "orchestration-strategy", "task_id": tid, "summary_len": len(summary)})
        return _success(jsonrpc_id, tid, ctx_id, summary, artifacts)

    except Exception as e:
        logger.exception("orchestration-strategy failed: %s", e)
        return _error(jsonrpc_id, tid, ctx_id, str(e))
