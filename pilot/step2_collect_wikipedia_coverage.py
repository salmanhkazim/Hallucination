#!/usr/bin/env python3
"""
step2_collect_wikipedia_coverage.py
====================================
Measures Wikipedia article depth (sentence count, character count, existence)
for each pilot entity across English (en), Arabic (ar), and Tamil (ta).

Sentence splitting follows the paper's knowledge_source.py heuristic:
    re.split(r'[.!?。｡।]', text)

Output: data/wikipedia_coverage.json

Usage (from pilot/ directory):
    python step2_collect_wikipedia_coverage.py
"""

import json
import os
import re
import time

try:
    import wikipediaapi
except ImportError:
    raise SystemExit(
        "wikipedia-api is required. Install it with: pip install wikipedia-api"
    )

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "data")
ENTITIES_FILE = os.path.join(DATA_DIR, "pilot_entities.json")
OUTPUT_FILE = os.path.join(DATA_DIR, "wikipedia_coverage.json")

LANGUAGES = ["en", "ar", "ta"]

# Rate-limiting between requests (seconds)
REQUEST_DELAY = 1.0

# User-Agent required by Wikipedia API policy
USER_AGENT = (
    "MST-FActScore-Pilot/1.0 (research project; "
    "https://github.com/salmanhkazim/Hallucination)"
)

# Sentence boundary characters (matching the paper's knowledge_source.py)
SENTENCE_SPLIT_RE = re.compile(r"[.!?。｡।]")


def count_sentences(text: str) -> int:
    """Count approximate sentences in *text* using the paper's splitting rule."""
    if not text:
        return 0
    parts = SENTENCE_SPLIT_RE.split(text)
    # Filter out empty/whitespace-only fragments
    return sum(1 for p in parts if p.strip())


def fetch_article_stats(
    wiki: wikipediaapi.Wikipedia, title: str
) -> dict:
    """
    Fetch an article by *title* and return coverage statistics.

    Returns a dict with keys: sentences, chars, exists.
    """
    page = wiki.page(title)
    if not page.exists():
        return {"sentences": 0, "chars": 0, "exists": False}

    text = page.text
    return {
        "sentences": count_sentences(text),
        "chars": len(text),
        "exists": True,
    }


def lang_title_key(lang: str) -> str:
    """Map a language code to the entity JSON key for its Wikipedia title."""
    return f"wikipedia_{lang}"


def main() -> None:
    """Main entry point: collect Wikipedia coverage for all pilot entities."""
    os.makedirs(DATA_DIR, exist_ok=True)

    with open(ENTITIES_FILE, "r", encoding="utf-8") as fh:
        entities = json.load(fh)

    # Build one Wikipedia API client per language
    wiki_clients: dict[str, wikipediaapi.Wikipedia] = {}
    for lang in LANGUAGES:
        wiki_clients[lang] = wikipediaapi.Wikipedia(
            language=lang,
            user_agent=USER_AGENT,
        )

    coverage: dict = {}

    for idx, entity in enumerate(entities, start=1):
        qid = entity["wikidata_qid"]
        name = entity["name"]
        print(f"[{idx:02d}/{len(entities)}] {name} ({qid})")

        coverage[qid] = {}

        for lang in LANGUAGES:
            title_key = lang_title_key(lang)
            title = entity.get(title_key, "")

            if not title:
                print(f"  [{lang.upper()}] No title configured — skipping")
                coverage[qid][lang] = {"sentences": 0, "chars": 0, "exists": False}
                continue

            stats = fetch_article_stats(wiki_clients[lang], title)
            coverage[qid][lang] = stats

            status = "✓" if stats["exists"] else "✗"
            print(
                f"  [{lang.upper()}] {status}  sentences={stats['sentences']:4d}  "
                f"chars={stats['chars']:7d}  title={title}"
            )
            time.sleep(REQUEST_DELAY)

    # Write output
    with open(OUTPUT_FILE, "w", encoding="utf-8") as fh:
        json.dump(coverage, fh, ensure_ascii=False, indent=2)

    print(f"\n[OK] Wikipedia coverage written to {OUTPUT_FILE}")

    # ------------------------------------------------------------------
    # Summary: coverage ratios relative to English
    # ------------------------------------------------------------------
    print("\n=== Coverage Summary (ratio relative to EN) ===")
    print(f"{'Entity':<25} {'EN sent':>8} {'AR/EN':>8} {'TA/EN':>8}")
    print("-" * 55)

    for entity in entities:
        qid = entity["wikidata_qid"]
        name = entity["name"]
        en_sents = coverage[qid]["en"]["sentences"]
        ar_sents = coverage[qid]["ar"]["sentences"]
        ta_sents = coverage[qid]["ta"]["sentences"]

        ar_ratio = (ar_sents / en_sents) if en_sents > 0 else 0.0
        ta_ratio = (ta_sents / en_sents) if en_sents > 0 else 0.0

        print(
            f"{name:<25} {en_sents:>8d} {ar_ratio:>8.2f} {ta_ratio:>8.2f}"
        )

    # Aggregate averages
    all_qids = [e["wikidata_qid"] for e in entities]
    avg_en = sum(coverage[q]["en"]["sentences"] for q in all_qids) / len(all_qids)
    avg_ar = sum(coverage[q]["ar"]["sentences"] for q in all_qids) / len(all_qids)
    avg_ta = sum(coverage[q]["ta"]["sentences"] for q in all_qids) / len(all_qids)

    print("-" * 55)
    print(
        f"{'AVERAGE':<25} {avg_en:>8.1f} "
        f"{(avg_ar / avg_en if avg_en > 0 else 0):>8.2f} "
        f"{(avg_ta / avg_en if avg_en > 0 else 0):>8.2f}"
    )


if __name__ == "__main__":
    main()
