# Clinical Site Operations Analytics with dbt and Grounded AI Extraction

Analytics engineering for clinical trial site operations: a dbt project on DuckDB that models sites, studies, visits, and source documents, plus a Python AI layer that extracts site-workflow fields from source snippets only when each value can be verified against its cited source text.

All data in this repository is synthetic. Site names, protocol numbers, dates, and participant references are invented for local development and testing.

## What this project does

- Models clinical site operations end to end with dbt: seeds, staging, intermediate, and marts layers, with data tests at every layer.
- Extracts structured site-workflow fields (`site_status`, `activation_date`, `visit_window_days`, `document_type`) from source document snippets with citations and grounding validation.
- Routes anything unverified, low-confidence, or blocked by guardrails to a human review queue instead of publishing it as fact.
- Learns from reviewer corrections: a correction becomes an alias that changes later extraction behaviour and is logged for audit.
- Scores extraction quality with an eval harness whose thresholds are enforced in tests.
- Defines semantic-layer-style metrics over the site operations fact table, plus a metrics mart for direct querying.

## Architecture

```mermaid
flowchart TD
    subgraph Sources["Synthetic sources"]
        S1["seeds/sites.csv<br/>seeds/studies.csv"]
        S2["seeds/visits.csv<br/>seeds/documents.csv"]
        S3["ai/data/source_snippets.json<br/>16 snippets SNP-001..SNP-016"]
    end

    subgraph AI["Python AI layer (ai/)"]
        R["retrieval.py<br/>TF-IDF index + citations"]
        E["extractor.py<br/>LocalExtractor v1<br/>+ LLM adapter interface"]
        G["guardrails.py<br/>citation / grounding /<br/>confidence / PHI-like block"]
        Q["review_queue.py<br/>review queue + feedback aliases"]
        V["eval_harness.py<br/>precision / recall / F1<br/>grounding rate"]
        A["audit.py<br/>JSONL audit log"]
    end

    subgraph DBT["dbt + DuckDB"]
        ST["staging<br/>stg_sites, stg_studies<br/>stg_visits, stg_documents<br/>stg_ai_extractions"]
        IN["intermediate<br/>int_site_activation<br/>int_visit_windows"]
        MA["marts<br/>dim_sites<br/>fct_site_operations<br/>metrics_site_performance"]
        ME["semantic layer<br/>metrics.yml<br/>5 metrics + time spine"]
    end

    S3 --> R
    R --> E
    E --> G
    G -->|accept| X["seeds/ai_extractions.csv<br/>grounded rows only"]
    G -->|review / reject| Q
    Q -->|corrections| E
    E --> V
    E --> A
    S1 --> ST
    S2 --> ST
    X --> ST
    ST --> IN
    IN --> MA
    MA --> ME
```

Text view of the same flow:

```text
source snippets
  -> TF-IDF retrieval (ranked snippets with exact citation text)
  -> extraction (deterministic local extractor; optional LLM adapter)
  -> grounding validation (value must match cited source text)
  -> guardrails (citation required, PHI-like block, confidence routing)
  -> accepted grounded fields -> dbt seed -> staging -> intermediate -> marts
  -> review queue -> reviewer corrections -> alias map -> later extraction
  -> eval harness (thresholds enforced in pytest) + JSONL audit log
```

### How the AI pieces interact

1. **Retrieval (`ai/retrieval.py`).** A pure-Python TF-IDF index vectorizes every source snippet and ranks results by cosine similarity. Each result carries the snippet id and the exact source text as its citation, so nothing downstream works from an uncited paraphrase. Example from the verified run: the query `site activation letter effective date` returns SNP-006 as the top hit with score 0.2805.

2. **Validated extraction (`ai/extractor.py`).** `LocalExtractor` (`local-extractor-v1`) is a deterministic rule engine with no external API dependency. It extracts `document_type`, `site_status`, `activation_date`, and `visit_window_days`. Every field records its `source_snippet_id`, the matched source phrase, a confidence score, and a `grounded` flag computed by `validate_grounding`:
   - dates validate by parsed-date equality (ISO and long-form dates both supported),
   - visit windows validate by the numeric window in the source text,
   - text fields validate by normalized containment of the matched phrase.
   A value that does not validate is marked ungrounded and is never accepted. `LlmExtractorAdapter` defines the plug-in point for a hosted model; any model output still passes through the same grounding validation and guardrails, with the local extractor as fallback.

3. **Guardrails (`ai/guardrails.py`).** Before acceptance, each field must cite a source snippet, be grounded, and meet the confidence threshold of 0.80. Missing citations are rejected. Ungrounded or low-confidence fields go to review. Snippets matching SSN, phone, or email patterns are blocked from extraction entirely and routed to review. This is a safety net for synthetic-data workflows, not a de-identification system.

4. **Human in the loop (`ai/review_queue.py`).** Review items are written as a JSON queue with review id, snippet id, field, proposed value, reason, and confidence. Reviewer corrections are stored in `ai/data/feedback.json`. Applying feedback builds an alias map: for example, a correction teaching `Active` as `Activated` makes later extraction recognize that phrase, ground it against the matched source phrase, and log the learned alias. The pytest suite proves this behaviour change end to end.

5. **Evaluation (`ai/eval_harness.py`).** The harness scores the extractor against `ai/data/labeled_dataset.json` (16 labeled snippets, 38 expected fields). It reports overall and per-field precision, recall, and F1, plus the grounding rate of accepted fields. Thresholds are enforced in tests: precision at least 0.90, recall at least 0.80, grounding rate exactly 1.0.

6. **Observability (`ai/audit.py`).** Each pipeline run appends a JSONL record with run id, extractor version, latency in milliseconds, and outcome counts (snippets, accepted, review, rejected, PHI-blocked), plus the eval pass flag and any learned aliases.

7. **dbt boundary.** Only grounded extractions are represented in `seeds/ai_extractions.csv`. The staging model `stg_ai_extractions` types and tests them, `int_site_activation` derives activation facts from grounded rows only, and a singular dbt test fails the build if any grounded row lacks a citation. The warehouse therefore cannot silently absorb an unverified extraction.

## Data model

### Seeds (synthetic)

| Seed | Rows | Grain |
| --- | ---: | --- |
| `sites` | 10 | one row per site |
| `studies` | 4 | one row per study |
| `visits` | 20 | one row per scheduled visit |
| `documents` | 10 | one row per received document |
| `ai_extractions` | 8 | one row per grounded extracted field |

### dbt models

| Layer | Model | Purpose |
| --- | --- | --- |
| Staging | `stg_sites` | Trimmed site source |
| Staging | `stg_studies` | Study source with phase validation |
| Staging | `stg_visits` | Typed visit dates and window days |
| Staging | `stg_documents` | Document registry with snippet ids |
| Staging | `stg_ai_extractions` | Typed grounded extractions |
| Intermediate | `int_site_activation` | Activation status and date pivoted from grounded extractions |
| Intermediate | `int_visit_windows` | Deviation days and window compliance per visit |
| Marts | `dim_sites` | Site dimension with study and visit counts |
| Marts | `fct_site_operations` | Visit-level fact joined to site, study, and activation |
| Marts | `metrics_site_performance` | Per-site performance metrics mart |
| Metrics | `metricflow_time_spine` | Daily time spine (2025-01-01 to 2027-12-31) for the semantic layer |

### Semantic layer

`models/metrics/metrics.yml` defines one semantic model (`site_operations`) over `fct_site_operations` and five metrics: `total_visits`, `in_window_visit_count`, `completed_visit_count`, `in_window_rate` (ratio), and `avg_deviation_days`. Measures use `scheduled_date` as the aggregation time dimension at day granularity.

### Tests

- Generic dbt tests: `unique`, `not_null`, `relationships`, `accepted_values` across seeds, staging, intermediate, and marts.
- Custom generic test: `value_in_range` in `macros/test_value_in_range.sql`, applied to window days, confidence scores, and percentages. A case-insensitive accepted-values helper (`accepted_values_ci`) is also provided.
- Singular tests in `tests/`: completed visits must have an actual date; grounded extractions must cite a snippet; activation must not fall after the first completed visit for a site and study.
- Python tests in `tests_ai/`: extraction, grounding validation, guardrails, retrieval citations, eval thresholds, review-queue routing, feedback learning, and audit logging.

## Verified results

Results below are from the local verification run recorded in `BUILD_EVIDENCE.txt` (dbt Core 1.12.8, dbt-duckdb 1.12.0, DuckDB 2.0.1).

### dbt build

```text
Finished running 5 seeds, 4 table models, 46 data tests, 7 view models
Completed successfully
Done. PASS=62 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=62
```

The build covers 11 models, 5 seeds, 46 data tests, 5 metrics, and 1 semantic model.

### Python tests

```text
17 passed
```

Coverage by file: audit (1), eval thresholds (2), extractor and grounding (5), guardrails (5), retrieval (2), review queue and feedback learning (2).

### AI eval

Labeled set: 16 snippets, 38 expected fields. Pipeline run: 38 accepted, 0 routed to review, 0 rejected, 0 PHI-blocked.

| Metric | Result | Threshold |
| --- | ---: | ---: |
| Precision | 1.0000 | at least 0.90 |
| Recall | 1.0000 | at least 0.80 |
| F1 | 1.0000 | reported |
| Grounding rate (accepted fields) | 1.0000 | exactly 1.0 |
| True positives / false positives / false negatives | 38 / 0 / 0 | reported |

| Field | TP | FP | FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| `activation_date` | 9 | 0 | 0 | 1.0000 | 1.0000 |
| `document_type` | 15 | 0 | 0 | 1.0000 | 1.0000 |
| `site_status` | 10 | 0 | 0 | 1.0000 | 1.0000 |
| `visit_window_days` | 4 | 0 | 0 | 1.0000 | 1.0000 |

These scores reflect a deterministic extractor evaluated on a small synthetic labeled set whose phrasing matches the source snippets. They verify the grounding contract, guardrails, and threshold wiring; they are not a claim about performance on unstructured real-world documents. Growing the labeled set with messier phrasing is the natural next step, and the harness will surface any regression as a test failure.

### Site performance mart (from DuckDB after build)

Fact table: 20 visits. Window compliance: 15 in window, 3 out of window, 2 with no visit.

| Site | Total | Completed | In window | Out of window | In-window % | Avg deviation days | Participants |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SITE-001 | 4 | 3 | 3 | 0 | 100.0 | 1.33 | 3 |
| SITE-002 | 2 | 2 | 2 | 0 | 100.0 | 0.0 | 2 |
| SITE-003 | 2 | 2 | 1 | 1 | 50.0 | 5.5 | 2 |
| SITE-004 | 2 | 2 | 2 | 0 | 100.0 | 1.5 | 2 |
| SITE-005 | 2 | 1 | 1 | 0 | 100.0 | 1.0 | 2 |
| SITE-006 | 2 | 2 | 1 | 1 | 50.0 | 4.0 | 2 |
| SITE-007 | 2 | 2 | 2 | 0 | 100.0 | 0.0 | 2 |
| SITE-008 | 1 | 1 | 1 | 0 | 100.0 | 1.0 | 1 |
| SITE-009 | 2 | 2 | 1 | 1 | 50.0 | 4.5 | 2 |
| SITE-010 | 1 | 1 | 1 | 0 | 100.0 | 0.0 | 1 |

## How to run

Prerequisites: Python 3.11 or newer. The verified environment used a project-local virtual environment with dbt-duckdb and pytest.

```bash
# 1. Create the environment (uv shown; pip with venv works too)
uv venv .venv
uv pip install --python .venv/bin/python dbt-duckdb pytest

# 2. Run the AI pipeline (retrieval, extraction, guardrails, review queue, audit, eval)
.venv/bin/python scripts/run_ai_pipeline.py
.venv/bin/python scripts/run_ai_pipeline.py --eval

# 3. Run the Python test suite
.venv/bin/python -m pytest -v

# 4. Build the warehouse (seeds + models + tests) into a local DuckDB file
DBT_PROFILES_DIR=. .venv/bin/dbt build

# 5. Inspect results
.venv/bin/python -c "import duckdb; c = duckdb.connect('clinical_site_analytics.duckdb', read_only=True); print(c.execute('select * from main.metrics_site_performance order by site_id').fetchall())"
```

Pipeline outputs are written to `ai/output/`: `extractions.json` (accepted grounded fields with citations), `review_queue.json` (fields awaiting human review), `eval_report.json`, and `audit.jsonl`. The DuckDB database file is `clinical_site_analytics.duckdb`. Generated outputs, `target/`, and the virtual environment are excluded from version control via `.gitignore`.

To teach the extractor a new phrase, record a reviewer correction and rerun:

```python
from ai.review_queue import record_correction
record_correction("ai/data/feedback.json", "site_status", "Active", "Activated", reviewer="qa-reviewer")
```

The next pipeline run applies the alias, grounds it against the matched source phrase, and logs the learning in the audit record.

## Repository layout

```text
.
|-- ai/                  # retrieval, extraction, guardrails, eval, review, audit
|   |-- data/            # source snippets, labeled dataset, feedback
|   `-- output/          # generated pipeline outputs (ignored)
|-- macros/              # custom generic dbt tests
|-- models/
|   |-- staging/         # typed, tested sources
|   |-- intermediate/    # activation pivot, visit windows
|   |-- marts/           # dimension, fact, metrics mart
|   `-- metrics/         # semantic model, metrics, time spine
|-- scripts/             # end-to-end AI pipeline runner
|-- seeds/               # synthetic CSV seeds
|-- tests/               # singular dbt tests
|-- tests_ai/            # pytest suite for the AI layer
|-- BUILD_EVIDENCE.txt   # verbatim verification output
|-- dbt_project.yml
|-- profiles.yml         # DuckDB local profile
`-- pytest.ini
```

## Design notes and limits

- Local first: DuckDB file storage and a deterministic extractor mean the full stack runs offline with no hosted API key. The LLM adapter is an interface with a local fallback, and grounding validation applies regardless of which extractor produced a value.
- Grounding is strict by design: normalized exact validation favours precision over recall. Phrasing variants that are not yet in the alias map will route to review rather than being guessed.
- The PHI-like block is a pattern-based safety net (SSN, phone, email shapes). It complements, and does not replace, proper data governance for any real deployment.
- The synthetic dataset is intentionally small so every number in this README can be traced to a seed row, a snippet, or a test.

## License

MIT. See `LICENSE`.
