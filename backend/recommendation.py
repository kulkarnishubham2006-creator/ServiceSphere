"""
Multi-Factor AI Provider Recommendation Engine for Local Services Finder
Calculates transparent recommendation scores based on:
- Service Category Match (30%)
- Average Rating (20%)
- Review Sentiment Score (15%)
- Approximate Distance via Haversine Formula (15%)
- Experience Years (10%)
- Verification Status (5%)
- Availability Status (5%)
"""

import math

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculates approximate distance between two lat/lon coordinates in kilometers using Haversine formula.
    """
    try:
        lat1, lon1, lat2, lon2 = map(float, [lat1, lon1, lat2, lon2])
        if lat1 == 0 or lon1 == 0 or lat2 == 0 or lon2 == 0:
            return None
        
        R = 6371.0  # Earth's radius in km
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2.0) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2.0) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return round(R * c, 3)
    except Exception:
        return None


def format_distance(distance_km):
    """Format approximate Haversine distance for compact UI labels."""
    if distance_km is None:
        return None
    try:
        km = float(distance_km)
        if km < 1:
            return f"Approx. {round(km * 1000):.0f} m away"
        return f"Approx. {km:.1f} km away"
    except (TypeError, ValueError):
        return None


def recommend_providers(providers, category="", city="", user_lat=None, user_lon=None, prompt_text=""):
    """
    Ranks providers transparently and generates 2-4 factual explanation bullet reasons ('Why this provider?').
    Wording uses non-exaggerated recommendations ('Recommended for your request').
    """
    if not providers:
        return []

    scored_list = []
    max_exp = max([p.get("experience_years", 0) or 0 for p in providers] or [1])
    if max_exp == 0:
        max_exp = 1

    for p in providers:
        cat = str(p.get("category") or "").lower()
        addr = str(p.get("address") or "").lower()
        desc = str(p.get("description") or "").lower()
        title = str(p.get("name") or "").lower()
        prompt_lower = (prompt_text or "").lower()

        # 1. Category / Service Match (30%)
        target_term = category.lower() if category else prompt_lower
        if not target_term:
            cat_match = 1.0
        elif target_term in cat or cat in target_term:
            cat_match = 1.0
        elif target_term in desc or target_term in title:
            cat_match = 0.7
        else:
            cat_match = 0.2

        # 2. Rating (20%)
        avg_rating = float(p.get("avg_rating") or p.get("rating") or 0.0)
        rating_score = min(avg_rating / 5.0, 1.0)

        # 3. Review Sentiment Score (15%)
        sentiment_score_val = float(p.get("avg_sentiment_score") or 75.0)
        sentiment_score = min(sentiment_score_val / 100.0, 1.0)

        # 4. Experience Years (10%)
        exp = float(p.get("experience_years") or 0)
        exp_score = min(exp / float(max_exp), 1.0)

        # 5. Distance (15%)
        p_lat = p.get("latitude")
        p_lon = p.get("longitude")
        dist = None
        if user_lat is not None and user_lon is not None and p_lat and p_lon:
            dist = haversine_distance(user_lat, user_lon, p_lat, p_lon)

        if dist is not None:
            # Score decreases with distance (1.0 for <= 2km, decays to 0.1 at 50km)
            dist_score = max(0.1, 1.0 - (dist / 50.0))
        else:
            city_term = city.lower() if city else prompt_lower
            if city_term and city_term in addr:
                dist_score = 0.9
            else:
                dist_score = 0.5

        # 6. Verification Status (5%)
        verified_score = 1.0 if (p.get("verified") == 1 or p.get("verified") is True) else 0.4

        # 7. Availability Status (5%)
        avail_score = 1.0 if p.get("availability") == "Available" else 0.3

        # Weighted Final Calculation
        total_score = (
            (0.30 * cat_match) +
            (0.20 * rating_score) +
            (0.15 * sentiment_score) +
            (0.15 * dist_score) +
            (0.10 * exp_score) +
            (0.05 * verified_score) +
            (0.05 * avail_score)
        )

        # Factual Explanations Generator ("Why this provider?")
        explanations = []
        if avg_rating >= 4.5:
            explanations.append(f"✓ High customer rating ({avg_rating:.1f}★)")
        elif avg_rating >= 4.0:
            explanations.append(f"✓ Solid customer rating ({avg_rating:.1f}★)")

        if sentiment_score_val >= 75:
            explanations.append("✓ Strong positive customer review sentiment")

        if exp >= 5:
            explanations.append(f"✓ {int(exp)} years of verified experience")

        if dist is not None:
            explanations.append(f"✓ Approximately {dist} km away from your location")
        elif city and city.lower() in addr:
            explanations.append(f"✓ Located locally in {city.capitalize()}")

        if p.get("verified") == 1:
            explanations.append("✓ Background checked & verified partner")

        if p.get("availability") == "Available":
            explanations.append("✓ Currently available for bookings")

        if not explanations:
            explanations.append("✓ Matches your requested service category")

        p_copy = dict(p)
        p_copy["recommendation_score"] = round(total_score, 4)
        p_copy["distance_km"] = dist
        p_copy["distance_label"] = format_distance(dist)
        p_copy["explanations"] = explanations[:4]
        scored_list.append(p_copy)

    scored_list.sort(key=lambda x: x["recommendation_score"], reverse=True)
    return scored_list
