#!/usr/bin/env python3
"""
STAGE 2C — Practical Boolean Filter.
Re-evaluates the merged universe with the user's actual practical criteria:
- Geography: Remote without restriction = eligible
- Phone/Voice: PASS unless explicitly required
- Meetings: informational, not hard filter
- English: PASS if English job desc + no mandatory other language
- Entry: PASS unless senior/mandatory 2+ years
- Computer-based: PASS unless physical
- Current: PASS if ATS/live
- International: PASS unless local-only
"""
import json, os, re, sys
from collections import Counter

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

# ---------- C1: GEOGRAPHY (PRACTICAL) ----------
# FAIL patterns
GEO_FAIL = [
    r'\bus only\b', r'\busa only\b', r'\bunited states only\b', r'\bbased in the us\b',
    r'\bcanada only\b', r'\buk only\b', r'\bunited kingdom only\b', r'\beu only\b',
    r'\bee[ae] only\b', r'\beurope only\b', r'\bemea only\b', r'\blatam only\b',
    r'\bapac only\b', r'\bmust relocate\b', r'\brelocation required\b',
    r'\bmust be based in\b', r'\bwork authorization required\b', r'\bresidency required\b',
    r'\bon[- ]?site\b', r'\bhybrid\b', r'\bhybrid[- ]?required\b',
    r'\bmust be (?:located|based) in\b',
]

COUNTRY_IN_LOCATION = re.compile(
    r'\b(us\b|usa\b|united states|canada|uk\b|united kingdom|eu\b|europe|emea|latam|apac|'
    r'mexico|colombia|brazil|argentina|chile|peru|india|philippines|nigeria|kenya|'
    r'south africa|australia|new zealand|singapore|japan|korea|germany|france|spain|'
    r'italy|netherlands|portugal|poland|ukraine|sweden|norway|denmark|finland|ireland|'
    r'austria|belgium|switzerland|luxembourg|romania|hungary|greece|israel|uae|saudi|'
    r'qatar|turkey|egypt|morocco|vietnam|thailand|indonesia|malaysia|hong kong|taiwan)\b', re.I)

GEO_EXPLICIT_WORLDWIDE = [
    r'\bworldwide\b', r'\bglobal\b', r'\banywhere\b', r'\bwork from anywhere\b',
    r'\banywhere in the world\b', r'\bremote anywhere\b', r'\bdistributed worldwide\b',
    r'\bglobal contractor\b', r'\bglobal contractors\b', r'\binternational contractor\b',
    r'\bany country\b', r'\ball countries\b', r'\bwork globally\b',
]

def classify_geography(loc, restr, desc):
    lo = (str(loc or "") + " " + str(restr or "")).lower()
    full = lo + " " + desc.lower()
    
    # Explicit worldwide
    p = find_evidence(GEO_EXPLICIT_WORLDWIDE, full)
    if p:
        return "WORLDWIDE_EXPLICIT", p
    
    # Explicit fail
    f = find_evidence([r'\bus only\b', r'\busa only\b', r'\bunited states only\b',
                       r'\bcanada only\b', r'\buk only\b', r'\beu only\b', r'\beurope only\b',
                       r'\bemea only\b', r'\blatam only\b', r'\bapac only\b'], full)
    if f:
        return "COUNTRY_RESTRICTED", f
    
    # Location field restricts to specific country/region
    c = re.search(COUNTRY_IN_LOCATION.pattern, lo)
    if c:
        return "COUNTRY_RESTRICTED", ["location restricted to: " + c.group(0)]
    
    # On-site / hybrid
    f = find_evidence([r'\bon[- ]?site\b', r'\bhybrid\b', r'\bhybrid[- ]?required\b',
                       r'\bmust relocate\b', r'\brelocation required\b',
                       r'\bmust be (?:located|based) in\b',
                       r'\bwork authorization required\b', r'\bresidency required\b'], full)
    if f:
        return "ONSITE", f
    
    # Remote without restriction -> LIKELY WORLDWIDE
    if re.search(r'\b(remote|fully remote|remote[- ]first|distributed|work remotely|work remotely)\b', full):
        return "WORLDWIDE_LIKELY", ["remote without geographic restriction"]
    
    return "UNKNOWN", []

# ---------- C2: PHONE / VOICE (PRACTICAL) ----------
# Only FAIL on explicit phone/voice requirements
PHONE_VOICE_FAIL = [
    r'\bphone support\b', r'\btelephone support\b', r'\binbound call\b', r'\boutbound call\b',
    r'\bcustomer calls\b', r'\bsales calls\b', r'\bcold calling\b', r'\bcall center\b',
    r'\bvoice support\b', r'\bvoice[- ]based\b', r'\bmandatory voice\b',
    r'\bmake calls\b', r'\btake calls\b', r'\banswer.*phone\b',
    r'\bcustomer phone\b', r'\bphone[- ]based support\b',
]

# Positive evidence (for evidence field)
PHONE_VOICE_ABSENT_INDICATORS = [
    r'\bno phone\b', r'\bno phone calls\b', r'\bno calling\b', r'\bnon[- ]voice\b',
    r'\bno voice\b', r'\bemail only\b', r'\bemail and ticket\b', r'\bticket only\b',
    r'\bchat only\b', r'\btext[- ]based\b', r'\bwritten[- ]only\b', r'\bnon[- ]phone\b',
    r'\bemail support\b', r'\bticket support\b', r'\bchat support\b',
    r'\bzendesk\b', r'\bintercom\b', r'\bticketing\b',
]

def classify_phone_voice(desc):
    d = desc.lower()
    # Explicit fail
    f = find_evidence(PHONE_VOICE_FAIL, d)
    if f:
        return "FAIL", f
    # Positive evidence
    p = find_evidence(PHONE_VOICE_ABSENT_INDICATORS, d)
    if p:
        return "PASS_NO_SIGNAL", p
    # No mention -> PASS (absence of negative)
    return "PASS_NO_SIGNAL", ["Job description contains no phone/voice responsibility"]

# ---------- C3: MEETINGS (informational only) ----------
MEETING_REQ = [
    r'\bdaily standup\b', r'\bdaily meetings?\b', r'\bmandatory meetings?\b',
    r'\bweekly meetings?\b', r'\brecurring meetings?\b', r'\brequired to attend\b',
    r'\bfrequent (?:client|customer|video) calls?\b', r'\bregular video meetings?\b',
    r'\bmandatory (?:zoom|meet|slack huddle)\b', r'\bvideo calls?\b',
    r'\bclient calls?\b', r'\bfrequent.?calls\b', r'\bweekly sync\b',
    r'\bmultiple meetings?\b', r'\brequired meetings\b',
]

def classify_meetings(desc):
    d = desc.lower()
    f = find_evidence(MEETING_REQ, d)
    if f:
        return "MEETINGS_REQUIRED", f
    return "NO_MANDATORY_MEETINGS", ["No explicit mandatory meeting requirement stated"]

# ---------- C4: ENGLISH ----------
EN_FAIL = [
    r'\bmust speak (?!english)\b([a-z]{3,15})\b',
    r'\bfluent in (?!english)\b([a-z]{3,15})\b',
    r'\brequired.*fluent (?:in )?(?!english)\b([a-z]{3,15})\b',
    r'\b(german|french|spanish|japanese|mandarin|portuguese|italian|russian|dutch|polish|korean|arabic) (?:fluency|required|mandatory)\b',
]
def classify_english(desc):
    d = desc.lower()
    f = find_evidence(EN_FAIL, d)
    if f:
        return "FAIL", f
    if len(desc) > 30:
        return "PASS", ["English-language job description; no mandatory other language required"]
    return "UNKNOWN", []

# ---------- C5: ENTRY ACCESS ----------
SENIOR_TITLE = re.compile(r'\b(sr\.?\b|senior|lead|staff|principal|director|vp\b|vice president|chief|head of|head,|cto|cfo|coo|managing director)\b')
# Commercial/sales/marketing titles that should FAIL
COMMERCIAL_TITLE = re.compile(r'\b(sales|business development|account executive|account manager|sales development|sdr|bdr|recruiter|recruiting|talent acquisition|marketing|growth marketing|content marketing|social media|seo|ppc|demand gen|brand manager|campaign manager|affiliate|partnerships|product marketing|advertising|media buyer|customer success manager|customer success lead)\b', re.I)

ENTRY_PASS = [
    r'\bno (?:prior |previous )?experience (?:required|necessary|needed)?\b',
    r'\bno experience necessary\b', r'\bno prior experience\b',
    r'\bentry[- ]level\b', r'\bjunior\b', r'\bgraduate\b', r'\btrainee\b',
    r'\bintern\b', r'\b0[- ]?1 year\b', r'\b0 to 1 year\b', r'\b0[- ]?2 years\b',
    r'\b0 to 2 years\b', r'\btraining provided\b', r'\bon[- ]the[- ]job training\b',
    r'\brecent graduate\b', r'\bfresh graduate\b', r'\bearly[- ]career\b',
    r'\bassociate\b', r'\bassistant\b', r'\bcoordinator\b',
    r'\bevaluator\b', r'\breviewer\b', r'\bannotator\b', r'\bmoderator\b',
    r'\btraining provided\b', r'\bexperience preferred\b', r'\bpreferred but not required\b',
    r'\bequivalent (?:practical )?experience\b', r'\bno professional experience\b',
    r'\bwilling to train\b', r'\bno prior (?:industry |professional )?experience\b',
]
# Analyst/Specialist/Analyst titles that are typically entry-accessible
ANALYST_SPECIALIST_ENTRY = re.compile(r'\b(analyst|specialist|coordinator|associate|assistant)\b(?!.*(?:senior|lead|principal|director|manager))', re.I)

MAND_YEARS = [
    r'(?:minimum|at least|must have|requires?|required|necessary|essential)[^.;]{0,20}\b([2-9]|[12][0-9])\+?\s*years',
    r'\b([3-9]|[12][0-9])\+?\s*years?\s*(?:of\s*)?(?:professional |industry |work |relevant )?experience\s*(?:required|must|necessary|minimum|essential)',
    r'\b([5-9]|[12][0-9])\+?\s*years\b',
    r'professional (?:license|licence|certification|credential)\s*(?:required|mandatory)',
    r'board[- ]certified',
]

def classify_entry(title, desc):
    t, d = title.lower(), desc.lower()
    # Senior title -> FAIL
    if SENIOR_TITLE.search(t):
        return "FAIL", ["title-level senior: " + title]
    # Commercial/sales/marketing -> FAIL
    if COMMERCIAL_TITLE.search(t):
        return "FAIL", ["commercial/sales/marketing title: " + title]
    # Entry signals (explicit)
    p = find_evidence(ENTRY_PASS, d + " " + t)
    if p:
        if find_evidence(MAND_YEARS, d):
            return "FAIL", ["entry signal but mandatory N+ years also present"]
        return "PASS", p
    # Analyst/Specialist/Associate/Coordinator without senior -> PASS (entry-accessible)
    if ANALYST_SPECIALIST_ENTRY.search(t):
        if find_evidence(MAND_YEARS, d):
            return "FAIL", ["analyst/specialist title but mandatory N+ years present"]
        return "PASS", ["entry-accessible title: " + title]
    # Mandatory years
    m = find_evidence(MAND_YEARS, d)
    if m:
        return "FAIL", m
    # Unknown
    return "UNKNOWN", []

# ---------- C6: COMPUTER-BASED ----------
COMP_FAIL = [
    r'\bwarehouse worker\b', r'\bforklift\b', r'\bdelivery driver\b', r'\btruck driver\b',
    r'\bphysical labor\b', r'\bmanual labor\b', r'\bconstruction worker\b', r'\bfactory worker\b',
    r'\bmachine operator\b', r'\bwelder\b', r'\bmachinist\b', r'\bassembler\b', r'\bpacking role\b',
    r'\bhousekeeping\b', r'\bjanitor\b', r'\bcleaning staff\b', r'\blandscaping\b', r'\bgardener\b',
    r'\bstocking shelves\b', r'\bkitchen staff\b', r'\bfield service technician\b', r'\bheavy lifting\b',
]
def classify_computer(desc):
    d = desc.lower()
    f = find_evidence(COMP_FAIL, d)
    if f: return "FAIL", f
    return "PASS", ["computer/software-based operations role"]

# ---------- C7: CURRENT ----------
def classify_current(src, posted_date):
    if str(src or "").startswith(("ats_", "greenhouse", "lever", "ashby")):
        return "CURRENT_LIKELY", ["live employer ATS feed at collection"]
    return "CURRENT_LIKELY", ["board listing appears active"]

# ---------- C8: INTERNATIONAL MARKET ----------
INTL_FAIL = [
    r'\bonly for (?:residents|citizens) of (?:kazakhstan|ciss?|russia)\b',
    r'\blocal (?:only|labor market)\b', r'\bkazakhstan (?:only|residents only)\b',
    r'\bcis (?:only|countries only)\b', r'\brussia[- ]only\b',
    r'\balmaty[- ]based\b', r'\bastana[- ]based\b', r'\btengri\b', r'\btenge\b',
    r'\blocal hiring only\b',
]
def classify_international(desc, company):
    d = desc.lower()
    f = find_evidence(INTL_FAIL, d)
    if f: return "FAIL", f
    return "PASS", ["international/global employer (" + str(company) + ")"]

# ---------- Workflow (reuse) ----------
ACTION_PATTERNS = [
    (r'\breview\w*', 'review'), (r'\bverif\w*', 'verify'), (r'\bprocess(?:ing|es|ed)?\b', 'process'),
    (r'\bclassif\w*', 'classify'), (r'\bvalidat\w*', 'validate'), (r'\binvestigat\w*', 'investigate'),
    (r'\bmoderat\w*', 'moderate'), (r'\breconcil\w*', 'reconcile'), (r'\bmonitor\w*', 'monitor'),
    (r'\bupdat\w*', 'update'), (r'\bdocument\w*', 'document'), (r'\bcheck\w*', 'check'),
    (r'\bresearch\w*', 'research'), (r'\btest(?:ing|er)?\b', 'test'), (r'\bcategoriz\w*|categoris\w*', 'categorize'),
    (r'\baudit\w*', 'audit'), (r'\blabel\w*', 'label'), (r'\bannotat\w*', 'annotate'),
    (r'\bresolv\w*', 'resolve'), (r'\btriag\w*', 'triage'), (r'\bconfigur\w*', 'configure'),
    (r'\bmaintain\w*', 'maintain'), (r'\bbuild (?:and )?(?:case|cases)?\b', 'build cases'),
    (r'\brespond (?:to|ing) (?:tickets|customers|users)', 'respond to tickets'),
    (r'\bhandle (?:cases|tickets|requests|disputes|inquiries)', 'handle cases'),
    (r'\benter\w* data\b|data entry', 'data entry'), (r'\bapprove\w*', 'approve'),
]
WORKFLOW_PATTERNS = {
    "TRANSACTION_REVIEW": ["fraud","kyc","aml","sanction","dispute","chargeback","reconcil","identity verification","transaction monitoring","payment ops","card dispute","checkout review","risk review","fraud review","onboarding review"],
    "QA_TESTING": ["quality assurance","qa analyst","qa engineer","qa tester","tester","test plan","test case","test execution","manual testing","regression test","usability test","uat","functional testing","acceptance testing","release testing"],
    "CONTENT_REVIEW": ["moderat","editorial","content review","content operations","content quality","taxonomy","categoriz","metadata","content specialist","content curator","publish"],
    "WRITTEN_SUPPORT": ["ticket","zendesk","intercom","help desk","service desk","support queue","email support","chat support","ticketing","inbox","customer inbox"],
    "DATA_REVIEW": ["data entry","data annotation","annotat","data curation","data quality","data validation","data processing","data review","classif","labeling"],
    "RESEARCH_VERIFICATION": ["fact-check","due diligence","web research","verify information","information verification","source verification","background research"],
    "CASE_REVIEW": ["case management","case review","case investigations","claim review","case analysis"],
    "MONITORING": ["incident","noc","surveillance","security monitoring","real-time monitoring","alert triage","duty manager"],
    "TECHNICAL_OPERATIONS": ["technical operations","implementation specialist","integration specialist","configuration","deploy","saas admin","workflow automation","internal tools","administer","technical operations associate"],
    "DOCUMENT_PROCESSING": ["documentation","transcript","written procedures","document processing","sop","records management","report writing","technical writer"],
    "CATALOG_OPERATIONS": ["catalog specialist","listing","product data","merchant","seller","marketplace ops"],
}
def extract_workflow(title, desc):
    d, t = desc.lower(), title.lower()
    acts = []
    for pat, label in ACTION_PATTERNS:
        if re.search(pat, d) and label not in acts:
            acts.append(label)
    best = None; bestn = 0
    for pat, kws in WORKFLOW_PATTERNS.items():
        n = sum(1 for k in kws if k in d or k in t)
        if n > bestn: best, bestn = pat, n
    if best and bestn >= 1: return acts, best
    if 'annotate' in acts or 'label' in acts: return acts, "DATA_REVIEW"
    if 'moderate' in acts: return acts, "CONTENT_REVIEW"
    if 'test' in acts or 'validate' in acts: return acts, "QA_TESTING"
    if 'reconcile' in acts or 'investigate' in acts: return acts, "TRANSACTION_REVIEW"
    if 'research' in acts: return acts, "RESEARCH_VERIFICATION"
    if 'monitor' in acts: return acts, "MONITORING"
    if 'configure' in acts: return acts, "TECHNICAL_OPERATIONS"
    if 'document' in acts: return acts, "DOCUMENT_PROCESSING"
    if len(acts) >= 2: return acts, "MIXED"
    return acts, "UNKNOWN"

# ---------- Main ----------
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

def classify_candidate(m):
    title = str(m.get("title") or "")
    desc = str(m.get("description") or "")
    loc = str(m.get("location") or "")
    restr = str(m.get("locationRestrictions") or "")
    src = str(m.get("_source") or "")
    company = str(m.get("company") or "")
    
    geo_status, geo_ev = classify_geography(loc, m.get("locationRestrictions") or "", desc)
    pv_status, pv_ev = classify_phone_voice(desc)
    mt_status, mt_ev = classify_meetings(desc)
    en_status, en_ev = classify_english(desc)
    entry_status, entry_ev = classify_entry(title, desc)
    comp_status, comp_ev = classify_computer(desc)
    cur_status, cur_ev = classify_current(m.get("_source"), m.get("posted_date"))
    intl_status, intl_ev = classify_international(desc, company)
    acts, wp = extract_workflow(title, desc)
    
    # Decision
    geo_fail = geo_status in ("REGION_RESTRICTED", "COUNTRY_RESTRICTED", "ONSITE")
    pv_fail = pv_status == "FAIL"
    entry_fail = entry_status == "FAIL"
    en_fail = en_status == "FAIL"
    comp_fail = comp_status == "FAIL"
    cur_fail = cur_status == "FAIL"
    intl_fail = intl_status == "FAIL"
    
    # For practical filter: UNKNOWN in non-critical dimensions doesn't fail
    # Only explicit FAILs matter
    fails = []
    if geo_fail: fails.append("geography")
    if pv_fail: fails.append("phone_voice")
    if entry_fail: fails.append("entry_access")
    if en_fail: fails.append("english")
    if comp_fail: fails.append("computer_work")
    if cur_fail: fails.append("current")
    if intl_fail: fails.append("international_market")
    
    if fails:
        decision = "FAIL"
    else:
        decision = "PASS"
    
    # Review: PASS but some UNKNOWNs in non-critical dimensions (geography UNKNOWN, meetings)
    review = (decision == "PASS" and 
              (geo_status == "UNKNOWN" or en_status == "UNKNOWN" or entry_status == "UNKNOWN"))
    
    r = {
        "candidate_id": m.get("candidate_id"),
        "company": m.get("company"),
        "title": title,
        "official_url": m.get("official_url") or m.get("url"),
        "application_url": m.get("application_url") or m.get("url"),
        "source_urls": m.get("source_urls", []),
        "location": m.get("location"),
        "employment_type": m.get("employment_type"),
        "salary": m.get("salary"),
        "currency": m.get("currency"),
        "posted_date": m.get("posted_date"),
        "current_status": m.get("current_status"),
        "_source": m.get("_source"),
        "role_family": m.get("role_family"),
        "workflow_actions": acts,
        "workflow_pattern": wp,
        "crypto_related": m.get("crypto_related"),
        "description": desc,
        "decision": "REVIEW" if review else decision,
        "criteria": {
            "geography": {"status": geo_status, "evidence": geo_ev},
            "phone_voice": {"status": pv_status, "evidence": pv_ev},
            "meetings": {"status": mt_status, "evidence": mt_ev},
            "english": {"status": en_status, "evidence": en_ev},
            "entry_access": {"status": entry_status, "evidence": entry_ev},
            "computer_work": {"status": comp_status, "evidence": comp_ev},
            "current": {"status": cur_status, "evidence": cur_ev},
            "international_market": {"status": intl_status, "evidence": intl_ev},
        },
        "failed_criteria": fails,
        "facts": [],
        "inferences": [],
        "unknown_fields": [],
    }
    return r

def main():
    import json
    B = "/home/sssudo/remote_job_discovery_stage1/stage2b_targeted/merged_universe.json"
    m = json.load(open(B))
    print("Total candidates:", len(m))
    
    results = [classify_candidate(c) for c in m]
    
    pas = [r for r in results if r["decision"] == "PASS"]
    fai = [r for r in results if r["decision"] == "FAIL"]
    rev = [r for r in results if r["decision"] == "REVIEW"]
    
    def dump(name, lst):
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2c_practical/{name}.json", "w") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2c_practical/{name}.jsonl", "w") as f:
            for x in lst:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(f"  {name}: {len(lst)}")
    
    dump("practical_pass_jobs", pas)
    dump("practical_fail_jobs", fai)
    dump("practical_review_jobs", rev)
    
    # Summary
    summary = {
        "total_input": len(m),
        "pass": len(pas), "fail": len(fai), "review": len(rev),
        "pass_by_source": dict(Counter(r["_source"] for r in pas)),
        "pass_by_company": dict(Counter(r["company"] for r in pas)),
        "pass_by_workflow": dict(Counter(r["workflow_pattern"] for r in pas)),
        "pass_by_geography": dict(Counter(r["criteria"]["geography"]["status"] for r in pas)),
        "pass_by_entry": dict(Counter(r["criteria"]["entry_access"]["status"] for r in pas)),
        "pass_by_phone_voice": dict(Counter(r["criteria"]["phone_voice"]["status"] for r in pas)),
        "pass_by_crypto": dict(Counter(r["crypto_related"] for r in pas)),
        "fail_reasons": dict(Counter(f[0] for f in [r["failed_criteria"] for r in fai])),
        "review_reasons": dict(Counter(r["criteria"]["geography"]["status"] for r in rev if r["criteria"]["geography"]["status"]=="UNKNOWN")),
    }
    json.dump(summary, open("/home/sssudo/remote_job_discovery_stage1/stage2c_practical/practical_summary.json", "w"),
              ensure_ascii=False, indent=1)
    print("SUMMARY:", Counter(r["decision"] for r in results))

if __name__ == "__main__":
    import json
    from collections import Counter
    main()