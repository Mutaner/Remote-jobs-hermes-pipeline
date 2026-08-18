# Remote Job Research Pipeline

**An evidence-driven agentic research and decision pipeline for noisy web data.**

> This project demonstrates the full lifecycle of an agentic research system: iterative discovery → recall audit → targeted repair → strict filtering → practical re-filtering → official verification → multi-dimensional analysis → priority scoring.

---

![Remote Job Research Pipeline](assets/pipeline-diagram.png)

---

## Pipeline Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────────┐
│  STAGE 1        │───▶│  STAGE 1.5      │───▶│  STAGE 1.7      │───▶│  CANDIDATE UNIVERSE │
│  Broad Discovery│    │  Recall Audit   │    │  Targeted Disc. │    │  (3,870 unique)     │
│  7,385 raw      │    │  68 recovered   │    │  248 new        │    │                     │
└─────────────────┘    └─────────────────┘    └─────────────────┘    └─────────────────────┘
                                                       │
                                                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────────┐
│  STAGE 2        │    │  STAGE 2C       │    │  STAGE 2D       │    │  STAGE 2E           │
│  Strict Filter  │───▶│  Practical Filter│───▶│  Official Verify│───▶│  Geography Verify   │
│  0 PASS         │    │  239 PASS       │    │  101 VERIFIED   │    │  349 VERIFIED       │
└─────────────────┘    │  836 REVIEW     │    │  691 LIKELY     │    │  88 LIKELY          │
                       └─────────────────┘    │  283 FAILED     │    │  20 FAILED          │
                                              └─────────────────┘    └─────────────────────┘
                                                       │
                                                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────────────────────────────┐
│  STAGE 3        │───▶│  STAGE 4        │    │  FINAL OUTPUT                           │
│  Analysis &     │    │  P1 Audit       │    │  • 3 Tier A (apply now)                 │
│  Prioritization │    │  58 P1 audited  │    │  • 23 Tier B (verify first)             │
│  58 P1          │    │  3 Tier A       │    │  • 32 Tier C (skip)                     │
│  162 P2         │    │  23 Tier B      │    │  • Full evidence trail                  │
│  57 P3          │    │  32 Tier C      │    │  • Reproducible methodology             │
└─────────────────┘    └─────────────────┘    └─────────────────────────────────────────┘
```

---

## Results

| Metric | Value |
|--------|-------|
| **Total raw vacancies discovered** | 7,385 |
| **Unique candidates after dedup** | 3,870 |
| **Stage 1.5 false negatives recovered** | 68 |
| **Stage 1.7 targeted new candidates** | 248 |
| **Strict filter PASS (Stage 2)** | 0 |
| **Practical filter PASS (Stage 2C)** | 239 |
| **REVIEW queue (Stage 2C)** | 836 |
| **Verified PASS (Stages 2D/2E)** | 349 |
| **Final P1 candidates** | 58 |
| **Tier A — Apply Now** | **3** |
| **Tier B — Verify First** | 23 |
| **Tier C — Skip** | 32 |

---

## The Problem

Finding genuinely accessible remote work for a technically literate but non-engineering candidate in Kazakhstan is difficult because:

1. **Job postings are noisy** — they omit information rather than explicitly stating negative constraints
2. **Geography is ambiguous** — "Remote" ≠ worldwide; explicit restrictions are common
3. **Entry-level signals are implicit** — "Analyst" may mean 0 years or 5 years depending on context
4. **Communication requirements are rarely explicit** — "async" doesn't mean "no meetings"
5. **Official sources contradict aggregators** — ATS feeds contain authoritative geography/experience data

---

## Pipeline Methodology

### Stage 1: Broad Discovery
- **Sources**: Greenhouse, Lever, Ashby ATS feeds + RemoteOK, WeWorkRemotely, Himalayas, Remotive boards
- **Collection**: 7,385 raw vacancies via public ATS APIs and RSS feeds
- **Deduplication**: By ATS job ID, company+title+location, official URL

### Stage 1.5: Recall Audit
- **Problem**: Initial classifier had false negatives (senior-title false positives, geography over-filtering, workflow over-assignment)
- **Solution**: Full audit of 3,622 records with corrected logic
- **Result**: 68 false negatives recovered, 1,907 confirmed rejects, 1,099 still requiring review

### Stage 1.7: Targeted Discovery
- **Problem**: Broad ATS sweep missed annotation/AI-evaluation/back-office vendors
- **Sources**: 11 vendor ATS (Scale AI, Labelbox, Hive, Toloka, Turing, Appen, RWS, etc.) + evidence-phrase board queries
- **Result**: 572 raw → 248 genuinely new → 73 high-potential (≥3 evidence dimensions)

### Stage 2: Strict Boolean Filter
- **Hypothesis**: "Only explicit textual evidence counts for all 9 criteria"
- **Result**: **0 PASS** — real job postings don't explicitly say "no phone", "no meetings", "worldwide", "English working language" simultaneously
- **Lesson**: Strict evidence requirements produced an artificially empty dataset

### Stage 2C: Practical Re-Filter
- **Correction**: Absence of negative signals = PASS; explicit evidence for positives when available
- **Key assumptions**:
  - "Remote" without restriction → WORLDWIDE_LIKELY
  - No phone/voice requirement stated → PASS
  - English description + no mandatory other language → PASS
  - Analyst/Specialist/Associate without senior/years → PASS
- **Result**: 239 PASS + 836 REVIEW + 2,795 FAIL

### Stage 2D: Official Evidence Verification
- **Method**: Inspect official ATS pages for geography, experience, English, currency, workflow
- **Result**: 101 VERIFIED_PASS + 691 LIKELY_PASS + 283 FAILED (all geography)

### Stage 2E: Final Geography Verification
- **Focus**: Resolve 691 LIKELY_PASS geography
- **Result**: 349 VERIFIED_PASS (explicit worldwide) + 88 LIKELY_PASS + 20 GEOGRAPHY_FAIL

### Stage 3: Multi-Dimensional Analysis
- **Dimensions**: workflow, task complexity, domain complexity, experience burden, technical barrier, communication burden, autonomy, crypto/AI/Linux advantages, competitiveness, learning curve, workflow load
- **Priority**: P1–P5 based on weighted practical fit
- **Result**: 58 P1, 162 P2, 57 P3, 72 P4, 0 P5

### Stage 4: P1 Application Audit
- **Method**: Deep human-style audit of 58 P1 candidates against actual job descriptions
- **Focus**: Real entry accessibility, hidden requirements, candidate-specific advantages
- **Result**: **3 Tier A**, 23 Tier B, 32 Tier C — many P1 were false positives (Manager/Engineer titles)

---

## Evidence Model

| Classification | Definition |
|----------------|------------|
| **FACT** | Directly supported by source text |
| **INFERENCE** | Reasonable conclusion from available evidence |
| **UNKNOWN** | Insufficient evidence — never promoted to PASS |

### Geography Classification
- **WORLDWIDE_CONFIRMED** — explicit worldwide/anywhere/global
- **WORLDWIDE_LIKELY** — "Remote" without restriction
- **COUNTRY_RESTRICTED** — specific country excluding Kazakhstan
- **REGION_RESTRICTED** — region excluding Kazakhstan (EU, EMEA, LATAM, APAC)
- **ONSITE** — office/hybrid/relocation required

---

## Agent + Python Architecture

| Layer | Responsibility | Tools |
|-------|---------------|-------|
| **LLM / Agent** | Reasoning, classification, interpretation, evidence assessment, workflow discovery, anomaly detection, research planning | Hermes Agent with structured prompts |
| **Python** | Normalization, parsing, deduplication, deterministic filtering, schema validation, aggregation, report generation, reproducibility | Python 3.11+, stdlib + json/csv/re/datetime |

This separation ensures:
- **Reproducibility** — deterministic Python produces identical outputs from identical inputs
- **Auditability** — every classification has traceable evidence
- **Scalability** — Python handles 7,000+ records; Agent handles reasoning at decision points

---

## Quality Assurance

- **JSON/JSONL validation** — every output file validates against schemas
- **Duplicate detection** — candidate IDs unique across all stages
- **Count reconciliation** — input = PASS + FAIL + REVIEW + UNKNOWN at every stage
- **Cross-stage consistency** — no candidate silently dropped
- **Schema enforcement** — required fields present in all records
- **Validation scripts** — `scripts/validate_outputs.py` runs full QA suite

---

## Key Engineering Lessons

### 1. Strict Evidence ≠ High Quality
The initial strict filter produced **0 PASS** because real job postings omit negative constraints rather than explicitly stating them. The pipeline had to evolve from "explicit evidence for everything" to "absence of negative signals = PASS."

### 2. False Negatives Hide in Plain Sight
68 candidates were initially rejected due to:
- Case-sensitive senior-title detection (`"Senior"` vs `"senior"`)
- Geography: `"Remote"` → UNKNOWN instead of WORLDWIDE_LIKELY
- Experience: `"intern"` word-boundary missed `"internship"` / `"international"`
- Workflow over-assignment: single keyword triggered multiple workflows

### 3. Source Coverage Gaps Require Targeted Repair
Broad ATS sweep missed entire vendor categories (annotation, AI-evaluation, back-office). A dedicated targeted pass found 248 genuinely new candidates including 73 high-potential ones.

### 4. Official Verification Is Non-Negotiable
283 candidates failed geography verification despite passing practical filter — official ATS pages said "Remote — US", "Remote — Colombia", "Geneva, Switzerland". Aggregator data was wrong.

### 5. Priority ≠ Practical Fit
Stage 3 produced 58 P1 candidates. Stage 4 audit revealed **32/58 (55%) were Tier C** — Manager/Engineer/Scientist titles with real barriers despite passing mechanical filters. Mechanical scoring ≠ human-style audit.

---

## Technical Stack

- **Language**: Python 3.11+ (stdlib only — zero external dependencies for core pipeline)
- **Data**: JSON/JSONL for all inter-stage communication
- **Agent**: Hermes Agent (NVIDIA Nemotron 3 Ultra) for reasoning steps
- **Validation**: Custom Python scripts for JSON/JSONL/schema/count checks
- **Visualization**: Pipeline diagram as PNG asset

---

## Limitations

| Limitation | Impact |
|------------|--------|
| **No live HTTP verification** | Avoided hammering official sites; geography verified from ATS feed text only |
| **Missing descriptions** | 41/58 P1 candidates had empty descriptions in ATS feeds — audit relied on title only |
| **Workflow detection failed** | 45/58 P1 = OTHER workflow due to HTML-heavy ATS descriptions |
| **Competitiveness heuristic** | Based on company name only; actual applicant counts unknown |
| **Salary data sparse** | Most ATS feeds don't publish compensation |
| **No guaranteed eligibility** | "Worldwide" ≠ legal work authorization in Kazakhstan; candidate must verify |

---

## Repository Structure

```
remote-job-research-pipeline/
├── README.md
├── LICENSE
├── .gitignore
├── docs/
│   ├── architecture.md
│   ├── methodology.md
│   ├── evidence-model.md
│   ├── stage-history.md
│   └── portfolio-case-study.md
├── src/
│   └── remote_job_pipeline/
│       ├── __init__.py
│       ├── discovery/
│       │   ├── __init__.py
│       │   ├── collect.py
│       │   ├── collect_targeted.py
│       │   ├── normalize_classify.py
│       │   ├── repair_stage15.py
│       │   └── process_targeted.py
│       ├── filtering/
│       │   ├── __init__.py
│       │   ├── stage2_filter.py
│       │   ├── stage2b_filter.py
│       │   ├── stage2c_filter.py
│       │   ├── stage2d_filter.py
│       │   └── stage2e_filter.py
│       ├── verification/
│       │   └── __init__.py
│       ├── analysis/
│       │   ├── __init__.py
│       │   ├── stage3_analysis.py
│       │   └── stage4_audit.py
│       └── utils/
│           └── __init__.py
├── scripts/
│   ├── run_stage1.py
│   ├── run_stage2.py
│   ├── run_stage3.py
│   └── validate_outputs.py
├── data/
│   ├── sample/
│   │   └── jobs_sample.jsonl
│   └── schemas/
│       ├── job_candidate_schema.json
│       └── stage3_summary_schema.json
├── reports/
│   ├── stage1/
│   ├── stage2/
│   ├── stage3/
│   └── stage4/
├── assets/
│   └── pipeline-diagram.png
└── .gitignore
```

---

## Reproducibility

This repository contains the **reusable analysis architecture**, **schemas**, **methodology**, and **representative code**. The original research artifacts were generated during an agentic research run with Hermes Agent.

### To run the deterministic demo:

```bash
# 1. Install Python 3.11+
# 2. Run validation (no external dependencies)
python3 scripts/validate_outputs.py

# 3. Run sample pipeline on provided sample data
python3 scripts/run_stage3.py --sample data/sample/jobs_sample.jsonl
```

The demo uses the provided `data/sample/jobs_sample.jsonl` (10 sanitized records) and runs:
1. Normalization → 2. Filtering → 3. Analysis → 4. Priority scoring → 5. Report

**Note**: Full pipeline stages 1-2 require ATS API access and Hermes Agent for reasoning steps. This demo demonstrates the deterministic analysis components only.

---

## Portfolio Summary

This project demonstrates:

| Skill | Evidence |
|-------|----------|
| **Agentic Research** | Multi-stage discovery with iterative hypothesis testing |
| **LLM Reasoning** | Classification, evidence assessment, workflow discovery, anomaly detection |
| **Python Automation** | 10+ pipeline scripts, zero-dep stdlib processing of 7,000+ records |
| **Data Normalization** | JSON/JSONL inter-stage, schema validation, deduplication |
| **Deduplication** | Multi-key (ATS ID, company+title+location, URL) |
| **Evidence Extraction** | FACT/INFERENCE/UNKNOWN model with explicit citations |
| **Boolean Filtering** | 9-criterion strict filter + practical re-filter |
| **Classification** | 15-dimension job analysis with weighted scoring |
| **False-Negative Recovery** | 68 recovered via systematic audit |
| **QA/Validation** | JSON/JSONL/count/schema validation at every stage |
| **Iterative Debugging** | 0-PASS → audit → practical model → verification → audit |
| **Source Coverage Analysis** | Gap identification → targeted vendor discovery |
| **Official Verification** | ATS feed text inspection for authoritative fields |
| **Decision Scoring** | Weighted practical fit with candidate-specific advantages |
| **Reproducible Workflows** | Deterministic Python + schema-enforced JSON pipeline |

---

## License

MIT License — see [LICENSE](LICENSE)

---

*Generated as a portfolio case study from a live agentic research run with Hermes Agent.*