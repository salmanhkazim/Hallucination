#!/usr/bin/env python3
"""
step1_collect_wikidata.py
=========================
Fetches structured biographical facts from Wikidata SPARQL endpoint for all
20 pilot entities and caches results locally.

Properties fetched per entity:
  P569  birth date
  P570  death date
  P19   place of birth
  P106  occupation
  P27   country of citizenship
  P166  award received
  P69   educated at
  P26   spouse
  P40   child

Usage (from pilot/ directory):
    python step1_collect_wikidata.py
"""

import json
import os
import time

try:
    from SPARQLWrapper import SPARQLWrapper, JSON as SPARQL_JSON
except ImportError:
    raise SystemExit(
        "SPARQLWrapper is required. Install it with: pip install SPARQLWrapper"
    )

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "data")
CACHE_DIR = os.path.join(SCRIPT_DIR, "wikidata_cache")
ENTITIES_FILE = os.path.join(DATA_DIR, "pilot_entities.json")
OUTPUT_FILE = os.path.join(DATA_DIR, "wikidata_facts_all.json")

# Wikidata SPARQL endpoint
SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

# Properties to fetch (property ID → human-readable label)
PROPERTIES = {
    "P569": "birth_date",
    "P570": "death_date",
    "P19": "birth_place",
    "P106": "occupation",
    "P27": "citizenship",
    "P166": "award",
    "P69": "educated_at",
    "P26": "spouse",
    "P40": "child",
}

# Rate-limiting: Wikidata allows ~1 request per second
REQUEST_DELAY = 1.5
MAX_RETRIES = 3


def build_sparql_query(qid: str) -> str:
    """Build a SPARQL query to retrieve biographical properties for a QID."""
    props = " ".join(f"wdt:{pid}" for pid in PROPERTIES)
    prop_clauses = "\n  ".join(
        f"OPTIONAL {{ wd:{qid} wdt:{pid} ?{label}. }}"
        for pid, label in PROPERTIES.items()
    )
    return f"""
SELECT ?property ?propertyLabel ?value ?valueLabel WHERE {{
  VALUES ?property {{ {props} }}
  wd:{qid} ?property ?value .
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
"""


def build_entity_query(qid: str) -> str:
    """Build a SPARQL query fetching all desired properties for one entity."""
    optional_blocks = "\n  ".join(
        f"OPTIONAL {{ wd:{qid} wdt:{pid} ?{label}. "
        f"SERVICE wikibase:label {{ bd:serviceParam wikibase:language \"en\". "
        f"?{label} rdfs:label ?{label}Label. }} }}"
        for pid, label in PROPERTIES.items()
    )
    # Simpler flat query — fetch each property in a VALUES + optional pattern
    prop_values = " ".join(f"(wdt:{pid} \"{label}\")" for pid, label in PROPERTIES.items())
    return f"""
SELECT ?propLabel ?value ?valueLabel WHERE {{
  VALUES (?prop ?propLabel) {{
    {chr(10).join(f'    (wdt:{pid} "{label}")' for pid, label in PROPERTIES.items())}
  }}
  OPTIONAL {{
    wd:{qid} ?prop ?value .
    SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
  }}
}}
"""


def fetch_wikidata_facts(qid: str, sparql: SPARQLWrapper) -> dict:
    """
    Fetch all biographical properties for a single Wikidata entity.

    Returns a dict keyed by property label containing lists of string values.
    Retries up to MAX_RETRIES times on HTTP 429 with exponential backoff.
    """
    query = f"""
SELECT ?prop ?propLabel ?value ?valueLabel WHERE {{
  VALUES (?prop ?propLabel) {{
    {chr(10).join(f'    (wdt:{pid} "{label}")' for pid, label in PROPERTIES.items())}
  }}
  wd:{qid} ?prop ?value .
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
"""
    sparql.setQuery(query)
    sparql.setReturnFormat(SPARQL_JSON)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            results = sparql.query().convert()
            break
        except Exception as exc:
            error_msg = str(exc)
            if "429" in error_msg and attempt < MAX_RETRIES:
                wait = 2 ** attempt * 5  # 10s, 20s, 40s
                print(
                    f"  [WARN] HTTP 429 for {qid} (attempt {attempt}/{MAX_RETRIES}). "
                    f"Waiting {wait}s..."
                )
                time.sleep(wait)
            else:
                print(f"  [ERROR] Failed to fetch {qid}: {exc}")
                return {}

    # Aggregate multi-valued properties into lists
    facts: dict = {label: [] for label in PROPERTIES.values()}
    for binding in results.get("results", {}).get("bindings", []):
        prop_label = binding.get("propLabel", {}).get("value", "")
        value_label = binding.get("valueLabel", {}).get("value", "")
        raw_value = binding.get("value", {}).get("value", "")
        # Prefer human-readable label; fall back to raw URI/literal
        display = value_label if value_label else raw_value
        if prop_label in facts and display and display not in facts[prop_label]:
            facts[prop_label].append(display)

    return facts


def main() -> None:
    """Main entry point: fetch Wikidata facts for all pilot entities."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)

    # Load pilot entity list
    with open(ENTITIES_FILE, "r", encoding="utf-8") as fh:
        entities = json.load(fh)

    sparql = SPARQLWrapper(SPARQL_ENDPOINT)
    sparql.addCustomHttpHeader(
        "User-Agent",
        "MST-FActScore-Pilot/1.0 (research project; "
        "https://github.com/salmanhkazim/Hallucination)",
    )

    all_facts: dict = {}

    for idx, entity in enumerate(entities, start=1):
        qid = entity["wikidata_qid"]
        name = entity["name"]
        cache_file = os.path.join(CACHE_DIR, f"{qid}.json")

        print(f"[{idx:02d}/{len(entities)}] {name} ({qid})", end="  ")

        # Use cached result if available
        if os.path.exists(cache_file):
            print("(cached)")
            with open(cache_file, "r", encoding="utf-8") as fh:
                facts = json.load(fh)
        else:
            print("fetching...", end=" ", flush=True)
            facts = fetch_wikidata_facts(qid, sparql)
            # Persist to cache
            with open(cache_file, "w", encoding="utf-8") as fh:
                json.dump(facts, fh, ensure_ascii=False, indent=2)
            print("done")
            time.sleep(REQUEST_DELAY)

        all_facts[qid] = facts

    # Write consolidated output
    with open(OUTPUT_FILE, "w", encoding="utf-8") as fh:
        json.dump(all_facts, fh, ensure_ascii=False, indent=2)

    print(f"\n[OK] Wikidata facts written to {OUTPUT_FILE}")
    print(f"     Entities processed: {len(all_facts)}")


if __name__ == "__main__":
    main()
