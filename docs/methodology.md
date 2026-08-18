# Methodology Documentation

## Core Philosophy

**Evidence-driven agentic research for noisy web data.**

This pipeline treats job postings as noisy, incomplete evidence sources rather than authoritative records. Every claim is classified as FACT, INFERENCE, or UNKNOWN, and decisions are made on the available evidence with explicit uncertainty tracking.

## Stage-by-Stage Methodology

### Stage 1: Broad Discovery

**Objective**: Maximize recall across diverse international remote job sources.

**Sources**:
- **ATS APIs**: Greenhouse, Lever, Ashby (public feeds)
- **Job Boards**: RemoteOK, WeWorkRemotely, Himalayas, Remotive (RSS/JSON feeds)

**Collection Strategy**:
- Query role families: Operations, Data Operations, AI Operations, Content Operations, Trust & Safety, Risk/Fraud, Research, QA, E-commerce, Technical Operations, Written Support
- Query workflow verbs: review, verify, process, classify, validate, investigate, moderate, reconcile, test, research, monitor, categorize, document, audit
- Query geography signals: worldwide, global, anywhere, remote anywhere, distributed worldwide
- Query entry signals: entry-level, junior, associate, coordinator, no experience, training provided

**Deduplication**:
- Primary: ATS job ID (from feed)
- Secondary: Company + normalized title + location
- Tertiary: Official application URL

### Stage 1.5: Recall Audit

**Problem Identified**: Initial classifier had systematic false negatives:
1. **Senior-title case sensitivity**: `"Senior"` not caught by `"senior"` regex
2. **Geography over-filtering**: `"Remote"` → UNKNOWN instead of WORLDWIDE_LIKELY
3. **Experience word-boundary**: `"intern"` missed `"internship"`, `"international"`
4. **Workflow over-assignment**: Single keyword triggered multiple workflows

**Audit Method**: Full re-classification of 3,622 records with corrected logic.

**Result**: 68 false negatives recovered, 1,907 confirmed rejects, 1,099 still requiring review.

### Stage 1.7: Targeted Discovery

**Gap Analysis**: Broad ATS sweep missed vendor categories:
- AI evaluation/annotation vendors (Scale AI, Labelbox, Hive, Toloka, etc.)
- Back-office/data operations vendors
- Contractor platforms with explicit evidence

**Strategy**:
- 11 vendor ATS feeds (Greenhouse/Lever)
- Evidence-phrase board queries (Himalayas worldwide/entry/no-phone, Remotive data/support, RemoteOK, WWR)
- Evidence dimension scoring: worldwide, entry, no-voice, no-phone, async, English, computer-work

**Result**: 572 raw → 248 genuinely new → 73 high-potential (≥3 evidence dimensions)

### Stage 2: Strict Boolean Filter

**Hypothesis**: Only explicit textual evidence should count for all 9 mandatory criteria.

**Criteria**:
1. Kazakhstan-eligible geography (explicit worldwide/anywhere)
2. No voice work (explicit "no phone", "no voice")
3. No phone work (explicit "no phone", "no calls")
4. No mandatory calls/meetings (explicit "no meetings")
5. English working language (explicit confirmation)
6. Entry accessible (explicit "no experience", "entry-level")
7. Current live vacancy
8. Computer-based work
9. International labor market

**Result**: **0 PASS** — Real job postings don't explicitly state all 9 simultaneously.

### Stage 2C: Practical Re-Filter

**Corrected Hypothesis**: Absence of negative signals = PASS; explicit evidence for positives when available.

**Key Practical Assumptions**:
| Dimension | Strict Rule | Practical Rule |
|-----------|-------------|----------------|
| Geography | Explicit "worldwide" | "Remote" without restriction = WORLDWIDE_LIKELY |
| Phone/Voice | Explicit "no phone" | No phone requirement stated = PASS |
| Meetings | Explicit "no meetings" | Informational, not hard filter |
| English | Explicit confirmation | English desc + no mandatory other = PASS |
| Entry | Explicit "no experience" | Analyst/Specialist/Associate without senior/years = PASS |

**Result**: 239 PASS + 836 REVIEW + 2,795 FAIL

### Stage 2D: Official Evidence Verification

**Method**: Inspect official ATS page text (from feed) for authoritative fields.

**Verified Fields**:
- Geography (location field + description)
- Experience requirements (years, senior markers)
- English (description language + mandatory other language)
- Currency/compensation
- Workflow (duties/requirements text)
- Phone/voice (explicit requirements)
- Current status (ATS feed = live)
- International market (company + no local-only signals)

**Result**: 101 VERIFIED_PASS + 691 LIKELY_PASS + 283 FAILED (all geography)

### Stage 2E: Final Geography Verification

**Focus**: Resolve 691 LIKELY_PASS geography.

**Classification**:
- WORLDWIDE_CONFIRMED: explicit worldwide/anywhere/global/Kazakhstan
- WORLDWIDE_LIKELY: "Remote" without restriction
- COUNTRY_RESTRICTED: specific country/US state excluding Kazakhstan
- REGION_RESTRICTED: EU/EMEA/APAC/LATAM
- ONSITE: office/hybrid/relocation

**Result**: 349 VERIFIED_PASS + 88 LIKELY_PASS + 20 GEOGRAPHY_FAIL

### Stage 3: Multi-Dimensional Analysis

**15 Dimensions** (each with explicit classification rules):

| Dimension | Classification | Key Rules |
|-----------|---------------|-----------|
| Workflow Type | 20 types | Keyword matching on description |
| Task Complexity | LOW/MEDIUM/HIGH | Title + description analysis |
| Domain Complexity | LOW/MEDIUM/HIGH | Company + industry keywords |
| Entry Accessibility | HIGH/MEDIUM/LOW/UNKNOWN | Title + description + entry status |
| Technical Barrier | NONE/LOW/MEDIUM/HIGH | Engineering vs tools distinction |
| Learning Curve | VERY_LOW/LOW/MEDIUM/HIGH | Task + domain complexity |
| Communication Burden | VERY_LOW/LOW/MEDIUM/HIGH | Workflow + stakeholder keywords |
| Written Compatibility | HIGH/MEDIUM | Workflow + written keywords |
| Autonomy | HIGH/MEDIUM/LOW | Workflow + supervision keywords |
| Crypto Advantage | STRONG/MODERATE/NONE | Domain relevance |
| AI/LLM Advantage | STRONG/MODERATE/NONE | Role relevance |
| Linux/Technical Advantage | STRONG/MODERATE/NONE | Tool relevance |
| Experience Burden | NONE/LOW/MEDIUM/HIGH | Title + years + senior markers |
| Competitiveness | LOW/MEDIUM/HIGH/VERY_HIGH | Company prestige + role genericness |
| Workflow Load | LOW/MEDIUM/HIGH/UNKNOWN | Queue volume / SLA keywords |

**Priority Scoring (Weighted)**:
- 25% Practical accessibility (entry + experience burden)
- 20% Workflow compatibility (task + domain complexity)
- 15% Candidate-specific advantage (crypto + AI + Linux)
- 15% Experience burden (inverse)
- 10% Technical barrier (inverse)
- 10% Communication burden (inverse)
- 5% Application competitiveness (inverse)

**Output**: P1–P5 priority tiers

### Stage 4: P1 Application Audit

**Objective**: Deep human-style audit of P1 candidates against actual job descriptions.

**Audit Dimensions**:
1. Real Entry Accessibility (EXCELLENT/GOOD/BORDERLINE/POOR)
2. Real Task Complexity
3. Real Domain Complexity
4. Real Technical Barrier
5. Real Communication Burden
6. Real Autonomy
7. Hidden Requirements (experience years, specific tools, domain knowledge, timezone, degree)
8. Candidate Advantage (Crypto/AI/Technical with evidence)
9. Application Difficulty
10. Practical Application Value (A/B/C tier)
11. Application Value Score (0–100)

**Key Insight**: Mechanical P1 ≠ Practical Fit. 32/58 P1 candidates were Tier C due to Manager/Engineer titles with real barriers.

## Evidence Model

**FACT**: Directly supported by source text (quoted)
**INFERENCE**: Reasonable conclusion from available evidence (labeled as inference)
**UNKNOWN**: Insufficient evidence — never promoted to PASS

Every classification in the pipeline carries evidence citations.

## Quality Gates

At every stage:
1. JSON/JSONL validation
2. Schema compliance
3. Count reconciliation (input = sum of outputs)
4. Duplicate detection (candidate IDs unique)
5. No silent drops (all inputs accounted for in outputs)