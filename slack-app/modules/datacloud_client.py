"""
Data Cloud Client — queries the Salesforce Data Cloud SQL API via the
sftutor org REST endpoint.  Uses the simple-salesforce session for auth.
All results are cached in-memory with a configurable TTL.
"""

import logging
import re
import time
from typing import Any

logger = logging.getLogger(__name__)

CACHE_TTL = 300  # 5 minutes

# ── Table names ──────────────────────────────────────────────────────
INDIVIDUAL = "ssot__Individual__dlm"
EMAIL_CP = "ssot__ContactPointEmail__dlm"
PHONE_CP = "ssot__ContactPointPhone__dlm"
ADDRESS_CP = "ssot__ContactPointAddress__dlm"
ACCOUNT = "ssot__Account__dlm"
SALES_ORDER = "ssot__SalesOrder__dlm"
SALES_ORDER_PRODUCT = "ssot__SalesOrderProduct__dlm"
PRODUCT = "ssot__Product__dlm"

# ── Field-to-column mapping for segment rules ────────────────────────
RULE_FIELD_MAP = {
    "loyalty tier": "Engagement_Category__c",
    "engagement score": "Engagement_Score__c",
    "engagement category": "Engagement_Category__c",
    "country": "ssot__ResidenceCountryName__c",
    "income": "ssot__YearlyIncome__c",
    "occupation": "ssot__Occupation__c",
    "age group": "ssot__BirthDate__c",
    "status": "ssot__IsAnonymous__c",
    "churn risk": "Engagement_Score__c",
    "last purchase": None,
    "lifetime value": "ssot__NetWorth__c",
    "preferred channel": None,
    "purchase intent": "Engagement_Score__c",
    "case status": None,
    "sentiment": None,
}

# ── Pivot configurations (field -> label) ────────────────────────────
PIVOT_FIELDS = {
    "Engagement Category": "Engagement_Category__c",
    "Country": "ssot__ResidenceCountryName__c",
    "Income Range": "ssot__YearlyIncomeRangeId__c",
    "Occupation": "ssot__Occupation__c",
}


def _sanitize(value: str) -> str:
    """Strip anything that isn't alphanumeric, spaces, dots, underscores, or hyphens."""
    return re.sub(r"[^a-zA-Z0-9 _.@\-]", "", str(value))


class DataCloudClient:
    """Thin wrapper over the Data Cloud SQL API (via simple-salesforce REST)."""

    def __init__(self, sf_client=None):
        self._sf = sf_client
        self._cache: dict[str, tuple[float, Any]] = {}

    @property
    def connected(self) -> bool:
        return self._sf is not None and self._sf.is_connected()

    # ── raw query ────────────────────────────────────────────────────
    def query(self, sql: str, *, cache_key: str | None = None) -> list[dict]:
        if cache_key:
            hit = self._cache.get(cache_key)
            if hit and (time.time() - hit[0]) < CACHE_TTL:
                return hit[1]

        if not self.connected:
            logger.warning("DataCloudClient: not connected to Salesforce")
            return []

        try:
            resp = self._sf.sf.restful(
                "ssot/query",
                method="POST",
                json={"sql": sql},
            )
            rows = resp.get("data", []) if isinstance(resp, dict) else []
            if cache_key:
                self._cache[cache_key] = (time.time(), rows)
            return rows
        except Exception as e:
            logger.exception("Data Cloud query failed: %s — SQL: %.200s", e, sql)
            return []

    def invalidate_cache(self, prefix: str = ""):
        if prefix:
            self._cache = {k: v for k, v in self._cache.items() if not k.startswith(prefix)}
        else:
            self._cache.clear()

    # ── high-level helpers ───────────────────────────────────────────
    def get_population_stats(self) -> dict:
        """High-level stats for grounding: total individuals, top countries, engagement distribution."""
        stats: dict[str, Any] = {}

        rows = self.query(
            f"SELECT COUNT(*) AS cnt FROM {INDIVIDUAL}",
            cache_key="pop_total",
        )
        stats["total_individuals"] = rows[0]["cnt"] if rows else 0

        rows = self.query(
            f"SELECT ssot__ResidenceCountryName__c AS country, COUNT(*) AS cnt "
            f"FROM {INDIVIDUAL} "
            f"WHERE ssot__ResidenceCountryName__c IS NOT NULL "
            f"GROUP BY ssot__ResidenceCountryName__c ORDER BY cnt DESC LIMIT 10",
            cache_key="pop_top_countries",
        )
        stats["top_countries"] = [{"country": r["country"], "count": r["cnt"]} for r in rows]

        rows = self.query(
            f"SELECT Engagement_Category__c AS cat, COUNT(*) AS cnt "
            f"FROM {INDIVIDUAL} "
            f"WHERE Engagement_Category__c IS NOT NULL "
            f"GROUP BY Engagement_Category__c ORDER BY cnt DESC",
            cache_key="pop_engagement_dist",
        )
        stats["engagement_distribution"] = [{"category": r["cat"], "count": r["cnt"]} for r in rows]

        rows = self.query(
            f"SELECT COUNT(*) AS cnt FROM {EMAIL_CP}",
            cache_key="pop_email_count",
        )
        stats["email_contacts"] = rows[0]["cnt"] if rows else 0

        rows = self.query(
            f"SELECT COUNT(*) AS cnt FROM {PHONE_CP}",
            cache_key="pop_phone_count",
        )
        stats["phone_contacts"] = rows[0]["cnt"] if rows else 0

        rows = self.query(
            f"SELECT COUNT(*) AS cnt FROM {SALES_ORDER}",
            cache_key="pop_orders",
        )
        stats["total_orders"] = rows[0]["cnt"] if rows else 0

        return stats

    def get_segment_population_count(self, rules: dict) -> int | None:
        """Translate segment rules into a WHERE clause and COUNT from Individual."""
        where = self._rules_to_where(rules)
        sql = f"SELECT COUNT(*) AS cnt FROM {INDIVIDUAL}"
        if where:
            sql += f" WHERE {where}"
        rows = self.query(sql)
        return rows[0]["cnt"] if rows else None

    def get_aggregate_pivots(self, pivot_field_label: str, rules: dict | None = None) -> dict[str, int]:
        """Run a GROUP BY on a pivot field, optionally filtered by segment rules."""
        col = PIVOT_FIELDS.get(pivot_field_label)
        if not col:
            return {}
        where = self._rules_to_where(rules) if rules else ""
        sql = (
            f"SELECT {col} AS val, COUNT(*) AS cnt FROM {INDIVIDUAL} "
            f"WHERE {col} IS NOT NULL"
        )
        if where:
            sql += f" AND ({where})"
        sql += f" GROUP BY {col} ORDER BY cnt DESC LIMIT 15"
        rows = self.query(sql, cache_key=f"pivot_{pivot_field_label}_{hash(where) if where else 'all'}")
        return {r["val"]: r["cnt"] for r in rows if r.get("val")}

    def get_channel_reach(self, rules: dict | None = None) -> dict:
        """Count individuals who have email, phone, or both contact points."""
        email_count = self.query(
            f"SELECT COUNT(DISTINCT KQ_PartyId__c) AS cnt FROM {EMAIL_CP}",
            cache_key="reach_email",
        )
        phone_count = self.query(
            f"SELECT COUNT(DISTINCT KQ_PartyId__c) AS cnt FROM {PHONE_CP}",
            cache_key="reach_phone",
        )
        sms_count = self.query(
            f"SELECT COUNT(DISTINCT KQ_PartyId__c) AS cnt FROM {PHONE_CP} "
            f"WHERE ssot__IsSMSCapable__c = true",
            cache_key="reach_sms",
        )
        return {
            "email": email_count[0]["cnt"] if email_count else 0,
            "phone": phone_count[0]["cnt"] if phone_count else 0,
            "sms": sms_count[0]["cnt"] if sms_count else 0,
        }

    def sample_individuals(self, rules: dict | None = None, limit: int = 10) -> list[dict]:
        """Fetch sample individuals, optionally filtered by rules."""
        where = self._rules_to_where(rules) if rules else ""
        sql = (
            f"SELECT ssot__Id__c, ssot__FirstName__c, ssot__LastName__c, "
            f"ssot__ResidenceCountryName__c, Engagement_Score__c, "
            f"Engagement_Category__c, ssot__Occupation__c "
            f"FROM {INDIVIDUAL}"
        )
        if where:
            sql += f" WHERE {where}"
        sql += f" LIMIT {min(limit, 50)}"
        rows = self.query(sql)
        return [
            {
                "id": r.get("ssot__Id__c", ""),
                "first_name": r.get("ssot__FirstName__c", ""),
                "last_name": r.get("ssot__LastName__c", ""),
                "country": r.get("ssot__ResidenceCountryName__c", ""),
                "engagement_score": r.get("Engagement_Score__c"),
                "engagement_category": r.get("Engagement_Category__c", ""),
                "occupation": r.get("ssot__Occupation__c", ""),
            }
            for r in rows
        ]

    def get_individual_profile(self, individual_id: str) -> dict:
        """Full profile: individual + email + phone + address."""
        safe_id = _sanitize(individual_id)
        profile: dict[str, Any] = {}

        rows = self.query(
            f"SELECT * FROM {INDIVIDUAL} WHERE ssot__Id__c = '{safe_id}' LIMIT 1",
        )
        if rows:
            profile["individual"] = rows[0]

        rows = self.query(
            f"SELECT ssot__EmailAddress__c FROM {EMAIL_CP} "
            f"WHERE KQ_PartyId__c = '{safe_id}' LIMIT 5",
        )
        profile["emails"] = [r.get("ssot__EmailAddress__c") for r in rows if r.get("ssot__EmailAddress__c")]

        rows = self.query(
            f"SELECT ssot__TelephoneNumber__c, ssot__IsSMSCapable__c "
            f"FROM {PHONE_CP} WHERE KQ_PartyId__c = '{safe_id}' LIMIT 5",
        )
        profile["phones"] = [
            {"number": r.get("ssot__TelephoneNumber__c"), "sms": r.get("ssot__IsSMSCapable__c")}
            for r in rows
        ]

        return profile

    def get_purchase_history(self, individual_id: str, limit: int = 10) -> list[dict]:
        """Recent orders for an individual."""
        safe_id = _sanitize(individual_id)
        rows = self.query(
            f"SELECT ssot__Id__c, ssot__PurchaseOrderDate__c, "
            f"ssot__TotalWithTaxDeliveryAdjDistAmount__c "
            f"FROM {SALES_ORDER} WHERE ssot__BillToAccountId__c = '{safe_id}' "
            f"ORDER BY ssot__PurchaseOrderDate__c DESC LIMIT {min(limit, 50)}",
        )
        return [
            {
                "order_id": r.get("ssot__Id__c"),
                "date": r.get("ssot__PurchaseOrderDate__c"),
                "amount": r.get("ssot__TotalWithTaxDeliveryAdjDistAmount__c"),
            }
            for r in rows
        ]

    def format_stats_for_context(self, stats: dict) -> str:
        """Format population stats into a readable string for LLM grounding."""
        lines = [
            f"Total Individuals in Data Cloud: {stats.get('total_individuals', 0):,}",
            f"Total Email Contact Points: {stats.get('email_contacts', 0):,}",
            f"Total Phone Contact Points: {stats.get('phone_contacts', 0):,}",
            f"Total Sales Orders: {stats.get('total_orders', 0):,}",
        ]
        if stats.get("top_countries"):
            lines.append("Top Countries by Individual Count:")
            for c in stats["top_countries"][:5]:
                lines.append(f"  - {c['country']}: {c['count']:,}")
        if stats.get("engagement_distribution"):
            lines.append("Engagement Category Distribution:")
            for e in stats["engagement_distribution"]:
                lines.append(f"  - {e['category']}: {e['count']:,}")
        return "\n".join(lines)

    # ── internal ─────────────────────────────────────────────────────
    def _rules_to_where(self, rules: dict | None) -> str:
        """Best-effort translation of segment rules to SQL WHERE clauses."""
        if not rules:
            return ""
        clauses = []
        for rule in rules.get("inclusion", []):
            clause = self._rule_to_clause(rule)
            if clause:
                clauses.append(clause)
        # exclusion: NOT (...)
        for rule in rules.get("exclusion", []):
            clause = self._rule_to_clause(rule)
            if clause:
                clauses.append(f"NOT ({clause})")
        return " AND ".join(clauses)

    def _rule_to_clause(self, rule: dict) -> str | None:
        field_label = (rule.get("field") or "").lower().strip()
        col = RULE_FIELD_MAP.get(field_label)
        if not col:
            return None
        op = rule.get("operator", ">=").strip()
        val = _sanitize(str(rule.get("value", "")))
        if not val:
            return None

        if op.upper() == "IN":
            parts = [f"'{v.strip()}'" for v in val.split(",") if v.strip()]
            return f"{col} IN ({', '.join(parts)})" if parts else None
        if val.replace(".", "").replace("-", "").isdigit():
            return f"{col} {op} {val}"
        return f"{col} {op} '{val}'"
