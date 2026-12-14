"""
AI Review Analysis Service for Local Services Finder
Provides automated sentiment analysis, key aspect extraction, and review summarization.
Supports external AI API configuration via AI_API_KEY in .env with a robust local fallback.
"""

import os
import json
import re
import urllib.request
import urllib.error

def analyze_review(review_text):
    """
    Analyzes review text and returns a dictionary:
    {
        "sentiment": "Positive" | "Neutral" | "Negative",
        "sentiment_score": int (0-100),
        "summary": str,
        "aspects": dict,
        "is_fallback": bool
    }
    """
    if not review_text or not review_text.strip():
        return {
            "sentiment": "Neutral",
            "sentiment_score": 50,
            "summary": "No review text provided.",
            "aspects": {},
            "is_fallback": True
        }

    # Optional real AI analysis using Google's Generative Language REST API.
    # If no key is configured or the API is unavailable, the local fallback below is used.
    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("AI_API_KEY") or "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    if api_key:
        try:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            prompt = f"""Analyze this customer service review. Return ONLY valid JSON with these keys: sentiment (Positive, Neutral, or Negative), sentiment_score (0-100 integer), summary (one short sentence), aspects (object with Punctuality, Quality, Professionalism, Pricing, Communication values -1, 0, or 1). Review: {review_text}"""
            payload = json.dumps({"contents":[{"parts":[{"text":prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(endpoint, data=payload, headers={"Content-Type":"application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=12) as response:
                raw = json.loads(response.read().decode("utf-8"))
            text = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
            result = json.loads(text)
            sentiment = result.get("sentiment", "Neutral")
            if sentiment not in {"Positive", "Neutral", "Negative"}:
                sentiment = "Neutral"
            score = max(0, min(100, int(result.get("sentiment_score", 50))))
            aspects = result.get("aspects") if isinstance(result.get("aspects"), dict) else {}
            normalized_aspects = {
                k: (1 if v == 1 else -1 if v == -1 else 0)
                for k, v in aspects.items()
            }
            return {
                "sentiment": sentiment,
                "sentiment_score": score,
                "summary": str(result.get("summary") or "AI analyzed the customer review."),
                "aspects": normalized_aspects,
                "is_fallback": False
            }
        except Exception as e:
            print(f"Gemini review analysis unavailable: {e}. Falling back to local analysis.")

    # Local Rule-based & Lexicon Fallback Sentiment Analyzer
    text_lower = review_text.lower()

    positive_words = [
        "excellent", "great", "good", "amazing", "awesome", "fast", "prompt", "clean",
        "polite", "professional", "quick", "best", "perfect", "honest", "reliable",
        "punctual", "thorough", "expert", "satisfied", "recommend", "neat", "helpful", "friendly"
    ]
    negative_words = [
        "bad", "terrible", "poor", "slow", "late", "dirty", "rude", "unprofessional",
        "expensive", "overpriced", "worst", "waste", "horrible", "delay", "damaged",
        "broken", "unfinished", "messy", "careless", "regret"
    ]

    pos_count = sum(1 for w in positive_words if w in text_lower)
    neg_count = sum(1 for w in negative_words if w in text_lower)

    # Score calculation (0 - 100 scale)
    base_score = 70.0
    score = base_score + (pos_count * 10) - (neg_count * 15)
    score = max(10, min(98, score))

    if pos_count > neg_count or score >= 65:
        sentiment = "Positive"
    elif neg_count > pos_count or score <= 40:
        sentiment = "Negative"
    else:
        sentiment = "Neutral"

    # Aspect Extraction
    aspects = {
        "Punctuality": 1 if any(k in text_lower for k in ["punctual", "on time", "prompt", "quick", "fast", "time"]) else 0,
        "Quality": 1 if any(k in text_lower for k in ["quality", "excellent", "great", "perfect", "neat", "clean", "thorough"]) else 0,
        "Professionalism": 1 if any(k in text_lower for k in ["professional", "expert", "polite", "honest", "reliable", "friendly"]) else 0,
        "Pricing": -1 if any(k in text_lower for k in ["expensive", "overpriced", "costly"]) else (1 if any(k in text_lower for k in ["affordable", "reasonable", "fair price", "cheap"]) else 0),
        "Communication": 1 if any(k in text_lower for k in ["explained", "communication", "listen", "polite"]) else 0
    }

    # Generate Summary
    extracted_aspects = [k for k, v in aspects.items() if v == 1]
    if extracted_aspects:
        summary_aspects = ", ".join(extracted_aspects[:3])
        summary = f"Customer expressed satisfaction regarding {summary_aspects}."
    else:
        summary = f"Customer left a {sentiment.lower()} review regarding the service performance."

    return {
        "sentiment": sentiment,
        "sentiment_score": int(score),
        "summary": summary,
        "aspects": aspects,
        "is_fallback": True
    }


def get_review_insights(reviews_with_analysis):
    """
    Computes aggregate review insights for a provider profile from analyzed reviews.
    """
    if not reviews_with_analysis or len(reviews_with_analysis) < 2:
        return {
            "has_enough": False,
            "message": "Not enough reviews for meaningful AI insights."
        }

    total = len(reviews_with_analysis)
    positives = sum(1 for r in reviews_with_analysis if r.get("sentiment") == "Positive")
    neutrals = sum(1 for r in reviews_with_analysis if r.get("sentiment") == "Neutral")
    negatives = sum(1 for r in reviews_with_analysis if r.get("sentiment") == "Negative")

    pos_pct = round((positives / total) * 100)
    neu_pct = round((neutrals / total) * 100)
    neg_pct = round((negatives / total) * 100)

    # Count aspect mentions
    aspect_counts = {}
    concerns = []

    for r in reviews_with_analysis:
        aspect_data = r.get("aspect_data")
        if isinstance(aspect_data, str):
            try:
                aspect_data = json.loads(aspect_data)
            except Exception:
                aspect_data = {}

        if isinstance(aspect_data, dict):
            for aspect, val in aspect_data.items():
                if val == 1:
                    aspect_counts[aspect] = aspect_counts.get(aspect, 0) + 1
                elif val == -1:
                    if aspect not in concerns:
                        concerns.append(aspect)

    top_aspects = sorted(aspect_counts.items(), key=lambda x: x[1], reverse=True)
    top_aspect_names = [a[0] for a in top_aspects if a[1] > 0][:3]

    if not top_aspect_names:
        top_aspect_names = ["Quality", "Professionalism"]

    return {
        "has_enough": True,
        "total_analyzed": total,
        "positive_pct": pos_pct,
        "neutral_pct": neu_pct,
        "negative_pct": neg_pct,
        "top_aspects": top_aspect_names,
        "concerns": concerns if concerns else ["None reported"]
    }
