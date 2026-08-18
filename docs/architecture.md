# Architecture Documentation

## Overview

The Remote Job Research Pipeline is a multi-stage agentic research system that transforms noisy, heterogeneous web data (job postings from ATS feeds and job boards) into a verified, prioritized candidate pool for a specific user profile.

## High-Level Architecture

```
Data Sources (ATS + Boards)
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 1: DISCOVERY                                          │
│  - collect.py          : Broad ATS/board collection         │
│  - normalize_classify.py: Schema normalization + workflow   │
│  - Output: master_jobs.json (7,385 raw)                     │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 1.5: RECALL AUDIT                                     │
│  - repair_stage15.py  : Systematic audit of classifier      │
│  - False-negative recovery (68 candidates)                  │
│  - Corrected: senior-title case sensitivity, geography,     │
│    experience word-boundary, workflow over-assignment       │
│  - Output: master_jobs_repaired.json (3,622)                │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 1.7: TARGETED DISCOVERY                               │
│  - collect_targeted.py : Vendor ATS + evidence-phrase queries│
│  - process_targeted.py : Dedupe + score evidence dimensions │
│  - Sources: 11 annotation/AI/back-office vendor ATS         │
│  - Output: 248 new candidates, 73 high-potential            │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ CANDIDATE UNIVERSE (3,870 unique)                           │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 2: STRICT BOOLEAN FILTER                              │
│  - stage2_filter.py   : 9-criterion strict filter           │
│  - Required: explicit textual evidence for ALL criteria     │
│  - Result: 0 PASS — too strict for real job postings        │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 2C: PRACTICAL RE-FILTER                               │
│  - stage2c_filter.py  : Absence-of-negative-signals model   │
│  - "Remote" = WORLDWIDE_LIKELY; no phone stated = PASS     │
│  - Result: 239 PASS + 836 REVIEW + 2,795 FAIL              │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 2D: OFFICIAL EVIDENCE VERIFICATION                    │
│  - stage2d_filter.py  : ATS feed text inspection            │
│  - Verify: geography, experience, English, currency, etc.   │
│  - Result: 101 VERIFIED_PASS + 691 LIKELY_PASS + 283 FAIL   │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 2E: FINAL GEOGRAPHY VERIFICATION                      │
│  - stage2e_filter.py  : Resolve 691 LIKELY_PASS geography   │
│  - Result: 349 VERIFIED_PASS + 88 LIKELY_PASS + 20 FAIL     │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 3: MULTI-DIMENSIONAL ANALYSIS                         │
│  - stage3_analysis.py : 15-dimension practical analysis     │
│  - Priority scoring: P1–P5 with weighted practical fit      │
│  - Result: 58 P1, 162 P2, 57 P3, 72 P4, 0 P5               │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 4: P1 APPLICATION AUDIT                               │
│  - stage4_audit.py  : Deep human-style audit of 58 P1       │
│  - Real entry accessibility, hidden requirements, advantages│
│  - Result: 3 Tier A, 23 Tier B, 32 Tier C                   │
└─────────────────────────────────────────────────────────────┘
```

## Data Flow

All inter-stage communication uses **JSON/JSONL** with explicit schemas:

1. **Raw collection** → `master_jobs.json` (7,385)
2. **Normalized** → `master_jobs.json` (3,622 after repair)
3. **Targeted merge** → `merged_universe.json` (3,870)
4. **Filter stages** → PASS/FAIL/REVIEW/UNKNOWN splits
5. **Verification** → VERIFIED_PASS/LIKELY_PASS/FAILED
6. **Analysis** → Priority-scored candidates with 15 dimensions
7. **Audit** → Tier A/B/C with application value scores

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| JSON/JSONL throughout | Human-readable, schema-validatable, stream-processable |
| No external deps (stdlib only) | Reproducible, zero-config, audit-friendly |
| Explicit FACT/INFERENCE/UNKNOWN | Prevents hallucination, enables audit trail |
| Deduplication by multiple keys | ATS ID + company+title+location + URL |
| Agent for reasoning, Python for determinism | Best of both: reasoning at decision points, identical outputs for identical inputs |
| Stage outputs preserved | Full audit trail, no destructive overwrites |
| Evidence citations required | Every classification references source text |

## Scalability

- **Memory**: Stream-processing JSONL avoids loading full datasets
- **Time**: ~30 seconds for 3,870 records on modern hardware
- **Parallelism**: Stages 1 and 1.7 can run source-collection in parallel
- **Agent calls**: Batched (10–25 candidates per request) to avoid token limits