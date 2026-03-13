"""
In-memory + file-backed state store for campaigns, segments, activations, orchestrations.
Persists to data/ directory as JSON for demo durability across restarts.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _ensure_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load(name: str) -> dict:
    _ensure_dir()
    path = DATA_DIR / f"{name}.json"
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return {}


def _save(name: str, data: dict):
    _ensure_dir()
    path = DATA_DIR / f"{name}.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


class StateStore:
    """Holds all workflow state and persists to disk."""

    def __init__(self):
        self._campaigns = _load("campaigns")
        self._segments = _load("segments")
        self._activations = _load("activations")
        self._orchestrations = _load("orchestrations")
        self._channel_roles: dict[str, str] = _load("channel_roles")
        self._current: dict[str, str] = _load("current")

    # -- channel roles ---------------------------------------------------
    def set_channel_role(self, channel_id: str, role: str):
        self._channel_roles[channel_id] = role
        _save("channel_roles", self._channel_roles)

    def get_channel_role(self, channel_id: str) -> str:
        return self._channel_roles.get(channel_id, "campaign")

    # -- current pointers ------------------------------------------------
    def set_current(self, key: str, value: str):
        self._current[key] = value
        _save("current", self._current)

    def get_current(self, key: str) -> str | None:
        return self._current.get(key)

    # -- campaigns -------------------------------------------------------
    def save_campaign(self, data: dict) -> dict:
        cid = data.get("id") or str(uuid.uuid4())
        data["id"] = cid
        data.setdefault("created_at", datetime.now().isoformat())
        data.setdefault("status", "Draft")
        data.setdefault("audit_trail", [])
        data["audit_trail"].append({"action": "Created", "timestamp": datetime.now().isoformat()})
        self._campaigns[cid] = data
        _save("campaigns", self._campaigns)
        return data

    def get_campaign(self, campaign_id: str) -> dict | None:
        return self._campaigns.get(campaign_id)

    # -- segments --------------------------------------------------------
    def save_segment(self, data: dict) -> dict:
        sid = data.get("id") or str(uuid.uuid4())
        data["id"] = sid
        existing = self._segments.get(sid)
        if existing and not data.get("member_count"):
            data["member_count"] = existing.get("member_count", 0)
        data.setdefault("created_at", datetime.now().isoformat())
        data.setdefault("status", "Draft")
        data.setdefault("member_count", 14592)
        data.setdefault("audit_trail", [])
        self._segments[sid] = data
        _save("segments", self._segments)
        return data

    def get_segment(self, segment_id: str) -> dict | None:
        return self._segments.get(segment_id)

    def find_segment(self, segment_id: str) -> dict | None:
        """Find a segment by id, then fall back to current pointer."""
        seg = self._segments.get(segment_id)
        if seg:
            return seg
        current_id = self._current.get("segment_id")
        if current_id:
            seg = self._segments.get(current_id)
            if seg:
                return seg
        return None

    def find_segment_by_name(self, name: str) -> dict | None:
        """Find a segment whose name best matches the given text."""
        if not name or not self._segments:
            return None
        name_lower = name.lower().strip()
        # Exact match first
        for seg in self._segments.values():
            if seg.get("name", "").lower().strip() == name_lower:
                return seg
        # Substring: segment name appears in text, or text appears in segment name
        best, best_len = None, 0
        for seg in self._segments.values():
            seg_name = seg.get("name", "").lower().strip()
            if not seg_name:
                continue
            if seg_name in name_lower or name_lower in seg_name:
                if len(seg_name) > best_len:
                    best, best_len = seg, len(seg_name)
        return best

    def list_segments(self) -> list[dict]:
        return list(self._segments.values())

    def get_segment_overlap(
        self,
        segment_id: str,
        rule_count: int = 0,
        member_count: int | None = None,
    ) -> list[dict]:
        """Return simulated overlap data between this segment and all other segments.

        ``rule_count`` and ``member_count`` allow the frontend to pass the
        *current* state of the segment-in-progress so the percentages shift
        as the marketer adds/removes rules and the audience shrinks.
        """
        segment = self.get_segment(segment_id)
        if not segment:
            return []

        seg_count = member_count if member_count and member_count > 0 else segment.get("member_count", 14592)
        if rule_count <= 0:
            rules = segment.get("rules", {})
            rule_count = len(rules.get("inclusion", [])) + len(rules.get("exclusion", []))

        DEMO_SEGMENTS = [
            {"name": "Holiday Shoppers 2025", "member_count": 18420, "base_pct": 72},
            {"name": "Premium Loyalty Members", "member_count": 9850, "base_pct": 58},
            {"name": "Email Engaged Users", "member_count": 22100, "base_pct": 34},
            {"name": "High Intent Browsers", "member_count": 11300, "base_pct": 47},
            {"name": "Churn Prevention Q4", "member_count": 7600, "base_pct": 19},
        ]

        SPREAD_ANCHORS = [73, 51, 36, 22, 62, 44, 15, 55, 28, 68]

        other_segments = [s for s in self._segments.values() if s.get("id") != segment_id]
        seen_names: dict[str, dict] = {}
        for idx, other in enumerate(other_segments):
            name = other.get("name", "Unknown Segment")
            if not name or name.strip().rstrip(":") in ("Segment for", ""):
                continue
            h = int(hashlib.md5(f"{segment_id}{other['id']}".encode()).hexdigest(), 16)
            anchor = SPREAD_ANCHORS[idx % len(SPREAD_ANCHORS)]
            jitter = ((h >> 4) % 13) - 6
            base_pct = max(8, min(82, anchor + jitter))

            rule_penalty = rule_count * (3 + ((h >> 8) % 5))
            base_pct = max(5, base_pct - rule_penalty)

            size_ratio = seg_count / 14592.0
            if size_ratio < 1.0:
                base_pct = max(5, int(base_pct * (0.6 + 0.4 * size_ratio)))

            shared = int(seg_count * base_pct / 100)
            entry = {
                "id": other["id"],
                "name": name,
                "member_count": other.get("member_count", 0),
                "overlap_pct": base_pct,
                "shared_members": shared,
            }
            if name not in seen_names or base_pct > seen_names[name]["overlap_pct"]:
                seen_names[name] = entry

        results = list(seen_names.values())

        for demo in DEMO_SEGMENTS:
            if not any(r["name"] == demo["name"] for r in results):
                base_pct = demo["base_pct"]
                h = int(hashlib.md5(f"{segment_id}{demo['name']}".encode()).hexdigest(), 16)
                rule_penalty = rule_count * (2 + ((h >> 8) % 4))
                adj_pct = max(5, base_pct - rule_penalty)

                size_ratio = seg_count / 14592.0
                if size_ratio < 1.0:
                    adj_pct = max(5, int(adj_pct * (0.6 + 0.4 * size_ratio)))

                shared = int(seg_count * adj_pct / 100)
                results.append({
                    "name": demo["name"],
                    "member_count": demo["member_count"],
                    "overlap_pct": adj_pct,
                    "shared_members": shared,
                })

        results.sort(key=lambda x: x["overlap_pct"], reverse=True)
        return results[:6]

    def get_segment_analytics(self, segment_id: str) -> dict:
        """Return synthetic analytics for a segment."""
        segment = self.get_segment(segment_id)
        if not segment:
            return {}
        return {
            "total_members": segment.get("member_count", 0),
            "pivots": {
                "purchase_intent": {"High": 35, "Medium": 40, "Low": 25},
                "loyalty_tier": {"Gold": 20, "Silver": 45, "Bronze": 35},
                "channel_preference": {"Email": 30, "WhatsApp": 25, "SMS": 20, "Push": 15, "Web": 10},
                "churn_risk": {"Low": 50, "Medium": 30, "High": 20},
            },
        }

    # -- activations -----------------------------------------------------
    def save_activation(self, data: dict) -> dict:
        aid = data.get("id") or str(uuid.uuid4())
        data["id"] = aid
        data.setdefault("created_at", datetime.now().isoformat())
        data.setdefault("status", "Draft")
        data.setdefault("audit_trail", [])
        self._activations[aid] = data
        _save("activations", self._activations)
        return data

    def get_activation(self, activation_id: str) -> dict | None:
        return self._activations.get(activation_id)

    # -- orchestrations --------------------------------------------------
    def save_orchestration(self, data: dict) -> dict:
        oid = data.get("activation_id") or str(uuid.uuid4())
        data["activation_id"] = oid
        data.setdefault("created_at", datetime.now().isoformat())
        data.setdefault("status", "Draft")
        self._orchestrations[oid] = data
        _save("orchestrations", self._orchestrations)
        return data

    def get_orchestration(self, activation_id: str) -> dict | None:
        return self._orchestrations.get(activation_id)
