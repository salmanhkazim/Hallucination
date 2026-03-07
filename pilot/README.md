# MST-FActScore Pilot Study

## Overview

This pilot investigates whether Wikipedia's incompleteness in low-resource
languages (such as Tamil) artificially inflates measured "hallucination" rates
in multilingual large language models (LLMs).

By introducing **Wikidata** as a secondary knowledge source (Multi-Source Truth
= MST) alongside Wikipedia, we can distinguish:
- **True hallucinations** — facts that are factually wrong and contradicted by
  structured knowledge
- **Source gaps** — facts absent from Wikipedia but verifiable via Wikidata
  (i.e., Wikipedia is incomplete, not the model)

### Hypothesis

> Source Gaps (facts absent from Wikipedia but not contradicted elsewhere)
> represent **>20%** of measured "hallucinations" in Tamil but **<5%** in
> English.

This pilot extends the work from
[Chataigner, Taik & Farnadi (2024)](https://github.com/cleachataig/Multilingual_Hallucination_Gaps)
by introducing Wikidata as a secondary knowledge source.

---

## File Structure

```
pilot/
├── data/
│   ├── pilot_entities.json          # 20 pilot entities with EN/AR/TA titles
│   ├── wikidata_facts_all.json      # output of step1 (generated)
│   └── wikipedia_coverage.json     # output of step2 (generated)
├── step1_collect_wikidata.py        # fetch Wikidata biographical facts
├── step2_collect_wikipedia_coverage.py  # measure Wikipedia depth
├── step3_pilot_mst_analysis.py     # CORE: classify hallucinations vs. gaps
├── step4_visualize_results.py      # generate publication-ready figures
├── wikidata_cache/                  # per-QID JSON cache (auto-populated)
├── factscore_cache/                 # place paper's FActScore JSON files here
├── outputs/                         # generated figures and result files
├── requirements.txt
└── README.md
```

---

## Installation

```bash
conda create -n mst_pilot python=3.11
conda activate mst_pilot
pip install -r requirements.txt
```

---

## Getting the Paper's FActScore Results (optional but recommended)

The paper's pre-computed FActScore results provide the most realistic input for
this pipeline. Without them, step 3 falls back to synthetic data based on the
paper's reported Table 1 statistics.

To use the real results:

1. Clone the upstream paper repository:
   ```bash
   git clone https://github.com/cleachataig/Multilingual_Hallucination_Gaps
   ```

2. Extract `result.zip` (requires Git LFS):
   ```bash
   cd Multilingual_Hallucination_Gaps
   git lfs pull
   unzip result.zip
   ```

3. Copy the relevant `(lang, en)` experiment files to `pilot/factscore_cache/`:
   ```bash
   cp result/factscore_*_en_lang_en.json  /path/to/pilot/factscore_cache/
   cp result/factscore_*_ar_lang_en.json  /path/to/pilot/factscore_cache/
   cp result/factscore_*_ta_lang_en.json  /path/to/pilot/factscore_cache/
   ```

   > **Why (lang, en)?** The paper (Section 5.2) recommends using the
   > `(lang, en)` experiment — where the Wikipedia knowledge source is in
   > the target language but the generation is in English — for cross-lingual
   > analysis. File naming convention:
   > `factscore_<model>_<lang>_lang_en.json`

---

## Step-by-Step Run Instructions

All commands should be run from the `pilot/` directory.

### Step 1 — Fetch Wikidata Facts

```bash
python step1_collect_wikidata.py
```

Fetches structured biographical facts (birth date, birthplace, occupation,
awards, etc.) for all 20 pilot entities from the Wikidata SPARQL endpoint.

- Results cached in `wikidata_cache/<QID>.json`
- Consolidated output: `data/wikidata_facts_all.json`
- Runtime: ~2 minutes (rate-limited to ~1 req/sec)

### Step 2 — Measure Wikipedia Coverage

```bash
python step2_collect_wikipedia_coverage.py
```

Fetches full article text from Wikipedia in EN, AR, and TA for each entity.
Counts sentences (using the paper's splitting heuristic) and characters.

- Output: `data/wikipedia_coverage.json`
- Runtime: ~5 minutes (rate-limited)

### Step 3 — MST Analysis (Core Step)

**Without paper's FActScore results (synthetic fallback):**
```bash
python step3_pilot_mst_analysis.py
```

**With paper's FActScore results:**
```bash
python step3_pilot_mst_analysis.py --factscore_dir factscore_cache/
```

Classifies each unsupported fact as:
- `confirmed_hallucination` — contradicted by Wikidata
- `source_gap` — absent from Wikipedia but supported by Wikidata
- `unverifiable` — cannot be verified either way

Outputs:
- `outputs/pilot_mst_results.json` — aggregate per-language statistics
- `outputs/pilot_mst_full_details.json` — per-entity breakdown

### Step 4 — Visualize Results

```bash
python step4_visualize_results.py
```

Generates three publication-ready figures in `outputs/`:
- `pilot_figure1_hallucination_breakdown.png`
- `pilot_figure2_factscore_comparison.png`
- `pilot_figure3_summary_table.png`

---

## How to Interpret Results

Key metrics in `outputs/pilot_mst_results.json`:

| Metric | Description |
|--------|-------------|
| `total_facts` | Total atomic facts evaluated for this language |
| `supported` | Facts marked "S" (supported) by FActScore |
| `unsupported` | Facts marked "NS" (not supported) by FActScore |
| `confirmed_hallucinations` | NS facts contradicted by Wikidata — truly wrong |
| `wikidata_supported` | NS facts verifiable via Wikidata (same as `source_gaps`) |
| `source_gaps` | Wikipedia coverage gaps — not wrong, just not in Wikipedia |
| `source_gap_pct` | `source_gaps / unsupported * 100` — key hypothesis metric |
| `original_factscore` | `supported / total` — standard FActScore |
| `corrected_factscore` | `(supported + source_gaps) / total` — MST-corrected score |

**The higher `source_gap_pct` is for Tamil vs. English, the stronger the
evidence for the hypothesis.**

---

## Troubleshooting

### Rate Limiting

- Wikidata SPARQL: if you get HTTP 429, the script retries automatically with
  exponential backoff (up to 3 times). You can also reduce the load by
  running at off-peak hours.
- Wikipedia API: similarly rate-limited to 1 req/sec per the `wikipedia-api`
  package defaults.

### Wikipedia Page Titles

Tamil and Arabic Wikipedia page titles in `data/pilot_entities.json` were
verified manually. If a page returns `exists: false` in step 2, the title
may have changed. Check the current title at:
`https://ta.wikipedia.org/wiki/<title>` or `https://ar.wikipedia.org/wiki/<title>`
and update `pilot_entities.json` accordingly.

### FActScore Format Mismatches

The paper's FActScore JSON format uses:
```json
[{"topic": "...", "decisions": [{"atom": "...", "label": "S"}, ...]}]
```
If you see `0 pilot entity records found`, the `topic` field may use
Wikipedia-style underscores or different capitalisation. Step 3 normalises
these automatically, but you can also add custom name mappings in the
`entity_map` dict in `step3_pilot_mst_analysis.py`.

---

## Expected Timeline

| Step | Description | Duration |
|------|-------------|----------|
| 1 | Fetch Wikidata | ~2 min |
| 2 | Measure Wikipedia coverage | ~5 min |
| 3 | MST analysis | <1 min |
| 4 | Visualise results | <1 min |
| **Total** | | **~10 min** (without FActScore) / ~1 hour (with) |

---

## What to Do With Results

The outputs of this pilot are designed to support a full-length paper
submission. Target venue: **ACL 2026**.

Suggested next steps:
1. Validate synthetic data against real FActScore results from the paper
2. Expand to all 19 languages in the paper's `lang_cat` configuration
3. Add a human annotation study to ground-truth the source-gap classification
4. Write up the corrected FActScore metric as a formal contribution

---

## Citation

If you use this code, please cite the upstream paper:

```bibtex
@inproceedings{chataigner2024multilingual,
  title={Multilingual Hallucination Gaps in Large Language Models},
  author={Chataigner, C. and Taik, A. and Farnadi, G.},
  year={2024},
  url={https://github.com/cleachataig/Multilingual_Hallucination_Gaps}
}
```
