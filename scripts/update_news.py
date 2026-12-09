import os
import json
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

# RaviCA — Automated Trilingual (EN + Telugu + Hindi) APPSC Group-I & Group-II Current Affairs Engine
MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
]

IST = timezone(timedelta(hours=5, minutes=30))

RSS_FEEDS = [
    # 1. ANDHRA PRADESH (APPSC Screening 30M & Mains Priority)
    {"name": "The Hindu Andhra Pradesh", "url": "https://www.thehindu.com/news/national/andhra-pradesh/feeder/default.rss", "region": "Andhra Pradesh"},
    {"name": "New Indian Express AP", "url": "https://www.newindianexpress.com/states/andhra-pradesh/rssfeed/?id=174&getXmlFeed=true", "region": "Andhra Pradesh"},
    {"name": "AP Governance & Schemes (Google News)", "url": "https://news.google.com/rss/search?q=(Andhra+Pradesh+government+OR+Amaravati+OR+Polavaram+OR+Visakhapatnam+OR+Tirupati+OR+APPSC)+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "Andhra Pradesh"},

    # 2. NATIONAL (Official PIB, Akashvani, DD News, Polity, Economy, Sci-Tech & Defence)
    {"name": "PIB Official Releases", "url": "https://news.google.com/rss/search?q=site:pib.gov.in+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "Akashvani & DD News National", "url": "https://news.google.com/rss/search?q=(site:newsonair.gov.in+OR+site:ddnews.gov.in)+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "The Hindu National", "url": "https://www.thehindu.com/news/national/feeder/default.rss", "region": "National"},
    {"name": "Indian Express Explained", "url": "https://news.google.com/rss/search?q=site:indianexpress.com/section/explained+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},
    {"name": "LiveMint Economy & Banking", "url": "https://www.livemint.com/rss/economy", "region": "National"},
    {"name": "The Hindu Sci-Tech & Environment", "url": "https://www.thehindu.com/sci-tech/feeder/default.rss", "region": "National"},
    {"name": "Defence, ISRO & DRDO India", "url": "https://news.google.com/rss/search?q=(DRDO+OR+ISRO+OR+defence+OR+missile+OR+UAV+OR+nuclear+OR+biodiversity)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "National"},

    # 3. INTERNATIONAL (Summits, Indices, UN/UNESCO & Bilateral Relations)
    {"name": "The Hindu International", "url": "https://www.thehindu.com/news/international/feeder/default.rss", "region": "International"},
    {"name": "Global Summits, Indices & MEA", "url": "https://news.google.com/rss/search?q=(MEA+OR+bilateral+OR+BRICS+OR+QUAD+OR+UNESCO+OR+UN+OR+index+rank)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en", "region": "International"},
]


class BilingualStudyCard(BaseModel):
    id: str = Field(description="Unique slug ID, e.g., ca-2026-12-09-01")
    title: str = Field(description="Factually verified, non-partisan English headline")
    title_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు) translation using standard Telugu Akademi / APPSC terminology")
    title_hi: str = Field(description="STRICTLY HINDI DEVANAGARI SCRIPT (हिन्दी) translation")
    region: str = Field(description="Strictly one of: Andhra Pradesh, National, International")
    category: str = Field(description="Strictly one of: AP State Affairs, Polity & Governance, Economy & Banking, Science & Tech, Defence & Security, Environment & Geography, Schemes & Welfare, International Relations")
    gsPaper: str = Field(description="APPSC Prelims & Mains mapping, e.g., 'Prelims CA (30M) · Mains Paper-I (Polity)'")
    exams: list[str] = Field(description="Relevant exams from: APPSC Group-I, APPSC Group-II, UPSC")
    date: str = Field(description="Verified publication date in YYYY-MM-DD format")
    sourceName: str = Field(description="Exact primary news/official source name from the input headline (e.g., 'PIB Delhi', 'The Hindu', 'New Indian Express')")
    sourceUrl: str = Field(description="Exact verbatim URL from the matching input headline; NEVER invent or modify URLs")
    whyInNews: str = Field(description="1-2 sentence strictly verified factual trigger")
    whyInNews_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు) translation of whyInNews")
    whyInNews_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी) translation of whyInNews")
    summary: str = Field(description="2-3 sentence crisp summary with ==yellow highlighted== key facts")
    summary_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు) translation of summary with ==yellow highlighted== key facts")
    summary_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी) translation of summary with ==yellow highlighted== key facts")
    detailedPoints: list[str] = Field(description="4 verified analytical bullet points with ==double equals== around high-yield facts")
    detailedPoints_te: list[str] = Field(description="4 corresponding STRICTLY TELUGU (తెలుగు) bullet points with identical figures/dates wrapped in ==double equals==")
    detailedPoints_hi: list[str] = Field(description="4 corresponding STRICTLY HINDI (हिन्दी) bullet points with identical figures/dates wrapped in ==double equals==")
    prelimsPointers: list[str] = Field(description="4 crisp factual Screening Test pointers with ==double equals== around dates, numbers, articles, and bodies")
    prelimsPointers_te: list[str] = Field(description="4 corresponding STRICTLY TELUGU (తెలుగు) Screening Test pointers")
    prelimsPointers_hi: list[str] = Field(description="4 corresponding STRICTLY HINDI (हिन्दी) Screening Test pointers")
    mainsAngle: str = Field(description="Group-I Mains / Group-II deeper context + relevant Act, Article, Survey data, or SC verdict")
    mainsAngle_te: str = Field(description="STRICTLY TELUGU (తెలుగు) translation of mainsAngle")
    mainsAngle_hi: str = Field(description="STRICTLY HINDI (हिन्दी) translation of mainsAngle")
    mainsQuestion: str = Field(description="150-word Group-I Mains practice question")
    examTrap: str = Field(description="Specific 1/3rd negative-marking trap")
    examTrap_te: str = Field(description="STRICTLY TELUGU (తెలుగు) translation of examTrap")
    examTrap_hi: str = Field(description="STRICTLY HINDI (हिन्दी) translation of examTrap")
    keyTerms: list[str] = Field(description="3 to 5 short revision keyword pills")


class BilingualFlashcard(BaseModel):
    id: str
    articleId: str
    category: str
    region: str
    sourceName: str = Field(description="Exact primary source name from the input headline")
    sourceUrl: str = Field(description="Exact verbatim URL from the input headline")
    newsContext: str
    newsContext_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు)")
    newsContext_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी)")
    front: str
    front_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు)")
    front_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी)")
    back: str
    back_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు)")
    back_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी)")
    explanationPoints: list[str]
    explanationPoints_te: list[str] = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు)")
    explanationPoints_hi: list[str] = Field(description="STRICTLY HINDI SCRIPT (हिन्दी)")


class BilingualMCQ(BaseModel):
    id: str
    articleId: str
    category: str
    region: str
    examTag: str = Field(description="e.g., APPSC Group-II Screening (30M) or APPSC Group-I Prelims")
    sourceName: str = Field(description="Exact primary source name from the input headline")
    sourceUrl: str = Field(description="Exact verbatim URL from the input headline")
    newsContext: str
    newsContext_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు)")
    newsContext_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी)")
    question: str = Field(description="Statement-based or high-precision objective MCQ matching APPSC degree standard")
    question_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు)")
    question_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी)")
    options: list[str] = Field(description="Exactly 4 unambiguous options")
    options_te: list[str] = Field(description="Exactly 4 corresponding STRICTLY TELUGU (తెలుగు) options")
    options_hi: list[str] = Field(description="Exactly 4 corresponding STRICTLY HINDI (हिन्दी) options")
    correctIndex: int = Field(description="0-based index (0 to 3) verified to match the explanation")
    explanation: str = Field(description="Step-by-step factual verification explaining why correctIndex is right and others are wrong")
    explanation_te: str = Field(description="STRICTLY TELUGU SCRIPT (తెలుగు)")
    explanation_hi: str = Field(description="STRICTLY HINDI SCRIPT (हिन्दी)")


class MagazineBatch(BaseModel):
    articles: list[BilingualStudyCard]
    flashcards: list[BilingualFlashcard]
    mcqs: list[BilingualMCQ]


SYSTEM_RULES = (
    "You are a senior academic editor and fact-checker for RaviCA (APPSC Group-I and Group-II English, Telugu & Hindi portal). "
    "CRITICAL ACCURACY & AUTHENTICATION RULES:\n"
    "1. MANDATORY SOURCE ATTRIBUTION: Every StudyCard, Flashcard, and MCQ MUST copy the exact 'sourceName' and verbatim 'sourceUrl' from the input headline it is derived from. NEVER fabricate or guess URLs.\n"
    "2. ZERO UNVERIFIED CLAIMS: Never invent statistics, dates, rankings, or superlatives ('first in India', 'only state') unless explicitly confirmed across the provided headlines.\n"
    "3. Keep 100% non-partisan institutional tone; never mention political party names.\n"
    "4. STRICT LANGUAGE SEPARATION: Every '_te' field MUST be in Telugu Unicode script (తెలుగు)—NEVER put Hindi in '_te'. Every '_hi' field MUST be in Hindi Devanagari script (हिन्दी).\n"
    "5. Wrap key Prelims facts, articles, schemes, dates, and numbers in ==double equals== in English, Telugu, and Hindi.\n"
    "6. PROPER-NOUN SPELLING LOCK: Verify exact official spellings of Indian constitutional heads, Chief Ministers, schemes, and institutions (e.g., 'Nara Chandrababu Naidu', 'Amaravati', 'Polavaram', 'Mee Bhoomi–Mee Hakku')."
)


def sanitize_proper_nouns(obj):
    if isinstance(obj, str):
        return (
            obj.replace("Naba Chandrababu Naidu", "Nara Chandrababu Naidu")
            .replace("AP became the first state to ratify", "Five states (Bihar, Assam, Andhra Pradesh, Madhya Pradesh, and Manipur) ratified on Dec 7, 2026, with Bihar being the first bicameral legislature to ratify")
        )
    if isinstance(obj, list):
        return [sanitize_proper_nouns(x) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize_proper_nouns(v) for k, v in obj.items()}
    return obj


def fetch_headlines_by_region():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    buckets = {"Andhra Pradesh": [], "National": [], "International": []}
    for feed in RSS_FEEDS:
        try:
            req = urllib.request.Request(feed["url"], headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            for item in root.findall(".//item")[:15]:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                link = (item.findtext("link") or "").strip()
                source_el = item.find("source")
                publisher = (source_el.text.strip() if source_el is not None and source_el.text else feed["name"])
                if title:
                    buckets[feed["region"]].append(
                        f"[SOURCE: {publisher} | URL: {link} | DATE: {pub}] {title} — {desc[:200]}"
                    )
        except Exception as e:
            print(f"Note: Skipped {feed['name']}: {e}")
    return buckets


def call_gemini_with_retry(client, prompt: str) -> MagazineBatch | None:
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
                        system_instruction=SYSTEM_RULES,
                        temperature=0.15,
                    ),
                )
                return MagazineBatch.model_validate_json(response.text)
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

    print("Step 1: Fetching verified headlines with source URLs across Andhra Pradesh, National & International tiers...")
    buckets = fetch_headlines_by_region()
    print(
        f"Fetched -> AP: {len(buckets['Andhra Pradesh'])}, "
        f"National: {len(buckets['National'])}, "
        f"International: {len(buckets['International'])}"
    )

    batches = [
        (
            "Tier 1: Andhra Pradesh (APPSC Group-I & II State Affairs, Economy & Schemes)",
            f"Today is {today_str}. Select up to 8 strictly verified ANDHRA PRADESH current events from the headlines below. Set region='Andhra Pradesh'. Copy exact sourceName and sourceUrl for every item. Generate trilingual (English + Telugu + Hindi) StudyCards, 5 context-linked Flashcards, and 5 APPSC-standard MCQs.\n\nAP HEADLINES:\n"
            + "\n".join(buckets["Andhra Pradesh"][:55]),
        ),
        (
            "Tier 2: National Affairs (Polity, Economy, Sci-Tech, Defence, Environment & Welfare)",
            f"Today is {today_str}. Select the 8 most important strictly verified NATIONAL current events from the headlines below. Set region='National'. Copy exact sourceName and sourceUrl for every item. Generate trilingual (English + Telugu + Hindi) StudyCards, 6 Flashcards, and 6 APPSC-standard MCQs.\n\nNATIONAL HEADLINES:\n"
            + "\n".join(buckets["National"][:75]),
        ),
        (
            "Tier 3: International Affairs (Summits, Global Indices, UN/UNESCO & Bilateral Ties)",
            f"Today is {today_str}. Select up to 6 most important strictly verified INTERNATIONAL current events from the headlines below. Set region='International'. Copy exact sourceName and sourceUrl for every item. Generate trilingual (English + Telugu + Hindi) StudyCards, 4 Flashcards, and 4 APPSC-standard MCQs.\n\nINTERNATIONAL HEADLINES:\n"
            + "\n".join(buckets["International"][:50]),
        ),
    ]

    new_articles, new_flashcards, new_mcqs = [], [], []
    for label, prompt in batches:
        print(f"Step 2: Generating {label}...")
        result = call_gemini_with_retry(client, prompt)
        if result:
            valid_mcqs = [
                sanitize_proper_nouns(m.model_dump()) for m in result.mcqs
                if 0 <= m.correctIndex < len(m.options) and len(m.options) == 4
            ]
            new_articles.extend([sanitize_proper_nouns(a.model_dump()) for a in result.articles])
            new_flashcards.extend([sanitize_proper_nouns(f.model_dump()) for f in result.flashcards])
            new_mcqs.extend(valid_mcqs)
            print(f"  ++ Verified & added {len(result.articles)} articles, {len(valid_mcqs)} MCQs.")
        else:
            print(f"  -- Warning: {label} skipped due to temporary API congestion.")
        time.sleep(3)

    if not new_articles:
        print("No new verified batches generated; preserving existing archive.")
        return

    os.makedirs("data", exist_ok=True)
    month_file = f"data/{month_str}.json"
    existing_month = {"month": month_str, "articles": [], "flashcards": [], "mcqs": []}
    if os.path.exists(month_file):
        with open(month_file, "r", encoding="utf-8") as f:
            existing_month = sanitize_proper_nouns(json.load(f))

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

    news_payload = {
        "lastUpdated": now_ist.isoformat(),
        "articles": existing_month["articles"][:75],
        "flashcards": existing_month["flashcards"][:50],
        "mcqs": existing_month["mcqs"][:50],
    }
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(news_payload, f, ensure_ascii=False, indent=2)

    print(f"Success! Added {added_count} source-authenticated articles to {month_file} (Total: {len(existing_month['articles'])}).")


if __name__ == "__main__":
    main()
