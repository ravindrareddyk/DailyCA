import json
import os
import sys
import time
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
month_str = now_ist.strftime("%Y-%m")
readable_date = now_ist.strftime("%B %d, %Y")

MODEL_ID = "gemini-3.5-flash-lite"

# Comprehensive 12-Feed Magazine Source List (National, International, Environment, Economy & Andhra Pradesh)
RSS_FEEDS = [
    ("PIB Press Releases", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
    ("The Hindu National", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("The Hindu International", "https://www.thehindu.com/news/international/feeder/default.rss"),
    ("The Hindu Economy", "https://www.thehindu.com/business/Economy/feeder/default.rss"),
    ("The Hindu Sci-Tech", "https://www.thehindu.com/sci-tech/feeder/default.rss"),
    ("The Hindu Environment", "https://www.thehindu.com/sci-tech/energy-and-environment/feeder/default.rss"),
    ("The Hindu Andhra Pradesh", "https://www.thehindu.com/news/national/andhra-pradesh/feeder/default.rss"),
    ("Indian Express Explained", "https://indianexpress.com/section/explained/feed/"),
    ("Indian Express India", "https://indianexpress.com/section/india/feed/"),
    ("LiveMint Economy", "https://www.livemint.com/rss/economy"),
    ("Down To Earth Environment", "https://www.downtoearth.org.in/rss/environment"),
    ("New Indian Express AP", "https://www.newindianexpress.com/states/andhra-pradesh/rssfeed/?id=174&getXmlFeed=true"),
]

def fetch_rss_headlines(limit_per_feed=10) -> str:
    collected = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; DailyCAMagazineBot/2.0)"}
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
                if "<" in desc:
                    try:
                        desc = ET.tostring(ET.fromstring(f"<d>{desc}</d>"), encoding="unicode", method="text")
                    except Exception:
                        pass
                if title:
                    collected.append(f"[{source_name}] {title} — {desc.strip()[:320]}")
        except Exception as e:
            print(f"Warning: Could not fetch {source_name}: {e}")
    return "\n".join(collected)

class MagazineArticle(BaseModel):
    id: str
    date: str
    region: str
    category: str
    exams: List[str]
    title: str
    summary: str
    detailedPoints: List[str]
    prelimsPoints: List[str]
    mainsPerspective: str
    examTrap: str
    keyTerms: List[str]
    source: str

class Flashcard(BaseModel):
    id: str
    region: str
    category: str
    front: str
    back: str

class MCQ(BaseModel):
    id: str
    region: str
    category: str
    examTag: str
    question: str
    options: List[str]
    answerIndex: int
    explanation: str

class MagazineEditionBatch(BaseModel):
    articles: List[MagazineArticle]
    flashcards: List[Flashcard]
    mcqs: List[MCQ]

print("Step 1: Fetching 120+ live headlines across 12 National, International, Sci-Tech & AP feeds...")
live_headlines = fetch_rss_headlines()
if not live_headlines:
    print("ERROR: Could not fetch any RSS headlines.")
    sys.exit(1)

client = genai.Client(api_key=api_key)

def generate_batch(batch_label: str, focus_instruction: str, id_prefix: str) -> dict:
    prompt = f"""
You are the Chief Editor of a visual, NCERT-style competitive exam current affairs guide for UPSC, APPSC (Andhra Pradesh), SSC, and Banking.
Today is {readable_date} (IST).

Below are today's raw news feeds:
{live_headlines}

TASK ({batch_label}):
{focus_instruction}

Write SCANNABLE, STEP-BY-STEP, HIGH-RETENTION study cards (NO dense paragraphs):
- Wrap the most important Prelims facts, dates, rupee/dollar amounts, percentages, articles/sections, and key names inside double equals like ==this== so the UI highlights them in bright yellow.
- Use today's date "{today_str}" for all article dates and IDs (e.g., "{id_prefix}-{today_str}-1").
- region must be strictly one of: "National", "International", or "Andhra Pradesh".
- category must be strictly one of: "Polity & Governance", "Economy & Banking", "Science & Tech", "Environment", "Government Schemes", "Defence & IR".
- exams: applicable tags from ["UPSC", "APPSC", "SSC", "Banking"].
- summary: 2 crisp sentences with ==yellow highlights== on the core Who/What/Where/Figures.
- detailedPoints: Exactly 4 numbered step-by-step points formatted with bold lead-ins:
  1. "1. Context & Trigger: ..."
  2. "2. Key Provisions & Numbers: ..."
  3. "3. Constitutional / Statutory Basis: ..."
  4. "4. Regional / APPSC & National Impact: ..."
  (Include ==yellow highlights== inside each step).
- prelimsPoints: 3 to 4 crisp factual bullets with ==yellow highlights== for Prelims, APPSC, SSC, and Banking.
- mainsPerspective: 2 sentences covering analytical significance and way forward for Mains/Interviews.
- examTrap: 1–2 sentences warning about a common Prelims/MCQ trap or confusing distinction (e.g., statutory vs constitutional, ministry/scheme confusion, year/limit trap).
- keyTerms: 4 to 6 short key-term tags (schemes, articles, acts, organizations) for last-minute pill revision.
- Also generate 5 active-recall flashcards (with ==yellow highlights== in `back`) and 5 exam MCQs (4 options, answerIndex 0-3) from these exact topics.
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=MagazineEditionBatch,
        ),
    )
    return json.loads(response.text)

try:
    print("Step 2A: Generating Batch 1 (Polity, Governance, Schemes & Andhra Pradesh APPSC - 8 deep articles)...")
    batch_1 = generate_batch(
        "Batch 1: Polity, Schemes & Andhra Pradesh",
        "Select the 8 MOST important items covering Indian Polity & Governance, Supreme Court/Parliament, Social Justice, Government Schemes, and at least 3 dedicated Andhra Pradesh (APPSC) governance/welfare/infrastructure items.",
        "mag-b1"
    )
    time.sleep(3)

    print("Step 2B: Generating Batch 2 (Economy, Banking, Sci-Tech, Environment & International - 8 deep articles)...")
    batch_2 = generate_batch(
        "Batch 2: Economy, Banking, Sci-Tech, Environment & IR",
        "Select the 8 MOST important items covering RBI/Economy & Banking, Science & Technology/ISRO, Environment/Biodiversity/Climate, and International Relations/Defence (at least 3 International items).",
        "mag-b2"
    )
except Exception as e:
    print(f"Gemini magazine generation failed: {e}")
    sys.exit(1)

combined_articles = batch_1.get("articles", []) + batch_2.get("articles", [])
combined_cards = batch_1.get("flashcards", []) + batch_2.get("flashcards", [])
combined_mcqs = batch_1.get("mcqs", []) + batch_2.get("mcqs", [])

# Save into unlimited Monthly Magazine Archive (data/YYYY-MM.json)
os.makedirs("data", exist_ok=True)
monthly_file = f"data/{month_str}.json"
monthly_data = {"month": month_str, "lastUpdated": "", "articles": [], "flashcards": [], "mcqs": []}

if os.path.exists(monthly_file):
    try:
        with open(monthly_file, "r", encoding="utf-8") as f:
            monthly_data = json.load(f)
    except Exception:
        pass

def merge_unique(new_items, old_items, key_fn):
    seen = {key_fn(x) for x in old_items if key_fn(x)}
    fresh = [x for x in new_items if key_fn(x) and key_fn(x) not in seen]
    return fresh + old_items, len(fresh)

monthly_data["lastUpdated"] = now_ist.strftime("%Y-%m-%d %I:%M %p IST")
monthly_data["articles"], added_art = merge_unique(combined_articles, monthly_data.get("articles", []), lambda x: x.get("title"))
monthly_data["flashcards"], added_fc = merge_unique(combined_cards, monthly_data.get("flashcards", []), lambda x: x.get("front"))
monthly_data["mcqs"], added_mcq = merge_unique(combined_mcqs, monthly_data.get("mcqs", []), lambda x: x.get("question"))

with open(monthly_file, "w", encoding="utf-8") as f:
    json.dump(monthly_data, f, indent=2, ensure_ascii=False)

# Update manifest of available monthly magazines
available_months = sorted([fn.replace(".json", "") for fn in os.listdir("data") if fn.endswith(".json") and fn != "manifest.json"], reverse=True)
with open("data/manifest.json", "w", encoding="utf-8") as f:
    json.dump({"months": available_months, "lastUpdated": monthly_data["lastUpdated"]}, f, indent=2)

# Also keep rolling latest 250 articles in root news.json for fast initial load
existing_root = {"lastUpdated": "", "articles": [], "flashcards": [], "mcqs": []}
if os.path.exists("news.json"):
    try:
        with open("news.json", "r", encoding="utf-8") as f:
            existing_root = json.load(f)
    except Exception:
        pass

root_articles, _ = merge_unique(combined_articles, existing_root.get("articles", []), lambda x: x.get("title"))
root_cards, _ = merge_unique(combined_cards, existing_root.get("flashcards", []), lambda x: x.get("front"))
root_mcqs, _ = merge_unique(combined_mcqs, existing_root.get("mcqs", []), lambda x: x.get("question"))

with open("news.json", "w", encoding="utf-8") as f:
    json.dump({
        "lastUpdated": monthly_data["lastUpdated"],
        "articles": root_articles[:250],
        "flashcards": root_cards[:200],
        "mcqs": root_mcqs[:150],
    }, f, indent=2, ensure_ascii=False)

print(f"Magazine Edition Updated ({month_str}): +{added_art} deep articles (Total this month: {len(monthly_data['articles'])} articles ≈ {max(1, len(monthly_data['articles']) // 3)} print pages)")
