import os
import json
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
]

IST = timezone(timedelta(hours=5, minutes=30))

RSS_FEEDS = [
    # Andhra Pradesh (APPSC Group 1 & 2 Primary Focus)
    {"name": "The Hindu Andhra Pradesh", "url": "https://www.thehindu.com/news/national/andhra-pradesh/feeder/default.rss", "region": "Andhra Pradesh"},
    {"name": "New Indian Express AP", "url": "https://www.newindianexpress.com/states/andhra-pradesh/rssfeed/?id=174&getXmlFeed=true", "region": "Andhra Pradesh"},
    {"name": "AP Governance & APPSC News", "url": "https://news.google.com/rss/search?q=(Andhra+Pradesh+cabinet+OR+Amaravati+OR+Polavaram+OR+APPSC+OR+Tirupati+OR+Visakhapatnam)+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "Andhra Pradesh"},

    # National Polity, Economy & Schemes
    {"name": "The Hindu National", "url": "https://www.thehindu.com/news/national/feeder/default.rss", "region": "National"},
    {"name": "PIB Official Releases", "url": "https://news.google.com/rss/search?q=site:pib.gov.in+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "Indian Express Explained", "url": "https://news.google.com/rss/search?q=site:indianexpress.com/section/explained+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "LiveMint Economy & Policy", "url": "https://www.livemint.com/rss/economy", "region": "National"},

    # Science & Tech, Defence & Environment
    {"name": "The Hindu Sci-Tech", "url": "https://www.thehindu.com/sci-tech/feeder/default.rss", "region": "National"},
    {"name": "India Defence & Space", "url": "https://news.google.com/rss/search?q=(DRDO+OR+Pokhran+OR+defence+OR+missile+OR+UAV+OR+ISRO+OR+quantum)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "Environment & Heritage India", "url": "https://news.google.com/rss/search?q=(site:downtoearth.org.in+OR+biodiversity+OR+UNESCO+OR+wetland)+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},

    # International Relations
    {"name": "The Hindu International", "url": "https://www.thehindu.com/news/international/feeder/default.rss", "region": "International"},
    {"name": "India Bilateral & Summits", "url": "https://news.google.com/rss/search?q=(MEA+OR+bilateral+OR+BRICS+OR+QUAD+OR+UN+OR+WTO)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "International"},
]


class BilingualStudyCard(BaseModel):
    id: str = Field(description="Unique slug ID, e.g., appsc-2026-12-09-01")
    title: str = Field(description="Formal non-partisan English headline")
    title_te: str = Field(description="Accurate Telugu translation of headline in Telugu Akademi / Eenadu Pratibha style")
    region: str = Field(description="Strictly one of: Andhra Pradesh, National, International")
    category: str = Field(description="Strictly one of: AP State Affairs, Polity & Governance, Economy & Banking, Science & Tech, Environment & Geography, Schemes & Welfare, Defence & Security, International Relations")
    gsPaper: str = Field(description="Exact APPSC Group 1/2 & GS syllabus mapping")
    exams: list[str] = Field(description="Relevant tags from: APPSC, Group 1, Group 2, UPSC")
    date: str = Field(description="YYYY-MM-DD")
    whyInNews: str = Field(description="1-2 sentence English factual trigger")
    whyInNews_te: str = Field(description="1-2 sentence Telugu factual trigger")
    summary: str = Field(description="2-3 sentence English summary with ==double equals== around key facts")
    summary_te: str = Field(description="2-3 sentence Telugu summary with ==double equals== around key facts")
    detailedPoints: list[str] = Field(description="4 step-by-step English points with ==highlights==")
    detailedPoints_te: list[str] = Field(description="4 corresponding step-by-step Telugu points with ==highlights==")
    prelimsPointers: list[str] = Field(description="3-4 crisp English Prelims/Screening bullets with ==highlights==")
    prelimsPointers_te: list[str] = Field(description="3-4 crisp Telugu Prelims/Screening bullets with ==highlights==")
    mainsAngle: str = Field(description="English Group 1 Mains value addition (Acts, Articles, Committees, SC cases)")
    mainsAngle_te: str = Field(description="Telugu Group 1 Mains value addition")
    mainsQuestion: str = Field(description="150-word English Mains practice question")
    mainsQuestion_te: str = Field(description="150-word Telugu Mains practice question")
    examTrap: str = Field(description="English statement-question trap alert")
    examTrap_te: str = Field(description="Telugu statement-question trap alert")
    keyTerms: list[str] = Field(description="3-5 short English revision terms")
    keyTerms_te: list[str] = Field(description="3-5 short Telugu revision terms")


class BilingualFlashcard(BaseModel):
    id: str
    articleId: str
    category: str
    region: str
    newsContext: str
    newsContext_te: str
    front: str
    front_te: str
    back: str
    back_te: str
    explanationPoints: list[str]
    explanationPoints_te: list[str]


class BilingualMCQ(BaseModel):
    id: str
    articleId: str
    category: str
    region: str
    examTag: str
    newsContext: str
    newsContext_te: str
    question: str
    question_te: str
    options: list[str]
    options_te: list[str]
    correctIndex: int
    explanation: str
    explanation_te: str


class BilingualMagazineBatch(BaseModel):
    articles: list[BilingualStudyCard]
    flashcards: list[BilingualFlashcard]
    mcqs: list[BilingualMCQ]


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


def generate_with_retry(client, prompt: str) -> BilingualMagazineBatch | None:
    for model_name in MODEL_CANDIDATES:
        for attempt in range(1, 4):
            try:
                print(f"  -> Calling {model_name} (attempt {attempt}/3)...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=BilingualMagazineBatch,
                        system_instruction=(
                            "You are the Chief Academic Editor for APPSC Group 1 and Group 2 (English & Telugu Medium). "
                            "Generate 100% non-partisan, constitutional, syllabus-aligned current affairs in BOTH English and "
                            "standard Telugu (Telugu Akademi / Eenadu Pratibha administrative terminology). NEVER mention political "
                            "party names or acronyms in critiques; frame debates around Constitutional Articles, the AP Reorganisation "
                            "Act 2014, Supreme Court judgments, and Socio-Economic Survey data. Wrap high-yield facts in ==double equals== "
                            "in both English and Telugu fields."
                        ),
                    ),
                )
                return BilingualMagazineBatch.model_validate_json(response.text)
            except Exception as err:
                err_str = str(err)
                print(f"  !! {model_name} attempt {attempt} error: {err_str[:160]}")
                if any(k in err_str for k in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")):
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

    print("Step 1: Fetching live headlines across APPSC, National, Sci-Tech/Defence & International feeds...")
    headlines = fetch_headlines()
    print(f"Collected {len(headlines)} raw headlines.")
    if not headlines:
        return

    headline_blob = "\n".join(headlines[:130])

    batches = [
        (
            "Batch 1 (Andhra Pradesh APPSC Group 1 & 2 Core - 6 Bilingual Study Cards)",
            f"Today is {today_str}. Select the 6 most important ANDHRA PRADESH (APPSC Group 1 & 2) developments covering AP state policies, economy, Amaravati/Polavaram/port infrastructure, agriculture, welfare schemes, and AP Reorganisation Act 2014 linkages (set region='Andhra Pradesh'). Generate 6 BilingualStudyCards, 4 BilingualFlashcards, and 4 APPSC-pattern BilingualMCQs.\n\nHEADLINES:\n{headline_blob}",
        ),
        (
            "Batch 2 (National Polity, Constitution, Economy & Welfare Schemes - 6 Bilingual Study Cards)",
            f"Today is {today_str}. Select the 6 most important NATIONAL Polity, Constitutional Amendments, Supreme Court judgments, Union Economy/RBI policy, and Central Schemes relevant for APPSC Group 1 & 2 and UPSC. Generate 6 BilingualStudyCards, 4 BilingualFlashcards, and 4 statement-based BilingualMCQs.\n\nHEADLINES:\n{headline_blob}",
        ),
        (
            "Batch 3 (Science & Tech, Defence/Modern Warfare, Environment & IR - 6 Bilingual Study Cards)",
            f"Today is {today_str}. Select the 6 most important Science & Technology, ISRO/SHAR, Defence trials/UAVs, Environment/UNESCO heritage, and International Relations developments relevant for APPSC Group 1 Paper V & Group 2 Paper II. Generate 6 BilingualStudyCards, 4 BilingualFlashcards, and 4 BilingualMCQs.\n\nHEADLINES:\n{headline_blob}",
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
            print(f"  ++ Added {len(result.articles)} bilingual articles from {label}.")
        else:
            print(f"  -- Warning: {label} skipped due to temporary API congestion.")
        time.sleep(3)

    if not new_articles:
        print("All batches hit temporary API congestion; keeping existing archive intact.")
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

    # Backward-compatible manifest.json updater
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
        months_list = [m for m in raw_months if (m.get("month") if isinstance(m, dict) else m) != month_str]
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

    with open("news.json", "w", encoding="utf-8") as f:
        json.dump({
            "lastUpdated": now_ist.isoformat(),
            "articles": existing_month["articles"][:60],
            "flashcards": existing_month["flashcards"][:45],
            "mcqs": existing_month["mcqs"][:45],
        }, f, ensure_ascii=False, indent=2)

    print(f"Success! Added {added_count} new bilingual APPSC articles to {month_file} (Total: {len(existing_month['articles'])}).")


if __name__ == "__main__":
    main()
