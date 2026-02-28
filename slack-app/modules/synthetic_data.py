"""
Synthetic Data Engine — generates deterministic, profile-mapped enrichment data
for clickstream, psychographic insights, brand/product affinity, channel affinity,
and AI-powered structured insights.

All data is seeded by hashing the individual_id or name so results are consistent
across requests. Designed to map onto sftutor Data Cloud Individual profiles.
"""

import hashlib
import random
from typing import Any

# ══════════════════════════════════════════════════════════════════════════════
# REFERENCE TABLES — mirror Channel Affinity project structures in Data Cloud
# ══════════════════════════════════════════════════════════════════════════════

BRAND_CATALOG = [
    "Nike", "Adidas", "Apple", "Samsung", "Zara", "H&M", "Ralph Lauren",
    "Hugo Boss", "Sephora", "L'Oreal", "Sony", "Bose", "Lululemon",
    "Patagonia", "The North Face", "Levi's", "Uniqlo", "Burberry",
    "Gucci", "Prada", "Rolex", "Omega", "Tesla", "BMW",
]

PRODUCT_CATEGORIES = [
    "Electronics", "Fashion & Apparel", "Sports & Outdoors", "Beauty & Skincare",
    "Home & Living", "Travel & Luggage", "Food & Beverages", "Health & Wellness",
    "Automotive", "Books & Media", "Jewellery & Watches", "Toys & Games",
]

LIFESTYLE_SEGMENTS = [
    "Premium Urban Professional", "Digital Native Explorer", "Eco-Conscious Minimalist",
    "Luxury Lifestyle Enthusiast", "Active Wellness Seeker", "Budget-Smart Shopper",
    "Tech-Forward Innovator", "Family-First Planner", "Social Trendsetter",
    "Culturally Curious Traveler",
]

PERSONALITY_TRAITS = [
    "Adventurous", "Analytical", "Creative", "Detail-Oriented", "Empathetic",
    "Optimistic", "Pragmatic", "Social", "Ambitious", "Spontaneous",
]

INTERESTS = [
    "Travel", "Cooking", "Fitness", "Reading", "Photography", "Gaming",
    "Music", "Art", "Technology", "Fashion", "Sustainability", "Sports",
    "Gardening", "Investing", "Yoga", "Hiking", "Dancing", "Film",
]

MEDIA_PREFERENCES = [
    "Social Media (Instagram)", "YouTube", "Podcasts", "Email Newsletters",
    "News Apps", "Streaming (Netflix/Disney+)", "TikTok", "LinkedIn",
    "Twitter/X", "Reddit", "WhatsApp Groups", "Blogs & RSS",
]

CHANNEL_PREFERENCES = ["Email", "WhatsApp", "SMS", "Push Notification", "In-App", "Web"]

SEARCH_QUERIES = [
    "best running shoes 2026", "wireless earbuds review", "organic skincare",
    "summer travel deals", "home office setup", "healthy meal prep",
    "investment portfolio tips", "yoga for beginners", "smart home devices",
    "sustainable fashion brands", "protein supplements", "luxury watches",
    "electric vehicles comparison", "winter jackets sale", "cooking gadgets",
    "gaming laptop under 2000", "kids educational toys", "meditation apps",
    "flight deals europe", "premium coffee beans", "fitness tracker comparison",
    "vegan recipes", "home gym equipment", "tech gadgets 2026",
]

PAGE_CATEGORIES = [
    "Product Detail Page", "Category Browse", "Checkout", "Account Settings",
    "Wishlist", "Search Results", "Blog/Content", "Loyalty Dashboard",
    "Support/FAQ", "Promotions Page", "Brand Story", "Size Guide",
]

NEXT_BEST_ACTIONS = [
    "Send personalized WhatsApp with loyalty reward",
    "Trigger email with curated product recommendations",
    "Offer exclusive early access to new collection",
    "Send birthday discount voucher via preferred channel",
    "Re-engage with cart abandonment reminder",
    "Invite to loyalty tier upgrade program",
    "Share seasonal lookbook matching their style",
    "Cross-sell complementary products from browse history",
    "Send survey to collect preference updates",
    "Activate retargeting ad on Meta with recent browse items",
    "Push notification for flash sale in favorite category",
    "Invite to brand ambassador program",
]


def _seed(identifier: str) -> random.Random:
    """Create a deterministic Random instance seeded by hashing the identifier."""
    h = int(hashlib.sha256(identifier.encode()).hexdigest(), 16)
    rng = random.Random(h)
    return rng


def _pick(rng: random.Random, items: list, k: int = 1) -> list:
    return rng.sample(items, min(k, len(items)))


def _score(rng: random.Random, low: float, high: float, decimals: int = 2) -> float:
    return round(rng.uniform(low, high), decimals)


# ══════════════════════════════════════════════════════════════════════════════
# CLICKSTREAM DATA
# ══════════════════════════════════════════════════════════════════════════════

def generate_clickstream(individual_id: str) -> dict[str, Any]:
    """Generate clickstream data for a Data Cloud individual."""
    rng = _seed(f"click_{individual_id}")
    sessions_30d = rng.randint(3, 45)
    pages_per_session = _score(rng, 2.5, 12.0, 1)
    avg_session_sec = rng.randint(60, 900)

    return {
        "sessions_last_30d": sessions_30d,
        "total_page_views_30d": round(sessions_30d * pages_per_session),
        "avg_pages_per_session": pages_per_session,
        "avg_session_duration_sec": avg_session_sec,
        "bounce_rate_pct": _score(rng, 15, 65),
        "top_pages_visited": _pick(rng, PAGE_CATEGORIES, 4),
        "recent_search_queries": _pick(rng, SEARCH_QUERIES, 3),
        "last_visit_days_ago": rng.randint(0, 30),
        "device_split": {
            "mobile_pct": (mp := rng.randint(40, 80)),
            "desktop_pct": 100 - mp,
        },
        "peak_activity_hour": rng.choice([8, 9, 10, 12, 13, 18, 19, 20, 21]),
        "cart_abandonment_rate_pct": _score(rng, 10, 55),
        "products_browsed_30d": rng.randint(5, 60),
        "categories_browsed": _pick(rng, PRODUCT_CATEGORIES, rng.randint(2, 5)),
    }


# ══════════════════════════════════════════════════════════════════════════════
# PSYCHOGRAPHIC INSIGHTS
# ══════════════════════════════════════════════════════════════════════════════

def generate_psychographics(individual_id: str) -> dict[str, Any]:
    """Generate psychographic profile for a Data Cloud individual."""
    rng = _seed(f"psych_{individual_id}")

    return {
        "lifestyle_segment": _pick(rng, LIFESTYLE_SEGMENTS, 1)[0],
        "personality_traits": _pick(rng, PERSONALITY_TRAITS, 3),
        "interests": _pick(rng, INTERESTS, rng.randint(3, 6)),
        "values": _pick(rng, [
            "Quality over quantity", "Sustainability", "Innovation",
            "Family & community", "Personal growth", "Status & prestige",
            "Value for money", "Convenience", "Health & wellness",
        ], 2),
        "media_preferences": _pick(rng, MEDIA_PREFERENCES, 3),
        "social_activity_level": rng.choice(["Low", "Medium", "High", "Very High"]),
        "price_sensitivity": rng.choice(["Low", "Medium", "High"]),
        "brand_loyalty_index": _score(rng, 0.2, 0.95),
        "innovation_adoption": rng.choice([
            "Innovator", "Early Adopter", "Early Majority", "Late Majority",
        ]),
        "decision_style": rng.choice([
            "Research-Heavy", "Impulse Buyer", "Deal Seeker",
            "Brand Loyal", "Peer Influenced",
        ]),
    }


# ══════════════════════════════════════════════════════════════════════════════
# BRAND & PRODUCT AFFINITY
# ══════════════════════════════════════════════════════════════════════════════

def generate_brand_affinity(individual_id: str) -> dict[str, Any]:
    """Generate brand and product affinity data for a Data Cloud individual."""
    rng = _seed(f"brand_{individual_id}")

    top_brands = _pick(rng, BRAND_CATALOG, 5)
    brand_scores = {b: _score(rng, 0.4, 0.98) for b in top_brands}
    brand_scores = dict(sorted(brand_scores.items(), key=lambda x: -x[1]))

    top_categories = _pick(rng, PRODUCT_CATEGORIES, 4)

    return {
        "top_brands": brand_scores,
        "brand_loyalty_score": _score(rng, 0.3, 0.95),
        "brand_switch_propensity": _score(rng, 0.05, 0.60),
        "top_product_categories": {
            cat: {
                "affinity_score": _score(rng, 0.3, 0.95),
                "purchase_frequency": rng.choice(["Weekly", "Bi-weekly", "Monthly", "Quarterly"]),
                "avg_spend": round(rng.uniform(25, 500), 2),
            }
            for cat in top_categories
        },
        "cross_sell_propensity": _score(rng, 0.2, 0.85),
        "upsell_propensity": _score(rng, 0.15, 0.75),
        "product_return_rate_pct": _score(rng, 2, 18),
        "wishlist_items": rng.randint(0, 15),
        "recently_viewed_brands": _pick(rng, BRAND_CATALOG, 3),
    }


# ══════════════════════════════════════════════════════════════════════════════
# CHANNEL AFFINITY
# ══════════════════════════════════════════════════════════════════════════════

def generate_channel_affinity(individual_id: str) -> dict[str, Any]:
    """Generate channel affinity data for a Data Cloud individual."""
    rng = _seed(f"chan_{individual_id}")

    channels = {}
    for ch in CHANNEL_PREFERENCES:
        channels[ch] = {
            "affinity_score": _score(rng, 0.1, 0.95),
            "response_rate_pct": _score(rng, 5, 65),
            "avg_response_time_hrs": _score(rng, 0.5, 48, 1),
            "engagement_count_30d": rng.randint(0, 40),
        }

    preferred = max(channels.items(), key=lambda x: x[1]["affinity_score"])

    return {
        "preferred_channel": preferred[0],
        "channel_scores": channels,
        "best_contact_time": rng.choice([
            "Morning (8-11am)", "Midday (11am-2pm)", "Afternoon (2-5pm)",
            "Evening (5-8pm)", "Night (8-11pm)",
        ]),
        "contact_frequency_preference": rng.choice([
            "Daily", "2-3x per week", "Weekly", "Bi-weekly", "Monthly",
        ]),
        "opt_in_channels": _pick(rng, CHANNEL_PREFERENCES, rng.randint(3, 6)),
        "last_channel_used": rng.choice(CHANNEL_PREFERENCES),
        "multi_channel_engagement": rng.choice([True, False]),
    }


# ══════════════════════════════════════════════════════════════════════════════
# AI-POWERED STRUCTURED INSIGHTS
# ══════════════════════════════════════════════════════════════════════════════

def generate_ai_insights(individual_id: str) -> dict[str, Any]:
    """Generate ML/AI-powered structured insights for a Data Cloud individual."""
    rng = _seed(f"ai_{individual_id}")

    return {
        "purchase_propensity_score": _score(rng, 0.1, 0.95),
        "purchase_propensity_label": rng.choice(["Very High", "High", "Medium", "Low"]),
        "churn_prediction_score": _score(rng, 0.02, 0.85),
        "churn_risk_label": rng.choice(["High", "Medium", "Low"]),
        "customer_lifetime_value": round(rng.uniform(200, 15000), 2),
        "clv_segment": rng.choice(["Premium", "High", "Medium", "Low"]),
        "next_best_action": _pick(rng, NEXT_BEST_ACTIONS, 1)[0],
        "next_best_product": _pick(rng, PRODUCT_CATEGORIES, 1)[0],
        "next_purchase_prediction_days": rng.randint(3, 45),
        "sentiment_score": _score(rng, -1.0, 1.0),
        "sentiment_label": rng.choice(["Very Positive", "Positive", "Neutral", "Negative"]),
        "engagement_trend": rng.choice(["Rising", "Stable", "Declining"]),
        "win_back_probability": _score(rng, 0.1, 0.9),
        "discount_sensitivity": rng.choice(["High", "Medium", "Low"]),
        "optimal_discount_pct": rng.choice([5, 10, 15, 20, 25]),
    }


# ══════════════════════════════════════════════════════════════════════════════
# AGGREGATE / POPULATION-LEVEL INSIGHTS
# ══════════════════════════════════════════════════════════════════════════════

POPULATION_PSYCHOGRAPHIC_DISTRIBUTION = {
    "Lifestyle Segment": {
        "Premium Urban Professional": 18,
        "Digital Native Explorer": 22,
        "Eco-Conscious Minimalist": 12,
        "Luxury Lifestyle Enthusiast": 8,
        "Active Wellness Seeker": 15,
        "Budget-Smart Shopper": 10,
        "Tech-Forward Innovator": 15,
    },
    "Price Sensitivity": {"Low": 25, "Medium": 45, "High": 30},
    "Social Activity": {"Low": 15, "Medium": 35, "High": 35, "Very High": 15},
    "Innovation Adoption": {
        "Innovator": 8, "Early Adopter": 22, "Early Majority": 42, "Late Majority": 28,
    },
    "Decision Style": {
        "Research-Heavy": 28, "Impulse Buyer": 15, "Deal Seeker": 22,
        "Brand Loyal": 20, "Peer Influenced": 15,
    },
}

POPULATION_BRAND_AFFINITY = {
    "Top Brands by Affinity": {
        "Nike": 0.82, "Apple": 0.79, "Samsung": 0.76, "Zara": 0.74,
        "Adidas": 0.72, "Sephora": 0.70, "Lululemon": 0.68,
        "The North Face": 0.65, "Bose": 0.63, "Ralph Lauren": 0.61,
    },
    "Top Product Categories": {
        "Electronics": 0.78, "Fashion & Apparel": 0.75,
        "Beauty & Skincare": 0.71, "Sports & Outdoors": 0.68,
        "Health & Wellness": 0.65, "Home & Living": 0.62,
    },
    "Cross-Sell Propensity": {"High": 22, "Medium": 48, "Low": 30},
    "Brand Loyalty": {"Very Loyal": 18, "Loyal": 35, "Moderate": 32, "Low": 15},
}

POPULATION_CHANNEL_AFFINITY = {
    "Channel Preference": {
        "Email": 32, "WhatsApp": 24, "In-App": 18,
        "Push Notification": 12, "SMS": 10, "Web": 4,
    },
    "Best Contact Time": {
        "Morning (8-11am)": 25, "Evening (5-8pm)": 30,
        "Afternoon (2-5pm)": 20, "Midday (11am-2pm)": 15, "Night (8-11pm)": 10,
    },
    "Contact Frequency Preference": {
        "Weekly": 35, "2-3x per week": 25, "Bi-weekly": 20,
        "Monthly": 15, "Daily": 5,
    },
}

POPULATION_AI_INSIGHTS = {
    "Purchase Propensity": {"Very High": 12, "High": 28, "Medium": 38, "Low": 22},
    "Churn Risk": {"High": 15, "Medium": 30, "Low": 55},
    "CLV Segment": {"Premium": 10, "High": 25, "Medium": 40, "Low": 25},
    "Sentiment": {"Very Positive": 20, "Positive": 40, "Neutral": 25, "Negative": 15},
    "Engagement Trend": {"Rising": 30, "Stable": 45, "Declining": 25},
}


# ══════════════════════════════════════════════════════════════════════════════
# COMBINED PROFILE
# ══════════════════════════════════════════════════════════════════════════════

def get_enriched_profile(individual_id: str) -> dict[str, Any]:
    """Return the full enriched profile combining all synthetic data sources."""
    return {
        "clickstream": generate_clickstream(individual_id),
        "psychographics": generate_psychographics(individual_id),
        "brand_affinity": generate_brand_affinity(individual_id),
        "channel_affinity": generate_channel_affinity(individual_id),
        "ai_insights": generate_ai_insights(individual_id),
    }


def format_enriched_context_for_llm(individual_id: str) -> str:
    """Format enriched synthetic data as text context for LLM grounding."""
    p = get_enriched_profile(individual_id)
    cs = p["clickstream"]
    ps = p["psychographics"]
    ba = p["brand_affinity"]
    ca = p["channel_affinity"]
    ai = p["ai_insights"]

    lines = [
        "=== Enriched Profile (Synthetic + Data Cloud) ===",
        "",
        "-- Clickstream --",
        f"  Sessions (30d): {cs['sessions_last_30d']}  |  Page Views: {cs['total_page_views_30d']}",
        f"  Avg Session: {cs['avg_session_duration_sec']}s  |  Bounce Rate: {cs['bounce_rate_pct']}%",
        f"  Last Visit: {cs['last_visit_days_ago']} days ago",
        f"  Recent Searches: {', '.join(cs['recent_search_queries'])}",
        f"  Categories Browsed: {', '.join(cs['categories_browsed'])}",
        "",
        "-- Psychographics --",
        f"  Lifestyle: {ps['lifestyle_segment']}",
        f"  Traits: {', '.join(ps['personality_traits'])}",
        f"  Interests: {', '.join(ps['interests'])}",
        f"  Values: {', '.join(ps['values'])}",
        f"  Price Sensitivity: {ps['price_sensitivity']}  |  Brand Loyalty: {ps['brand_loyalty_index']}",
        f"  Innovation Adoption: {ps['innovation_adoption']}  |  Decision Style: {ps['decision_style']}",
        "",
        "-- Brand & Product Affinity --",
        f"  Top Brands: {', '.join(f'{b} ({s:.0%})' for b, s in list(ba['top_brands'].items())[:5])}",
        f"  Top Categories: {', '.join(ba['top_product_categories'].keys())}",
        f"  Cross-Sell: {ba['cross_sell_propensity']:.0%}  |  Upsell: {ba['upsell_propensity']:.0%}",
        f"  Wishlist Items: {ba['wishlist_items']}",
        "",
        "-- Channel Affinity --",
        f"  Preferred: {ca['preferred_channel']}  |  Best Time: {ca['best_contact_time']}",
        f"  Frequency Pref: {ca['contact_frequency_preference']}",
        f"  Opt-In: {', '.join(ca['opt_in_channels'])}",
        "",
        "-- AI Insights --",
        f"  Purchase Propensity: {ai['purchase_propensity_label']} ({ai['purchase_propensity_score']:.0%})",
        f"  Churn Risk: {ai['churn_risk_label']} ({ai['churn_prediction_score']:.0%})",
        f"  CLV: ${ai['customer_lifetime_value']:,.0f} ({ai['clv_segment']})",
        f"  Sentiment: {ai['sentiment_label']} ({ai['sentiment_score']:.2f})",
        f"  Next Best Action: {ai['next_best_action']}",
        f"  Engagement Trend: {ai['engagement_trend']}",
        f"  Discount Sensitivity: {ai['discount_sensitivity']} (optimal {ai['optimal_discount_pct']}%)",
    ]
    return "\n".join(lines)


def format_population_insights_for_llm() -> str:
    """Format population-level aggregate insights for LLM grounding."""
    lines = [
        "=== Population-Level Enrichment Insights ===",
        "",
    ]

    for section_name, data in [
        ("Psychographic Distribution", POPULATION_PSYCHOGRAPHIC_DISTRIBUTION),
        ("Brand & Product Affinity", POPULATION_BRAND_AFFINITY),
        ("Channel Affinity", POPULATION_CHANNEL_AFFINITY),
        ("AI-Powered Insights", POPULATION_AI_INSIGHTS),
    ]:
        lines.append(f"-- {section_name} --")
        for metric, dist in data.items():
            if isinstance(list(dist.values())[0], float):
                items = [f"{k}: {v:.0%}" for k, v in list(dist.items())[:8]]
            else:
                items = [f"{k}: {v}%" for k, v in list(dist.items())[:8]]
            lines.append(f"  {metric}: {', '.join(items)}")
        lines.append("")

    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# SEGMENT-AWARE FIELDS — available for segmentation rules
# ══════════════════════════════════════════════════════════════════════════════

ENRICHMENT_FIELDS = {
    "Lifestyle Segment": {
        "type": "select",
        "values": LIFESTYLE_SEGMENTS,
        "source": "psychographics",
    },
    "Purchase Propensity": {
        "type": "select",
        "values": ["Very High", "High", "Medium", "Low"],
        "source": "ai_insights",
    },
    "CLV Segment": {
        "type": "select",
        "values": ["Premium", "High", "Medium", "Low"],
        "source": "ai_insights",
    },
    "Brand Loyalty Score": {
        "type": "slider",
        "min": 0, "max": 1, "step": 0.05,
        "source": "brand_affinity",
    },
    "Cross-Sell Propensity": {
        "type": "slider",
        "min": 0, "max": 1, "step": 0.05,
        "source": "brand_affinity",
    },
    "Preferred Channel": {
        "type": "select",
        "values": CHANNEL_PREFERENCES,
        "source": "channel_affinity",
    },
    "Price Sensitivity": {
        "type": "select",
        "values": ["Low", "Medium", "High"],
        "source": "psychographics",
    },
    "Innovation Adoption": {
        "type": "select",
        "values": ["Innovator", "Early Adopter", "Early Majority", "Late Majority"],
        "source": "psychographics",
    },
    "Sentiment Label": {
        "type": "select",
        "values": ["Very Positive", "Positive", "Neutral", "Negative"],
        "source": "ai_insights",
    },
    "Engagement Trend": {
        "type": "select",
        "values": ["Rising", "Stable", "Declining"],
        "source": "ai_insights",
    },
    "Discount Sensitivity": {
        "type": "select",
        "values": ["High", "Medium", "Low"],
        "source": "ai_insights",
    },
    "Decision Style": {
        "type": "select",
        "values": ["Research-Heavy", "Impulse Buyer", "Deal Seeker", "Brand Loyal", "Peer Influenced"],
        "source": "psychographics",
    },
    "Social Activity Level": {
        "type": "select",
        "values": ["Low", "Medium", "High", "Very High"],
        "source": "psychographics",
    },
    "Sessions Last 30 Days": {
        "type": "slider",
        "min": 0, "max": 60, "step": 1,
        "source": "clickstream",
    },
    "Cart Abandonment Rate": {
        "type": "slider",
        "min": 0, "max": 100, "step": 5, "unit": "%",
        "source": "clickstream",
    },
}
