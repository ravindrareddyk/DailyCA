import os
import json
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

# Fallback chain so transient 503 high-demand spikes never abort the 5:00 AM cron job
MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
]

IST = timezone(timedelta(hours=5, minutes=30))

# Specialized RSS feeds (using browser User-Agent + Google News site feeds where direct RSS blocks cloud IPs)
RSS_FEEDS = [
    # National, Polity, Governance & Schemes
    {"name": "The Hindu National", "url": "https://www.thehindu.com/news/national/feeder/default.rss", "region": "National"},
    {"name": "PIB Official Releases", "url": "https://news.google.com/rss/search?q=site:pib.gov.in+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "Indian Express Explained", "url": "https://news.google.com/rss/search?q=site:indianexpress.com/section/explained+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "LiveMint Economy & Policy", "url": "https://www.livemint.com/rss/economy", "region": "National"},
    {"name": "LiveMint Money & Banking", "url": "https://www.livemint.com/rss/money", "region": "National"},

    # Defence, Modern Warfare, Sci-Tech & Environment
    {"name": "The Hindu Sci-Tech", "url": "https://www.thehindu.com/sci-tech/feeder/default.rss", "region": "National"},
    {"name": "PIB Defence & DRDO", "url": "https://news.google.com/rss/search?q=site:pib.gov.in+(DRDO+OR+defence+OR+missile+OR+UAV+OR+ISRO)+when:3d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "India Defence & Aerospace", "url": "https://news.google.com/rss/search?q=(DRDO+OR+Pokhran+OR+loitering+munition+OR+ISRO+OR+quantum+mission)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "Environment & Climate India", "url": "https://news.google.com/rss/search?q=(site:downtoearth.org.in+OR+biodiversity+OR+UNESCO+OR+wetland)+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},

    # International Relations
    {"name": "The Hindu International", "url": "https://www.thehindu.com/news/international/feeder/default.rss", "region": "International"},
    {"name": "India Bilateral & Global Summits", "url": "https://news.google.com/rss/search?q=(MEA+OR+bilateral+OR+BRICS+OR+QUAD+OR+UN+OR+WTO)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "International"},

    # Andhra Pradesh (APPSC Group 1 & 2 Focus)
    {"name": "The Hindu Andhra Pradesh", "url": "https://www.thehindu.com/news/national/andhra-pradesh/feeder/default.rss", "region": "Andhra Pradesh"},
    {"name": "New Indian Express AP", "url": "https://www.newindianexpress.com/states/andhra-pradesh/rssfeed/?id=174&getXmlFeed=true", "region": "Andhra Pradesh"},
    {"name": "AP Government & APPSC News", "url": "https://news.google.com/rss/search?q=(Andhra+Pradesh+cabinet+OR+Amaravati+OR+Polavaram+OR+APPSC+OR+Tirupati+OR+Visakhapatnam)+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "Andhra Pradesh"},
]


class StudyCard(BaseModel):
    id: str = Field(description="Unique slug ID, e.g., ca-2026-12-09-01")
    title: str = Field(description="Formal IAS-institute style headline (non-partisan)")
    region: str = Field(description="Strictly one of: National, International, Andhra Pradesh")
    category: str = Field(description="Strictly one of: Economy & Banking, Polity & Governance, Science & Tech, Schemes & Welfare, International Relations, Environment & Geography, Defence & Security, AP State Affairs")
    gsPaper: str = Field(description="Exact GS paper & syllabus mapping, e.g., 'GS Paper III · Defence Indigenisation & Modern Warfare'")
    exams: list[str] = Field(description="Relevant exams from: UPSC, SSC, Banking, APPSC")
    date: str = Field(description="Publication date in YYYY-MM-DD format")
    whyInNews: str = Field(description="1-2 sentence factual trigger explaining why this is in news right now")
    summary: str = Field(description="2-3 sentence crisp executive summary with ==yellow highlighted== key facts")
    detailedPoints: list[str] = Field(description="4 step-by-step analytical bullet points covering Context, Core Provisions/Data, Statutory/Institutional Linkage, and Strategic Significance, using ==double equals== around high-yield Prelims facts")
    prelimsPointers: list[str] = Field(description="4 crisp, factual Prelims/SSC/Banking bullet points with ==double equals== around numbers, dates, bodies, and articles")
    mainsAngle: str = Field(description="Analytical perspective for UPSC/APPSC Mains + relevant Act, Article, Committee, or Supreme Court case")
    mainsQuestion: str = Field(description="150-word Mains practice question on this topic")
    examTrap: str = Field(description="Common Prelims/MCQ trap or misconception to watch out for")
    keyTerms: list[str] = Field(description="3 to 5 short revision keyword pills")


class FlashcardItem(BaseModel):
    id: str
    articleId: str
    category: str
    region: str
    newsContext: str = Field(description="Brief 2026 current affairs trigger for the front of the flashcard")
    front: str = Field(description="Context-linked active recall question")
    back: str = Field(description="Direct highlighted answer with ==double equals== around key terms")
    explanationPoints: list[str] = Field(description="3 step-by-step plain-English explanation bullets")


class MCQItem(BaseModel):
    id: str
    articleId: str
    category: str
    region: str
    examTag: str = Field(description="e.g., UPSC Prelims Statement MCQ or APPSC / SSC / Banking")
    newsContext: str = Field(description="Brief current affairs trigger shown above the question")
    question: str = Field(description="UPSC statement-based MCQ or high-yield objective question")
    options: list[str] = Field(description="Exactly 4 options")
    correctIndex: int = Field(description="0-based index of the correct option (0 to 3)")
    explanation: str = Field(description="Detailed step-by-step explanation of why the correct option is right and why traps are wrong")


class MagazineBatch(BaseModel):
    articles: list[StudyCard]
    flashcards: list[FlashcardItem]
    mcqs: list[MCQItem]


def fetch_headlines():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    collected = []
    for feed in RSS_FEEDS:
        try:
            req = urllib.request.Request(feed["url"], headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            items = root.findall(".//item")[:14]
            for item in items:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                if title:
                    collected.append(f"[{feed['region']} | {feed['name']}] {title} — {desc[:180]}")
        except Exception as e:
            print(f"Note: Skipped {feed['name']}: {e}")
    return collected


def generate_with_retry(client, prompt: str) -> MagazineBatch | None:
    for model_name in MODEL_CANDIDATES:
        for attempt in range(1, 4):
            try:
                print(f"  -> Calling {model_name} (attempt {attempt}/3)...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=MagazineBatch,
                        system_instruction=(
                            "You are a senior academic editor at a premier IAS & APPSC coaching institute. "
                            "Write 100% non-partisan, constitutional, data-rich study notes. NEVER name political parties "
                            "or politicians in analytical critiques; frame debates around constitutional articles, statutory "
                            "provisions, economic indicators, and institutional governance. Wrap key Prelims facts, figures, "
                            "dates, schemes, and institutions in ==double equals== (e.g., ==Article 368(2)==). "
                            "Every flashcard and MCQ MUST include its 2026 newsContext trigger."
                        ),
                    ),
                )
                return MagazineBatch.model_validate_json(response.text)
            except Exception as err:
                err_str = str(err)
                print(f"  !! {model_name} attempt {attempt} error: {err_str[:160]}")
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    wait_sec = attempt * 8
                    print(f"  .. Backing off {wait_sec}s before retry/fallback...")
                    time.sleep(wait_sec)
                else:
                    break
    return None


def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is missing.")

    client = genai.Client(api_key=api_key)
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime("%Y-%m-%d")
    month_str = now_ist.strftime("%Y-%m")

    print("Step 1: Fetching live headlines across National, Defence, Sci-Tech, International & AP feeds...")
    headlines = fetch_headlines()
    print(f"Collected {len(headlines)} raw headlines.")
    if not headlines:
        print("No headlines fetched; exiting gracefully.")
        return

    headline_blob = "\n".join(headlines[:140])

    batches = [
        (
            "Batch 1 (National Polity, Governance, Supreme Court & Welfare Schemes - 8 deep articles)",
            f"Today is {today_str}. From the headlines below, select the 8 most important NATIONAL Polity, Constitutional, Supreme Court, Social Justice, and Government Scheme developments for UPSC/SSC/Banking. Generate 8 detailed StudyCards, 6 context-linked Flashcards, and 6 UPSC-pattern MCQs.\n\nHEADLINES:\n{headline_blob}",
        ),
        (
            "Batch 2 (Defence, Modern Warfare/UAVs, Sci-Tech, Economy, Environment & IR - 8 deep articles)",
            f"Today is {today_str}. From the headlines below, select the 8 most important Economy/Banking, Defence/Modern Warfare/UAV/Missile, Science & Technology, Environment, and International Relations developments. Generate 8 detailed StudyCards, 6 context-linked Flashcards, and 6 UPSC/Banking MCQs.\n\nHEADLINES:\n{headline_blob}",
        ),
        (
            "Batch 3 (Andhra Pradesh APPSC Governance, Infrastructure, Economy & Schemes - 8 deep articles)",
            f"Today is {today_str}. From the headlines below, select up to 8 most important ANDHRA PRADESH (APPSC Group 1 & 2) governance, economy, infrastructure, agriculture, and state scheme developments (set region='Andhra Pradesh' and include 'APPSC' in exams). Generate StudyCards, Flashcards, and APPSC MCQs.\n\nHEADLINES:\n{headline_blob}",
        ),
    ]

    new_articles, new_flashcards, new_mcqs = [], [], []
    for label, prompt in batches:
        print(f"Step 2: Generating {label}...")
        result = generate_with_retry(client, prompt)
        if result:
            new_articles.extend([a.model_dump() for a in result.articles])
            new_flashcards.extend([f.model_dump() for f in result.flashcards])
            new_mcqs.extend([m.model_dump() for m in result.mcqs])
            print(f"  ++ Added {len(result.articles)} articles from {label}.")
        else:
            print(f"  -- Warning: {label} skipped after retries due to API congestion.")
        time.sleep(3)

    if not new_articles:
        print("All batches hit temporary API congestion; keeping existing archive intact without failing workflow.")
        return

    os.makedirs("data", exist_ok=True)
    month_file = f"data/{month_str}.json"
    existing_month = {"month": month_str, "articles": [], "flashcards": [], "mcqs": []}
    if os.path.exists(month_file):
        with open(month_file, "r", encoding="utf-8") as f:
            existing_month = json.load(f)

    seen_titles = {a.get("title", "").strip().lower() for a in existing_month.get("articles", [])}
    added_count = 0
    for art in new_articles:
        key = art.get("title", "").strip().lower()
        if key and key not in seen_titles:
            seen_titles.add(key)
            existing_month["articles"].insert(0, art)
            added_count += 1

    seen_fc = {fc.get("front", "").strip().lower() for fc in existing_month.get("flashcards", [])}
    for fc in new_flashcards:
        key = fc.get("front", "").strip().lower()
        if key and key not in seen_fc:
            seen_fc.add(key)
            existing_month["flashcards"].insert(0, fc)

    seen_mcq = {q.get("question", "").strip().lower() for q in existing_month.get("mcqs", [])}
    for q in new_mcqs:
        key = q.get("question", "").strip().lower()
        if key and key not in seen_mcq:
            seen_mcq.add(key)
            existing_month["mcqs"].insert(0, q)

    existing_month["updatedAt"] = now_ist.isoformat()
    with open(month_file, "w", encoding="utf-8") as f:
        json.dump(existing_month, f, ensure_ascii=False, indent=2)

    # Update manifest.json (supports both ["2026-12"] string format and [{"month": "2026-12"}] object format)
    manifest_file = "data/manifest.json"
    manifest = {"months": []}
    if os.path.exists(manifest_file):
        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest = json.load(f)

    raw_months = manifest.get("months", [])
    uses_strings = bool(raw_months and isinstance(raw_months[0], str))

    if uses_strings:
        months_list = [m for m in raw_months if m != month_str]
        months_list.append(month_str)
        months_list.sort(reverse=True)
    else:
        months_list = [
            m for m in raw_months
            if (m.get("month") if isinstance(m, dict) else m) != month_str
        ]
        months_list.append({
            "month": month_str,
            "file": month_file,
            "articleCount": len(existing_month["articles"]),
            "updatedAt": now_ist.isoformat(),
        })
        months_list.sort(key=lambda x: x["month"] if isinstance(x, dict) else x, reverse=True)

    manifest["months"] = months_list
    manifest["lastUpdated"] = now_ist.isoformat()
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        
    # Also update news.json with the latest 60 items for fast initial load
    news_payload = {
        "lastUpdated": now_ist.isoformat(),
        "articles": existing_month["articles"][:60],
        "flashcards": existing_month["flashcards"][:45],
        "mcqs": existing_month["mcqs"][:45],
    }
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(news_payload, f, ensure_ascii=False, indent=2)

    print(f"Success! Added {added_count} new unique articles to {month_file} (Total this month: {len(existing_month['articles'])}).")


if __name__ == "__main__":
    main()
