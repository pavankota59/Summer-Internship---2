import os
import logging
import requests
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Predefined mock news events for last 7 days
MOCK_NEWS_DATA = {
    "RELIANCE.NS": [
        {
            "source": "Economic Times",
            "title": "Reliance Industries expansion into green hydrogen facilities",
            "description": "Reliance details investment plan for new clean energy solar and green hydrogen giga-factories in Gujarat.",
            "url": "https://economictimes.indiatimes.com/reliance-green-hydrogen",
            "published_at": "2026-07-03T10:00:00Z"
        },
        {
            "source": "Bloomberg",
            "title": "Jio Platforms announces revised subscription tariff structure",
            "description": "Reliance Jio increases cellular pricing plans by 12-15% to boost average revenue per user (ARPU).",
            "url": "https://www.bloomberg.com/jio-tariff-hike",
            "published_at": "2026-07-05T08:30:00Z"
        }
    ],
    "TCS.NS": [
        {
            "source": "Reuters",
            "title": "TCS bags mega $1.5 billion deal in UK insurance sector",
            "description": "Tata Consultancy Services secures a long-term core transformation contract with a UK financial client.",
            "url": "https://www.reuters.com/tcs-uk-insurance-deal",
            "published_at": "2026-07-02T14:15:00Z"
        },
        {
            "source": "Business Standard",
            "title": "TCS attrition stabilizes as software industry hiring slows",
            "description": "Attrition levels drop to 12.1% at TCS, reflecting stabilization in enterprise employee turnover.",
            "url": "https://www.business-standard.com/tcs-attrition-levels",
            "published_at": "2026-07-04T11:45:00Z"
        }
    ],
    "INFY.NS": [
        {
            "source": "TechCrunch",
            "title": "Infosys expands global AI collaboration with NVIDIA",
            "description": "Infosys expands partnership to build generative AI solutions for telecommunications and retail enterprises.",
            "url": "https://techcrunch.com/infosys-nvidia-alliance",
            "published_at": "2026-07-01T09:00:00Z"
        },
        {
            "source": "Mint",
            "title": "Infosys signs $800M cloud transition deal with European retailer",
            "description": "Infosys to transform digital retail infrastructure using Cobalt cloud suite services.",
            "url": "https://livemint.com/infosys-800m-retail-contract",
            "published_at": "2026-07-06T06:00:00Z"
        }
    ]
}

def fetch_recent_news_with_meta(query: str, ticker: str = None, days: int = 7) -> dict:
    """
    Fetches news articles from the last `days` days matching a query and returns
    both the articles list and source health metadata ('live' | 'mock' | 'failed').
    """
    api_key = os.getenv("NEWS_API_KEY")

    if not api_key:
        logger.warning("NEWS_API_KEY not found. Returning mock news dataset.")
        return {
            "articles": _get_mock_news(query, ticker),
            "source_mode": "mock",
            "reason": "NEWS_API_KEY not configured",
        }

    try:
        logger.info(f"Calling NewsAPI for query: {query} (last {days} days)")
        lookback_date = (datetime.utcnow() - timedelta(days=int(days))).strftime("%Y-%m-%d")

        url = "https://newsapi.org/v2/everything"
        params = {
            "q": query,
            "from": lookback_date,
            "sortBy": "publishedAt",
            "language": "en",
            "apiKey": api_key,
            "pageSize": 5 if int(days) <= 7 else 8
        }

        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            articles = response.json().get("articles", [])
            news_items = []
            for art in articles:
                news_items.append({
                    "source": art.get("source", {}).get("name", "Unknown Source"),
                    "title": art.get("title", ""),
                    "description": art.get("description", ""),
                    "url": art.get("url", "#"),
                    "published_at": art.get("publishedAt", "")
                })
            if not news_items:
                return {
                    "articles": _get_mock_news(query, ticker),
                    "source_mode": "mock",
                    "reason": "No live articles returned; used fallback dataset",
                }
            return {
                "articles": news_items,
                "source_mode": "live",
                "reason": "",
            }
        else:
            logger.warning(f"NewsAPI error {response.status_code}: {response.text}. Using fallback.")
            return {
                "articles": _get_mock_news(query, ticker),
                "source_mode": "failed",
                "reason": f"HTTP {response.status_code}",
            }

    except Exception as e:
        logger.error(f"Failed to fetch NewsAPI data: {e}. Using fallback.")
        return {
            "articles": _get_mock_news(query, ticker),
            "source_mode": "failed",
            "reason": str(e),
        }


def fetch_recent_news(query: str, ticker: str = None, days: int = 7) -> list:
    """
    Fetches news articles from the last `days` days matching a query.
    If the API key is missing or calls fail, it falls back to mock news.
    """
    return fetch_recent_news_with_meta(query, ticker, days=days)["articles"]

def _get_mock_news(query: str, ticker: str = None) -> list:
    """
    Retrieves mock news articles based on query terms or ticker.
    """
    normalized_query = query.lower()
    
    # Try match by ticker first
    if ticker and ticker in MOCK_NEWS_DATA:
        return MOCK_NEWS_DATA[ticker]
        
    # Match query strings
    if "reliance" in normalized_query:
        return MOCK_NEWS_DATA["RELIANCE.NS"]
    elif "tcs" in normalized_query or "tata consultancy" in normalized_query:
        return MOCK_NEWS_DATA["TCS.NS"]
    elif "infosys" in normalized_query or "infy" in normalized_query:
        return MOCK_NEWS_DATA["INFY.NS"]
        
    # Generic fallback news (no placeholder example.com URLs — explicitly marked simulated)
    return [
        {
            "source": "Simulated Fallback",
            "title": f"Live news unavailable for {query}",
            "description": (
                "Configure NEWS_API_KEY for live headlines and verified publisher URLs. "
                "No live news articles were returned in this session."
            ),
            "url": "",
            "published_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "simulated": True,
        }
    ]
