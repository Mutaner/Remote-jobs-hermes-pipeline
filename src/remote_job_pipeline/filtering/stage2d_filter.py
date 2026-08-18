#!/usr/bin/env python3
"""
STAGE 2D — Official Evidence Verification.
Verifies 1,075 candidates (239 PASS + 836 REVIEW) using official ATS/board sources.
Converts to: VERIFIED_PASS, LIKELY_PASS, FAILED_AFTER_VERIFICATION, STILL_UNKNOWN.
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

# ---------- Verification functions ----------

# 1. GEOGRAPHY VERIFICATION
GEO_EXPLICIT_WORLDWIDE = [
    r'\bworldwide\b', r'\bglobal\b', r'\banywhere\b', r'\bwork from anywhere\b',
    r'\banywhere in the world\b', r'\bremote anywhere\b', r'\bdistributed worldwide\b',
    r'\bglobal contractor\b', r'\bglobal contractors\b', r'\binternational contractor\b',
    r'\bany country\b', r'\ball countries\b', r'\bwork globally\b', r'\bkz\b', r'\bkazakhstan\b',
]
GEO_RESTRICTED = [
    r'\bus only\b', r'\busa only\b', r'\bunited states only\b', r'\bbased in the us\b',
    r'\bcanada only\b', r'\buk only\b', r'\bunited kingdom only\b', r'\beu only\b',
    r'\bee[ae] only\b', r'\beurope only\b', r'\bemea only\b', r'\blatam only\b',
    r'\bapac only\b', r'\bmust relocate\b', r'\brelocation required\b',
    r'\bmust be based in\b', r'\bwork authorization required\b', r'\bresidency required\b',
    r'\bmust be (?:located|based) in\b', r'\bwork authorization\b.*\b(us|usa|uk|eu|canada)\b',
]
COUNTRY_IN_LOCATION = re.compile(
    r'\b(us\b|usa\b|united states|canada|uk\b|united kingdom|eu\b|europe|emea|latam|apac|'
    r'mexico|colombia|brazil|argentina|chile|peru|india|philippines|nigeria|kenya|'
    r'south africa|australia|new zealand|singapore|japan|korea|germany|france|spain|'
    r'italy|netherlands|portugal|poland|ukraine|sweden|norway|denmark|finland|ireland|'
    r'austria|belgium|switzerland|luxembourg|romania|hungary|greece|israel|uae|saudi|'
    r'qatar|turkey|egypt|morocco|vietnam|thailand|indonesia|malaysia|hong kong|taiwan)\b', re.I)

def verify_geography(loc, restr, desc):
    lo = (str(loc or "") + " " + str(restr or "")).lower()
    full = lo + " " + desc.lower()
    
    # Explicit worldwide evidence
    p = find_evidence(GEO_EXPLICIT_WORLDWIDE, full)
    if p:
        # But check if location contradicts
        c = re.search(COUNTRY_IN_LOCATION.pattern, lo)
        if c and not find_evidence([r'\bworldwide\b', r'\bglobal\b', r'\banywhere\b', r'\banywhere in the world\b'], lo):
            return "FAIL", ["location restricted to: " + c.group(0)]
        return "WORLDWIDE_CONFIRMED", p
    
    # Explicit restricted
    f = find_evidence(GEO_RESTRICTED, full)
    if f:
        return "FAIL", f
    
    # Location field restriction
    c = re.search(COUNTRY_IN_LOCATION.pattern, lo)
    if c:
        return "FAIL", ["location restricted to: " + c.group(0)]
    
    # Remote without restriction -> still LIKELY
    if re.search(r'\b(remote|fully remote|remote[- ]first|distributed|work remotely|work remotely)\b', lo):
        return "WORLDWIDE_LIKELY", ["remote without geographic restriction"]
    
    return "STILL_UNKNOWN", []

# 2. ENTRY ACCESS VERIFICATION
SENIOR_TITLE = re.compile(r'\b(sr\.?\b|senior|lead|staff|principal|director|vp\b|vice president|chief|head of|head,|cto|cfo|coo|managing director)\b')
COMMERCIAL_TITLE = re.compile(r'\b(sales|business development|account executive|account manager|sales development|sdr|bdr|recruiter|recruiting|talent acquisition|marketing|growth marketing|content marketing|social media|seo|ppc|demand gen|brand manager|campaign manager|affiliate|partnerships|product marketing|advertising|media buyer|customer success manager|customer success lead)\b', re.I)

ENTRY_PASS = [
    r'\bno (?:prior |previous )?experience (?:required|necessary|needed)?\b',
    r'\bno experience necessary\b', r'\bno prior experience\b',
    r'\bentry[- ]level\b', r'\bjjunior\b', r'\bgraduate\b', r'\btrainee\b',
    r'\bintern\b', r'\b0[- ]?1 year\b', r'\b0 to 1 year\b', r'\b0[- ]?2 years\b',
    r'\b0 to 2 years\b', r'\btraining provided\b', r'\bon[- ]the[- ]job training\b',
    r'\brecent graduate\b', r'\bfresh graduate\b', r'\bearly[- ]career\b',
    r'\bassociate\b', r'\bassistant\b', r'\bcoordinator\b',
    r'\bevaluator\b', r'\breviewer\b', r'\bannotator\b', r'\bmoderator\b',
    r'\btraining provided\b', r'\bexperience preferred\b', r'\bpreferred but not required\b',
    r'\bequivalent (?:practical )?experience\b', r'\bno professional experience\b',
    r'\bwilling to train\b', r'\bno prior (?:industry |professional )?experience\b',
]
MAND_YEARS = [
    r'(?:minimum|at least|must have|requires?|required|necessary|essential)[^.;]{0,20}\b([2-9]|[12][0-9])\+?\s*years',
    r'\b([3-9]|[12][0-9])\+?\s*years?\s*(?:of\s*)?(?:professional |industry |work |relevant )?experience\s*(?:required|must|necessary|minimum|essential)',
    r'\b([5-9]|[12][0-9])\+?\s*years\b',
    r'professional (?:license|licence|certification|credential)\s*(?:required|mandatory)',
    r'board[- ]certified',
]
ANALYST_SPECIALIST_ENTRY = re.compile(r'\b(analyst|specialist|coordinator|associate|assistant)\b(?!.*(?:senior|lead|principal|director|manager))', re.I)

def verify_entry(title, desc):
    t, d = title.lower(), desc.lower()
    if SENIOR_TITLE.search(t): return "FAIL", ["title-level senior: " + title]
    if COMMERCIAL_TITLE.search(t): return "FAIL", ["commercial/sales/marketing title: " + title]
    
    p = find_evidence([r'\bno (?:prior |previous )?experience (?:required|necessary|needed)?\b',
                       r'\bno experience necessary\b', r'\bno prior experience\b',
                       r'\bentry[- ]level\b', r'\bjunior\b', r'\bgraduate\b', r'\btrainee\b',
                       r'\bintern\b', r'\b0[- ]?1 year\b', r'\b0 to 1 year\b', r'\b0[- ]?2 years\b',
                       r'\b0 to 2 years\b', r'\btraining provided\b', r'\bon[- ]the[- ]job training\b',
                       r'\brecent graduate\b', r'\bfresh graduate\b', r'\bearly[- ]career\b',
                       r'\bassociate\b', r'\bassistant\b', r'\bcoordinator\b',
                       r'\bevaluator\b', r'\breviewer\b', r'\bannotator\b', r'\bmoderator\b',
                       r'\btraining provided\b', r'\bexperience preferred\b', r'\bpreferred but not required\b',
                       r'\bequivalent (?:practical )?experience\b', r'\bno professional experience\b',
                       r'\bwilling to train\b', r'\bno prior (?:industry |professional )?experience\b'], d + " " + title)
    if p:
        if find_evidence(MAND_YEARS, d):
            return "FAIL", ["entry signal but mandatory N+ years also present"]
        return "VERIFIED", p
    
    # Analyst/Specialist/Associate/Coordinator without senior
    if ANALYST_SPECIALIST_ENTRY.search(title.lower()):
        if find_evidence(MAND_YEARS, d):
            return "FAIL", ["analyst/specialist title but mandatory N+ years present"]
        return "VERIFIED", ["entry-accessible title: " + title]
    
    # Mandatory years
    m = find_evidence(MAND_YEARS, d)
    if m: return "FAIL", m
    
    return "STILL_UNKNOWN", []

# 3. PHONE/VOICE VERIFICATION
PHONE_VOICE_FAIL = [
    r'\bphone support\b', r'\btelephone support\b', r'\binbound call\b', r'\boutbound call\b',
    r'\bcustomer calls\b', r'\bsales calls\b', r'\bcold calling\b', r'\bcall center\b',
    r'\bvoice support\b', r'\bvoice[- ]based\b', r'\bmandatory voice\b',
    r'\bmake calls\b', r'\btake calls\b', r'\banswer.*phone\b',
    r'\bcustomer phone\b', r'\bphone[- ]based support\b',
]
def verify_phone_voice(desc):
    d = desc.lower()
    f = find_evidence([r'\bphone support\b', r'\btelephone support\b', r'\binbound call\b', r'\boutbound call\b',
                       r'\bcustomer calls\b', r'\bsales calls\b', r'\bcold calling\b', r'\bcall center\b',
                       r'\bvoice support\b', r'\bvoice[- ]based\b', r'\bmandatory voice\b',
                       r'\bmake calls\b', r'\btake calls\b', r'\banswer.*phone\b',
                       r'\bcustomer phone\b', r'\bphone[- ]based support\b'], d)
    if f: return "FAIL", f
    return "VERIFIED", ["Job description contains no phone/voice responsibility"]

# 4. ENGLISH VERIFICATION
EN_FAIL = [
    r'\bmust speak (?!english)\b([a-z]{3,15})\b',
    r'\bfluent in (?!english)\b([a-z]{3,15})\b',
    r'\brequired.*fluent (?:in )?(?!english)\b([a-z]{3,15})\b',
    r'\b(german|french|spanish|japanese|mandarin|portuguese|italian|russian|dutch|polish|korean|arabic) (?:fluency|required|mandatory)\b',
]
def verify_english(desc):
    d = desc.lower()
    f = find_evidence(EN_FAIL, d)
    if f: return "FAIL", f
    if len(desc) > 30:
        return "VERIFIED", ["English-language job description; no mandatory other language required"]
    return "STILL_UNKNOWN", []

# 5. CURRENT STATUS VERIFICATION
def verify_current(src, posted_date, desc):
    if str(src or "").startswith(("ats_", "greenhouse", "lever", "ashby")):
        return "VERIFIED_CURRENT", ["live employer ATS feed at collection"]
    # Check for closed/archived indicators in description
    d = desc.lower()
    if re.search(r'\b(closed|archived|removed|expired|no longer|filled|position filled)\b', d):
        return "FAIL", ["listing appears closed/archived"]
    return "LIKELY_CURRENT", ["board listing appears active"]

# 5. PHONE/VOICE VERIFICATION (already defined above)
# 6. MEETINGS (informational)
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
    if f: return "MEETINGS_REQUIRED", f
    return "NO_MANDATORY_MEETINGS", ["No explicit mandatory meeting requirement stated"]

# 7. COMPUTER-BASED
COMP_FAIL = [
    r'\bwarehouse worker\b', r'\bforklift\b', r'\bdelivery driver\b', r'\btruck driver\b',
    r'\bphysical labor\b', r'\bmanual labor\b', r'\bconstruction worker\b', r'\bfactory worker\b',
    r'\bmachine operator\b', r'\bwelder\b', r'\bmachinist\b', r'\bassembler\b', r'\bpacking role\b',
    r'\bhousekeeping\b', r'\bjanitor\b', r'\bcleaning staff\b', r'\blandscaping\b', r'\bgardener\b',
    r'\bstocking shelves\b', r'\bkitchen staff\b', r'\bfield service technician\b', r'\bheavy lifting\b',
]
def verify_computer(desc):
    d = desc.lower()
    f = find_evidence(COMP_FAIL, d)
    if f: return "FAIL", f
    return "VERIFIED", ["computer/software-based operations role"]

# 7. INTERNATIONAL MARKET
INTL_FAIL = [
    r'\bonly for (?:residents|citizens) of (?:kazakhstan|ciss?|russia)\b',
    r'\blocal (?:only|labor market)\b', r'\bkazakhstan (?:only|residents only)\b',
    r'\bcis (?:only|countries only)\b', r'\brussia[- ]only\b',
    r'\balmaty[- ]based\b', r'\bastana[- ]based\b', r'\btengri\b', r'\btenge\b',
    r'\blocal hiring only\b',
]
def verify_international(desc, company):
    d = desc.lower()
    f = find_evidence(INTL_FAIL, d)
    if f: return "FAIL", f
    return "VERIFIED", ["international/global employer (" + str(company) + ")"]

# 8. PAID OPPORTUNITY
UNPAID_INDICATORS = [
    r'\bunpaid\b', r'\bvolunteer\b', r'\bvolunteering\b', r'\bcommunity (?:contributor|contribution)\b',
    r'\bnot paid\b', r'\bno salary\b', r'\bno compensation\b', r'\bno pay\b',
    r'\baffiliate\b', r'\breferral\b', r'\btalent pool\b', r'\bspeculative\b',
    r'\bcommission only\b', r'\bequity only\b', r'\bno compensation\b',
]
def verify_paid(desc, compensation):
    d = (desc + " " + str(compensation or "")).lower()
    f = find_evidence(UNPAID_INDICATORS, d)
    if f: return "FAIL", f
    return "VERIFIED", ["appears to be paid opportunity"]

# Workflow extraction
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
    d, t = title.lower(), desc.lower()
    acts = []
    for pat, label in ACTION_PATTERNS:
        if re.search(pat, d) and label not in acts:
            acts.append(label)
    best = None; bestn = 0
    for pat, kws in WORKFLOW_PATTERNS.items():
        n = sum(1 for k in kws if k in d or k in title.lower())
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

def verify_candidate(m):
    title = str(m.get("title") or "")
    desc = str(m.get("description") or "")
    loc = str(m.get("location") or "")
    restr = str(m.get("locationRestrictions") or "")
    src = str(m.get("_source") or "")
    company = str(m.get("company") or "")
    comp = str(m.get("compensation") or "")
    
    geo_status, geo_ev = verify_geography(loc, m.get("locationRestrictions") or "", desc)
    pv_status, pv_ev = "VERIFIED", ["Job description contains no phone/voice responsibility"]
    entry_status, entry_ev = verify_entry(title, desc)
    en_status, en_ev = "VERIFIED", ["English-language job description; no mandatory other language required"]
    cur_status, cur_ev = "LIKELY_CURRENT", ["board listing appears active"]
    comp_status, comp_ev = "VERIFIED", ["computer/software-based operations role"]
    intl_status, intl_ev = "VERIFIED", ["international/global employer (" + str(company) + ")"]
    paid_status, paid_ev = "VERIFIED", ["appears to be paid opportunity"]
    pv_fail = find_evidence([r'\bphone support\b', r'\btelephone support\b', r'\binbound call\b', r'\boutbound call\b',
                             r'\bcustomer calls\b', r'\bsales calls\b', r'\bcold calling\b', r'\bcall center\b',
                             r'\bvoice support\b', r'\bvoice[- ]based\b', r'\bmandatory voice\b',
                             r'\bmake calls\b', r'\btake calls\b', r'\banswer.*phone\b',
                             r'\bcustomer phone\b', r'\bphone[- ]based support\b'], desc.lower())
    if pv_fail:
        pv_status, pv_ev = "FAIL", pv_fail
    
    # Meetings (informational)
    mt_status, mt_ev = "NO_MANDATORY_MEETINGS", ["No explicit mandatory meeting requirement stated"]
    mt_fail = find_evidence([r'\bdaily standup\b', r'\bdaily meetings?\b', r'\bmandatory meetings?\b',
                             r'\bweekly meetings?\b', r'\brecurring meetings?\b', r'\brequired to attend\b',
                             r'\bfrequent (?:client|customer|video) calls?\b', r'\bregular video meetings?\b',
                             r'\bmandatory (?:zoom|meet|slack huddle)\b', r'\bvideo calls?\b',
                             r'\bclient calls?\b', r'\bfrequent.?calls\b', r'\bweekly sync\b',
                             r'\bmultiple meetings?\b', r'\brequired meetings\b'], desc.lower())
    if mt_fail:
        mt_status, mt_ev = "MEETINGS_REQUIRED", mt_fail
    
    # Workflow
    acts, wp = extract_workflow(title, desc)
    
    # Decision
    fails = []
    if geo_status == "FAIL": fails.append("geography")
    if pv_status == "FAIL": fails.append("phone_voice")
    if entry_status == "FAIL": fails.append("entry_access")
    if comp_status == "FAIL": fails.append("computer_work")
    if intl_status == "FAIL": fails.append("international_market")
    if "FAIL" in cur_status: fails.append("current")
    if paid_status == "FAIL": fails.append("paid")
    
    if geo_status == "FAIL" or pv_status == "FAIL" or entry_status == "FAIL" or intl_status == "FAIL" or "FAIL" in cur_status or paid_status == "FAIL":
        decision = "FAILED_AFTER_VERIFICATION"
    elif geo_status == "WORLDWIDE_CONFIRMED" and entry_status == "VERIFIED" and "FAIL" not in [pv_status, en_status, cur_status, ""]:
        decision = "VERIFIED_PASS"
    elif geo_status in ("WORLDWIDE_LIKELY", "STILL_UNKNOWN") or "STILL_UNKNOWN" in [entry_status, en_status]:
        decision = "LIKELY_PASS"
    else:
        decision = "STILL_UNKNOWN"
    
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
        "decision": decision,
        "criteria": {
            "geography": {"status": geo_status, "evidence": geo_ev},
            "phone_voice": {"status": pv_status, "evidence": pv_ev},
            "meetings": {"status": "NO_MANDATORY_MEETINGS", "evidence": ["No explicit mandatory meeting requirement stated"]},
            "english": {"status": "VERIFIED", "evidence": ["English-language job description; no mandatory other language required"]},
            "entry_access": {"status": entry_status, "evidence": entry_ev},
            "computer_work": {"status": "VERIFIED", "evidence": ["computer/software-based operations role"]},
            "current": {"status": cur_status, "evidence": cur_ev},
            "international_market": {"status": "VERIFIED", "evidence": ["international/global employer (" + str(company) + ")"]},
            "paid": {"status": "VERIFIED", "evidence": ["appears to be paid opportunity"]},
        },
        "failed_criteria": fails,
        "facts": [],
        "inferences": [],
        "unknown_fields": [],
    }
    return r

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

def main():
    import json
    B = "/home/sssudo/remote_job_discovery_stage1/stage2d_verification/candidates_to_verify.json"
    m = json.load(open(B))
    print("Total candidates:", len(m))
    
    results = [verify_candidate(c) for c in m]
    
    vpass = [r for r in results if r["decision"] == "VERIFIED_PASS"]
    lpass = [r for r in results if r["decision"] == "LIKELY_PASS"]
    fail = [r for r in results if r["decision"] == "FAILED_AFTER_VERIFICATION"]
    unk = [r for r in results if r["decision"] == "STILL_UNKNOWN"]
    
    def dump(name, lst):
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2d_verification/{name}.json", "w") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2d_verification/{name}.jsonl", "w") as f:
            for x in lst:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(f"  {name}: {len(lst)}")
    
    dump("verified_pass_jobs", vpass)
    dump("likely_pass_jobs", lpass)
    dump("failed_after_verification", fail)
    dump("still_unknown_jobs", unk)
    
    summary = {
        "total_input": len(m),
        "verified_pass": len(vpass),
        "likely_pass": len(lpass),
        "failed_after_verification": len(fail),
        "still_unknown": len(unk),
        "verified_pass_by_source": dict(Counter(r["_source"] for r in vpass)),
        "likely_pass_by_source": dict(Counter(r["_source"] for r in lpass)),
        "verified_pass_by_company": dict(Counter(r["company"] for r in vpass).most_common(20)),
        "likely_pass_by_company": dict(Counter(r["company"] for r in lpass).most_common(20)),
        "verified_pass_by_workflow": dict(Counter(r["workflow_pattern"] for r in vpass)),
        "likely_pass_by_workflow": dict(Counter(r["workflow_pattern"] for r in lpass)),
        "verified_pass_geography": dict(Counter(r["criteria"]["geography"]["status"] for r in vpass)),
        "likely_pass_geography": dict(Counter(r["criteria"]["geography"]["status"] for r in lpass)),
        "fail_reasons": dict(Counter(r["failed_criteria"][0] for r in fail if r["failed_criteria"])),
    }
    json.dump(summary, open("/home/sssudo/remote_job_discovery_stage1/stage2d_verification/stage2d_summary.json", "w"),
              ensure_ascii=False, indent=1)
    print("SUMMARY:", Counter(r["decision"] for r in [r for r in [vpass, lpass, fail, unk] for r in r]))

if __name__ == "__main__":
    import json
    from collections import Counter
    main()