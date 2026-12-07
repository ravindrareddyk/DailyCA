import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from typing import List
from pydantic import BaseModel
from google import genai
from google.genai import types

# 1. Verify API key exists
api_key = os.environ.get("GEMINI_API_KEY", "").strip()
if not api_key:
    print("ERROR: GEMINI_API_KEY secret is missing or empty in GitHub Repository Secrets.")
    sys.exit(1)

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
today_str = now_ist.strftime("%Y-%m-%d")
readable_date = now_ist.strftime("%B %d, %Y")

# 2. Define strict JSON output schema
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

prompt = f"""
You are an expert UPSC, SSC, and Banking exam educator. Search for the most important Indian and global current affairs from the past 24 hours up to {readable_date} (IST).
Focus strictly on: Polity & Governance, Economy & Banking, Science & Technology, Environment, Defence & IR, and Government Schemes.

Generate 6 high-yield articles, 6 flashcards, and 5 MCQs.
Rules:
- Use today's date "{today_str}" for all article dates and IDs (e.g., "ca-{today_str}-1").
- category must be one of: "Polity & Governance", "Economy & Banking", "Science & Tech", "Environment", "Government Schemes", "Defence & IR".
- summary should be ~60 words covering Who, What, Where, and Key Figures.
- prelimsPoints should contain 2 to 3 crisp factual bullets.
- mainsPerspective should be 2 sentences on analytical significance.
- options must have exactly 4 choices, and answerIndex must be 0, 1, 2, or 3.
"""

try:
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            response_mime_type="application/json",
            response_schema=DailyCABundle,
            temperature=0.2,
        ),
    )
except Exception as e:
    print(f"Gemini API call failed: {e}")
    sys.exit(1)

raw_text = (response.text or "").strip()
# Extract JSON object safely in case any wrapper text exists
match = re.search(r"\{.*\}", raw_text, flags=re.DOTALL)
if not match:
    print(f"Failed to find JSON in model output:\n{raw_text[:500]}")
    sys.exit(1)

new_data = json.loads(match.group(0))

# 3. Load existing news.json and merge
existing = {"lastUpdated": "", "articles": [], "flashcards": [], "mcqs": []}
if os.path.exists("news.json"):
    try:
        with open("news.json", "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception as e:
        print(f"Warning: Could not read existing news.json ({e}), starting fresh.")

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
