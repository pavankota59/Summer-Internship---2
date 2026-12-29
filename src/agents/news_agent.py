import logging
from src.tools.newsapi_tool import fetch_recent_news, fetch_recent_news_with_meta

logger = logging.getLogger(__name__)

def evaluate_relevance_and_sentiment(title: str, desc: str) -> tuple:
    """
    Tags news items with relevance (High, Medium, Low) and simple sentiment indicators
    based on key operational indicators.
    """
    text = (title + " " + desc).lower()
    
    # Simple heuristic indicators for operational importance
    high_impact_keywords = ["hydrogen", "acquisition", "billion", "tariff", "deal", "contract", "earnings", "profit", "margin", "nvidia", "partnership"]
    medium_impact_keywords = ["expansion", "hiring", "attrition", "launch", "stability", "agreement"]
    
    sentiment = "Neutral"
    if any(pos in text for pos in ["growth", "expansion", "deal", "bagged", "secures", "revised", "partnership", "stabilizes"]):
        sentiment = "Positive"
    elif any(neg in text for neg in ["headwinds", "slows", "caution", "drop", "decline", "layoff"]):
        sentiment = "Cautious"
        
    relevance = "Low"
    if any(hk in text for hk in high_impact_keywords):
        relevance = "High"
    elif any(mk in text for mk in medium_impact_keywords):
        relevance = "Medium"
        
    return relevance, sentiment

def run_news_agent(ticker: str, days: int = 7) -> dict:
    """
    Executes the News Agent task. Pulls news from the last `days` days for the ticker
    and generates a structured markdown news digest with impact tags and linked citations.
    """
    logger.info(f"News Agent checking {days}-day news digest for ticker: {ticker}")
    # Preserve mockability if a test patches `fetch_recent_news` directly
    if getattr(fetch_recent_news, "__module__", "") != "src.tools.newsapi_tool":
        articles = fetch_recent_news(ticker, ticker)
        source_mode = "mock"
        source_reason = "Patched fetch_recent_news"
    else:
        meta = fetch_recent_news_with_meta(ticker, ticker, days=days)
        articles = meta["articles"]
        source_mode = meta["source_mode"]
        source_reason = meta.get("reason", "")

    if not articles:
        return {
            "success": True,
            "source_mode": source_mode,
            "source_reason": source_reason,
            "lookback_days": days,
            "digest": f"No material news identified in the last {days} days.",
            "items": []
        }

    digest_parts = []
    digest_parts.append(f"### Recent News & Sentiment Analysis (Last {days} Days)")

    structured_items = []
    for art in articles:
        title = art.get("title", "News Headline")
        desc = art.get("description", "No description available.")
        source = art.get("source", "Publisher")
        pub_time = art.get("published_at", "")
        date_str = pub_time[:10] if pub_time else "N/A"
        url = art.get("url", "#")

        relevance, sentiment = evaluate_relevance_and_sentiment(title, desc)

        item = {
            "title": title,
            "source": source,
            "date": date_str,
            "url": url,
            "description": desc,
            "relevance": relevance,
            "sentiment": sentiment
        }
        structured_items.append(item)

        if url and url.startswith("http"):
            cite_md = f"[[{source}, {date_str}]]({url})"
        else:
            cite_md = f"[Source: {source}, {date_str}]"

        digest_parts.append(
            f"- **{title}** {cite_md}\n"
            f"  - *Impact Relevance*: **{relevance}** | *Sentiment*: **{sentiment}**\n"
            f"  - *Summary*: {desc}"
        )

    digest_text = "\n\n".join(digest_parts)

    # Explainable sentiment summary
    pos_count = sum(1 for it in structured_items if it["sentiment"] == "Positive")
    neg_count = sum(1 for it in structured_items if it["sentiment"] in ("Cautious", "Negative"))
    neu_count = sum(1 for it in structured_items if it["sentiment"] == "Neutral")
    total = max(len(structured_items), 1)
    sentiment_score = round(((pos_count - neg_count) / total) * 100)
    if sentiment_score >= 20:
        sentiment_label = "Positive"
    elif sentiment_score <= -20:
        sentiment_label = "Negative"
    else:
        sentiment_label = "Neutral"
    major_events = [it for it in structured_items if it["relevance"] == "High"]

    return {
        "success": True,
        "source_mode": source_mode,
        "source_reason": source_reason,
        "lookback_days": days,
        "digest": digest_text,
        "items": structured_items,
        "sentiment_summary": {
            "positive": pos_count,
            "negative": neg_count,
            "neutral": neu_count,
            "total": len(structured_items),
            "score": sentiment_score,
            "label": sentiment_label,
            "major_events_count": len(major_events),
        },
        "major_events": major_events,
    }
