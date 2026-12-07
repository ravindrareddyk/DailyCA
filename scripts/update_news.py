import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from typing import List
from pydantic import BaseModel
from google import genai
from google.genai import types

api_key = os.environ.get("GEMINI_API_KEY", "").strip()
if not api_key:
    print("ERROR: GEMINI_API_KEY secret is missing or empty in GitHub Repository Secrets.")
    sys.exit(1)

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
today_str = now_ist.strftime("%Y-%m-%d")
readable_date = now_ist.strftime("%B %d, %Y")

MODEL_ID = "gemini-3.5-flash-lite"

# Official & trusted Indian RSS feeds (100% free, no API keys needed)
RSS_FEEDS = [
    ("PIB Press Releases", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
    ("The Hindu National", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("The Hindu Economy", "https://www.thehindu.com/business/Economy/feeder/default.rss"),
    ("The Hindu Sci-Tech", "https://www.thehindu.com/sci-tech/feeder/default.rss"),
    ("LiveMint Economy", "https://www.livemint.com/rss/economy"),
]

def fetch_rss_headlines(limit_per_feed=8) -> str:
    collected = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; DailyCABot/1.0)"}
    for source_name, url in RSS_FEEDS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            items = root.findall(".//item")[:limit_per_feed]
            for item in items:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                # Strip basic HTML tags from description
                clean_desc = ET.tostring(ET.fromstring(f"<d>{desc}</d>"), encoding="unicode", method="text") if "<" in desc else desc
                if title:
                    collected.append(f"[{source_name}] {title} — {clean_desc[:220]}")
        except Exception as e:
            print(f"Warning: Could not fetch {source_name}: {e}")
    return "\n".join(collected)

class Article(BaseModel):
    id: str
    date: str
    category: str
    exams: List[str]
    title: str
    summary: str
    prelimsPoints: List[str]
    mainsPerspective: str
    source: str

class Flashcard(BaseModel):
    id: str
    category: str
    front: str
    back: str

class MCQ(BaseModel):
    id: str
    category: str
    examTag: str
    question: str
    options: List[str]
    answerIndex: int
    explanation: str

class DailyCABundle(BaseModel):
    articles: List[Article]
    flashcards: List[Flashcard]
    mcqs: List[MCQ]

print("Step 1: Fetching live headlines from PIB, The Hindu, and Mint RSS feeds...")
live_headlines = fetch_rss_headlines()
if not live_headlines:
    print("ERROR: Could not fetch any RSS headlines.")
    sys.exit(1)

print(f"Fetched {len(live_headlines.splitlines())} raw news items. Generating exam briefing with {MODEL_ID}...")

prompt = f"""
You are an expert UPSC, SSC, and Banking exam educator. Today is {readable_date} (IST).
Below are live news headlines and summaries fetched today from PIB, The Hindu, and Mint:

{live_headlines}

Select the 6 MOST exam-relevant items for UPSC Civil Services, SSC CGL, and IBPS/RBI Banking exams (prioritizing Polity & Governance, Economy & Banking, Science & Tech, Environment, Defence & IR, and Government Schemes; ignore routine crime/politics/entertainment).

Convert them into the required JSON schema:
- Use today's date "{today_str}" for all article dates and IDs (e.g., "ca-{today_str}-1", "fc-{today_str}-1", "mcq-{today_str}-1").
- category must be strictly one of: "Polity & Governance", "Economy & Banking", "Science & Tech", "Environment", "Government Schemes", "Defence & IR".
- summary: ~60 words covering Who, What, Where, and Key Figures.
- prelimsPoints: 2 to 3 crisp factual bullets for Prelims/SSC/Banking.
- mainsPerspective: 2 sentences on analytical significance for UPSC Mains / interviews.
- Create 6 flashcards and 5 competitive exam MCQs (4 options each, answerIndex 0-3) based on these 6 items.
"""

client = genai.Client(api_key=api_key)

try:
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DailyCABundle,
        ),
    )
    new_data = json.loads(response.text)
except Exception as e:
    print(f"Gemini generation failed: {e}")
    sys.exit(1)

# Merge with existing news.json
existing = {"lastUpdated": "", "articles": [], "flashcards": [], "mcqs": []}
if os.path.exists("news.json"):
    try:
        with open("news.json", "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        pass

existing_titles = {a.get("title") for a in existing.get("articles", [])}
fresh_articles = [a for a in new_data.get("articles", []) if a.get("title") not in existing_titles]

existing_fronts = {c.get("front") for c in existing.get("flashcards", [])}
fresh_cards = [c for c in new_data.get("flashcards", []) if c.get("front") not in existing_fronts]

existing_qs = {q.get("question") for q in existing.get("mcqs", [])}
fresh_mcqs = [q for q in new_data.get("mcqs", []) if q.get("question") not in existing_qs]

merged = {
    "lastUpdated": now_ist.strftime("%Y-%m-%d %I:%M %p IST"),
    "articles": (fresh_articles + existing.get("articles", []))[:60],
    "flashcards": (fresh_cards + existing.get("flashcards", []))[:50],
    "mcqs": (fresh_mcqs + existing.get("mcqs", []))[:40],
}

with open("news.json", "w", encoding="utf-8") as f:
    json.dump(merged, f, indent=2, ensure_ascii=False)

print(f"Success! Updated news.json for {today_str} (+{len(fresh_articles)} articles, +{len(fresh_cards)} cards, +{len(fresh_mcqs)} MCQs)")
