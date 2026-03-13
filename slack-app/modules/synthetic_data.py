"""
Synthetic Data Engine — generates deterministic, profile-mapped enrichment data
for clickstream, psychographic insights, brand/product affinity, channel affinity,
and AI-powered structured insights.

All data is seeded by hashing the individual_id or name so results are consistent
across requests. Designed to map onto sftutor Data Cloud Individual profiles.
"""
from __future__ import annotations

import hashlib
import random
from typing import Any

# ══════════════════════════════════════════════════════════════════════════════
# REFERENCE TABLES — mirror Channel Affinity project structures in Data Cloud
# ══════════════════════════════════════════════════════════════════════════════

BRAND_CATALOG = [
    # Unisex / Multi-category
    "Nike", "Adidas", "Apple", "Samsung", "Zara", "H&M", "Uniqlo",
    "Levi's", "Patagonia", "The North Face", "Lululemon", "Sony", "Bose",
    "Tesla", "BMW", "Dyson",
    # Men's-leaning
    "Ralph Lauren", "Hugo Boss", "Rolex", "Omega", "Tommy Hilfiger",
    "Brooks Brothers", "Under Armour", "Jack & Jones", "Timberland", "Herschel",
    # Women's-leaning
    "Sephora", "L'Oreal", "Gucci", "Prada", "Burberry", "Chanel",
    "Dior", "Estée Lauder", "Tory Burch", "Kate Spade", "Fenty Beauty",
    "Glossier", "Victoria's Secret", "Anthropologie", "Free People",
]

PRODUCT_CATEGORIES = [
    "Electronics & Gadgets", "Men's Fashion & Apparel", "Women's Fashion & Apparel",
    "Unisex Streetwear", "Sports & Outdoors", "Beauty & Skincare",
    "Fragrances & Grooming", "Home & Living", "Travel & Luggage",
    "Food & Beverages", "Health & Wellness", "Automotive & Mobility",
    "Books & Media", "Jewellery & Watches", "Toys & Games",
    "Women's Activewear", "Men's Formal Wear", "Handbags & Accessories",
    "Kids & Family", "Sustainable & Ethical Products",
]

LIFESTYLE_SEGMENTS = [
    "Premium Urban Professional", "Digital Native Explorer", "Eco-Conscious Minimalist",
    "Luxury Lifestyle Enthusiast", "Active Wellness Seeker", "Budget-Smart Shopper",
    "Tech-Forward Innovator", "Family-First Planner", "Social Trendsetter",
    "Culturally Curious Traveler", "Fitness & Outdoor Enthusiast",
    "Fashion-Forward Curator", "Home & Comfort Nester",
]

PERSONALITY_TRAITS = [
    "Adventurous", "Analytical", "Creative", "Detail-Oriented", "Empathetic",
    "Optimistic", "Pragmatic", "Social", "Ambitious", "Spontaneous",
    "Resilient", "Nurturing", "Methodical", "Visionary",
]

INTERESTS = [
    "Travel", "Cooking", "Fitness", "Reading", "Photography", "Gaming",
    "Music", "Art", "Technology", "Fashion", "Sustainability", "Sports",
    "Gardening", "Investing", "Yoga", "Hiking", "Dancing", "Film",
    "Baking", "DIY & Crafts", "Pet Care", "Meditation", "Wine & Spirits",
    "Board Games", "Cycling", "Running", "Swimming", "Camping",
    "Interior Design", "Volunteering",
]

HOBBIES = [
    "Marathon Running", "Trail Hiking", "Yoga & Pilates", "CrossFit",
    "Cooking Gourmet Meals", "Baking Artisan Bread", "Landscape Photography",
    "Street Photography", "Watercolour Painting", "Pottery & Ceramics",
    "Guitar / Piano", "DJing & Music Production", "Gardening & Botany",
    "Bird Watching", "Scuba Diving", "Rock Climbing", "Skiing & Snowboarding",
    "Surfing", "Cycling Touring", "Chess & Strategy Games",
    "Book Club & Literary Fiction", "Journaling & Creative Writing",
    "Wine Tasting", "Craft Beer Brewing", "DIY Home Renovation",
    "Knitting & Crochet", "Calligraphy", "3D Printing & Maker Projects",
    "Drone Racing", "Volunteering & Community Service", "Travel Vlogging",
    "Stand-Up Comedy", "Theatre & Improv", "Salsa & Ballroom Dancing",
    "Martial Arts", "Fishing", "Stargazing & Astronomy",
]

SENTIMENT_EMOTIONS = [
    "Ecstatic", "Elated", "Delighted", "Happy", "Pleased", "Content",
    "Satisfied", "Hopeful", "Neutral", "Indifferent",
    "Frustrated", "Irritated", "Disappointed", "Sad", "Angry",
]

SENTIMENT_POLARITY = {
    "Ecstatic": "Very Positive", "Elated": "Very Positive",
    "Delighted": "Positive", "Happy": "Positive", "Pleased": "Positive",
    "Content": "Positive", "Satisfied": "Positive", "Hopeful": "Positive",
    "Neutral": "Neutral", "Indifferent": "Neutral",
    "Frustrated": "Negative", "Irritated": "Negative",
    "Disappointed": "Negative", "Sad": "Negative", "Angry": "Very Negative",
}

URGENCY_LEVELS = [
    "Impulsive", "Time-Sensitive", "Moderate", "Patient", "Deliberate",
]

PRODUCT_COMPARISON_STYLES = [
    "Heavy Researcher", "Quick Scanner", "Brand Loyalist", "Review Dependent",
    "Price Comparator", "Feature Focused", "Peer Influenced", "Minimal Research",
]

# ── Demographics ──────────────────────────────────────────────────────────────

_FEMALE_FIRST_NAMES = {
    "Priya", "Aisha", "Emily", "Sophie", "Fatima", "Lena", "Maria", "Yuki",
    "Amara", "Nina", "Chloe", "Ananya", "Mei", "Isabella", "Sakura", "Victoria",
    "Zara", "Leila", "Sofia", "Hana", "Mila", "Nadia", "Aya", "Rashida",
    "Sana", "Tomoko", "Elena", "Clara", "Dina", "Iris", "Juliette", "Yara",
    "Ada", "Ingrid", "Noor", "Chiara", "Amira", "Petra", "Layla", "Freya",
    "Aaliyah", "Kira", "Vera", "Tanya", "Zuri", "Elsa", "Naomi", "Reina",
    "Maya", "Luna", "Selma", "Bianca",
}

AGE_GROUPS = ["18-24", "25-34", "35-44", "45-54", "55+"]
_AGE_GROUP_WEIGHTS = [28, 38, 18, 10, 6]

GENDERS = ["Male", "Female"]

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
# DEMOGRAPHICS
# ══════════════════════════════════════════════════════════════════════════════

def generate_demographics(name: str) -> dict[str, str]:
    """Deterministically generate gender and age group for a named profile."""
    rng = _seed(f"demo_{name}")
    first_name = name.split()[0] if name else "Unknown"
    gender = "Female" if first_name in _FEMALE_FIRST_NAMES else "Male"
    age_group = rng.choices(AGE_GROUPS, weights=_AGE_GROUP_WEIGHTS, k=1)[0]
    return {"gender": gender, "age_group": age_group}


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
        "hobbies": _pick(rng, HOBBIES, rng.randint(2, 4)),
        "values": _pick(rng, [
            "Quality over quantity", "Sustainability", "Innovation",
            "Family & community", "Personal growth", "Status & prestige",
            "Value for money", "Convenience", "Health & wellness",
            "Ethical sourcing", "Self-expression", "Security & stability",
        ], rng.randint(2, 4)),
        "media_preferences": _pick(rng, MEDIA_PREFERENCES, 3),
        "social_activity_level": rng.choice(["Low", "Medium", "High", "Very High"]),
        "price_sensitivity": rng.choices(
            ["Very Low", "Low", "Medium", "High", "Very High"],
            weights=[30, 30, 22, 12, 6], k=1
        )[0],
        "brand_loyalty_index": _score(rng, 0.2, 0.95),
        "innovation_adoption": rng.choice([
            "Innovator", "Early Adopter", "Early Majority", "Late Majority",
        ]),
        "decision_style": rng.choice([
            "Research-Heavy", "Impulse Buyer", "Deal Seeker",
            "Brand Loyal", "Peer Influenced",
        ]),
        "lifestyle_quotient": rng.randint(15, 98),
        "urgency_level": rng.choice(URGENCY_LEVELS),
        "product_comparison_style": rng.choice(PRODUCT_COMPARISON_STYLES),
    }


# ══════════════════════════════════════════════════════════════════════════════
# BRAND & PRODUCT AFFINITY
# ══════════════════════════════════════════════════════════════════════════════

def generate_brand_affinity(individual_id: str) -> dict[str, Any]:
    """Generate brand and product affinity data for a Data Cloud individual."""
    rng = _seed(f"brand_{individual_id}")

    top_brands = _pick(rng, BRAND_CATALOG, rng.randint(5, 8))
    brand_scores = {b: _score(rng, 0.4, 0.98) for b in top_brands}
    brand_scores = dict(sorted(brand_scores.items(), key=lambda x: -x[1]))

    top_categories = _pick(rng, PRODUCT_CATEGORIES, rng.randint(7, 12))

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

    sentiment_emotion = rng.choice(SENTIMENT_EMOTIONS)
    sentiment_polarity = SENTIMENT_POLARITY.get(sentiment_emotion, "Neutral")
    clv_raw = round(rng.uniform(200, 15000), 2)

    clv_seg = (
        "Premium" if clv_raw >= 10000 else
        "High" if clv_raw >= 5000 else
        "Medium" if clv_raw >= 1500 else "Low"
    )

    ltv_score = round(rng.uniform(5, 100), 1)

    return {
        "purchase_propensity_score": _score(rng, 0.1, 0.95),
        "purchase_propensity_label": rng.choice(["Very High", "High", "Medium", "Low"]),
        "churn_prediction_score": _score(rng, 0.20, 0.98),
        "churn_risk_label": rng.choice(["High", "Medium", "Low"]),
        "customer_lifetime_value": clv_raw,
        "clv_segment": clv_seg,
        "ltv_score": ltv_score,
        "next_best_action": _pick(rng, NEXT_BEST_ACTIONS, 1)[0],
        "next_best_product": _pick(rng, PRODUCT_CATEGORIES, 1)[0],
        "next_purchase_prediction_days": rng.randint(3, 45),
        "sentiment_score": _score(rng, -1.0, 1.0),
        "sentiment_emotion": sentiment_emotion,
        "sentiment_polarity": sentiment_polarity,
        "sentiment_label": sentiment_polarity,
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
        "Premium Urban Professional": 14, "Digital Native Explorer": 16,
        "Eco-Conscious Minimalist": 10, "Luxury Lifestyle Enthusiast": 7,
        "Active Wellness Seeker": 12, "Budget-Smart Shopper": 9,
        "Tech-Forward Innovator": 11, "Family-First Planner": 6,
        "Social Trendsetter": 5, "Culturally Curious Traveler": 4,
        "Fitness & Outdoor Enthusiast": 3, "Fashion-Forward Curator": 2,
        "Home & Comfort Nester": 1,
    },
    "Price Sensitivity": {
        "Very Low": 10, "Low": 20, "Medium": 35, "High": 25, "Very High": 10,
    },
    "Social Activity": {"Low": 15, "Medium": 35, "High": 35, "Very High": 15},
    "Innovation Adoption": {
        "Innovator": 8, "Early Adopter": 22, "Early Majority": 42, "Late Majority": 28,
    },
    "Decision Style": {
        "Research-Heavy": 28, "Impulse Buyer": 15, "Deal Seeker": 22,
        "Brand Loyal": 20, "Peer Influenced": 15,
    },
    "Urgency Level": {
        "Impulsive": 12, "Time-Sensitive": 20, "Moderate": 35,
        "Patient": 22, "Deliberate": 11,
    },
    "Product Comparison Style": {
        "Heavy Researcher": 18, "Quick Scanner": 15, "Brand Loyalist": 14,
        "Review Dependent": 16, "Price Comparator": 14,
        "Feature Focused": 10, "Peer Influenced": 8, "Minimal Research": 5,
    },
}

POPULATION_BRAND_AFFINITY = {
    "Top Brands by Affinity": {
        "Nike": 0.82, "Apple": 0.79, "Samsung": 0.76, "Zara": 0.74,
        "Adidas": 0.72, "Sephora": 0.70, "Lululemon": 0.68,
        "Chanel": 0.66, "Dior": 0.65, "The North Face": 0.64,
    },
    "Top Product Categories": {
        "Electronics & Gadgets": 0.78, "Women's Fashion & Apparel": 0.76,
        "Men's Fashion & Apparel": 0.74, "Beauty & Skincare": 0.71,
        "Sports & Outdoors": 0.68, "Health & Wellness": 0.65,
        "Handbags & Accessories": 0.62, "Unisex Streetwear": 0.60,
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
    "Sentiment Emotion": {
        "Ecstatic": 4, "Elated": 6, "Delighted": 10, "Happy": 12,
        "Pleased": 10, "Content": 10, "Satisfied": 8, "Hopeful": 5,
        "Neutral": 8, "Indifferent": 5, "Frustrated": 6, "Irritated": 5,
        "Disappointed": 5, "Sad": 3, "Angry": 3,
    },
    "Sentiment Polarity": {
        "Very Positive": 10, "Positive": 45, "Neutral": 13,
        "Negative": 19, "Very Negative": 3,
    },
    "Engagement Trend": {"Rising": 30, "Stable": 45, "Declining": 25},
}


# ══════════════════════════════════════════════════════════════════════════════
# COMBINED PROFILE
# ══════════════════════════════════════════════════════════════════════════════

def get_enriched_profile(individual_id: str, name: str | None = None) -> dict[str, Any]:
    """Return the full enriched profile combining all synthetic data sources."""
    display_name = name or individual_id.replace("_", " ").title()
    return {
        "demographics": generate_demographics(display_name),
        "clickstream": generate_clickstream(individual_id),
        "psychographics": generate_psychographics(individual_id),
        "brand_affinity": generate_brand_affinity(individual_id),
        "channel_affinity": generate_channel_affinity(individual_id),
        "ai_insights": generate_ai_insights(individual_id),
    }


def format_enriched_context_for_llm(individual_id: str, name: str | None = None) -> str:
    """Format enriched synthetic data as text context for LLM grounding."""
    p = get_enriched_profile(individual_id, name=name)
    dm = p["demographics"]
    cs = p["clickstream"]
    ps = p["psychographics"]
    ba = p["brand_affinity"]
    ca = p["channel_affinity"]
    ai = p["ai_insights"]

    lines = [
        "=== Enriched Profile (Synthetic + Data Cloud) ===",
        "",
        "-- Demographics --",
        f"  Gender: {dm['gender']}  |  Age Group: {dm['age_group']}",
        "",
        "-- Clickstream --",
        f"  Sessions (30d): {cs['sessions_last_30d']}  |  Page Views: {cs['total_page_views_30d']}",
        f"  Avg Session: {cs['avg_session_duration_sec']}s  |  Bounce Rate: {cs['bounce_rate_pct']}%",
        f"  Last Visit: {cs['last_visit_days_ago']} days ago",
        f"  Recent Searches: {', '.join(cs['recent_search_queries'])}",
        f"  Categories Browsed: {', '.join(cs['categories_browsed'])}",
        "",
        "-- Psychographics --",
        f"  Lifestyle: {ps['lifestyle_segment']}  |  Lifestyle Quotient: {ps['lifestyle_quotient']}/100",
        f"  Traits: {', '.join(ps['personality_traits'])}",
        f"  Interests: {', '.join(ps['interests'])}",
        f"  Hobbies: {', '.join(ps['hobbies'])}",
        f"  Values: {', '.join(ps['values'])}",
        f"  Price Sensitivity: {ps['price_sensitivity']}  |  Brand Loyalty: {ps['brand_loyalty_index']}",
        f"  Innovation Adoption: {ps['innovation_adoption']}  |  Decision Style: {ps['decision_style']}",
        f"  Urgency: {ps['urgency_level']}  |  Product Comparison: {ps['product_comparison_style']}",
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
        f"  CLV: ${ai['customer_lifetime_value']:,.0f} ({ai['clv_segment']})  |  LTV Score: {ai['ltv_score']}/100",
        f"  Sentiment: {ai['sentiment_emotion']} ({ai['sentiment_polarity']}, score: {ai['sentiment_score']:.2f})",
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
    "Gender": {
        "type": "select", "values": GENDERS, "source": "demographics",
    },
    "Age Group": {
        "type": "select", "values": AGE_GROUPS, "source": "demographics",
    },
    "Product Category": {
        "type": "select", "values": PRODUCT_CATEGORIES, "source": "brand_affinity",
    },
    "Lifestyle Segment": {
        "type": "select", "values": LIFESTYLE_SEGMENTS, "source": "psychographics",
    },
    "Purchase Propensity": {
        "type": "select", "values": ["Very High", "High", "Medium", "Low"], "source": "ai_insights",
    },
    "CLV Segment": {
        "type": "select", "values": ["Premium", "High", "Medium", "Low"], "source": "ai_insights",
    },
    "LTV Score": {
        "type": "slider", "min": 0, "max": 100, "step": 5, "source": "ai_insights",
    },
    "Brand Loyalty Score": {
        "type": "slider", "min": 0, "max": 1, "step": 0.05, "source": "brand_affinity",
    },
    "Cross-Sell Propensity": {
        "type": "slider", "min": 0, "max": 1, "step": 0.05, "source": "brand_affinity",
    },
    "Preferred Channel": {
        "type": "select", "values": CHANNEL_PREFERENCES, "source": "channel_affinity",
    },
    "Price Sensitivity": {
        "type": "select", "values": ["Very Low", "Low", "Medium", "High", "Very High"], "source": "psychographics",
    },
    "Innovation Adoption": {
        "type": "select", "values": ["Innovator", "Early Adopter", "Early Majority", "Late Majority"], "source": "psychographics",
    },
    "Sentiment Emotion": {
        "type": "select", "values": SENTIMENT_EMOTIONS, "source": "ai_insights",
    },
    "Sentiment Polarity": {
        "type": "select", "values": ["Very Positive", "Positive", "Neutral", "Negative", "Very Negative"], "source": "ai_insights",
    },
    "Engagement Trend": {
        "type": "select", "values": ["Rising", "Stable", "Declining"], "source": "ai_insights",
    },
    "Discount Sensitivity": {
        "type": "select", "values": ["High", "Medium", "Low"], "source": "ai_insights",
    },
    "Decision Style": {
        "type": "select", "values": ["Research-Heavy", "Impulse Buyer", "Deal Seeker", "Brand Loyal", "Peer Influenced"], "source": "psychographics",
    },
    "Social Activity Level": {
        "type": "select", "values": ["Low", "Medium", "High", "Very High"], "source": "psychographics",
    },
    "Urgency Level": {
        "type": "select", "values": URGENCY_LEVELS, "source": "psychographics",
    },
    "Product Comparison Style": {
        "type": "select", "values": PRODUCT_COMPARISON_STYLES, "source": "psychographics",
    },
    "Lifestyle Quotient": {
        "type": "slider", "min": 0, "max": 100, "step": 5, "source": "psychographics",
    },
    "Sessions Last 30 Days": {
        "type": "slider", "min": 0, "max": 60, "step": 1, "source": "clickstream",
    },
    "Cart Abandonment Rate": {
        "type": "slider", "min": 0, "max": 100, "step": 5, "unit": "%", "source": "clickstream",
    },
}


# ══════════════════════════════════════════════════════════════════════════════
# SHARED MEMBER NAMES — single source of truth for all agents & templates
# ══════════════════════════════════════════════════════════════════════════════

_FIRST_NAMES = [
    "Priya", "James", "Aisha", "Raj", "Emily", "Carlos", "Sophie", "Kenji",
    "Fatima", "Oliver", "Lena", "David", "Maria", "Yuki", "Amara", "Lucas",
    "Nina", "Hassan", "Chloe", "Marco", "Ananya", "Thomas", "Mei", "Daniel",
    "Isabella", "Alex", "Sakura", "Ahmed", "Victoria", "Ravi", "Zara", "Ethan",
    "Leila", "Kwame", "Sofia", "Tariq", "Hana", "Derek", "Mila", "Nadia",
    "Oscar", "Aya", "Felix", "Rashida", "Ben", "Sana", "Tomoko", "Gabriel",
    "Elena", "Arjun", "Clara", "Pierre", "Dina", "Kofi", "Iris", "Ryan",
    "Juliette", "Samuel", "Yara", "Liam", "Ada", "Victor", "Ingrid", "Wei",
    "Noor", "Hugo", "Chiara", "Takeshi", "Amira", "Erik", "Petra", "Jin",
    "Layla", "Matteo", "Freya", "Ryu", "Aaliyah", "Stefan", "Kira", "Omar",
    "Vera", "Leo", "Tanya", "Kaito", "Zuri", "Nikolai", "Elsa", "Dante",
    "Naomi", "Ivan", "Reina", "Axel", "Maya", "Finn", "Luna", "Adrien",
    "Selma", "Kai", "Bianca", "Rafael",
]

_LAST_NAMES = [
    "Sharma", "Carter", "Khan", "Patel", "Chen", "Mendez", "Martin", "Tanaka",
    "Al-Rashid", "Wright", "Müller", "Kim", "Garcia", "Sato", "Okafor", "Silva",
    "Petrova", "Ali", "Brown", "Rossi", "Gupta", "Anderson", "Lin", "Osei",
    "Santos", "Johansson", "Yamamoto", "Hassan", "Palmer", "Krishnan",
    "Williams", "Moore", "Bakhtiari", "Mensah", "Reyes", "Nasser", "Novak",
    "Chang", "Kozlov", "El-Amin", "Fernandez", "Taniguchi", "Braun", "Okonkwo",
    "Gallagher", "Mirza", "Ishida", "Costa", "Vasquez", "Mehta", "Lindqvist",
    "Moreau", "Abboud", "Adu", "Papadopoulos", "Kapoor", "Fontaine", "Njoroge",
    "Mahmoud", "O'Brien", "Nakamura", "Bianchi", "Jansen", "Kovalenko", "Park",
    "Nguyen", "Larsson", "Fischer", "Dubois", "Volkov", "Herrera", "Inoue",
    "Berg", "Cho", "Rivera", "Kowalski", "Svensson", "Diaz", "Ito", "Cruz",
]

_SEED_NAMES = [
    "Priya Sharma", "James Carter", "Aisha Khan", "Raj Patel", "Emily Chen",
    "Carlos Mendez", "Sophie Martin", "Kenji Tanaka", "Fatima Al-Rashid",
    "Oliver Wright", "Lena Müller", "David Kim", "Maria Garcia", "Yuki Sato",
    "Amara Okafor", "Lucas Silva", "Nina Petrova", "Hassan Ali", "Chloe Brown",
    "Marco Rossi", "Ananya Gupta", "Thomas Anderson", "Mei Lin", "Daniel Osei",
    "Isabella Santos", "Alex Johansson", "Sakura Yamamoto", "Ahmed Hassan",
    "Victoria Palmer", "Ravi Krishnan", "Zara Williams", "Ethan Moore",
    "Leila Bakhtiari", "Kwame Mensah", "Sofia Reyes", "Tariq Nasser",
    "Hana Novak", "Derek Chang", "Mila Kozlov", "Nadia El-Amin",
    "Oscar Fernandez", "Aya Taniguchi", "Felix Braun", "Rashida Okonkwo",
    "Ben Gallagher", "Sana Mirza", "Tomoko Ishida", "Gabriel Costa",
    "Elena Vasquez", "Arjun Mehta", "Clara Lindqvist", "Pierre Moreau",
    "Dina Abboud", "Kofi Adu", "Iris Papadopoulos", "Ryan Kapoor",
    "Juliette Fontaine", "Samuel Njoroge", "Yara Mahmoud", "Liam O'Brien",
]


def _generate_names(count: int = 1000) -> list[str]:
    """Generate *count* unique names: original 60 seed names first, then random combos."""
    rng = random.Random(42)
    seen: set[str] = set()
    names: list[str] = []
    for n in _SEED_NAMES:
        if len(names) >= count:
            break
        seen.add(n)
        names.append(n)
    attempts = 0
    while len(names) < count and attempts < count * 10:
        f = rng.choice(_FIRST_NAMES)
        l = rng.choice(_LAST_NAMES)
        full = f"{f} {l}"
        if full not in seen:
            seen.add(full)
            names.append(full)
        attempts += 1
    return names

SEGMENT_MEMBER_NAMES = _generate_names(1000)


def _extract_profile_field(profile: dict, field: str):
    """Extract a profile attribute value by its rule field name."""
    dm = profile.get("demographics", {})
    ai = profile["ai_insights"]
    ps = profile["psychographics"]
    ca = profile["channel_affinity"]
    ba = profile["brand_affinity"]
    cs = profile["clickstream"]

    all_categories = set(ba["top_product_categories"].keys()) | set(cs.get("categories_browsed", []))

    mapping = {
        "gender": dm.get("gender", "Unknown"),
        "age group": dm.get("age_group", "Unknown"),
        "product category": ", ".join(sorted(all_categories)),
        "lifestyle segment": ps["lifestyle_segment"],
        "purchase propensity": ai["purchase_propensity_label"],
        "clv segment": ai["clv_segment"],
        "ltv score": ai["ltv_score"],
        "ltv": ai["ltv_score"],
        "brand loyalty score": ba["brand_loyalty_score"],
        "cross-sell propensity": ba["cross_sell_propensity"],
        "preferred channel": ca["preferred_channel"],
        "price sensitivity": ps["price_sensitivity"],
        "innovation adoption": ps["innovation_adoption"],
        "sentiment label": ai["sentiment_label"],
        "sentiment": ai["sentiment_label"],
        "sentiment emotion": ai["sentiment_emotion"],
        "sentiment polarity": ai["sentiment_polarity"],
        "engagement trend": ai["engagement_trend"],
        "discount sensitivity": ai["discount_sensitivity"],
        "decision style": ps["decision_style"],
        "social activity level": ps["social_activity_level"],
        "sessions last 30 days": cs["sessions_last_30d"],
        "cart abandonment rate": cs["cart_abandonment_rate_pct"],
        "churn risk": ai["churn_risk_label"],
        "churn prediction score": ai["churn_prediction_score"],
        "purchase propensity score": ai["purchase_propensity_score"],
        "customer lifetime value": ai["customer_lifetime_value"],
        "clv": ai["customer_lifetime_value"],
        "income": ai["customer_lifetime_value"],
        "income range": ai["customer_lifetime_value"],
        "last purchase": cs["last_visit_days_ago"],
        "last purchase days": cs["last_visit_days_ago"],
        "products browsed": cs["products_browsed_30d"],
        "bounce rate": cs["bounce_rate_pct"],
        "lifestyle quotient": ps["lifestyle_quotient"],
        "urgency level": ps["urgency_level"],
        "urgency": ps["urgency_level"],
        "product comparison style": ps["product_comparison_style"],
    }
    return mapping.get(field.lower().strip())


_ORDINAL_RANKS = {
    "very high": 5, "high": 4, "medium": 3, "low": 2, "very low": 1,
    "premium": 4, "rising": 3, "stable": 2, "declining": 1,
    "very positive": 5, "positive": 4, "neutral": 3, "negative": 2, "very negative": 1,
    "ecstatic": 7, "elated": 6, "delighted": 5, "happy": 5, "pleased": 4,
    "content": 4, "satisfied": 4, "hopeful": 4, "indifferent": 3,
    "frustrated": 2, "irritated": 2, "disappointed": 2, "sad": 1, "angry": 1,
    "innovator": 4, "early adopter": 3, "early majority": 2, "late majority": 1,
    "impulsive": 5, "time-sensitive": 4, "moderate": 3, "patient": 2, "deliberate": 1,
}


_NUMERIC_COMPANIONS = {
    "churn risk": lambda p: p["ai_insights"]["churn_prediction_score"],
    "purchase propensity": lambda p: p["ai_insights"]["purchase_propensity_score"],
}


def _matches_rule(profile: dict, rule: dict) -> bool | None:
    """Evaluate whether a single enriched profile matches one rule.
    Returns True/False for definite match/no-match, None for indeterminate (field unknown).
    """
    field = rule.get("field", "")
    operator = rule.get("operator", "IN").strip().upper()
    value = rule.get("value", "")
    pval = _extract_profile_field(profile, field)
    if pval is None:
        return None

    if operator == "IN" or operator == "=":
        targets = [v.strip().lower() for v in str(value).split(",")]
        pval_str = str(pval).lower().strip()
        if pval_str in targets:
            return True
        pval_parts = [v.strip() for v in pval_str.split(",")]
        return any(p in targets for p in pval_parts)

    if operator == "NOT IN" or operator == "!=":
        targets = [v.strip().lower() for v in str(value).split(",")]
        pval_str = str(pval).lower().strip()
        if pval_str in targets:
            return False
        pval_parts = [v.strip() for v in pval_str.split(",")]
        return not any(p in targets for p in pval_parts)

    try:
        threshold = float(value)
    except (ValueError, TypeError):
        pr = _ORDINAL_RANKS.get(str(pval).lower(), 0)
        tr = _ORDINAL_RANKS.get(str(value).lower().strip(), 0)
        if operator == ">=":
            return pr >= tr
        if operator == "<=":
            return pr <= tr
        if operator == ">":
            return pr > tr
        if operator == "<":
            return pr < tr
        return True

    if isinstance(pval, (int, float)):
        numeric_val = float(pval)
    else:
        companion = _NUMERIC_COMPANIONS.get(field.lower().strip())
        if companion:
            numeric_val = float(companion(profile))
        else:
            pr = _ORDINAL_RANKS.get(str(pval).lower())
            if pr is not None:
                numeric_val = float(pr)
            else:
                numeric_val = 0.0

    if operator == ">=":
        return numeric_val >= threshold
    if operator == "<=":
        return numeric_val <= threshold
    if operator == ">":
        return numeric_val > threshold
    if operator == "<":
        return numeric_val < threshold
    return True


def evaluate_profiles_against_rules(
    rules: dict, names: list[str] | None = None
) -> list[str]:
    """Deterministically evaluate all profiles against segment rules.
    Returns names that pass all inclusion rules and no exclusion rules.
    _matches_rule returns True/False/None; None (indeterminate) is treated leniently:
      - inclusion: None → pass (don't reject for unknown fields)
      - exclusion: None → don't exclude (don't penalise for unknown fields)
    """
    source = names if names else SEGMENT_MEMBER_NAMES
    inclusion = rules.get("inclusion", [])
    exclusion = rules.get("exclusion", [])

    if not inclusion and not exclusion:
        return list(source)

    qualifying: list[str] = []
    for name in source:
        pid = name.lower().replace(" ", "_")
        profile = get_enriched_profile(pid, name=name)

        inc_ok = True
        if inclusion:
            for r in inclusion:
                result = _matches_rule(profile, r)
                if result is False:
                    inc_ok = False
                    break
        if not inc_ok:
            continue

        exc_hit = False
        if exclusion:
            for r in exclusion:
                result = _matches_rule(profile, r)
                if result is True:
                    exc_hit = True
                    break
        if exc_hit:
            continue

        qualifying.append(name)

    return qualifying


def build_enriched_member_list(count: int = 10, names: list[str] | None = None) -> list[dict]:
    """Build a list of enriched member dicts from synthetic data (single source for Slack & DC)."""
    source = names if names else SEGMENT_MEMBER_NAMES
    members = []
    for name in source[:count]:
        pid = name.lower().replace(" ", "_")
        p = get_enriched_profile(pid, name=name)
        dm = p["demographics"]
        ai = p["ai_insights"]
        ps = p["psychographics"]
        ca = p["channel_affinity"]
        ba = p["brand_affinity"]
        cs = p["clickstream"]
        members.append({
            "id": pid,
            "name": name,
            "email": f"{name.split()[0].lower()}@example.com",
            "gender": dm["gender"],
            "ageGroup": dm["age_group"],
            "tier": ai["clv_segment"],
            "purchase_intent": ai["purchase_propensity_label"],
            "sentiment": ai["sentiment_emotion"],
            "sentiment_polarity": ai["sentiment_polarity"],
            "preferred_channel": ca["preferred_channel"],
            "channel": ca["preferred_channel"],
            "lifestyle": ps["lifestyle_segment"],
            "lifestyle_quotient": ps["lifestyle_quotient"],
            "interests": ", ".join(ps["interests"][:3]),
            "hobbies": ", ".join(ps["hobbies"][:2]),
            "top_brands": ", ".join(list(ba["top_brands"].keys())[:3]),
            "top_categories": ", ".join(list(ba["top_product_categories"].keys())[:3]),
            "clv": f"${ai['customer_lifetime_value']:,.0f}",
            "clv_segment": ai["clv_segment"],
            "ltv_score": ai["ltv_score"],
            "next_best_action": ai["next_best_action"],
            "personality": ", ".join(ps["personality_traits"][:2]),
            "decision_style": ps["decision_style"],
            "price_sensitivity": ps["price_sensitivity"],
            "urgency_level": ps["urgency_level"],
            "product_comparison_style": ps["product_comparison_style"],
            "sessions_30d": cs["sessions_last_30d"],
            "categories_browsed": ", ".join(cs["categories_browsed"][:3]),
            "churn_risk": ai["churn_risk_label"],
            "discount_sensitivity": ai["discount_sensitivity"],
            "engagement_trend": ai["engagement_trend"],
            "country": "N/A",
            "phone": "N/A",
        })
    return members


def generate_offer_image_svg(contact: dict) -> str:
    """Generate a dynamic SVG offer card based on the contact's enrichment data."""
    name = contact.get("name", "Customer")
    first_name = name.split()[0]
    lifestyle = contact.get("lifestyle", "valued customer")
    discount = contact.get("discount_sensitivity", "Medium")
    top_brands = contact.get("top_brands", "")
    channel = contact.get("preferred_channel", contact.get("channel", "Email"))

    offer_map = {"High": "30%", "Medium": "20%", "Low": "15%"}
    offer_pct = offer_map.get(discount, "20%")

    color_schemes = {
        "Premium Urban Professional": ("#1a1a2e", "#e94560", "#ffffff"),
        "Digital Native Explorer": ("#0f3460", "#16a085", "#ffffff"),
        "Eco-Conscious Minimalist": ("#2d6a4f", "#95d5b2", "#1a1a1a"),
        "Luxury Lifestyle Enthusiast": ("#2c003e", "#d4af37", "#ffffff"),
        "Active Wellness Seeker": ("#ff6b35", "#004e89", "#ffffff"),
        "Budget-Smart Shopper": ("#0176d3", "#fe9339", "#ffffff"),
        "Tech-Forward Innovator": ("#121212", "#00d4ff", "#ffffff"),
        "Family-First Planner": ("#5b2c6f", "#f39c12", "#ffffff"),
        "Social Trendsetter": ("#c0392b", "#2c3e50", "#ffffff"),
        "Culturally Curious Traveler": ("#1e8449", "#f4d03f", "#1a1a1a"),
    }
    bg1, accent, text_color = color_schemes.get(
        lifestyle, ("#0176d3", "#fe9339", "#ffffff")
    )
    brand_text = top_brands.split(",")[0].strip() if top_brands else "your favorites"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="280" viewBox="0 0 480 280">'
        f'<defs>'
        f'<linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" style="stop-color:{bg1}"/>'
        f'<stop offset="100%" style="stop-color:{accent};stop-opacity:0.85"/>'
        f'</linearGradient>'
        f'<filter id="glow"><feGaussianBlur stdDeviation="2" result="blur"/>'
        f'<feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        f'</defs>'
        f'<rect width="480" height="280" rx="16" fill="url(#bg)"/>'
        f'<circle cx="400" cy="60" r="80" fill="{accent}" opacity="0.15"/>'
        f'<circle cx="440" cy="220" r="50" fill="{text_color}" opacity="0.05"/>'
        f'<text x="32" y="44" font-family="system-ui,-apple-system,sans-serif" font-size="12" '
        f'font-weight="600" letter-spacing="2" fill="{text_color}" opacity="0.6">EXCLUSIVE OFFER</text>'
        f'<text x="32" y="80" font-family="system-ui,-apple-system,sans-serif" font-size="16" '
        f'fill="{text_color}" opacity="0.9">Hi {first_name},</text>'
        f'<text x="32" y="130" font-family="system-ui,-apple-system,sans-serif" font-size="52" '
        f'font-weight="800" fill="{text_color}" filter="url(#glow)">{offer_pct} OFF</text>'
        f'<text x="32" y="158" font-family="system-ui,-apple-system,sans-serif" font-size="15" '
        f'fill="{text_color}" opacity="0.85">on {brand_text} &amp; more</text>'
        f'<text x="32" y="185" font-family="system-ui,-apple-system,sans-serif" font-size="12" '
        f'fill="{text_color}" opacity="0.6">Curated for your '
        f'{lifestyle.lower() if lifestyle else "unique"} lifestyle</text>'
        f'<rect x="32" y="210" width="150" height="38" rx="19" fill="{text_color}"/>'
        f'<text x="107" y="234" font-family="system-ui,-apple-system,sans-serif" font-size="13" '
        f'font-weight="700" fill="{bg1}" text-anchor="middle">Shop Now \u2192</text>'
        f'<text x="448" y="264" font-family="system-ui,-apple-system,sans-serif" font-size="10" '
        f'fill="{text_color}" opacity="0.4" text-anchor="end">Delivered via {channel}</text>'
        f'</svg>'
    )
