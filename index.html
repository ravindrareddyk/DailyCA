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

# Expanded 18-Feed Source List ensuring zero blind spots across Defence, Sci-Tech, APPSC, Economy & World
RSS_FEEDS = [
    ("PIB Press Releases", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
    ("PIB Defence Releases", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
    ("The Hindu National", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("The Hindu International", "https://www.thehindu.com/news/international/feeder/default.rss"),
    ("The Hindu Economy", "https://www.thehindu.com/business/Economy/feeder/default.rss"),
    ("The Hindu Markets & Banking", "https://www.thehindu.com/business/markets/feeder/default.rss"),
    ("The Hindu Sci-Tech", "https://www.thehindu.com/sci-tech/feeder/default.rss"),
    ("The Hindu Technology", "https://www.thehindu.com/sci-tech/technology/feeder/default.rss"),
    ("The Hindu Environment", "https://www.thehindu.com/sci-tech/energy-and-environment/feeder/default.rss"),
    ("The Hindu Andhra Pradesh", "https://www.thehindu.com/news/national/andhra-pradesh/feeder/default.rss"),
    ("The Hindu Telangana", "https://www.thehindu.com/news/national/telangana/feeder/default.rss"),
    ("Indian Express Explained", "https://indianexpress.com/section/explained/feed/"),
    ("Indian Express India", "https://indianexpress.com/section/india/feed/"),
    ("Indian Express Technology", "https://indianexpress.com/section/technology/feed/"),
    ("LiveMint Economy", "https://www.livemint.com/rss/economy"),
    ("LiveMint Companies & Defence", "https://www.livemint.com/rss/companies"),
    ("Down To Earth Environment", "https://www.downtoearth.org.in/rss/environment"),
    ("New Indian Express AP", "https://www.newindianexpress.com/states/andhra-pradesh/rssfeed/?id=174&getXmlFeed=true"),
]

def fetch_rss_headlines(limit_per_feed=12) -> str:
    collected = []
    seen = set()
    headers = {"User-Agent": "Mozilla/5.0 (compatible; DailyCAMagazineBot/3.0)"}
    for source_name, url in RSS_FEEDS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            items = root.findall(".//item")[:limit_per_feed]
            for item in items:
                title = (item.findtext("title") or "").strip()
                if not title or title in seen:
                    continue
                seen.add(title)
                desc = (item.findtext("description") or "").strip()
                if "<" in desc:
                    try:
                        desc = ET.tostring(ET.fromstring(f"<d>{desc}</d>"), encoding="unicode", method="text")
                    except Exception:
                        pass
                collected.append(f"[{source_name}] {title} — {desc.strip()[:340]}")
        except Exception as e:
            print(f"Warning: Could not fetch {source_name}: {e}")
    return "\n".join(collected)

class MagazineArticle(BaseModel):
    id: str
    date: str
    region: str
    category: str
    gsPaper: str
    exams: List[str]
    newsContext: str
    title: str
    summary: str
    detailedPoints: List[str]
    prelimsPoints: List[str]
    mainsValueAddition: str
    mainsQuestion: str
    examTrap: str
    keyTerms: List[str]
    source: str

class Flashcard(BaseModel):
    id: str
    region: str
    category: str
    newsContext: str
    front: str
    back: str
    explanation: List[str]

class MCQ(BaseModel):
    id: str
    region: str
    category: str
    examTag: str
    newsContext: str
    question: str
    options: List[str]
    answerIndex: int
    explanation: str

class MagazineEditionBatch(BaseModel):
    articles: List[MagazineArticle]
    flashcards: List[Flashcard]
    mcqs: List[MCQ]

print("Step 1: Fetching 180+ live headlines across 18 National, Defence, Sci-Tech, International & AP feeds...")
live_headlines = fetch_rss_headlines()
if not live_headlines:
    print("ERROR: Could not fetch any RSS headlines.")
    sys.exit(1)

client = genai.Client(api_key=api_key)

def generate_batch(batch_label: str, focus_instruction: str, id_prefix: str) -> dict:
    prompt = f"""
You are the Academic Director of a premier IAS Coaching Institute (Vision IAS PT365 / Mains 365 & NEXT IAS standard) preparing current affairs for UPSC Civil Services, APPSC Group 1 & 2 (Andhra Pradesh), SSC, and RBI/Banking exams.
Today is {readable_date} (IST).

Below are today's raw news feeds:
{live_headlines}

TASK ({batch_label}):
{focus_instruction}

STRICT IAS INSTITUTE EDITORIAL STANDARDS:
1. 100% NON-PARTISAN & INSTITUTIONAL TONE: NEVER mention political party names or acronyms (no BJP, Congress, APCC, TPCC, TDP, YSRCP, BRS, AAP, TMC, etc.). Frame all policy debates strictly through Constitutional Articles, Statutory Sections (e.g., AP Reorganisation Act, 2014), Supreme Court judgments, and Committee recommendations.
2. INLINE YELLOW HIGHLIGHTS: Wrap high-yield Prelims dates, rupee/dollar amounts, percentages, weapons/UAV names, Constitutional Articles/Sections, and key institutions inside double equals like ==this==.
3. Use today's date "{today_str}" for all article dates and IDs (e.g., "{id_prefix}-{today_str}-1").
4. region must be strictly one of: "National", "International", or "Andhra Pradesh".
5. category must be strictly one of: "Polity & Governance", "Economy & Banking", "Science & Tech", "Environment", "Government Schemes", "Defence & IR".
6. gsPaper: Explicit UPSC GS Paper & Syllabus tag (e.g., "GS Paper III · Defence Indigenisation & Modern Warfare").
7. newsContext: 1–2 sentences explaining the exact current affairs trigger (Why in News).
8. summary: 2 crisp sentences with ==yellow highlights== on core facts.
9. detailedPoints: Exactly 4 step-by-step numbered analytical points:
   - "1. Context & Why in News: ..."
   - "2. Core Provisions & Technical/Data Specifications: ..."
   - "3. Constitutional / Statutory / Doctrinal Framework: ..."
   - "4. Way Forward & Governance/Strategic Impact: ..."
10. prelimsPoints: 3 to 4 crisp factual bullets with ==yellow highlights==.
11. mainsValueAddition: 2 sentences citing relevant Supreme Court judgments, Committees, or national policies for Mains enrichment.
12. mainsQuestion: One analytical 150-word UPSC/APPSC Mains practice question ending with "(150 Words)".
13. examTrap: 1–2 sentences warning about a subtle Prelims/MCQ trap or distinction.
14. keyTerms: 4 to 6 short revision keywords.
15. Flashcards & MCQs: Generate 4 context-linked flashcards (with `newsContext` on front and 4-step `explanation` list on back) and 4 UPSC-pattern statement-based MCQs ("How many of the statements given above are correct?" / "Which of the statements given above are correct?").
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
    print("Step 2A: Generating Batch 1 (National Polity, Governance, Supreme Court & Welfare Schemes - 8 deep articles)...")
    batch_1 = generate_batch(
        "Batch 1: National Polity, Governance & Schemes",
        "Select the 8 MOST important National items covering Indian Polity & Governance, Parliament/Supreme Court, Social Justice, and Union Government Schemes.",
        "mag-b1"
    )
    time.sleep(3)

    print("Step 2B: Generating Batch 2 (Defence, Modern Warfare/UAVs, Sci-Tech, Economy, Environment & IR - 8 deep articles)...")
    batch_2 = generate_batch(
        "Batch 2: Defence, Sci-Tech, Economy, Environment & International Relations",
        "Select the 8 MOST important items covering Defence Trials & Modern Warfare (UAVs, missiles, naval/air systems), Science & Technology/ISRO, RBI/Economy & Banking, Environment/Biodiversity, and International Relations (at least 2 Defence/Sci-Tech and 2 International items).",
        "mag-b2"
    )
    time.sleep(3)

    print("Step 2C: Generating Batch 3 (Andhra Pradesh APPSC Governance, Infrastructure, Economy & Schemes - 8 deep articles)...")
    batch_3 = generate_batch(
        "Batch 3: Andhra Pradesh (APPSC) & Regional Focus",
        "Select the 8 MOST important Andhra Pradesh (APPSC Group 1 & 2) items covering AP state policies, Amaravati/Polavaram/port infrastructure, state welfare schemes, coastal economy, and AP-linked national events (set region='Andhra Pradesh' and include 'APPSC' in exams).",
        "mag-b3"
    )
except Exception as e:
    print(f"Gemini magazine generation failed: {e}")
    sys.exit(1)

combined_articles = batch_1.get("articles", []) + batch_2.get("articles", []) + batch_3.get("articles", [])
combined_cards = batch_1.get("flashcards", []) + batch_2.get("flashcards", []) + batch_3.get("flashcards", [])
combined_mcqs = batch_1.get("mcqs", []) + batch_2.get("mcqs", []) + batch_3.get("mcqs", [])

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

available_months = sorted([fn.replace(".json", "") for fn in os.listdir("data") if fn.endswith(".json") and fn != "manifest.json"], reverse=True)
with open("data/manifest.json", "w", encoding="utf-8") as f:
    json.dump({"months": available_months, "lastUpdated": monthly_data["lastUpdated"]}, f, indent=2)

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
        "articles": root_articles[:300],
        "flashcards": root_cards[:240],
        "mcqs": root_mcqs[:180],
    }, f, indent=2, ensure_ascii=False)

print(f"Magazine Edition Updated ({month_str}): +{added_art} deep articles (Total this month: {len(monthly_data['articles'])} articles)")
