# Portfolio Case Study: Remote Job Research Pipeline

## What I Actually Built

I built a **multi-stage agentic research pipeline** that discovers, filters, verifies, and prioritizes international remote job vacancies for a technically literate candidate in Kazakhstan. The pipeline processes 7,385 raw vacancies through 9 iterative stages to produce 3 high-value applications with full evidence trails.

This is not a job scraper. It's an **evidence-driven decision system** that combines LLM reasoning with deterministic Python processing to handle noisy, incomplete web data.

---

## Why It Was Difficult

### The Data Is Hostile
- Job postings **omit information** rather than explicitly stating constraints
- "Remote" ≠ worldwide; "Async" ≠ no meetings; "Analyst" ≠ entry-level
- Aggregator data (LinkedIn, Indeed) contradicts official ATS feeds
- HTML-heavy ATS descriptions break keyword-based classifiers

### The Requirements Are Nuanced
The candidate profile:
- Technically literate (Linux, CLI, LLM, crypto) but **not a professional engineer**
- Needs **no phone/voice**, **no mandatory calls**, **written-first** work
- **Kazakhstan-eligible** remote (not "Remote - US" or "Remote - EU")
- **Entry-accessible** (no 3+ years mandatory, no senior titles)

### The Evidence Is Incomplete
Most job descriptions don't say "no phone calls" — they just don't mention phones. They don't say "worldwide" — they say "Remote". They don't say "English working language" — they write in English.

A strict filter requiring explicit evidence for everything produces **0 results**.

---

## What Went Wrong (And How I Debugged It)

### Failure 1: The 0-PASS Strict Filter
**Stage 2** required explicit textual evidence for all 9 criteria. Result: **0 PASS**.

**Diagnosis**: Real job postings don't work that way. They omit negatives.

**Fix**: Stage 2C introduced a practical evidence model — "absence of negative signals = PASS" for phone/voice/meetings; explicit evidence only for positives.

### Failure 2: False Negatives in Initial Classifier
**Stage 1** classifier had systematic bugs:
- Case-sensitive senior title detection ("Senior" ≠ "senior")
- Geography: "Remote" → UNKNOWN instead of WORLDWIDE_LIKELY
- Experience word-boundary: "intern" missed "internship"/"international"
- Workflow over-assignment: single keyword triggered multiple workflows

**Fix**: Stage 1.5 full audit recovered **68 false negatives** with corrected logic.

### Failure 3: Source Coverage Gaps
Broad ATS sweep missed entire vendor categories: AI evaluation (Scale AI, Labelbox), annotation (Appen, RWS, Toloka), back-office operations.

**Fix**: Stage 1.7 targeted discovery on 11 vendor ATS feeds + evidence-phrase queries found **248 genuinely new candidates**, including 73 high-potential.

### Failure 4: Aggregator Data Was Wrong
283 candidates failed geography verification despite passing practical filter. Official ATS pages said "Remote - US", "Geneva, Switzerland", "Frisco, Texas".

**Fix**: Stages 2D/2E official evidence verification using ATS feed text as authoritative source.

### Failure 5: Mechanical P1 ≠ Practical Fit
Stage 3 produced 58 P1 candidates. Stage 4 audit revealed **32/58 (55%) were Tier C** — Manager/Engineer/Scientist titles with real barriers.

**Fix**: Stage 4 deep human-style audit checking real entry accessibility, hidden requirements, and candidate-specific advantages.

---

## What I Changed

| Stage | Before | After | Result |
|-------|--------|-------|--------|
| Evidence Model | Strict: explicit for everything | Practical: absence = PASS for negatives | 0 → 239 PASS |
| Senior Detection | Case-sensitive | Case-insensitive + title patterns | 68 false negatives recovered |
| Geography | "Remote" = UNKNOWN | "Remote" = WORLDWIDE_LIKELY | 900+ candidates rescued |
| Source Strategy | Broad ATS only | + Vendor ATS + evidence-phrase queries | 248 new, 73 high-potential |
| Verification | None | Official ATS feed text inspection | 283 geography failures caught |
| Priority | Mechanical 15-dim score | + Deep human-style audit | 55% P1 false positives identified |

---

## What the Final System Produces

### Verified Candidate Pool
- **349 VERIFIED_PASS** with confirmed Kazakhstan-eligible remote work
- **88 LIKELY_PASS** (Remote without restriction, needs manual URL check)
- Full evidence trail for every decision (FACT/INFERENCE/UNKNOWN)

### Priority Tiers
- **Tier A (3)**: Apply immediately — explicit intern/rotational programs
- **Tier B (23)**: Strong options — verify entry-level on official page first
- **Tier C (32)**: Skip — Manager/Engineer titles with real barriers

### Evidence Model
Every classification carries explicit evidence:
```json
{
  "criteria": {
    "geography": {
      "status": "WORLDWIDE_LIKELY",
      "evidence": ["remote without geographic restriction"],
      "evidence_type": "INFERENCE"
    }
  }
}
```

---

## Skills Demonstrated

### Agentic Research
- Multi-stage discovery with iterative hypothesis testing
- Gap analysis → targeted repair → verification
- Recall audit with false-negative recovery

### LLM Reasoning
- Classification with FACT/INFERENCE/UNKNOWN
- Evidence assessment and citation
- Workflow discovery from unstructured text
- Anomaly detection (0-PASS diagnosis)

### Python Automation
- 10+ pipeline scripts, zero external dependencies
- JSON/JSONL inter-stage communication
- Schema validation, deduplication, count reconciliation
- Deterministic processing of 7,000+ records

### Data Engineering
- Multi-key deduplication (ATS ID + company+title+location + URL)
- Stream-processing JSONL for memory efficiency
- Schema-enforced inter-stage contracts

### QA & Validation
- JSON/JSONL/schema validation at every stage
- Count reconciliation (input = sum of outputs)
- Duplicate detection across all stages
- No silent drops

### Iterative Debugging
- 0-PASS → audit → practical model → verification → audit
- Systematic false-negative recovery
- Source coverage gap identification

---

## What This Project Is NOT

- **Not a job scraper** — no Selenium/Playwright, no anti-bot evasion, no credentialed access
- **Not production infrastructure** — no scheduling, monitoring, alerting, API
- **Not guaranteed eligibility** — "Worldwide" ≠ legal work authorization in Kazakhstan
- **Not perfect** — 88 LIKELY_PASS need manual verification; 41/58 P1 had missing descriptions

---

## Honest Limitations

1. **No live HTTP verification** — avoided hammering official sites
2. **Missing descriptions** — 41/58 P1 candidates had empty descriptions in ATS feeds
3. **Workflow detection failed** — 45/58 P1 = OTHER due to HTML-heavy descriptions
4. **Competitiveness heuristic** — based on company name only
5. **Salary data sparse** — most ATS feeds don't publish compensation

---

## Reproducibility

The repository contains:
- Reusable analysis architecture (`src/remote_job_pipeline/`)
- Schemas (`data/schemas/`)
- Methodology documentation (`docs/`)
- Sample data (`data/sample/jobs_sample.jsonl`)
- Validation script (`scripts/validate_outputs.py`)

The full pipeline stages 1-2 require ATS API access and Hermes Agent for reasoning. The deterministic analysis components (stages 3-4) run on provided sample data.

---

## Bottom Line

I built a system that **thinks like a researcher, not a scraper**. It treats job postings as noisy evidence, classifies every claim explicitly, iterates when assumptions fail, and produces a decision-ready candidate pool with full auditability.

The 3 Tier A applications are ready to submit. The methodology is documented. The code is clean. The evidence is traceable.

This is what agentic research looks like in practice.