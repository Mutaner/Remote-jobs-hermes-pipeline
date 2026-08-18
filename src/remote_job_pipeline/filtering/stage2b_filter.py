#!/usr/bin/env python3
"""STAGE 2B — strict boolean filter on merged universe (~3870 candidates).
Produces PASS/FAIL/UNKNOWN with detailed evidence per criterion."""
import json, os, re, sys
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

LOW = lambda s: (s or "").lower()

def clean(s):
    s = re.sub(r'<[^>]+>', ' ', s or "")
    return re.sub(r'\s+', ' ', s).strip()

# ---------- Criterion functions (exact evidence extraction) ----------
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

# C1: Geography (Kazakhstan eligibility)
GEO_PASS = [
    r'\bworldwide\b', r'\bglobal\b', r'\banywhere\b', r'\bwork from anywhere\b',
    r'\banywhere in the world\b', r'\bremote anywhere\b', r'\bdistributed worldwide\b',
    r'\bglobal contractor\b', r'\bglobal contractors\b', r'\binternational contractor\b',
    r'\bkz\b', r'\bkazakhstan\b', r'\ball countries\b', r'\bwork globally\b',
]
GEO_FAIL = [
    r'\bus only\b', r'\busa only\b', r'\bunited states only\b', r'\bbased in the us\b',
    r'\bcanada only\b', r'\buk only\b', r'\bunited kingdom only\b', r'\beu only\b',
    r'\bee[ae] only\b', r'\beurope only\b', r'\bemea only\b', r'\blatam only\b',
    r'\bapac only\b', r'\bmust relocate\b', r'\brelocation required\b',
    r'\bmust be based in\b', r'\bwork authorization required\b', r'\bresidency required\b',
]
COUNTRY_IN_LOCATION = re.compile(
    r'\b(us|usa|united states|canada|uk|united kingdom|eu|europe|emea|latam|apac|'
    r'mexico|colombia|brazil|argentina|chile|peru|india|philippines|nigeria|kenya|'
    r'south africa|australia|new zealand|singapore|japan|korea|germany|france|spain|'
    r'italy|netherlands|portugal|poland|ukraine|sweden|norway|denmark|finland|ireland|'
    r'austria|belgium|switzerland|luxembourg|romania|hungary|greece|israel|uae|saudi|'
    r'qatar|turkey|egypt|morocco|vietnam|thailand|indonesia|malaysia|hong kong|taiwan)\b', re.I)

def classify_geography(loc, restr, desc):
    lo = (str(loc or "") + " " + str(restr or "")).lower()
    full = lo + " " + desc.lower()
    # explicit worldwide/anywhere/global in description
    p = find_evidence(GEO_PASS, full)
    if p:
        # but if location field restricts to a country/region, FAIL
        c = COUNTRY_IN_LOCATION.search(lo)
        if c and not find_evidence([r'\bworldwide\b', r'\bglobal\b', r'\banywhere\b', r'\banywhere in the world\b'], lo):
            return "FAIL", ["location restricted to: " + c.group(0)]
        return "PASS", p
    # location field explicitly restricts
    c = COUNTRY_IN_LOCATION.search(lo)
    if c:
        return "FAIL", ["location restricted to: " + c.group(0)]
    f = find_evidence(GEO_FAIL, full)
    if f:
        return "FAIL", f
    return "UNKNOWN", []

# C2: No Voice
VOICE_PASS = [
    r'\bno phone\b', r'\bno phone calls\b', r'\bno calling\b', r'\bnon[- ]voice\b',
    r'\bno voice\b', r'\bwritten[- ]only\b', r'\bemail and ticket\b', r'\bemail and ticket\b',
    r'\bchat and tickets\b', r'\bemail or ticket\b', r'\bticket[- ]based\b', r'\btext[- ]based\b',
    r'\bno voice interaction\b', r'\bno phone support\b', r'\bwritten[- ]first\b',
]
VOICE_FAIL = [
    r'\bphone support\b', r'\binbound call\b', r'\boutbound call\b', r'\bvoice support\b',
    r'\bcall center\b', r'\bcall[- ]centre\b', r'\btake calls\b', r'\banswer.*phone\b',
    r'\bprimarily phone\b', r'\bvoice[- ]based\b', r'\bmust make calls\b',
    r'\bcustomer calls\b', r'\bover the phone\b', r'\bphone[- ]based\b',
]
def classify_no_voice(desc):
    d = desc.lower()
    p = find_evidence(VOICE_PASS, d)
    if p: return "PASS", p
    f = find_evidence(VOICE_FAIL, d)
    if f: return "FAIL", f
    return "UNKNOWN", []

# C3: No Phone
PHONE_PASS = [
    r'\bno phone\b', r'\bno telephone\b', r'\bno phone calls\b', r'\bno calling\b',
    r'\bnon[- ]phone\b', r'\bemail and ticket\b', r'\bticket[- ]based\b', r'\bchat[- ]based\b',
    r'\btext[- ]based\b', r'\bno phone support\b', r'\bwritten[- ]only\b',
]
PHONE_FAIL = [
    r'\bphone support\b', r'\btelephone support\b', r'\binbound call\b', r'\boutbound call\b',
    r'\btelephone\b', r'\bcall queue\b', r'\bcalling customers\b', r'\bcustomer phone\b',
    r'\bphone[- ]based\b', r'\bmakes? calls\b', r'\btake calls\b', r'\banswer calls\b',
]
def classify_no_phone(desc):
    d = desc.lower()
    p = find_evidence(PHONE_PASS, d)
    if p: return "PASS", p
    f = find_evidence(PHONE_FAIL, d)
    if f: return "FAIL", f
    return "UNKNOWN", []

# C4: No Mandatory Calls / Meetings
CALL_PASS = [
    r'\bno meetings\b', r'\bno (?:mandatory )?meetings required\b', r'\bno calls required\b',
    r'\bfully asynchronous\b', r'\basynchronous (?:communication|work|team|company)\b',
    r'\bwork asynchronously\b', r'\basynchronous.?written\b', r'\bno recurring meetings\b',
    r'\bmeetings optional\b', r'\bno (?:mandatory )?calls\b', r'\basync[- ]first\b',
    r'\bno video calls required\b', r'\bmeetings (?:are )?(?:not required|optional)\b',
]
CALL_FAIL = [
    r'\bdaily standup\b', r'\bdaily meetings?\b', r'\bmandatory meetings?\b',
    r'\bweekly meetings?\b', r'\brecurring meetings?\b', r'\brequired to attend\b',
    r'\bfrequent (?:client|customer|video) calls?\b', r'\bregular video meetings?\b',
    r'\bmandatory (?:zoom|meet|slack huddle)\b', r'\bvideo calls?\b',
    r'\bclient calls?\b', r'\bfrequent.?calls\b', r'\bweekly sync\b', r'\bmultiple meetings?\b',
]
def classify_mandatory_calls(desc):
    d = desc.lower()
    p = find_evidence(CALL_PASS, d)
    if p: return "PASS", p
    f = find_evidence(CALL_FAIL, d)
    if f: return "FAIL", f
    return "UNKNOWN", []

# C5: English
EN_PASS = [
    r'\bfluent (?:in )?(?:written and spoken )?english\b', r'\benglish (?:fluency|proficiency|fluent|required|is required)\b',
    r'\benglish[ -]speaking\b', r'\benglish (?:is )?the (?:working|company|business) language\b',
    r'\bwork (?:is )?in english\b', r'\bproficient (?:in|written) english\b',
    r'\benglish skills required\b', r'\bnative[- ]level english\b', r'\bwritten (?:and spoken )?english\b',
    r'\bmust (?:be able to )?(?:speak|write|communicate) (?:in )?english\b',
    r'\bexcellent (?:written )?english\b', r'\bcommunicate (?:with|in) english\b',
    r'\benglish[- ]speaking (?:team|customers?|clients)\b',
]
EN_FAIL = [
    r'\bmust speak (?!english)\b([a-z]{3,15})\b', r'\bfluent in (?!english)\b([a-z]{3,15})\b',
    r'\brequired.*fluent (?:in )?(?!english)\b([a-z]{3,15})\b',
    r'\b(german|french|spanish|japanese|mandarin|portuguese|italian|russian|dutch|polish|korean|arabic) (?:fluency|required|mandatory)\b',
]
def classify_english(desc):
    d = desc.lower()
    p = find_evidence(EN_PASS, d)
    if p: return "PASS", p
    f = find_evidence(EN_FAIL, d)
    if f: return "FAIL", f
    # English-language posting with no mandatory other language -> inference PASS
    if len(desc) > 30:
        return "PASS", ["English-language posting; no mandatory other language identified (inference)"]
    return "UNKNOWN", []

# C6: Entry Access
ENTRY_PASS = [
    r'\bno (?:prior |previous )?experience (?:required|necessary|needed)?\b', r'\bno experience necessary\b',
    r'\bno prior experience\b', r'\bentry[- ]level\b', r'\bjunior\b', r'\bgraduate\b',
    r'\btrainee\b', r'\bintern\b', r'\b0[- ]?1 year\b', r'\b0 to 1 year\b',
    r'\b0[- ]?2 years\b', r'\b0 to 2 years\b', r'\btraining provided\b',
    r'\bon[- ]the[- ]job training\b', r'\brecent graduate\b', r'\bfresh graduate\b',
    r'\bearly[- ]career\b', r'\bassociate\b', r'\bassistant\b', r'\btraining provided\b',
    r'\bexperience preferred\b', r'\bpreferred but not required\b', r'\bequivalent (?:practical )?experience\b',
    r'\bno professional experience\b', r'\bwilling to train\b', r'\bno prior (?:industry |professional )?experience\b',
]
MAND_YEARS = [
    r'(?:minimum|at least|must have|requires?|required|necessary|essential)[^.;]{0,20}\b([2-9]|[12][0-9])\+?\s*years',
    r'\b([3-9]|[12][0-9])\+?\s*years?\s*(?:of\s*)?(?:professional |industry |work |relevant )?experience\s*(?:required|must|necessary|minimum|essential)',
    r'\b([5-9]|[12][0-9])\+?\s*years\b',
    r'professional (?:license|licence|certification|credential)\s*(?:required|mandatory)',
    r'board[- ]certified',
]
SENIOR_TITLE = re.compile(r'\b(sr\.?\b|senior|lead|staff|principal|director|vp\b|vice president|chief|head of|head,|cto|cfo|coo|managing director)\b')
def classify_entry(title, desc):
    t, d = title.lower(), desc.lower()
    # senior in title -> FAIL
    if SENIOR_TITLE.search(t):
        return "FAIL", ["title-level senior: " + title]
    # entry signals
    p = find_evidence(ENTRY_PASS, d + " " + t)
    if p:
        if find_evidence(MAND_YEARS, d):
            return "FAIL", ["entry signal but mandatory N+ years also present"]
        return "PASS", p
    # mandatory years
    m = find_evidence(MAND_YEARS, d)
    if m:
        return "FAIL", m
    return "UNKNOWN", []

# C7: Current
def classify_current(src, posted_date):
    if str(src or "").startswith(("ats_", "greenhouse", "lever", "ashby")):
        return "PASS", ["live employer ATS feed at collection"]
    return "UNKNOWN", ["board listing; not independently live-verified"]

# C8: Computer Work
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

# C9: International Market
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

# Workflow extraction (reuse from Stage 1.5)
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
def extract_workflow(title, desc, fam):
    d, t = desc.lower(), title.lower()
    acts = []
    for pat, label in ACTION_PATTERNS:
        if re.search(pat, d) and label not in acts:
            acts.append(label)
    # pick workflow pattern
    best = None; bestn = 0
    for pat, kws in WORKFLOW_PATTERNS.items():
        n = sum(1 for k in kws if k in d or k in t)
        if n > bestn: best, bestn = pat, n
    if best and bestn >= 1: return acts, best
    # fallback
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

# ---------- Main classifier ----------
def classify_candidate(m):
    title = str(m.get("title") or "")
    desc = str(m.get("description") or "")
    loc = str(m.get("location") or "")
    restr = str(m.get("locationRestrictions") or "")
    src = str(m.get("_source") or "")
    pd = str(m.get("posted_date") or "")
    company = str(m.get("company") or "")
    
    crit = {}
    crit["geography"] = classify_geography(loc, m.get("locationRestrictions") or "", desc)
    crit["no_voice"] = classify_no_voice(desc)
    crit["no_phone"] = classify_no_phone(desc)
    crit["mandatory_calls"] = classify_mandatory_calls(desc)
    crit["english"] = classify_english(desc)
    crit["entry_access"] = classify_entry(title, desc)
    crit["current"] = classify_current(src, m.get("posted_date"))
    crit["computer_work"] = classify_computer(desc)
    crit["international_market"] = classify_international(desc, company)
    
    # workflow
    acts, wp = extract_workflow(title, desc, m.get("role_family") or "")
    
    # decision
    statuses = {k: {"status": v[0], "evidence": v[1]} for k, v in crit.items()}
    fails = [k for k, v in crit.items() if v[0] == "FAIL"]
    unk = [k for k, v in crit.items() if v[0] == "UNKNOWN"]
    
    # PASS requires: no FAILs AND no UNKNOWNs
    if not fails and not unk:
        decision = "PASS"
    elif fails:
        decision = "FAIL"
    else:
        decision = "UNKNOWN"
    
    r = {
        "candidate_id": m.get("candidate_id"),
        "company": company,
        "title": title,
        "official_url": m.get("official_url") or m.get("url"),
        "application_url": m.get("application_url") or m.get("url"),
        "source_urls": m.get("source_urls", []),
        "location": loc,
        "employment_type": m.get("employment_type"),
        "salary": m.get("salary"),
        "currency": m.get("currency"),
        "posted_date": m.get("posted_date"),
        "current_status": m.get("current_status"),
        "_source": src,
        "role_family": m.get("role_family"),
        "workflow_actions": acts,
        "workflow_pattern": wp,
        "crypto_related": m.get("crypto_related"),
        "description": desc,
        "criteria": statuses,
        "decision": decision,
        "failed_criteria": fails,
        "unknown_criteria": unk,
        "facts": [],
        "inferences": [],
        "unknown_fields": unk,
    }
    return r

def main():
    m = json.load(open("/home/sssudo/remote_job_discovery_stage1/stage2b_targeted/merged_universe.json"))
    print("Total candidates:", len(m))
    
    results = [classify_candidate(c) for c in m]
    
    pas = [r for r in results if r["decision"] == "PASS"]
    fai = [r for r in results if r["decision"] == "FAIL"]
    unk = [r for r in results if r["decision"] == "UNKNOWN"]
    
    def dump(name, lst):
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2b_targeted/{name}.json", "w") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2b_targeted/{name}.jsonl", "w") as f:
            for x in lst:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(f"  {name}: {len(lst)}")
    
    dump("stage2b_pass_jobs", pas)
    dump("stage2b_fail_jobs", fai)
    dump("stage2b_unknown_jobs", unk)
    
    # High-potential detailed audit
    hp_ids = set()
    try:
        hp = json.load(open("/home/sssudo/remote_job_discovery_stage1/targeted_discovery/targeted_high_potential.json"))
        hp_ids = set(h["candidate_id"] for h in hp)
    except: pass
    
    hp_results = [r for r in results if r["candidate_id"] in hp_ids]
    with open("/home/sssudo/remote_job_discovery_stage1/stage2b_targeted/stage2b_verified_high_potential.json", "w") as f:
        json.dump(hp_results, f, ensure_ascii=False, indent=1)
    print(f"  high-potential verified: {len(hp_results)}")
    
    # Summary
    summary = {
        "total_input": len(m),
        "pass": len(pas), "fail": len(fai), "unknown": len(unk),
        "pass_by_source": dict(Counter(r["_source"] for r in pas)),
        "pass_by_company": dict(Counter(r["company"] for r in pas)),
        "pass_by_workflow": dict(Counter(r["workflow_pattern"] for r in pas)),
        "pass_by_geography": dict(Counter(r["criteria"]["geography"]["status"] for r in pas)),
        "pass_by_experience": dict(Counter(r["criteria"]["entry_access"]["status"] for r in pas)),
        "pass_by_crypto": dict(Counter(r["crypto_related"] for r in pas)),
        "fail_reasons": dict(Counter(r["failed_criteria"][0] for r in fai)),
        "unknown_reasons": {c: sum(1 for r in unk if c in r["unknown_criteria"]) for c in
                            ["geography","no_voice","no_phone","mandatory_calls","english","entry_access",
                             "current","computer_work","international_market"]},
        "current_status_pass": sum(1 for r in pas if r["criteria"]["current"]["status"]=="PASS"),
        "official_verification_pass": sum(1 for r in pas if r["_source"].startswith("ats_")),
        "high_potential_pass": sum(1 for r in hp_results if r["decision"]=="PASS"),
        "high_potential_fail": sum(1 for r in hp_results if r["decision"]=="FAIL"),
        "high_potential_unknown": sum(1 for r in hp_results if r["decision"]=="UNKNOWN"),
    }
    json.dump(summary, open("/home/sssudo/remote_job_discovery_stage1/stage2b_targeted/stage2b_summary.json", "w"),
              ensure_ascii=False, indent=1)
    print("SUMMARY:", Counter(r["decision"] for r in results))
    return results

if __name__ == "__main__":
    import json
    from collections import Counter
    main()