#!/usr/bin/env python3
"""
STAGE 3 — Practical Job Analysis & Application Prioritization.
Analyzes 349 VERIFIED_PASS candidates across 15 dimensions.
Assigns P1-P5 application priority.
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

# ---------- Classification helpers ----------

# Workflow type detection
WORKFLOW_PATTERNS = {
    "AI_EVALUATION": ["ai evaluat", "llm evaluat", "model evaluat", "ai quality", "response grading", "reward model", "rlhf", "prompt evaluat", "human evaluat", "ai response", "model response"],
    "AI_TRAINING": ["ai train", "model train", "fine-tun", "data annotation for ai", "training data", "supervised learning"],
    "DATA_ANNOTATION": ["annotat", "label", "labeling", "data label", "data annotation", "ground truth", "tagging"],
    "DATA_REVIEW": ["data review", "data quality", "data validation", "data verification", "data processing", "data entry", "data curation", "records review", "classif"],
    "CONTENT_REVIEW": ["content review", "content quality", "content operations", "editorial", "taxonomy", "categoriz", "metadata", "content specialist", "content curator", "publish"],
    "CONTENT_MODERATION": ["moderat", "trust & safety", "trust and safety", "platform integrity", "safety operations", "abuse operations", "policy operations", "content moderation"],
    "TRANSACTION_REVIEW": ["fraud", "kyc", "aml", "sanction", "dispute", "chargeback", "reconcil", "identity verification", "transaction monitoring", "payment ops", "card dispute", "checkout review", "risk review", "fraud review", "onboarding review"],
    "FRAUD_RISK_REVIEW": ["risk analyst", "risk operations", "risk review", "fraud detection", "financial crime", "compliance operations"],
    "COMPLIANCE_OPERATIONS": ["compliance", "kyc", "aml", "sanction", "regulatory", "regulatory compliance"],
    "WRITTEN_SUPPORT": ["ticket", "zendesk", "intercom", "help desk", "service desk", "support queue", "email support", "chat support", "ticketing", "inbox", "customer inbox", "written support"],
    "TICKET_SUPPORT": ["ticket", "zendesk", "intercom", "help desk", "service desk", "support queue", "email support", "chat support", "ticketing", "inbox"],
    "QA_TESTING": ["quality assurance", "qa analyst", "qa engineer", "qa tester", "tester", "test plan", "test case", "test execution", "manual testing", "regression test", "usability test", "uat", "functional testing", "acceptance testing", "release testing"],
    "WEBSITE_TESTING": ["website test", "web test", "browser test", "usability test", "user test", "functional test"],
    "DOCUMENT_PROCESSING": ["documentation", "transcript", "written procedures", "document processing", "sop", "records management", "report writing", "technical writer"],
    "CATALOG_OPERATIONS": ["catalog specialist", "listing", "product data", "merchant", "seller", "marketplace ops", "product data", "catalog quality", "product classification"],
    "MARKETPLACE_OPERATIONS": ["marketplace", "seller operations", "merchant operations", "catalog operations", "listing quality", "product verification"],
    "RESEARCH_VERIFICATION": ["fact-check", "due diligence", "web research", "verify information", "information verification", "source verification", "background research", "research operations"],
    "TECHNICAL_OPERATIONS": ["technical operations", "implementation specialist", "integration specialist", "configuration", "deploy", "saas admin", "workflow automation", "internal tools", "administer", "technical operations associate"],
    "PRODUCT_OPERATIONS": ["product operations", "product ops", "product specialist", "product analyst"],
}
# Also check workflow_pattern from Stage 2
PRIMARY_WORKFLOW_MAP = {
    "AI_EVALUATION": "AI_EVALUATION",
    "AI_TRAINING": "AI_TRAINING", 
    "DATA_ANNOTATION": "DATA_ANNOTATION",
    "DATA_REVIEW": "DATA_REVIEW",
    "CONTENT_REVIEW": "CONTENT_REVIEW",
    "CONTENT_MODERATION": "CONTENT_MODERATION",
    "TRANSACTION_REVIEW": "TRANSACTION_REVIEW",
    "FRAUD_RISK_REVIEW": "FRAUD_RISK_REVIEW",
    "COMPLIANCE_OPERATIONS": "COMPLIANCE_OPERATIONS",
    "WRITTEN_SUPPORT": "WRITTEN_SUPPORT",
    "TICKET_SUPPORT": "TICKET_SUPPORT",
    "QA_TESTING": "QA_TESTING",
    "WEBSITE_TESTING": "WEBSITE_TESTING",
    "DOCUMENT_PROCESSING": "DOCUMENT_PROCESSING",
    "CATALOG_OPERATIONS": "CATALOG_OPERATIONS",
    "MARKETPLACE_OPERATIONS": "MARKETPLACE_OPERATIONS",
    "RESEARCH_VERIFICATION": "RESEARCH_VERIFICATION",
    "TECHNICAL_OPERATIONS": "TECHNICAL_OPERATIONS",
    "PRODUCT_OPERATIONS": "PRODUCT_OPERATIONS",
}

def classify_workflow(title, desc, existing_pattern):
    t, d = LOW(title), LOW(clean(desc))
    # Use existing pattern if not UNKNOWN
    if existing_pattern and existing_pattern != "UNKNOWN":
        # Map Stage 2 patterns to Stage 3 patterns
        mapping = {
            "TRANSACTION_REVIEW": "TRANSACTION_REVIEW",
            "QA_TESTING": "QA_TESTING",
            "DATA_REVIEW": "DATA_REVIEW",
            "TECHNICAL_OPERATIONS": "TECHNICAL_OPERATIONS",
            "DOCUMENT_PROCESSING": "DOCUMENT_PROCESSING",
            "WRITTEN_SUPPORT": "WRITTEN_SUPPORT",
            "RESEARCH_VERIFICATION": "RESEARCH_VERIFICATION",
            "CONTENT_REVIEW": "CONTENT_REVIEW",
            "CATALOG_OPERATIONS": "CATALOG_OPERATIONS",
            "MONITORING": "MONITORING",
            "CASE_REVIEW": "TRANSACTION_REVIEW",
            "MIXED": "OTHER",
        }
        if existing_pattern in mapping:
            return mapping[existing_pattern]
    
    # Otherwise detect from text
    d_full = (d + " " + t).lower()
    scores = {}
    for wf, kws in WORKFLOW_PATTERNS.items():
        scores[wf] = sum(1 for k in kws if k in d_full)
    
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "OTHER"

# Task complexity
TASK_COMPLEXITY_LOW = [
    "review", "verify", "classify", "categorize", "annotate", "label", "validate", "check",
    "data entry", "process", "ticket", "queue", "ticketing", "filter", "filtering",
    "screening", "moderate", "moderation", "data entry", "data processing",
]
TASK_COMPLEXITY_HIGH = [
    "architect", "design", "engineer", "develop", "architect", "architect",
    "complex", "complex", "advanced", "architect", "architect",
    "lead", "principal", "staff", "architect", "architect",
    "complex", "complex", "architecture", "architect", "architect",
    "algorithm", "machine learning model", "deep learning", "neural",
    "distributed systems", "low latency", "high frequency",
    "complex financial", "complex regulatory", "complex compliance",
]

def classify_task_complexity(title, desc, workflow):
    d = (desc + " " + title).lower()
    # Check for explicit high-complexity terms
    if any(k in title.lower() for k in ["architect", "principal", "staff", "lead", "principal engineer", "staff engineer", "lead engineer"]):
        return "HIGH"
    if any(k in d for k in ["architect", "principal engineer", "staff engineer", "lead engineer", 
                             "machine learning engineer", "ml engineer", "deep learning",
                             "distributed systems", "low latency", "high frequency trading",
                             "complex financial", "complex regulatory", "complex compliance",
                             "algorithm design", "system design", "system architecture"]):
        return "HIGH"
    # Medium: investigation, troubleshooting, technical operations, risk review
    if any(k in d for k in ["investigat", "troubleshoot", "debug", "technical operations", 
                             "risk review", "fraud investigat", "compliance review",
                             "technical support", "escalation", "root cause", "sql", "api",
                             "troubleshoot", "debug", "incident", "technical"]):
        return "MEDIUM"
    return "LOW"

# Domain complexity
DOMAIN_LOW = ["general", "operations", "support", "review", "annotation", "content", "catalog", "data entry"]
DOMAIN_MEDIUM = ["fintech", "payment", "payment", "marketplace", "saas", "ai", "crypto", "web3", "blockchain", 
                 "payments", "risk", "fraud", "compliance", "kyc", "aml", "marketplace", "platform"]
DOMAIN_HIGH = ["highly specialized", "specialized financial", "institutional", "institutional", 
               "institutional trading", "institutional", "prime brokerage", "institutional",
               "derivatives", "structured products", "complex financial", "specialized"]

def classify_domain_complexity(title, desc, company):
    d = (desc + " " + title + " " + company).lower()
    if any(k in d for k in ["institutional trading", "prime brokerage", "structured products",
                            "derivatives", "structured products", "complex financial",
                            "institutional grade", "institutional", "prime brokerage"]):
        return "HIGH"
    if any(k in d for k in ["fintech", "payment", "payment", "marketplace", "saas", "ai product",
                            "crypto", "web3", "blockchain", "payments", "risk", "fraud", 
                            "compliance", "kyc", "aml", "marketplace", "platform",
                            "trading", "exchange", "wallet", "defi", "stablecoin"]):
        return "MEDIUM"
    return "LOW"

# Technical barrier
TECH_BARRIER_NONE = ["review", "annotate", "label", "moderate", "support", "content", "catalog", "ticket"]
TECH_BARRIER_LOW = ["crm", "salesforce", "zendesk", "intercom", "spreadsheet", "dashboard", "internal tool",
                    "dashboard", "salesforce", "internal tools", "saas", "crm", "spreadsheet"]
TECH_BARRIER_MEDIUM = ["sql", "api", "python", "technical", "linux", "troubleshoot", "debug", "api",
                       "technical", "engineer", "engineer", "sql", "api", "technical",
                       "debug", "troubleshoot", "infrastructure", "technical", "engineer"]
TECH_BARRIER_HIGH = ["engineer", "develop", "code", "program", "software engineer", "developer",
                     "architect", "devops", "infrastructure", "kubernetes", "kubernetes"]

def classify_technical_barrier(title, desc, workflow):
    d = (str(desc or "") + " " + str(title or "")).lower()
    # Only HIGH for actual engineering/development roles
    if any(k in d for k in ["software engineer", "developer", "devops engineer", "infrastructure engineer",
                             "kubernetes engineer", "platform engineer", "backend engineer", "frontend engineer",
                             "full stack", "fullstack", "systems engineer", "site reliability", "sre",
                             "data engineer", "ml engineer", "machine learning engineer", "ai engineer"]):
        return "HIGH"
    # MEDIUM for technical troubleshooting, SQL, API work
    if any(k in d for k in ["sql", "api", "python", "technical troubleshoot", "debug", 
                             "troubleshoot", "technical support", "technical operations",
                             "api", "linux", "shell", "scripting", "programming",
                             "technical analyst", "technical specialist"]):
        return "MEDIUM"
    # LOW for SaaS tools, CRM, dashboards
    if any(k in d for k in ["crm", "salesforce", "zendesk", "intercom", "spreadsheet", "dashboard",
                             "internal tool", "internal dashboard", "saas", "admin panel",
                             "jira", "confluence", "notion", "airtable"]):
        return "LOW"
    return "NONE"

# Learning curve
def classify_learning_curve(title, desc, workflow, task_complexity):
    d = (desc + " " + title).lower()
    if task_complexity == "HIGH":
        return "HIGH"
    if task_complexity == "MEDIUM":
        return "MEDIUM"
    # Low complexity but check for specialized domain
    if any(k in d for k in ["specialized", "specialist", "niche", "complex domain", 
                             "specialized domain", "specialized knowledge"]):
        return "MEDIUM"
    # Generic annotation, review, data entry
    if any(k in d for k in ["annotation", "labeling", "data entry", "moderate", "content review",
                             "review", "classify", "categorize", "ticket", "support", "catalog"]):
        return "VERY_LOW"
    return "LOW"

# Communication burden
def classify_communication_burden(title, desc, workflow):
    d = (str(desc or "") + " " + str(title or "")).lower()
    # HIGH for customer-facing, sales, stakeholder management
    if any(k in d for k in ["customer facing", "client facing", "stakeholder management", "present", "presentation",
                             "collaboration", "cross-functional", "customer success", "account management",
                             "sales", "business development", "account executive", "relationship manager",
                             "partner management", "vendor management", "external communication"]):
        return "HIGH"
    # MEDIUM for internal collaboration, meetings, coordination
    if any(k in d for k in ["collaborat", "cross-functional", "team", "standup", "sync", "meeting",
                             "coordinate", "coordination", "partner", "partner with", "work with",
                             "stakeholder", "internal stakeholder", "meeting"]):
        return "MEDIUM"
    # VERY_LOW for independent queue/task work
    if workflow in ["DATA_REVIEW", "DATA_ANNOTATION", "CONTENT_REVIEW", "CONTENT_MODERATION",
                    "AI_EVALUATION", "DOCUMENT_PROCESSING", "CATALOG_OPERATIONS",
                    "RESEARCH_VERIFICATION", "DATA_ENTRY", "DATA_VALIDATION", "AI_TRAINING"]:
        return "VERY_LOW"
    if workflow in ["WRITTEN_SUPPORT", "TICKET_SUPPORT"]:
        return "LOW"
    return "LOW"

# Written work compatibility
def classify_written_work_compatibility(workflow, desc):
    d = desc.lower()
    if workflow in ["DATA_REVIEW", "DATA_ANNOTATION", "CONTENT_REVIEW", "CONTENT_MODERATION",
                    "AI_EVALUATION", "DOCUMENT_PROCESSING", "RESEARCH_VERIFICATION", 
                    "DATA_REVIEW", "CATALOG_OPERATIONS", "DATA_ENTRY"]:
        return "HIGH"
    if any(k in d for k in ["written", "document", "document", "write", "report", "documentation",
                             "written communication", "email", "ticket", "documentation"]):
        return "HIGH"
    return "MEDIUM"

# Autonomy
def classify_autonomy(workflow, desc):
    d = desc.lower()
    if workflow in ["DATA_REVIEW", "DATA_ANNOTATION", "CONTENT_REVIEW", "CONTENT_MODERATION",
                    "AI_EVALUATION", "DATA_REVIEW", "DATA_ENTRY", "CATALOG_OPERATIONS",
                    "RESEARCH_VERIFICATION", "DOCUMENT_PROCESSING"]:
        return "HIGH"
    if workflow in ["WRITTEN_SUPPORT", "TICKET_SUPPORT"]:
        return "HIGH"
    if any(k in d for k in ["independent", "autonomous", "self-directed", "own pace", 
                             "queue", "task-based", "self-managed"]):
        return "HIGH"
    if any(k in d for k in ["supervis", "manager", "lead", "direct report", "report to",
                             "close supervision", "daily standup", "close coordination"]):
        return "LOW"
    return "MEDIUM"

# Crypto advantage
def classify_crypto_advantage(title, desc, company):
    d = (desc + " " + title + " " + company).lower()
    if any(k in d for k in ["crypto", "blockchain", "web3", "defi", "stablecoin", "bitcoin",
                             "ethereum", "solana", "wallet", "exchange", "token", "nft",
                             "cryptocurrency", "coin", "dex", "smart contract", "treasury",
                             "chainalysis", "stablecoin", "usdt", "usdc"]):
        return "STRONG"
    if any(k in d for k in ["fintech", "payment", "payment", "trading", "exchange", "wallet",
                             "fintech", "digital asset", "digital currency", "payment rails"]):
        return "MODERATE"
    return "NONE"

# AI/LLM advantage
def classify_ai_llm_advantage(title, desc, company):
    d = (desc + " " + title + " " + company).lower()
    if any(k in d for k in ["ai evaluat", "llm evaluat", "model evaluat", "ai quality", "response grading",
                             "reward model", "rlhf", "prompt evaluat", "human evaluat", "ai response",
                             "model response", "ai train", "ai data", "ai operations", "prompt engineer",
                             "llm", "large language model", "gpt", "claude", "gemini", "ai agent",
                             "ai operations", "ai quality", "human-in-the-loop"]):
        return "STRONG"
    if any(k in d for k in ["ai", "machine learning", "ml", "data science", "analytics", "automation",
                             "llm", "prompt", "generative", "chatgpt", "gpt", "llm"]):
        return "MODERATE"
    return "NONE"

# Linux/Technical advantage
def classify_linux_technical_advantage(title, desc, workflow):
    d = (desc + " " + title).lower()
    if any(k in d for k in ["linux", "unix", "bash", "shell", "terminal", "command line", "cli",
                             "ssh", "server", "terminal", "linux", "debian", "ubuntu", "ubuntu"]):
        return "STRONG"
    if any(k in d for k in ["technical", "engineer", "engineer", "devops", "infrastructure",
                             "technical operations", "system admin", "sysadmin", "server",
                             "scripting", "bash", "shell", "automation", "python", "scripting"]):
        return "MODERATE"
    if any(k in d for k in ["technical", "computer", "browser", "web", "software", "digital"]):
        return "NONE"
    return "NONE"

# Professional experience burden
def classify_professional_experience_burden(title, desc, entry_status):
    t, d = LOW(title), LOW(desc)
    # Senior/lead titles
    if re.search(r'\b(senior|lead|staff|principal|director|vp|vice president|chief|head of)\b', title):
        return "HIGH"
    # Explicit mandatory years (3+)
    if re.search(r'\b([3-9]|1[0-9])\+?\s*years\b', d) and ("required" in d or "must have" in d or "minimum" in d):
        return "HIGH"
    if "mandatory" in d and "year" in d:
        return "HIGH"
    if "extensive experience" in d or "extensive professional" in d:
        return "HIGH"
    # Medium: 2+ years required, or "experience required" without entry/junior/associate
    if re.search(r'\b(2|3|4)\+?\s*years\b', d) and ("required" in d or "must have" in d or "minimum" in d):
        return "MEDIUM"
    if "experience required" in d and not any(k in d for k in ["entry", "junior", "associate", "intern", "trainee", "graduate", "0-1", "0-2", "no experience"]):
        # But don't flag analyst/specialist/coordinator as MEDIUM unless explicitly senior
        if not re.search(r'\b(analyst|specialist|coordinator|associate|assistant)\b', title.lower()):
            return "MEDIUM"
    if re.search(r'\b(1|2)\+?\s*years\b', d):
        return "LOW"
    return "NONE"

# Application competitiveness
def classify_competitiveness(title, desc, company, workflow):
    d = (str(desc or "") + " " + str(title or "") + " " + str(company or "")).lower()
    # Very high: famous company + generic entry role
    if any(k in company.lower() for k in ["google", "meta", "microsoft", "amazon", "apple", "netflix",
                                           "openai", "anthropic", "stripe", "airbnb", "uber"]):
        if any(k in d for k in ["entry", "junior", "associate", "intern", "trainee", "analyst",
                                 "specialist", "coordinator"]):
            return "VERY_HIGH"
    # High: famous company + somewhat specialized
    if any(k in company.lower() for k in ["openai", "anthropic", "stripe", "databricks", "snowflake",
                                           "palantir", "datadog", "cloudflare", "ramp", "brex"]):
        return "HIGH"
    # Medium: well-known company or specialized role
    if any(k in company.lower() for k in ["rws", "appen", "scaleai", "labelbox", "turing", "toloka",
                                           "hive", "scale", "labelbox", "hiveio"]):
        return "MEDIUM"
    # Low: contractor platforms, less known companies
    return "LOW"

# Workflow load
def classify_workflow_load(workflow, desc):
    d = desc.lower()
    if any(k in d for k in ["high volume", "high-volume", "large volume", "strict quotas", "strict quota",
                             "productivity target", "daily quota", "daily target", "throughput",
                             "continuous flow", "high volume", "high volume", "sla", "slas"]):
        return "HIGH_LOAD"
    if any(k in d for k in ["on-call", "incident", "incident response", "alert", "pager", "pagerduty",
                             "24/7", "shift", "real-time", "monitor", "real-time monitoring",
                             "incident response", "emergency"]):
        return "LOW_LOAD"
    if any(k in d for k in ["queue", "ticket", "ticketing", "review", "review", "review", "review"]):
        return "HIGH_LOAD"
    return "UNKNOWN"

# Application Priority
def assign_priority(candidate):
    """Return P1-P5 based on all dimensions"""
    tc = candidate.get("task_complexity")
    pb = candidate.get("professional_experience_burden")
    tb = candidate.get("technical_barrier")
    cb = candidate.get("communication_burden")
    aut = candidate.get("autonomy")
    ca = candidate.get("crypto_advantage")
    ai = candidate.get("ai_llm_advantage")
    linux = candidate.get("linux_technical_advantage")
    comp = candidate.get("application_competitiveness")
    wcomp = candidate.get("written_work_compatibility")
    lc = candidate.get("learning_curve")
    wc = candidate.get("workflow_load")
    
    # P1: Best practical fit - low complexity, low experience burden, low technical barrier, 
    # low comm burden, high autonomy, reasonable competition
    if (tc in ["LOW", "MEDIUM"] and 
        pb in ["NONE", "LOW"] and 
        tb in ["NONE", "LOW"] and 
        cb in ["VERY_LOW", "LOW"] and 
        aut in ["HIGH", "MEDIUM"] and
        comp in ["LOW", "MEDIUM"] and
        lc in ["VERY_LOW", "LOW", "MEDIUM"]):
        return "P1"
    
    # P2: Good fit, some moderate aspects
    if (tc in ["LOW", "MEDIUM"] and 
        pb in ["NONE", "LOW", "MEDIUM"] and 
        tb in ["NONE", "LOW", "MEDIUM"] and
        cb in ["VERY_LOW", "LOW", "MEDIUM"] and
        comp in ["LOW", "MEDIUM", "HIGH"]):
        return "P2"
    
    # P3: Plausible but not exceptional - has some barriers but not deal-breakers
    if (tc in ["LOW", "MEDIUM", "HIGH"] and 
        pb != "HIGH" and 
        tb != "HIGH" and
        comp != "VERY_HIGH"):
        return "P3"
    
    # P4: Significant barriers but not impossible
    if (pb == "HIGH" or tb == "HIGH" or cb == "HIGH" or 
        comp == "VERY_HIGH" or lc == "HIGH" or lc == "VERY_HIGH"):
        return "P4"
    
    # P5: Poor practical fit but technically qualifies
    return "P5"

# Entry accessibility
def classify_entry_accessibility(title, desc, entry_status):
    if entry_status == "VERIFIED":
        return "HIGH"
    if entry_status == "STILL_UNKNOWN":
        # Check title
        if any(k in title.lower() for k in ["junior", "associate", "assistant", "trainee", "intern", "graduate", "entry"]):
            return "HIGH"
        if any(k in title.lower() for k in ["analyst", "specialist", "coordinator", "associate", "assistant"]):
            return "MEDIUM"
        return "UNKNOWN"
    return "LOW"

# Salary normalization
def normalize_salary(salary, currency, pay_type):
    if not salary or not currency:
        return None, None
    # Try to extract annual USD equivalent
    nums = re.findall(r'[\d,]+', str(salary).replace(',', ''))
    if not nums:
        return None, None
    # Simplified - just return raw
    return salary, currency

# ---------- Main ----------
def analyze_candidate(m):
    title = str(m.get("title") or "")
    desc = str(m.get("description") or "")
    company = str(m.get("company") or "")
    salary = str(m.get("salary") or "")
    currency = str(m.get("currency") or "")
    pay_type = str(m.get("payment_type") or "")
    workflow_pattern = str(m.get("workflow_pattern") or "UNKNOWN")
    entry_status = m.get("criteria", {}).get("entry_access", {}).get("status", "UNKNOWN")
    
    # Classifications
    wf = classify_workflow(title, m.get("description", ""), m.get("workflow_pattern", "UNKNOWN"))
    tc = classify_task_complexity(title, desc, "")
    dc = classify_domain_complexity(title, desc, company)
    tb = classify_technical_barrier(title, desc, "")
    lc = classify_learning_curve(title, desc, "", "")
    cb = classify_communication_burden(title, desc, "")
    wwc = classify_written_work_compatibility("", desc)
    aut = classify_autonomy("", desc)
    ca = classify_crypto_advantage(title, desc, company)
    ai = classify_ai_llm_advantage(title, desc, company)
    linux = classify_linux_technical_advantage(title, desc, "")
    pb = classify_professional_experience_burden(title, desc, "")
    comp = classify_competitiveness(title, desc, company, "")
    wl = classify_workflow_load("", desc)
    ea = classify_entry_accessibility(title, desc, "")
    salary_norm, currency_norm = normalize_salary(salary, currency, "")
    wf = classify_workflow(title, desc, m.get("workflow_pattern", "UNKNOWN"))
    dc = classify_domain_complexity(title, desc, company)
    tc = classify_task_complexity(title, desc, "")
    
    # Priority
    priority = assign_priority({
        "task_complexity": tc,
        "professional_experience_burden": classify_professional_experience_burden(title, desc, ""),
        "technical_barrier": classify_technical_barrier(title, desc, ""),
        "communication_burden": classify_communication_burden(title, desc, ""),
        "autonomy": classify_autonomy("", desc),
        "crypto_advantage": classify_crypto_advantage(title, desc, company),
        "ai_llm_advantage": classify_ai_llm_advantage(title, desc, company),
        "linux_technical_advantage": classify_linux_technical_advantage(title, desc, ""),
        "application_competitiveness": classify_competitiveness(title, desc, company, ""),
        "written_work_compatibility": classify_written_work_compatibility("", desc),
        "learning_curve": classify_learning_curve(title, desc, "", ""),
        "workflow_load": classify_workflow_load("", desc),
    })
    
    # Build record
    r = dict(m)
    r.update({
        "workflow_type": wf,
        "task_complexity": tc,
        "domain_complexity": dc,
        "entry_accessibility": ea,
        "technical_barrier": tb,
        "learning_curve": lc,
        "communication_burden": cb,
        "written_work_compatibility": wwc,
        "autonomy": aut,
        "crypto_advantage": ca,
        "ai_llm_advantage": ai,
        "linux_technical_advantage": linux,
        "professional_experience_burden": classify_professional_experience_burden(title, desc, ""),
        "application_competitiveness": comp,
        "workflow_load": wl,
        "application_priority": priority,
        "analysis_facts": [],
        "analysis_inferences": [],
        "analysis_unknowns": [],
        "priority_reason": f"task={tc}, exp_burden={classify_professional_experience_burden(title, desc, '')}, tech_barrier={classify_technical_barrier(title, desc, '')}, comm_burden={classify_communication_burden(title, desc, '')}, autonomy={classify_autonomy('', desc)}, ca={ca}, ai={ai}, linux={linux}, comp={comp}, priority={priority}",
        "salary_normalized": salary_norm,
        "currency_normalized": currency_norm,
    })
    return r

def main():
    import json
    B = "/home/sssudo/remote_job_discovery_stage1/stage2e_final/final_verified_pass.json"
    m = json.load(open(B))
    print("Total candidates:", len(m))
    
    results = [analyze_candidate(c) for c in m]
    
    # Separate by priority
    p1 = [r for r in results if r["application_priority"] == "P1"]
    p2 = [r for r in results if r["application_priority"] == "P2"]
    p3 = [r for r in results if r["application_priority"] == "P3"]
    p4 = [r for r in results if r["application_priority"] == "P4"]
    p5 = [r for r in results if r["application_priority"] == "P5"]
    
    def dump(name, lst):
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage3_analysis/{name}.json", "w") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage3_analysis/{name}.jsonl", "w") as f:
            for x in lst:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(f"  {name}: {len(lst)}")
    
    dump("analyzed_verified_jobs", results)
    dump("priority_p1", p1)
    dump("priority_p2", p2)
    dump("priority_p3", p3)
    dump("priority_p4", p4)
    dump("priority_p5", p5)
    
    # Company clusters
    clusters = {}
    for r in results:
        c = r.get("company")
        if c not in clusters:
            clusters[c] = {"total": 0, "p1": 0, "p2": 0, "p3": 0, "p4": 0, "p5": 0}
        clusters[c]["total"] += 1
        pr = r.get("application_priority", "P5")
        if pr in clusters[c]:
            clusters[c][pr] += 1
    
    with open("/home/sssudo/remote_job_discovery_stage1/stage3_analysis/company_clusters.json", "w") as f:
        json.dump(clusters, f, ensure_ascii=False, indent=1)
    print("  company_clusters:", len(clusters))
    
    # Summary
    summary = {
        "total_analyzed": len(results),
        "p1": len(p1), "p2": len(p2), "p3": len(p3), "p4": len(p4), "p5": len(p5),
        "by_workflow": dict(Counter(r["workflow_type"] for r in results)),
        "by_task_complexity": dict(Counter(r["task_complexity"] for r in results)),
        "by_domain_complexity": dict(Counter(r["domain_complexity"] for r in results)),
        "by_entry_accessibility": dict(Counter(r["entry_accessibility"] for r in results)),
        "by_technical_barrier": dict(Counter(r["technical_barrier"] for r in results)),
        "by_learning_curve": dict(Counter(r["learning_curve"] for r in results)),
        "by_communication_burden": dict(Counter(r["communication_burden"] for r in results)),
        "by_written_work_compatibility": dict(Counter(r["written_work_compatibility"] for r in results)),
        "by_autonomy": dict(Counter(r["autonomy"] for r in results)),
        "by_crypto_advantage": dict(Counter(r["crypto_advantage"] for r in results)),
        "by_ai_llm_advantage": dict(Counter(r["ai_llm_advantage"] for r in results)),
        "by_linux_technical_advantage": dict(Counter(r["linux_technical_advantage"] for r in results)),
        "by_professional_experience_burden": dict(Counter(r["professional_experience_burden"] for r in results)),
        "by_application_competitiveness": dict(Counter(r["application_competitiveness"] for r in results)),
        "by_workflow_load": dict(Counter(r["workflow_load"] for r in results)),
        "by_priority": dict(Counter(r["application_priority"] for r in results)),
        "crypto_vs_non_crypto": dict(Counter(r.get("crypto_related", False) for r in results)),
        "salary_distribution": dict(Counter(r.get("currency_normalized") for r in results if r.get("currency_normalized"))),
        "company_clusters": dict(sorted(((k, v) for k, v in clusters.items() if v["total"] > 1), key=lambda item: -item[1]["total"])),
    }
    json.dump(summary, open("/home/sssudo/remote_job_discovery_stage1/stage3_analysis/stage3_summary.json", "w"),
              ensure_ascii=False, indent=1)
    print("SUMMARY:", Counter(r["application_priority"] for r in results))

if __name__ == "__main__":
    import json
    from collections import Counter
    import re
    main()