import json
import os
import sys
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

client = genai.Client(api_key=api_key)

# STEP 1: Fetch grounded news using Google Search (no JSON mime type here)
search_prompt = f"""
Search for the 6 most important Indian and global current affairs from the past 24 hours up to {readable_date} (IST) relevant for UPSC, SSC, and Banking exams.
Cover: Polity & Governance, Economy & Banking, Science & Technology, Environment, Defence & IR, and Government Schemes.
For each of the 6 news items, provide:
1. Exact headline and category
2. Relevant exams (UPSC, SSC, Banking)
3. A 60-word factual summary (Who, What, Where, Key Figures)
4. 2-3 Prelims factual bullet points
5. 2 sentences on Mains/Interview analytical significance
6. Official source (e.g., PIB, RBI, The Hindu, ISRO)
"""

try:
    print("Step 1: Fetching live news with Google Search grounding...")
    search_resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=search_prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.2,
        ),
    )
    grounded_notes = search_resp.text
except Exception as e:
    print(f"Step 1 (Google Search grounding) failed: {e}")
    sys.exit(1)

# STEP 2: Convert grounded notes into strict JSON schema (no tools here)
format_prompt = f"""
Convert the following verified current affairs report into the required JSON schema.
Use today's date "{today_str}" for all article dates and IDs (e.g., "ca-{today_str}-1", "fc-{today_str}-1", "mcq-{today_str}-1").
Ensure category is strictly one of: "Polity & Governance", "Economy & Banking", "Science & Tech", "Environment", "Government Schemes", "Defence & IR".
Create 6 articles, 6 flashcards, and 5 competitive exam MCQs (each with 4 options and answerIndex 0-3) based strictly on this report:

{grounded_notes}
"""

try:
    print("Step 2: Formatting into strict JSON schema...")
    json_resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=format_prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DailyCABundle,
            temperature=0.1,
        ),
    )
    new_data = json.loads(json_resp.text)
except Exception as e:
    print(f"Step 2 (JSON formatting) failed: {e}")
    sys.exit(1)

# STEP 3: Merge with existing news.json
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
