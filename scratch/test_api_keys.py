"""
API Key Verification Script
Tests: Google Gemini, Grok (xAI), Tavily, NewsAPI
"""
import sys
import os

# Fix console encoding on Windows
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass

# Add project root to path and load .env
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv()

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"

print("=" * 60)
print("  AlphaAgents — API Key Verification")
print("=" * 60)

# ── 1. Google Gemini ───────────────────────────────────────────
print("\n[1/4] Testing Google Gemini API...")
try:
    from google import genai
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        print(f"  {FAIL} GOOGLE_API_KEY not set in .env")
    else:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents="Reply with exactly: OK"
        )
        reply = response.text.strip()
        print(f"  {PASS} Gemini responded: '{reply}'")
except Exception as e:
    print(f"  {FAIL} Gemini error: {e}")

# ── 2. Grok (xAI) ─────────────────────────────────────────────
print("\n[2/4] Testing Grok (xAI) API...")
try:
    from openai import OpenAI
    xai_key = os.getenv("XAI_API_KEY")
    if not xai_key:
        print(f"  {FAIL} XAI_API_KEY not set in .env")
    else:
        client = OpenAI(
            api_key=xai_key,
            base_url="https://api.x.ai/v1"
        )
        completion = client.chat.completions.create(
            model="grok-3-mini",
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_tokens=5
        )
        reply = completion.choices[0].message.content.strip()
        print(f"  {PASS} Grok responded: '{reply}'")
except Exception as e:
    print(f"  {FAIL} Grok error: {e}")

# ── 3. Tavily ──────────────────────────────────────────────────
print("\n[3/4] Testing Tavily Search API...")
try:
    from tavily import TavilyClient
    tavily_key = os.getenv("TAVILY_API_KEY")
    if not tavily_key:
        print(f"  {FAIL} TAVILY_API_KEY not set in .env")
    else:
        client = TavilyClient(api_key=tavily_key)
        results = client.search(query="TCS stock India", max_results=1)
        count = len(results.get("results", []))
        print(f"  {PASS} Tavily returned {count} result(s)")
except Exception as e:
    print(f"  {FAIL} Tavily error: {e}")

# ── 4. NewsAPI ─────────────────────────────────────────────────
print("\n[4/4] Testing NewsAPI...")
try:
    import requests
    news_key = os.getenv("NEWS_API_KEY")
    if not news_key:
        print(f"  {FAIL} NEWS_API_KEY not set in .env")
    else:
        url = "https://newsapi.org/v2/top-headlines"
        params = {"country": "in", "pageSize": 1, "apiKey": news_key}
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            articles = resp.json().get("articles", [])
            print(f"  {PASS} NewsAPI returned {len(articles)} article(s)")
        else:
            data = resp.json()
            print(f"  {FAIL} NewsAPI HTTP {resp.status_code}: {data.get('message', resp.text)}")
except Exception as e:
    print(f"  {FAIL} NewsAPI error: {e}")

print("\n" + "=" * 60)
print("  Verification complete.")
print("=" * 60)
