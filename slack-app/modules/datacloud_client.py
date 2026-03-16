"""
Data Cloud Client — queries the Salesforce Data Cloud SQL API via the
sftutor org REST endpoint.  Uses the simple-salesforce session for auth.
All results are cached in-memory with a configurable TTL.

Covers Standard DMOs, Engagement DMOs, and Calculated Insight Objects (CIOs)
from the Channel Affinity project.
"""
from __future__ import annotations

import logging
import re
import time
from typing import Any

logger = logging.getLogger(__name__)

CACHE_TTL = 300  # 5 minutes

# ── Standard DMO Tables ──────────────────────────────────────────────
INDIVIDUAL = "ssot__Individual__dlm"
EMAIL_CP = "ssot__ContactPointEmail__dlm"
PHONE_CP = "ssot__ContactPointPhone__dlm"
ADDRESS_CP = "ssot__ContactPointAddress__dlm"
CONTACT_APP = "ssot__ContactPointApp__dlm"
ACCOUNT = "ssot__Account__dlm"
SALES_ORDER = "ssot__SalesOrder__dlm"
SALES_ORDER_PRODUCT = "ssot__SalesOrderProduct__dlm"
PRODUCT = "ssot__Product__dlm"
GOODS_PRODUCT = "ssot__GoodsProduct__dlm"

# ── Engagement DMO Tables ────────────────────────────────────────────
EMAIL_ENGAGEMENT = "ssot__EmailEngagement__dlm"
MESSAGE_ENGAGEMENT = "ssot__MessageEngagement__dlm"
WEBSITE_ENGAGEMENT = "ssot__WebsiteEngagement__dlm"
DEVICE_APP_ENGAGEMENT = "ssot__DeviceApplicationEngagement__dlm"
PRODUCT_BROWSE = "ssot__ProductBrowseEngagement__dlm"
SHOPPING_CART = "ssot__ShoppingCartEngagement__dlm"
ENGAGEMENT_TOPIC = "ssot__EngagementTopic__dlm"

# ── Calculated Insight Objects (ML-derived / Channel Affinity) ───────
CIO_CONTACT_ENGAGEMENT = "Contact_Engagement_Score__cio"
CIO_ACCOUNT_ENGAGEMENT = "Account_Engagement_Score__cio"
CIO_ACCOUNT_FIT = "Account_Fit_Score__cio"
CIO_ATTRITION_RISK = "Account_Interactions_Score_and_Level__cio"
CIO_AVG_ORDER = "avg_order_amount_by_individual__cio"
CIO_AVG_INSIGHTS = "avg_calculated_Insights__cio"
CIO_BROWSE_CATEGORY = "BrowseCountByCategory__cio"
CIO_EMAIL_TOTAL = "Account_Total_Email_Engagement__cio"
CIO_CUSTOMER_CASES = "Customer_Cases__cio"
CIO_CUSTOMER_360 = "Customer_360_Insight__cio"
CIO_EMAIL_ENGAGEMENT = "CI_On_Email_Engagement1__cio"

# ── Field-to-column mapping for segment rules ────────────────────────
RULE_FIELD_MAP = {
    "loyalty tier": "Engagement_Category__c",
    "engagement score": "Engagement_Score__c",
    "engagement category": "Engagement_Category__c",
    "country": "ssot__ResidenceCountryName__c",
    "state": "ssot__ResidenceStateProvinceName__c",
    "city": "ssot__ResidenceCityName__c",
    "income range": "ssot__YearlyIncomeRangeId__c",
    "occupation": "ssot__Occupation__c",
    "age group": None,  # BirthDate is timestamptz; LLM generates age ranges, not dates
    "gender": "ssot__GenderName__c",
    "industry": "ssot__IndustryName__c",
    "status": "ssot__IsAnonymous__c",
    "churn risk": "Engagement_Score__c",
    "last purchase": None,
    "product category": None,
    "case status": None,
}

# ── Pivot configurations (field -> label) ────────────────────────────
PIVOT_FIELDS = {
    "Engagement Category": "Engagement_Category__c",
    "Country": "ssot__ResidenceCountryName__c",
    "Income Range": "ssot__YearlyIncomeRangeId__c",
    "Occupation": "ssot__Occupation__c",
}


def _sanitize(value: str) -> str:
    """Strip anything that isn't alphanumeric, spaces, dots, underscores, hyphens, or commas."""
    return re.sub(r"[^a-zA-Z0-9 _.@,\-]", "", str(value))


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

    # ══════════════════════════════════════════════════════════════════
    # HIGH-LEVEL HELPERS — Population & Demographics
    # ══════════════════════════════════════════════════════════════════

    def get_population_stats(self) -> dict:
        """High-level stats for grounding: total individuals, countries, engagement, channels."""
        stats: dict[str, Any] = {}

        rows = self.query(f"SELECT COUNT(*) AS cnt FROM {INDIVIDUAL}", cache_key="pop_total")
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

        rows = self.query(f"SELECT COUNT(*) AS cnt FROM {EMAIL_CP}", cache_key="pop_email_count")
        stats["email_contacts"] = rows[0]["cnt"] if rows else 0

        rows = self.query(f"SELECT COUNT(*) AS cnt FROM {PHONE_CP}", cache_key="pop_phone_count")
        stats["phone_contacts"] = rows[0]["cnt"] if rows else 0

        rows = self.query(f"SELECT COUNT(*) AS cnt FROM {SALES_ORDER}", cache_key="pop_orders")
        stats["total_orders"] = rows[0]["cnt"] if rows else 0

        return stats

    def get_segment_population_count(self, rules: dict) -> int | None:
        where = self._rules_to_where(rules)
        sql = f"SELECT COUNT(*) AS cnt FROM {INDIVIDUAL}"
        if where:
            sql += f" WHERE {where}"
        logger.info("segment_population SQL: %s", sql)
        rows = self.query(sql)
        count = rows[0]["cnt"] if rows else None
        logger.info("segment_population result: %s", count)
        return count

    def get_aggregate_pivots(self, pivot_field_label: str, rules: dict | None = None) -> dict[str, int]:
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

    # ══════════════════════════════════════════════════════════════════
    # CHANNEL AFFINITY — Engagement Analytics
    # ══════════════════════════════════════════════════════════════════

    def get_channel_reach(self, rules: dict | None = None) -> dict:
        """Count individuals who have email, phone, or SMS contact points."""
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
            f"WHERE ssot__IsSMSCapable__c = 'true'",
            cache_key="reach_sms",
        )
        return {
            "email": email_count[0]["cnt"] if email_count else 0,
            "phone": phone_count[0]["cnt"] if phone_count else 0,
            "sms": sms_count[0]["cnt"] if sms_count else 0,
        }

    def get_channel_engagement_summary(self) -> dict:
        """Aggregate engagement counts across all channels for Channel Affinity grounding."""
        summary: dict[str, Any] = {}

        # Email engagement by action type
        rows = self.query(
            f"SELECT ssot__EngagementChannelActionId__c AS action, COUNT(*) AS cnt "
            f"FROM {EMAIL_ENGAGEMENT} "
            f"GROUP BY ssot__EngagementChannelActionId__c ORDER BY cnt DESC LIMIT 10",
            cache_key="ch_email_actions",
        )
        summary["email_actions"] = {r["action"]: r["cnt"] for r in rows if r.get("action")}

        # Total engagement volumes per channel
        for label, table, key in [
            ("email", EMAIL_ENGAGEMENT, "ch_email_total"),
            ("website", WEBSITE_ENGAGEMENT, "ch_web_total"),
            ("message", MESSAGE_ENGAGEMENT, "ch_msg_total"),
            ("mobile_app", DEVICE_APP_ENGAGEMENT, "ch_app_total"),
            ("product_browse", PRODUCT_BROWSE, "ch_browse_total"),
            ("shopping_cart", SHOPPING_CART, "ch_cart_total"),
        ]:
            rows = self.query(f"SELECT COUNT(*) AS cnt FROM {table}", cache_key=key)
            summary[f"{label}_total"] = rows[0]["cnt"] if rows else 0

        return summary

    def get_email_engagement_by_individual(self, individual_id: str) -> dict:
        """Per-individual email engagement breakdown."""
        safe_id = _sanitize(individual_id)
        rows = self.query(
            f"SELECT ssot__EngagementChannelActionId__c AS action, COUNT(*) AS cnt "
            f"FROM {EMAIL_ENGAGEMENT} "
            f"WHERE KQ_IndividualId__c = '{safe_id}' "
            f"GROUP BY ssot__EngagementChannelActionId__c",
        )
        return {r["action"]: r["cnt"] for r in rows if r.get("action")}

    def get_website_engagement_count(self, individual_id: str | None = None) -> int:
        """Website engagement count, optionally for a specific individual."""
        if individual_id:
            safe_id = _sanitize(individual_id)
            rows = self.query(
                f"SELECT COUNT(*) AS cnt FROM {WEBSITE_ENGAGEMENT} "
                f"WHERE KQ_IndividualId__c = '{safe_id}'"
            )
        else:
            rows = self.query(
                f"SELECT COUNT(*) AS cnt FROM {WEBSITE_ENGAGEMENT}",
                cache_key="web_eng_total",
            )
        return rows[0]["cnt"] if rows else 0

    # ══════════════════════════════════════════════════════════════════
    # CHANNEL AFFINITY — Calculated Insight Objects (ML-derived)
    # ══════════════════════════════════════════════════════════════════

    def get_attrition_risk_summary(self) -> dict:
        """Churn/attrition risk distribution from Account_Interactions_Score_and_Level."""
        rows = self.query(
            f"SELECT risk_level__c AS risk, COUNT(*) AS cnt, "
            f"AVG(attrition_score__c) AS avg_score "
            f"FROM {CIO_ATTRITION_RISK} "
            f"GROUP BY risk_level__c",
            cache_key="cio_attrition_dist",
        )
        return {
            "distribution": {r["risk"]: r["cnt"] for r in rows if r.get("risk")},
            "avg_scores": {r["risk"]: round(r.get("avg_score", 0), 2) for r in rows if r.get("risk")},
        }

    def get_attrition_risk_for_account(self, account_id: str) -> dict | None:
        """Get attrition/churn risk for a specific account."""
        safe_id = _sanitize(account_id)
        rows = self.query(
            f"SELECT attrition_score__c, risk_level__c "
            f"FROM {CIO_ATTRITION_RISK} "
            f"WHERE account_id__c = '{safe_id}' LIMIT 1"
        )
        if rows:
            return {"attrition_score": rows[0].get("attrition_score__c"), "risk_level": rows[0].get("risk_level__c")}
        return None

    def get_account_engagement_scores(self, limit: int = 20) -> list[dict]:
        """Top engaged accounts from Account_Engagement_Score CIO."""
        rows = self.query(
            f"SELECT AccountId__c, Engagement_Score__c, Raw_Engagement_Score__c "
            f"FROM {CIO_ACCOUNT_ENGAGEMENT} "
            f"WHERE Engagement_Score__c > 0 "
            f"ORDER BY Engagement_Score__c DESC LIMIT {min(limit, 50)}",
            cache_key="cio_acct_eng_top",
        )
        return [
            {"account_id": r.get("AccountId__c"), "score": r.get("Engagement_Score__c"), "raw_score": r.get("Raw_Engagement_Score__c")}
            for r in rows
        ]

    def get_account_fit_scores(self, limit: int = 20) -> list[dict]:
        """Account Fit (Loyalty) scores from Account_Fit_Score CIO."""
        rows = self.query(
            f"SELECT AccountId__c, Fit_Score__c, Raw_Fit_Score__c "
            f"FROM {CIO_ACCOUNT_FIT} "
            f"WHERE Fit_Score__c > 0 "
            f"ORDER BY Fit_Score__c DESC LIMIT {min(limit, 50)}",
            cache_key="cio_acct_fit_top",
        )
        return [
            {"account_id": r.get("AccountId__c"), "fit_score": r.get("Fit_Score__c"), "raw_fit": r.get("Raw_Fit_Score__c")}
            for r in rows
        ]

    def get_account_fit_distribution(self) -> dict[str, int]:
        """Distribution of account fit scores in buckets."""
        rows = self.query(
            f"SELECT "
            f"CASE WHEN Fit_Score__c >= 80 THEN 'High' "
            f"WHEN Fit_Score__c >= 50 THEN 'Medium' "
            f"ELSE 'Low' END AS bucket, "
            f"COUNT(*) AS cnt "
            f"FROM {CIO_ACCOUNT_FIT} "
            f"GROUP BY bucket",
            cache_key="cio_fit_dist",
        )
        return {r["bucket"]: r["cnt"] for r in rows if r.get("bucket")}

    def get_avg_engagement_per_individual(self, limit: int = 20) -> list[dict]:
        """Average income and engagement count per individual."""
        rows = self.query(
            f"SELECT customer_unified_id__c, avg_income__c, count_of_engagement__c "
            f"FROM {CIO_AVG_INSIGHTS} "
            f"WHERE count_of_engagement__c > 0 "
            f"ORDER BY count_of_engagement__c DESC LIMIT {min(limit, 50)}",
            cache_key="cio_avg_eng",
        )
        return [
            {"id": r.get("customer_unified_id__c"), "avg_income": r.get("avg_income__c"), "engagement_count": r.get("count_of_engagement__c")}
            for r in rows
        ]

    def get_customer_cases_summary(self) -> dict:
        """Case status distribution from Customer_Cases CIO."""
        rows = self.query(
            f"SELECT casestatus__c AS status, COUNT(*) AS cnt "
            f"FROM {CIO_CUSTOMER_CASES} "
            f"GROUP BY casestatus__c ORDER BY cnt DESC LIMIT 10",
            cache_key="cio_cases_dist",
        )
        return {r["status"]: r["cnt"] for r in rows if r.get("status")}

    # ══════════════════════════════════════════════════════════════════
    # INDIVIDUAL PROFILE & SAMPLE
    # ══════════════════════════════════════════════════════════════════

    def sample_individuals(self, rules: dict | None = None, limit: int = 10) -> list[dict]:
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
        """Full profile: individual + email + phone + engagement stats."""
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

        # Email engagement summary
        email_eng = self.get_email_engagement_by_individual(safe_id)
        if email_eng:
            profile["email_engagement"] = email_eng

        # Website engagement count
        web_count = self.get_website_engagement_count(safe_id)
        if web_count:
            profile["website_engagements"] = web_count

        return profile

    def get_purchase_history(self, individual_id: str, limit: int = 10) -> list[dict]:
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

    # ══════════════════════════════════════════════════════════════════
    # FORMATTING — for LLM grounding context
    # ══════════════════════════════════════════════════════════════════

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

    def format_channel_affinity_context(self) -> str:
        """Build a comprehensive Channel Affinity context string for LLM grounding."""
        lines = []

        # Channel engagement volumes
        try:
            eng = self.get_channel_engagement_summary()
            lines.append("Channel Engagement Volumes (from Data Cloud):")
            for ch in ["email", "website", "message", "mobile_app", "product_browse", "shopping_cart"]:
                total = eng.get(f"{ch}_total", 0)
                if total:
                    lines.append(f"  - {ch.replace('_', ' ').title()}: {total:,} events")
            if eng.get("email_actions"):
                lines.append("  Email Actions Breakdown:")
                for action, cnt in list(eng["email_actions"].items())[:5]:
                    lines.append(f"    - {action}: {cnt:,}")
        except Exception:
            pass

        # Attrition/Churn risk
        try:
            risk = self.get_attrition_risk_summary()
            if risk.get("distribution"):
                lines.append("Attrition/Churn Risk Distribution:")
                for level, cnt in risk["distribution"].items():
                    avg = risk.get("avg_scores", {}).get(level, 0)
                    lines.append(f"  - {level}: {cnt:,} accounts (avg score: {avg})")
        except Exception:
            pass

        # Account Fit (Loyalty)
        try:
            fit = self.get_account_fit_distribution()
            if fit:
                lines.append("Account Fit (Loyalty) Score Distribution:")
                for bucket, cnt in fit.items():
                    lines.append(f"  - {bucket}: {cnt:,} accounts")
        except Exception:
            pass

        # Customer cases
        try:
            cases = self.get_customer_cases_summary()
            if cases:
                lines.append("Customer Case Status Distribution:")
                for status, cnt in list(cases.items())[:5]:
                    lines.append(f"  - {status}: {cnt:,}")
        except Exception:
            pass

        return "\n".join(lines)

    def format_full_grounding_context(self) -> str:
        """Combine population stats + channel affinity data for maximum grounding."""
        stats = self.get_population_stats()
        base = self.format_stats_for_context(stats)
        affinity = self.format_channel_affinity_context()

        # Channel reach
        try:
            reach = self.get_channel_reach()
            reach_text = (
                f"\nChannel Reach (Contact Points):\n"
                f"  - Email: {reach.get('email', 0):,}\n"
                f"  - Phone: {reach.get('phone', 0):,}\n"
                f"  - SMS-Capable: {reach.get('sms', 0):,}"
            )
        except Exception:
            reach_text = ""

        parts = [p for p in [base, reach_text, affinity] if p]
        return "\n".join(parts)

    # ══════════════════════════════════════════════════════════════════
    # ENRICHED PROFILE — Data Cloud + Synthetic Data
    # ══════════════════════════════════════════════════════════════════

    def get_enriched_profile(self, individual_id: str) -> dict:
        """Combine Data Cloud profile with synthetic enrichment data."""
        from modules.synthetic_data import get_enriched_profile as synth_profile
        profile = self.get_individual_profile(individual_id) if self.connected else {}
        profile["enrichment"] = synth_profile(individual_id)
        return profile

    def format_enriched_individual_context(self, individual_id: str) -> str:
        """Full individual context combining DC + synthetic data for LLM grounding."""
        from modules.synthetic_data import format_enriched_context_for_llm
        dc_ctx = ""
        if self.connected:
            try:
                profile = self.get_individual_profile(individual_id)
                indiv = profile.get("individual", {})
                parts = [
                    "=== Data Cloud Individual Profile ===",
                    f"  Name: {indiv.get('ssot__FirstName__c', '')} {indiv.get('ssot__LastName__c', '')}",
                    f"  Country: {indiv.get('ssot__ResidenceCountryName__c', 'N/A')}",
                    f"  Engagement Score: {indiv.get('Engagement_Score__c', 'N/A')}",
                    f"  Engagement Category: {indiv.get('Engagement_Category__c', 'N/A')}",
                    f"  Occupation: {indiv.get('ssot__Occupation__c', 'N/A')}",
                    f"  Emails: {', '.join(profile.get('emails', [])) or 'N/A'}",
                ]
                if profile.get("email_engagement"):
                    parts.append(f"  Email Engagement: {profile['email_engagement']}")
                if profile.get("website_engagements"):
                    parts.append(f"  Website Engagements: {profile['website_engagements']:,}")
                dc_ctx = "\n".join(parts)
            except Exception as e:
                logger.warning("DC profile for enrichment failed: %s", e)
        synth_ctx = format_enriched_context_for_llm(individual_id)
        return f"{dc_ctx}\n\n{synth_ctx}" if dc_ctx else synth_ctx

    def format_full_grounding_with_enrichment(self) -> str:
        """Combine DC population stats + channel affinity + population-level enrichment."""
        from modules.synthetic_data import format_population_insights_for_llm
        base = self.format_full_grounding_context()
        enrichment = format_population_insights_for_llm()
        return f"{base}\n\n{enrichment}"

    # ══════════════════════════════════════════════════════════════════
    # INTERNAL — SQL builder
    # ══════════════════════════════════════════════════════════════════

    def _rules_to_where(self, rules: dict | None) -> str:
        if not rules:
            return ""
        clauses = []
        for rule in rules.get("inclusion", []):
            clause = self._rule_to_clause(rule)
            if clause:
                clauses.append(clause)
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
        raw_value = rule.get("value", "")

        # Handle list values (Gemini sometimes returns arrays instead of strings)
        if isinstance(raw_value, list):
            raw_value = ",".join(str(v) for v in raw_value)

        val = _sanitize(str(raw_value))
        if not val:
            return None

        if op.upper() == "IN":
            parts = [f"'{v.strip()}'" for v in val.split(",") if v.strip()]
            return f"{col} IN ({', '.join(parts)})" if parts else None
        if val.replace(".", "").replace("-", "").isdigit():
            return f"{col} {op} {val}"
        return f"{col} {op} '{val}'"
