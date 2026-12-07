import json
import os
import re
from datetime import datetime, timezone, timedelta
from google import genai
from google.genai import types

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
today_str = now_ist.strftime("%Y-%m-%d")
readable_date = now_ist.strftime("%B %d, %Y")

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = f"""
You are an expert UPSC, SSC, and Banking exam educator. Search for the most important Indian and global current affairs from the past 24 hours up to {readable_date} (IST).
Focus strictly on: Polity & Governance, Economy & Banking, Science & Technology, Environment, Defence, and Government Schemes.

Return ONLY valid raw JSON (no markdown code fences, no commentary) matching this exact schema:
{{
  "articles": [
    {{
      "id": "ca-{today_str}-1",
      "date": "{today_str}",
      "category": "Polity & Governance",
      "exams": ["UPSC", "SSC"],
      "title": "Concise exam-focused headline",
      "summary": "60-word crisp summary covering Who, What, Where, and Key Figures.",
      " PrelimsPoints": [
        "Key factual bullet 1",
        "Key factual bullet 2"
      ],
      "mainsPerspective": "2-3 sentence analytical significance for UPSC Mains / Banking interviews.",
      "source": "PIB / The Hindu / RBI"
    }}
  ],
  "flashcards": [
    {{
      "id": "fc-{today_str}-1",
      "category": "Economy & Banking",
      "front": "Direct factual question from today's news",
      "back": "Crisp, accurate answer with key figure/institution"
    }}
  ],
  "mcqs": [
    {{
      "id": "mcq-{today_str}-1",
      "category": "Polity & Governance",
      "examTag": "UPSC Prelims",
      "question": "Statement-based or direct competitive exam MCQ",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "answerIndex": 0,
      "explanation": "Clear explanation referencing today's current affair."
    }}
  ]
}}

Rules:
- Generate 6 to 8 high-yield articles, 6 flashcards, and 5 MCQs.
- Ensure category values use ONLY: "Polity & Governance", "Economy & Banking", "Science & Tech", "Environment", "Government Schemes", or "Defence & IR".
- Use exact key name "prelimsPoints" (lowercase p).
- Ensure answerIndex is an integer 0, 1, 2, or 3.
"""

response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=prompt,
    config=types.GenerateContentConfig(
        tools=[types.Tool(google_search=types.GoogleSearch())],
        temperature=0.2,
    ),
)

raw_text = response.text.strip()
# Strip markdown fences if model wraps output
raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()
new_data = json.loads(raw_text)

# Normalize key casing just in case
for art in new_data.get("articles", []):
    if " PrelimsPoints" in art:
        art["prelimsPoints"] = art.pop(" PrelimsPoints")

# Load existing news.json to keep rolling history (up to 60 items)
existing = {"lastUpdated": "", "articles": [], "flashcards": [], "mcqs": []}
if os.path.exists("news.json"):
    try:
        with open("news.json", "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        pass

# Deduplicate by title/front/question and prepend today's fresh items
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

print(f"Successfully updated news.json for {today_str} (+{len(fresh_articles)} articles)")
