# Stage History

| Stage | Purpose | Input | Output | Key Metrics | Main Lesson |
|-------|---------|-------|--------|-------------|-------------|
| **1** | Broad Discovery | ATS feeds + job boards | 7,385 raw vacancies | 3,554 initial candidates after dedup | Recall-first collection across 4 ATS + 4 boards |
| **1.5** | Recall Audit | 3,622 candidates | 3,622 repaired | 68 false negatives recovered, 1,907 confirmed rejects, 1,099 review | Systematic audit catches case-sensitivity, word-boundary, over-assignment bugs |
| **1.7** | Targeted Discovery | 11 vendor ATS + evidence-phrase queries | 248 new candidates | 73 high-potential (≥3 evidence dims), 2 with explicit worldwide | Broad sweep misses vendor categories; targeted repair fills gaps |
| **2** | Strict Boolean Filter | 3,870 merged | 0 PASS, 2,855 FAIL, 767 UNKNOWN | 0 PASS — explicit evidence required for all 9 criteria | **Strict evidence ≠ quality**; real postings omit negatives rather than state them |
| **2C** | Practical Re-Filter | 3,870 merged | 239 PASS, 836 REVIEW, 2,795 FAIL | 239 PASS with absence-of-negative model | Practical assumptions match human evaluation; 0→239 PASS |
| **2D** | Official Verification | 1,075 (PASS+REVIEW) | 101 VERIFIED, 691 LIKELY, 283 FAIL | 283 failed on geography (ATS: "Remote - US", "Geneva") | Aggregator data wrong; official ATS text is authoritative |
| **2E** | Geography Verification | 691 LIKELY_PASS | 349 VERIFIED, 88 LIKELY, 20 FAIL | 248 upgraded to WORLDWIDE_CONFIRMED | Explicit worldwide found in 248; 88 remain "Remote" only |
| **3** | Analysis & Prioritization | 349 VERIFIED_PASS | 58 P1, 162 P2, 57 P3, 72 P4 | 15-dimension weighted scoring | Mechanical P1 ≠ practical fit; many Manager/Engineer false positives |
| **4** | P1 Application Audit | 58 P1 candidates | 3 Tier A, 23 Tier B, 32 Tier C | 3 HIGH-VALUE, 55% Tier C | Title-based false positives (Manager/Engineer); need deep audit |

---

## Cumulative Candidate Flow

```
7,385 raw vacancies (Stage 1)
    │
    ├─▶ 3,554 initial candidates (dedup)
    │
    ├─▶ 68 recovered (Stage 1.5 audit)
    │
    ├─▶ 248 new targeted (Stage 1.7)
    │
    ▼
3,870 merged unique candidates (universe)
    │
    ├─▶ 0 PASS / 2,855 FAIL / 767 UNKNOWN (Stage 2 strict)
    │
    ├─▶ 239 PASS / 836 REVIEW / 2,795 FAIL (Stage 2C practical)
    │
    ├─▶ 101 VERIFIED / 691 LIKELY / 283 FAIL (Stage 2D)
    │
    ├─▶ 349 VERIFIED / 88 LIKELY / 20 FAIL (Stage 2E)
    │
    ├─▶ 58 P1 / 162 P2 / 57 P3 / 72 P4 / 0 P5 (Stage 3)
    │
    ▼
3 Tier A / 23 Tier B / 32 Tier C (Stage 4 audit)
```

---

## Key Numbers at Each Stage

| Metric | Stage 1 | Stage 1.5 | Stage 1.7 | Stage 2 | Stage 2C | Stage 2D | Stage 2E | Stage 3 | Stage 4 |
|--------|---------|-----------|-----------|---------|----------|----------|----------|---------|---------|
| Raw vacancies | 7,385 | — | 572 | — | — | — | — | — | — |
| Unique candidates | 3,554 | 3,622 | 248 new | 3,870 | 3,870 | 1,075 | 691 | 349 | 58 |
| PASS/VERIFIED | — | — | 73 high-pot | 0 | 239 | 101 | 349 | 58 P1 | 3 Tier A |
| FAIL | — | 1,907 | — | 2,855 | 2,795 | 283 | 20 | 72 P4 | 32 Tier C |
| REVIEW/UNKNOWN | — | 1,099 | — | 767 | 836 | 691 LIKELY | 88 LIKELY | 57 P3 | 23 Tier B |
| False negatives recovered | — | 68 | — | — | — | — | — | — | — |

---

## Methodological Evolution

### Hypothesis 1: Strict Evidence (Stage 2)
> "Only explicit textual evidence counts for all mandatory criteria."

**Result**: 0 PASS.  
**Diagnosis**: Real job postings omit negative constraints; they don't say "no phone" or "worldwide" explicitly.

### Hypothesis 2: Practical Evidence (Stage 2C)
> "Absence of negative signals = PASS; explicit evidence for positives."

**Result**: 239 PASS + 836 REVIEW.  
**Validation**: Matches how human recruiters actually evaluate postings.

### Hypothesis 3: Official Verification (Stages 2D/2E)
> "ATS feed text is more authoritative than aggregator summaries."

**Result**: 283 geography failures caught (e.g., "Remote - US", "Geneva, Switzerland").  
**Validation**: Aggregator data was systematically wrong on geography.

### Hypothesis 4: Mechanical Scoring = Practical Fit (Stage 3)
> "Weighted 15-dimension score predicts application value."

**Result**: 32/58 P1 were Tier C (Manager/Engineer titles with real barriers).  
**Correction**: Stage 4 deep audit required; mechanical scoring misses title-level signals.

---

## Source Coverage Analysis

| Source Type | Stage 1 | Stage 1.7 | Total Candidates | Notable |
|-------------|---------|-----------|------------------|---------|
| Greenhouse ATS | 2,167 | — | 2,167 | Broad coverage |
| Lever ATS | 394 | — | 394 | — |
| Ashby ATS | 1,126 | — | 1,126 | — |
| RemoteOK | 100 | — | 100 | — |
| WeWorkRemotely | 51 | — | 51 | — |
| Himalayas | 18 | — | 18 | — |
| Remotive | 12 | — | 12 | — |
| **Vendor ATS** (Scale AI, Labelbox, Hive, Toloka, Turing, Appen, RWS, etc.) | — | 572 raw | 248 new | 73 high-potential |
| **Evidence-phrase board queries** | — | included | included | "worldwide", "no phone", "entry" |

---

## False-Negative Recovery Details (Stage 1.5)

| Bug Type | Candidates Affected | Fix Applied |
|----------|---------------------|-------------|
| Senior-title case sensitivity | ~200 | Added case-insensitive regex |
| Geography: "Remote" → UNKNOWN | ~900 | Added WORLDWIDE_LIKELY for unrestricted Remote |
| Experience: "intern" word-boundary | ~50 | Fixed regex to catch "internship", "international" |
| Workflow over-assignment | ~300 | Required minimum keyword count per workflow |
| Experience: "2+ years" vs "2 years preferred" | ~150 | Distinguished mandatory vs preferred |

---

## Verification Gap Analysis (Stage 2D/2E)

| Failure Type | Count | Example |
|--------------|-------|---------|
| Explicit US-only | 150+ | "Remote - US", "New York, NY", "San Francisco, CA" |
| Explicit country | 80+ | "Remote - Colombia", "Geneva, Switzerland", "Tokyo, Japan" |
| US state | 40+ | "Frisco, Texas", "Boston, MA", "Denver, CO" |
| On-site/hybrid | 10+ | "Hybrid required", "On-site", "Relocation required" |
| Region-restricted | 3 | "EMEA only", "EU only" |

---

## Stage 3 → Stage 4 Discrepancy

| P1 Candidate Type | Stage 3 Score | Stage 4 Tier | Reason |
|-------------------|---------------|--------------|--------|
| Compliance Manager (Blockchain) | P1 | Tier C | Manager title, HIGH comm burden |
| Privacy Engineer (Robinhood) | P1 | Tier C | Engineer title, HIGH tech barrier |
| Product Manager (Okta) | P1 | Tier C | Manager title, POOR entry |
| Customer Enablement Manager (Figma) | P1 | Tier C | Manager title |
| Research Scientist (Scale AI) | P1 | Tier C | Scientist title, HIGH tech |
| Events Producer (Intercom) | P1 | Tier B | UNKNOWN entry (no desc) |
| Product Designer (N26) | P1 | Tier B | UNKNOWN entry (no desc) |
| Rotational Program (Notion) | P1 | **Tier A** | Explicit intern, EXCELLENT entry |

**Lesson**: Stage 3 mechanical filter missed title-level seniority signals. Stage 4 human-style audit is essential.