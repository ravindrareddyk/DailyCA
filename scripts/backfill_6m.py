import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta
from typing import List
from pydantic import BaseModel
from google import genai
from google.genai import types

api_key = os.environ.get("GEMINI_API_KEY", "").strip()
if not api_key:
    print("ERROR: GEMINI_API_KEY environment variable / secret is missing.")
    sys.exit(1)

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
MODEL_ID = "gemini-3.5-flash-lite"

# Months to backfill (June 2026 to November 2026)
TARGET_MONTHS = [
    ("2026-06", "June 2026", "2026-06-15"),
    ("2026-07", "July 2026", "2026-07-15"),
    ("2026-08", "August 2026", "2026-08-15"),
    ("2026-09", "September 2026", "2026-09-15"),
    ("2026-10", "October 2026", "2026-10-15"),
    ("2026-11", "November 2026", "2026-11-15"),
]

# 5 Thematic Batches per Month × 6 Articles per Batch = 30 Deep Magazine Articles per Month (180 Total across 6 Months)
THEMATIC_BATCHES = [
    (
        "Batch 1: Indian Polity, Constitution, Supreme Court & Governance",
        "National",
        "Polity & Governance",
        ["UPSC", "APPSC", "SSC"],
        "Major Indian Polity, Constitutional Amendments, Supreme Court landmark judgments, Parliament bills, Election Commission reforms, and Federalism developments"
    ),
    (
        "Batch 2: Economy, RBI Monetary Policy, Banking & Infrastructure",
        "National",
        "Economy & Banking",
        ["Banking", "UPSC", "SSC"],
        "RBI MPC decisions, banking regulations, fiscal deficit & GDP data, UPI/digital payments, taxation, agriculture, and national infrastructure milestones"
    ),
    (
        "Batch 3: Andhra Pradesh (APPSC) Schemes, Polavaram, Amaravati & State Economy",
        "Andhra Pradesh",
        "Government Schemes",
        ["APPSC", "UPSC"],
        "Andhra Pradesh State Government welfare schemes (Thalliki Vandanam, Annadata Sukhibhava, Deepam 2.0, Matsyakarula Sevalo), Swarna Andhra @2047 & P4 model, Polavaram Irrigation Project, Amaravati capital works, Kakinada Green Hydrogen Valley, and AP state awards/appointments"
    ),
    (
        "Batch 4: International Relations, Summits, Defence & Bilateral Treaties",
        "International",
        "Defence & IR",
        ["UPSC", "SSC"],
        "India's bilateral summits, BRICS+, G20, UN/Quad/SCO meetings, major global geopolitical developments, and Indian Armed Forces exercises/acquisitions"
    ),
    (
        "Batch 5: Science & Technology, ISRO, Environment, Ramsar & Social Schemes",
        "National",
        "Science & Tech",
        ["UPSC", "SSC", "Banking"],
        "ISRO space missions, AI/Quantum/Biotech breakthroughs, Ramsar wetlands, wildlife conservation, COP climate summits, and central government social sector schemes"
    ),
]

class MagazineArticle(BaseModel):
    id: str
    date: str
    region: str
    category: str
    exams: List[str]
    title: str
    summary: str
    detailedAnalysis: str
    prelimsPoints: List[str]
    mainsPerspective: str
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

class MonthlyBatchBundle(BaseModel):
    articles: List[MagazineArticle]
    flashcards: List[Flashcard]
    mcqs: List[MCQ]

client = genai.Client(api_key=api_key)

def generate_month_batch(month_code: str, month_label: str, anchor_date: str, batch_idx: int, batch_info: tuple) -> dict:
    batch_title, default_region, default_cat, default_exams, topic_scope = batch_info
    prompt = f"""
You are the Chief Editor of a premier 50-page monthly UPSC, APPSC (Andhra Pradesh), SSC, and Banking Current Affairs Magazine (like Vision IAS Monthly + Eenadu Pratibha).
Compile the **{month_label} ({month_code})** Monthly Magazine Compendium section for: **{batch_title}**.

Generate **6 comprehensive, magazine-grade articles** covering the most important verified events of **{month_label}** within this theme:
{topic_scope}

Strict Formatting Rules:
- Use realistic dates within {month_label} (e.g., "{month_code}-04", "{month_code}-11", "{month_code}-18", "{month_code}-25") for `date`, and unique IDs like "bf-{month_code}-b{batch_idx}-1".
- `region` must be strictly one of: "National", "International", or "Andhra Pradesh" (use "{default_region}" as primary focus).
- `category` must be strictly one of: "Polity & Governance", "Economy & Banking", "Science & Tech", "Environment", "Government Schemes", "Defence & IR".
- `exams`: choose applicable tags from ["UPSC", "APPSC", "SSC", "Banking"].
- `summary`: 60-word crisp overview (Who, What, Where, Why in news).
- `detailedAnalysis`: 150-200 word in-depth magazine explanation covering constitutional/statutory articles, historical background, institutional framework, and key data points.
- `prelimsPoints`: 4 to 5 crisp, factual exam bullets for Prelims, APPSC, SSC, and Banking.
- `mainsPerspective`: 3 sentences analyzing significance, challenges, and way forward for Mains/Interviews.
- Also generate **4 active-recall flashcards** and **4 exam-standard MCQs** (4 options each, `answerIndex` 0-3) based on these 6 articles.
"""
    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=MODEL_ID,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=MonthlyBatchBundle,
                ),
            )
            return json.loads(resp.text)
        except Exception as e:
            print(f"  Attempt {attempt + 1} failed for {month_code} Batch {batch_idx}: {e}")
            time.sleep(6 * (attempt + 1))
    return {"articles": [], "flashcards": [], "mcqs": []}

def merge_unique(new_items, old_items, key_fn):
    seen = {key_fn(x) for x in old_items if key_fn(x)}
    fresh = [x for x in new_items if key_fn(x) and key_fn(x) not in seen]
    return old_items + fresh, len(fresh)

os.makedirs("data", exist_ok=True)
last_updated_str = now_ist.strftime("%Y-%m-%d %I:%M %p IST")

for month_code, month_label, anchor_date in TARGET_MONTHS:
    monthly_file = f"data/{month_code}.json"
    monthly_data = {
        "month": month_code,
        "editionTitle": f"{month_label} Monthly Magazine Compendium",
        "lastUpdated": last_updated_str,
        "articles": [],
        "flashcards": [],
        "mcqs": []
    }

    if os.path.exists(monthly_file):
        try:
            with open(monthly_file, "r", encoding="utf-8") as f:
                existing = json.load(f)
                monthly_data["articles"] = existing.get("articles", [])
                monthly_data["flashcards"] = existing.get("flashcards", [])
                monthly_data["mcqs"] = existing.get("mcqs", [])
        except Exception:
            pass

    if len(monthly_data["articles"]) >= 25:
        print(f"Skipping {month_label} ({month_code}) — already has {len(monthly_data['articles'])} articles.")
        continue

    print(f"\n=== Generating {month_label} ({month_code}) Magazine Edition ===")
    for b_idx, batch_info in enumerate(THEMATIC_BATCHES, start=1):
        print(f"  -> {batch_info[0]}...")
        batch_result = generate_month_batch(month_code, month_label, anchor_date, b_idx, batch_info)

        monthly_data["articles"], added_a = merge_unique(
            batch_result.get("articles", []), monthly_data["articles"], lambda x: x.get("title")
        )
        monthly_data["flashcards"], added_f = merge_unique(
            batch_result.get("flashcards", []), monthly_data["flashcards"], lambda x: x.get("front")
        )
        monthly_data["mcqs"], added_m = merge_unique(
            batch_result.get("mcqs", []), monthly_data["mcqs"], lambda x: x.get("question")
        )
        print(f"     Added +{added_a} articles, +{added_f} flashcards, +{added_m} MCQs")
        time.sleep(4)  # Respect free-tier RPM rate limits

    monthly_data["lastUpdated"] = last_updated_str
    with open(monthly_file, "w", encoding="utf-8") as f:
        json.dump(monthly_data, f, indent=2, ensure_ascii=False)

    print(f"Saved {monthly_file}: {len(monthly_data['articles'])} total deep articles.")

# Update data/manifest.json so index.html automatically loads all months
available_months = sorted(
    [fn.replace(".json", "") for fn in os.listdir("data") if fn.endswith(".json") and fn != "manifest.json"],
    reverse=True
)
with open("data/manifest.json", "w", encoding="utf-8") as f:
    json.dump({"months": available_months, "lastUpdated": last_updated_str}, f, indent=2)

print(f"\nBackfill complete! Available monthly editions in data/manifest.json: {available_months}")
