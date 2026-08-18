#!/usr/bin/env python3
"""
STAGE 4 — P1 Application Audit.
Deep audit of 58 P1 candidates using available data.
Produces Tier A/B/C classification with application_value_score.
"""
import json, os, re, sys
from collections import Counter
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

LOW = lambda s: (s or "").lower()

def clean(s):
    s = re.sub(r'<[^>]+>', ' ', s or "")
    return re.sub(r'\s+', ' ', s).strip()

def find_evidence(patterns, text, max_snips=4):
    out = []
    for p in patterns:
        for m in re.finditer(p, text):
            snip = re.sub(r'\s+', ' ', m.group(0)).strip()
            if snip and snip not in out:
                out.append(snip)
            if len(out) >= max_snips:
                return out
    return out

# ---------- Audit helpers ----------

def audit_entry_accessibility(title, desc, workflow, company):
    t, d = LOW(title), LOW(desc)
    # Explicit intern/trainee/entry-level
    if any(k in t for k in ["intern", "trainee", "entry level", "junior", "graduate", "rotational"]):
        return "EXCELLENT", ["title indicates intern/entry-level"]
    # Associate/assistant/coordinator with no senior markers
    if any(k in t for k in ["associate", "assistant", "coordinator"]):
        if not any(k in t for k in ["senior", "lead", "manager", "principal", "director"]):
            if any(k in d for k in ["training", "onboard", "learn", "mentor", "entry", "no experience", "0-1 year", "0-2 years"]):
                return "EXCELLENT", ["entry title + training/experience mentions"]
            return "GOOD", ["associate/assistant/coordinator title without senior markers"]
    # Analyst/specialist
    if any(k in t for k in ["analyst", "specialist"]):
        if any(k in d for k in ["training", "onboard", "entry", "no experience", "0-1 year", "0-2 years", "junior"]):
            return "GOOD", ["analyst/specialist with entry signals in description"]
        if not any(k in t for k in ["senior", "lead", "principal", "manager", "director"]):
            return "BORDERLINE", ["analyst/specialist title; unclear if entry-level expectations"]
    # Manager in title
    if "manager" in t and "intern" not in t:
        return "POOR", ["manager title suggests professional experience expected"]
    return "UNKNOWN", ["insufficient evidence"]

def audit_task_complexity(title, desc, workflow):
    t, d = LOW(title), LOW(desc)
    # High complexity indicators
    if any(k in t for k in ["engineer", "architect", "scientist", "research scientist", "deputy cco", "privacy engineer"]):
        return "HIGH", ["title suggests engineering/research/leadership role"]
    if any(k in d for k in ["design", "implement", "architect", "develop", "build", "engineering", "research", "algorithm", "model", "ml", "machine learning", "statistical", "causal inference", "experimentation"]):
        return "HIGH", ["description mentions engineering/research/design responsibilities"]
    # Medium complexity
    if any(k in t for k in ["analyst", "specialist", "manager", "lead"]):
        if any(k in d for k in ["investigat", "analyz", "review", "monitor", "process", "coordinat", "operat"]):
            return "MEDIUM", ["analyst/manager role with investigation/analysis duties"]
    if workflow in ["TECHNICAL_OPERATIONS", "RESEARCH_VERIFICATION", "COMPLIANCE_OPERATIONS", "TRANSACTION_REVIEW"]:
        if any(k in d for k in ["investigat", "analyz", "troubleshoot", "debug", "technical", "sql", "api"]):
            return "MEDIUM", [f"{workflow} with technical investigation elements"]
    # Low complexity
    if workflow in ["DATA_REVIEW", "DATA_ANNOTATION", "CONTENT_REVIEW", "CONTENT_MODERATION", "AI_EVALUATION", "CATALOG_OPERATIONS", "DOCUMENT_PROCESSING", "WRITTEN_SUPPORT", "TICKET_SUPPORT", "QA_TESTING"]:
        return "LOW", [f"{workflow} - typically structured, procedure-driven work"]
    return "MEDIUM", ["default medium complexity"]

def audit_domain_complexity(title, desc, company):
    t, d, c = LOW(title), LOW(desc), LOW(company)
    # High complexity domains
    if any(k in c for k in ["crypto", "blockchain", "web3", "defi", "stablecoin"]):
        if any(k in t for k in ["compliance", "risk", "legal", "regulatory", "treasury", "trading", "institutional"]):
            return "HIGH", ["crypto/financial domain with compliance/risk/regulatory focus"]
    if any(k in d for k in ["regulatory compliance", "broker-dealer", "institutional", "prime brokerage", "derivatives", "structured products", "kyc", "aml", "sanctions"]):
        return "HIGH", ["specialized financial/regulatory domain"]
    if any(k in c for k in ["openai", "anthropic", "scaleai", "cohere", "harvey"]):
        if "research" in t or "scientist" in t or "engineer" in t:
            return "HIGH", ["frontier AI research domain"]
    # Medium complexity
    if any(k in c for k in ["fintech", "payment", "crypto", "web3", "blockchain", "bank", "trading", "exchange"]):
        return "MEDIUM", ["fintech/crypto/payments domain"]
    if any(k in d for k in ["compliance", "risk", "fraud", "kyc", "aml", "regulatory", "marketplace", "saas", "platform"]):
        return "MEDIUM", ["compliance/risk/marketplace/SaaS domain"]
    return "LOW", ["general operations/support/content domain"]

def audit_technical_barrier(title, desc, workflow):
    t, d = LOW(title), LOW(desc)
    # HIGH - actual engineering/development
    if any(k in t for k in ["engineer", "developer", "devops", "sre", "infrastructure", "backend", "frontend", "full stack", "fullstack", "platform engineer", "systems engineer", "data engineer", "ml engineer", "ai engineer", "research scientist", "applied scientist"]):
        return "HIGH", ["engineering/development/research role"]
    if any(k in d for k in ["code", "program", "develop", "build", "deploy", "kubernetes", "docker", "ci/cd", "infrastructure", "architecture", "system design", "machine learning model", "train model", "fine-tune"]):
        return "HIGH", ["description requires coding/infrastructure/ML engineering"]
    # MEDIUM - technical tools but not engineering
    if any(k in d for k in ["sql", "api", "python", "technical troubleshoot", "debug", "technical support", "technical operations", "api integration", "technical analyst", "scripting", "bash", "linux", "terminal", "command line"]):
        return "MEDIUM", ["requires technical tools: SQL/API/python/troubleshooting"]
    # LOW - SaaS tools, CRM, dashboards
    if any(k in d for k in ["crm", "salesforce", "zendesk", "intercom", "spreadsheet", "dashboard", "internal tool", "internal dashboard", "jira", "confluence", "notion", "airtable", "saas admin"]):
        return "LOW", ["SaaS tools/CRM/dashboard usage"]
    return "NONE", ["no technical barrier beyond basic computer use"]

def audit_communication_burden(title, desc, workflow):
    t, d = LOW(title), LOW(desc)
    # HIGH - customer-facing, meetings, stakeholder management
    if any(k in d for k in ["customer facing", "client facing", "stakeholder management", "present", "presentation", "customer success", "account management", "sales", "business development", "account executive", "relationship manager", "partner management", "vendor management", "external communication", "cross-functional", "stakeholder", "meeting", "standup", "sync"]):
        return "HIGH", ["customer-facing or stakeholder-heavy role"]
    if "manager" in t and "intern" not in t:
        return "HIGH", ["management title implies coordination/meetings"]
    # MEDIUM - internal collaboration
    if any(k in d for k in ["collaborat", "cross-functional", "team", "coordinate", "coordination", "partner with", "work with", "internal stakeholder"]):
        return "MEDIUM", ["internal collaboration required"]
    # VERY_LOW - queue/task independent
    if workflow in ["DATA_REVIEW", "DATA_ANNOTATION", "CONTENT_REVIEW", "CONTENT_MODERATION", "AI_EVALUATION", "DOCUMENT_PROCESSING", "CATALOG_OPERATIONS", "RESEARCH_VERIFICATION", "DATA_ENTRY", "DATA_VALIDATION", "AI_TRAINING"]:
        return "VERY_LOW", [f"{workflow} - independent queue/task work"]
    if workflow in ["WRITTEN_SUPPORT", "TICKET_SUPPORT"]:
        return "LOW", ["written support - mostly ticket/email based"]
    return "LOW", ["default low communication burden"]

def audit_autonomy(title, desc, workflow):
    t, d = LOW(title), LOW(desc)
    if workflow in ["DATA_REVIEW", "DATA_ANNOTATION", "CONTENT_REVIEW", "CONTENT_MODERATION", "AI_EVALUATION", "DOCUMENT_PROCESSING", "CATALOG_OPERATIONS", "RESEARCH_VERIFICATION", "DATA_ENTRY", "DATA_VALIDATION", "AI_TRAINING", "WRITTEN_SUPPORT", "TICKET_SUPPORT", "QA_TESTING"]:
        return "HIGH", [f"{workflow} - typically autonomous task/queue work"]
    if any(k in d for k in ["independent", "autonomous", "self-directed", "own pace", "queue", "task-based", "self-managed"]):
        return "HIGH", ["description mentions independent/autonomous work"]
    if any(k in d for k in ["supervis", "manager", "lead", "direct report", "report to", "close supervision", "daily standup", "close coordination", "micromanag"]):
        return "LOW", ["description mentions supervision/close coordination"]
    return "MEDIUM", ["moderate autonomy"]

def audit_hidden_requirements(title, desc, company):
    t, d = LOW(title), LOW(desc)
    hidden = []
    # Years of experience
    yrs = find_evidence([r'\b(\d)\+?\s*years?\b', r'\b(\d)\s*[-–]\s*(\d)\s*years?\b', r'\b(\d)\s*to\s*(\d)\s*years?\b'], d)
    if yrs:
        hidden.append(f"experience mentions: {', '.join(yrs[:3])}")
    # Specific tools/skills
    tools = find_evidence([r'\b(sql|python|tableau|looker|snowflake|bigquery|redshift|postgres|mysql|mongodb|elasticsearch|kafka|spark|airflow|dbt)\b',
                           r'\b(jira|confluence|salesforce|hubspot|zendesk|intercom|servicenow|workday|bamboohr)\b',
                           r'\b(excel|advanced excel|pivot|vlookup|powerpoint|powerbi|tableau)\b',
                           r'\b(figma|sketch|adobe|photoshop|illustrator|indesign)\b'], d)
    if tools:
        hidden.append(f"specific tools: {', '.join(tools[:5])}")
    # Domain knowledge
    domain = find_evidence([r'\b(kyc|aml|sanctions|compliance|regulatory|financial crime|fraud|trading|derivatives|broker-dealer|institutional|prime brokerage)\b',
                            r'\b(gdpr|hipaa|soc2|iso|pci|sox)\b',
                            r'\b(crypto|blockchain|web3|defi|smart contract|ethereum|solana|bitcoin)\b'], d)
    if domain:
        hidden.append(f"domain knowledge: {', '.join(domain[:5])}")
    # Customer-facing
    if any(k in d for k in ["customer facing", "client facing", "external", "stakeholder", "present", "demo", "pitch"]):
        hidden.append("customer-facing/stakeholder responsibilities")
    # Timezone/availability
    tz = find_evidence([r'\b(timezone|time zone|pst|est|utc|gmt|europe|emea|apac|availability|hours|shift|on-call|pager)\b'], d)
    if tz:
        hidden.append(f"timezone/availability: {', '.join(tz[:3])}")
    # Degree requirements
    deg = find_evidence([r'\b(bachelor|master|phd|degree|bs|ms|ba|mba)\b'], d)
    if deg:
        hidden.append(f"degree mention: {', '.join(deg[:3])}")
    return hidden

def audit_candidate_advantage(title, desc, company):
    t, d, c = LOW(title), LOW(desc), LOW(company)
    crypto = "NONE"
    ai = "NONE"
    tech = "NONE"
    reasons = []
    # Crypto advantage
    if any(k in t+d+c for k in ["crypto", "blockchain", "web3", "defi", "stablecoin", "usdt", "usdc", "bitcoin", "ethereum", "wallet", "exchange", "token", "nft", "smart contract", "treasury", "chainalysis"]):
        crypto = "STRONG"
        reasons.append("direct crypto/blockchain domain match")
    elif any(k in t+d+c for k in ["fintech", "payment", "trading", "exchange", "wallet", "digital asset", "payment rails", "financial crime", "aml", "kyc"]):
        crypto = "MODERATE"
        reasons.append("fintech/payment domain where crypto experience transfers")
    # AI/LLM advantage
    if any(k in t+d+c for k in ["ai evaluat", "llm evaluat", "model evaluat", "ai quality", "response grading", "reward model", "rlhf", "prompt evaluat", "human evaluat", "ai response", "model response", "ai train", "ai data", "ai operations", "prompt engineer", "llm", "large language model", "gpt", "claude", "gemini", "ai agent", "ai operations", "human-in-the-loop", "ai product", "ml", "machine learning"]):
        ai = "STRONG"
        reasons.append("direct AI/LLM evaluation/training/operations role")
    elif any(k in t+d+c for k in ["ai", "machine learning", "ml", "data science", "analytics", "automation", "prompt", "generative", "chatgpt", "gpt", "llm", "ai product"]):
        ai = "MODERATE"
        reasons.append("AI-adjacent role where LLM skills accelerate work")
    # Technical/Linux advantage
    if any(k in t+d for k in ["linux", "unix", "bash", "shell", "terminal", "command line", "cli", "ssh", "server", "debian", "ubuntu", "scripting", "bash script", "shell script", "automation script", "python script"]):
        tech = "STRONG"
        reasons.append("Linux/CLI/scripting directly relevant")
    elif any(k in t+d for k in ["technical operations", "system admin", "sysadmin", "server", "infrastructure", "devops", "automation", "api", "sql", "python", "scripting", "technical", "troubleshoot", "debug"]):
        tech = "MODERATE"
        reasons.append("technical operations where Linux/technical literacy helps")
    return {
        "crypto_advantage": crypto,
        "ai_llm_advantage": ai,
        "technical_advantage": tech,
        "advantage_reasons": reasons
    }

def audit_application_difficulty(title, desc, company, workflow, competitiveness):
    c = LOW(company)
    # VERY_HIGH
    if any(k in c for k in ["google", "meta", "microsoft", "amazon", "apple", "netflix", "openai", "anthropic", "stripe", "airbnb", "uber"]):
        return "VERY_HIGH", ["top-tier tech company; massive global applicant pool"]
    if any(k in c for k in ["openai", "anthropic", "databricks", "snowflake", "palantir", "datadog", "cloudflare", "ramp", "brex", "stripe"]):
        return "HIGH", ["well-known tech company; high applicant volume"]
    # MEDIUM
    if any(k in c for k in ["rws", "appen", "scaleai", "labelbox", "turing", "toloka", "hive", "scale", "hiveio", "invisible"]):
        return "MEDIUM", ["annotation/AI data vendor; contractor platform dynamics"]
    if any(k in c for k in ["figma", "notion", "intercom", "lyft", "robinhood", "okta", "cohere", "harvey", "n26", "gusto", "twilio", "adyen"]):
        return "MEDIUM", ["well-known tech company; moderate specialization"]
    # LOW
    return "LOW", ["lesser-known company or contractor role"]

def calculate_score(access, task, domain, tech, comm, auto, exp_burden, comp, advantage):
    """Calculate 0-100 application value score"""
    score = 0
    # 25% practical accessibility (entry accessibility + experience burden)
    access_score = {"EXCELLENT": 25, "GOOD": 20, "BORDERLINE": 10, "POOR": 0, "UNKNOWN": 5}.get(access, 5)
    score += access_score
    # 20% workflow compatibility (task complexity + domain complexity)
    task_score = {"LOW": 20, "MEDIUM": 12, "HIGH": 5}.get(task, 10)
    domain_score = {"LOW": 20, "MEDIUM": 12, "HIGH": 5}.get(domain, 10)
    score += min(20, (task_score + domain_score) / 2)
    # 15% candidate-specific advantage
    adv_score = 0
    if advantage["crypto_advantage"] == "STRONG": adv_score += 7
    elif advantage["crypto_advantage"] == "MODERATE": adv_score += 4
    if advantage["ai_llm_advantage"] == "STRONG": adv_score += 7
    elif advantage["ai_llm_advantage"] == "MODERATE": adv_score += 4
    if advantage["technical_advantage"] == "STRONG": adv_score += 5
    elif advantage["technical_advantage"] == "MODERATE": adv_score += 3
    score += min(15, adv_score)
    # 15% experience burden (inverse)
    exp_score = {"NONE": 15, "LOW": 12, "MEDIUM": 7, "HIGH": 0, "UNKNOWN": 5}.get(exp_burden, 5)
    score += exp_score
    # 10% technical barrier (inverse)
    tech_score = {"NONE": 10, "LOW": 8, "MEDIUM": 5, "HIGH": 0}.get(tech, 5)
    score += tech_score
    # 10% communication burden (inverse)
    comm_score = {"VERY_LOW": 10, "LOW": 8, "MEDIUM": 5, "HIGH": 0}.get(comm, 5)
    score += comm_score
    # 5% application competitiveness (inverse)
    comp_score = {"LOW": 5, "MEDIUM": 3, "HIGH": 1, "VERY_HIGH": 0}.get(comp, 2)
    score += comp_score
    return min(100, max(0, round(score)))

def assign_tier(score, access, task, domain, tech, comm, auto, adv):
    if score >= 75 and access in ["EXCELLENT", "GOOD"] and task in ["LOW", "MEDIUM"] and tech != "HIGH" and comm in ["VERY_LOW", "LOW"]:
        return "A"
    if score >= 55 and access != "POOR" and tech != "HIGH":
        return "B"
    return "C"

# ---------- Main ----------
def audit_candidate(m):
    title = str(m.get("title") or "")
    desc = str(m.get("description") or "")
    company = str(m.get("company") or "")
    workflow = str(m.get("workflow_type") or "UNKNOWN")
    exp_burden = str(m.get("professional_experience_burden") or "UNKNOWN")
    competitiveness = str(m.get("application_competitiveness") or "UNKNOWN")
    
    access, access_ev = audit_entry_accessibility(title, desc, workflow, company)
    task, task_ev = audit_task_complexity(title, desc, workflow)
    domain, domain_ev = audit_domain_complexity(title, desc, company)
    tech, tech_ev = audit_technical_barrier(title, desc, workflow)
    comm, comm_ev = audit_communication_burden(title, desc, workflow)
    auto, auto_ev = audit_autonomy(title, desc, workflow)
    hidden = audit_hidden_requirements(title, desc, company)
    advantage = audit_candidate_advantage(title, desc, company)
    app_diff, app_diff_ev = audit_application_difficulty(title, desc, company, workflow, competitiveness)
    
    score = calculate_score(access, task, domain, tech, comm, auto, exp_burden, competitiveness, advantage)
    tier = assign_tier(score, access, task, domain, tech, comm, auto, advantage)
    
    # Decision reason
    reason_parts = []
    reason_parts.append(f"access={access}")
    reason_parts.append(f"task={task}")
    reason_parts.append(f"domain={domain}")
    reason_parts.append(f"tech_barrier={tech}")
    reason_parts.append(f"comm={comm}")
    reason_parts.append(f"auto={auto}")
    reason_parts.append(f"exp_burden={exp_burden}")
    reason_parts.append(f"comp={competitiveness}")
    for k, v in advantage.items():
        if k != "advantage_reasons" and v != "NONE":
            reason_parts.append(f"{k}={v}")
    if hidden:
        reason_parts.append(f"hidden={'; '.join(hidden[:3])}")
    reason_parts.append(f"tier={tier}")
    reason_parts.append(f"score={score}")
    
    r = dict(m)
    r.update({
        "real_entry_accessibility": access,
        "real_task_complexity": task,
        "real_domain_complexity": domain,
        "real_technical_barrier": tech,
        "real_communication_burden": comm,
        "real_autonomy": auto,
        "hidden_requirements": hidden,
        "candidate_advantage": advantage,
        "crypto_advantage": advantage["crypto_advantage"],
        "ai_llm_advantage": advantage["ai_llm_advantage"],
        "technical_advantage": advantage["technical_advantage"],
        "application_difficulty": app_diff,
        "application_value_score": score,
        "application_tier": tier,
        "decision_reason": " | ".join(reason_parts),
        "audit_facts": [],
        "audit_inferences": [],
        "audit_unknowns": ["description may be incomplete/missing from ATS feed"] if len(desc) < 100 else [],
    })
    return r

def main():
    import json
    B = "/home/sssudo/remote_job_discovery_stage1/stage3_analysis/priority_p1.json"
    m = json.load(open(B))
    print("Total P1 candidates:", len(m))
    
    results = [audit_candidate(c) for c in m]
    
    tier_a = [r for r in results if r["application_tier"] == "A"]
    tier_b = [r for r in results if r["application_tier"] == "B"]
    tier_c = [r for r in results if r["application_tier"] == "C"]
    
    def dump(name, lst):
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage4_p1_audit/{name}.json", "w") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage4_p1_audit/{name}.jsonl", "w") as f:
            for x in lst:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(f"  {name}: {len(lst)}")
    
    dump("audited_p1", results)
    dump("tier_a", tier_a)
    dump("tier_b", tier_b)
    dump("tier_c", tier_c)
    
    summary = {
        "total_audited": len(results),
        "tier_a": len(tier_a),
        "tier_b": len(tier_b),
        "tier_c": len(tier_c),
        "score_distribution": dict(Counter(r["application_value_score"] for r in results)),
        "score_ranges": {
            "90-100": len([r for r in results if r["application_value_score"] >= 90]),
            "80-89": len([r for r in results if 80 <= r["application_value_score"] < 90]),
            "70-79": len([r for r in results if 70 <= r["application_value_score"] < 80]),
            "60-69": len([r for r in results if 60 <= r["application_value_score"] < 70]),
            "50-59": len([r for r in results if 50 <= r["application_value_score"] < 60]),
            "40-49": len([r for r in results if 40 <= r["application_value_score"] < 50]),
            "0-39": len([r for r in results if r["application_value_score"] < 40]),
        },
        "by_tier": dict(Counter(r["application_tier"] for r in results)),
        "by_workflow": dict(Counter(r["workflow_type"] for r in results)),
        "by_company": dict(Counter(r["company"] for r in results)),
        "by_crypto_advantage": dict(Counter(r["crypto_advantage"] for r in results)),
        "by_ai_llm_advantage": dict(Counter(r["ai_llm_advantage"] for r in results)),
        "by_technical_advantage": dict(Counter(r["technical_advantage"] for r in results)),
        "by_real_entry_accessibility": dict(Counter(r["real_entry_accessibility"] for r in results)),
        "by_real_task_complexity": dict(Counter(r["real_task_complexity"] for r in results)),
        "by_real_domain_complexity": dict(Counter(r["real_domain_complexity"] for r in results)),
        "by_real_technical_barrier": dict(Counter(r["real_technical_barrier"] for r in results)),
        "by_real_communication_burden": dict(Counter(r["real_communication_burden"] for r in results)),
        "by_real_autonomy": dict(Counter(r["real_autonomy"] for r in results)),
        "hidden_requirement_frequency": dict(Counter(len(r["hidden_requirements"]) for r in results)),
    }
    json.dump(summary, open("/home/sssudo/remote_job_discovery_stage1/stage4_p1_audit/stage4_summary.json", "w"),
              ensure_ascii=False, indent=1)
    print("SUMMARY:", Counter(r["application_tier"] for r in results))

if __name__ == "__main__":
    import json
    from collections import Counter
    main()