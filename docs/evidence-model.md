# Evidence Model

## Core Principle

**Every claim in this pipeline is explicitly classified as FACT, INFERENCE, or UNKNOWN.**

This prevents hallucination, enables auditability, and forces honest uncertainty tracking.

---

## Classification Definitions

### FACT
**Directly supported by source text.**

- Quoted verbatim from job description, ATS field, or official page
- No interpretation required
- Example: `"Job description says: 'Remote - US only'"` → COUNTRY_RESTRICTED

### INFERENCE
**Reasonable conclusion from available evidence.**

- Logical deduction from FACTs
- Explicitly labeled as inference
- Example: "Job description is in English, no mandatory other language mentioned" → ENGLISH = PASS (inference)

### UNKNOWN
**Insufficient evidence to make a determination.**

- Source text doesn't address the question
- Contradictory signals
- Never promoted to PASS or FAIL
- Example: "Description doesn't mention meetings" → MEETINGS = UNKNOWN (not PASS)

---

## Why This Matters

### The Strict Filter Failure (Stage 2)
Initial filter required **FACT** for all 9 criteria → **0 PASS**.

Real job postings:
- Don't say "no phone calls" — they just don't mention phones
- Don't say "worldwide" — they say "Remote"
- Don't say "English working language" — they write in English
- Don't say "entry level" — they say "Analyst" or "Specialist"

Treating absence of evidence as FAIL produced an artificially empty dataset.

### The Practical Filter Correction (Stage 2C)
Changed evidence model:
- **Positives**: Require FACT or strong INFERENCE
- **Negatives**: Absence of negative signal = PASS (unless contradicted)
- **UNKNOWN**: Acceptable for non-critical dimensions

This matches how human recruiters actually evaluate postings.

---

## Geography Classification Evidence Model

| Classification | Evidence Required | Evidence Type |
|----------------|-------------------|---------------|
| WORLDWIDE_CONFIRMED | "worldwide", "anywhere", "global", "Kazakhstan", "all countries" | FACT |
| WORLDWIDE_LIKELY | "Remote" / "Fully remote" / "Distributed" **AND** no restriction | INFERENCE (from absence of restriction) |
| COUNTRY_RESTRICTED | "US only", "Remote - US", "Geneva, Switzerland", "Frisco, Texas" | FACT |
| REGION_RESTRICTED | "EU only", "EMEA", "APAC", "LATAM", "Europe only" | FACT |
| ONSITE | "On-site", "Hybrid required", "Relocation required", "Must be based in" | FACT |
| UNKNOWN | No geography signal at all | UNKNOWN |

---

## Experience/Entry Classification Evidence Model

| Classification | Evidence Required | Evidence Type |
|----------------|-------------------|---------------|
| EXCELLENT | "no experience", "entry level", "intern", "trainee", "0-1 year", "training provided" | FACT |
| GOOD | "associate", "assistant", "coordinator", "junior" + no senior/years contradiction | INFERENCE |
| BORDERLINE | "analyst", "specialist" without entry signals or senior/years contradiction | INFERENCE |
| POOR | "senior", "lead", "principal", "manager", "director", "3+ years required" | FACT |
| UNKNOWN | No experience signal at all | UNKNOWN |

---

## Phone/Voice Classification Evidence Model

| Classification | Evidence Required | Evidence Type |
|----------------|-------------------|---------------|
| PASS_NO_SIGNAL | No phone/voice/call requirement mentioned | INFERENCE (absence) |
| FAIL | "phone support", "inbound calls", "outbound calls", "call center", "voice support" | FACT |
| UNKNOWN | Ambiguous signals | UNKNOWN |

**Critical**: The practical model treats "no mention" as PASS for phone/voice because:
- Most postings simply don't address it
- Explicit "no phone" is vanishingly rare (~2% of postings)
- Human recruiters infer no phone from context (ticket-based, email, chat)

---

## English Classification Evidence Model

| Classification | Evidence Required | Evidence Type |
|----------------|-------------------|---------------|
| VERIFIED | "fluent English required", "English is working language" | FACT |
| PASS | English description + no mandatory other language | INFERENCE |
| FAIL | "German fluency required", "Spanish mandatory", "French required" | FACT |
| UNKNOWN | Non-English description, no language signal | UNKNOWN |

---

## Verification Hierarchy

When multiple sources conflict, use the most specific/current official evidence:

1. **Official ATS page** (authoritative)
2. **Official company careers page**
3. **Job board aggregator** (least authoritative)

Example: Board says "Remote" → ATS says "Remote - US" → **COUNTRY_RESTRICTED** (ATS wins)

---

## Pipeline-Wide Evidence Tracking

Every classification record in the pipeline includes:

```json
{
  "criteria": {
    "geography": {
      "status": "WORLDWIDE_LIKELY",
      "evidence": ["remote without geographic restriction"],
      "evidence_type": "INFERENCE"
    },
    "phone_voice": {
      "status": "PASS_NO_SIGNAL",
      "evidence": ["Job description contains no phone/voice responsibility"],
      "evidence_type": "INFERENCE"
    }
  }
}
```

This enables:
- Full audit trail
- Re-audit with corrected logic
- Human review of specific decisions
- Aggregation statistics (how many FACT vs INFERENCE)

---

## Risk of Practical Assumptions

The practical filter (Stage 2C) introduces calibrated risk:

| Assumption | Risk | Mitigation |
|------------|------|------------|
| "Remote" = worldwide | Employer may have unstated restrictions | Stage 2D/2E official verification |
| No phone mentioned = no phone | Hidden phone requirement | Deep audit (Stage 4) checks actual duties |
| English desc = English work | Internal language may differ | Flag as INFERENCE, not FACT |
| Analyst title = entry | May expect 3+ years | Experience burden classification + Stage 4 audit |

---

## Why UNKNOWN ≠ PASS

**Never promote UNKNOWN to PASS.** 

This is the single most important rule. UNKNOWN means "we don't know" — not "it's probably fine."

If geography is UNKNOWN after official verification, the candidate stays LIKELY_PASS, not VERIFIED_PASS. The human operator decides whether to apply.

This preserves the integrity of the VERIFIED_PASS pool and prevents false confidence.