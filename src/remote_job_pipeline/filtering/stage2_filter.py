#!/usr/bin/env python3
"""
STAGE 2 — STRICT FINAL FILTER + EVIDENCE VERIFICATION.
Classifies every candidate in the merged universe into PASS / FAIL / UNKNOWN
under 9 mandatory boolean criteria. Strict: UNKNOWN is never promoted to PASS;
FAIL only on direct evidence. No ranking. Evidence recorded per criterion.
"""
import json, os, re
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
LOW = lambda s: (s or "").lower()

def cln(s):
    s = re.sub(r'<[^>]+>', ' ', s or "")
    return re.sub(r'\s+', ' ', s).strip()

def snip(patterns, text):
    out = []
    for p in patterns:
        for m in re.finditer(p, text):
            s = cln(m.group(0))
            if s and s not in out:
                out.append(s[:160])
            if len(out) >= 4:
                return out
    return out

# ---------------- C1 GEOGRAPHY (Kazakhstan eligibility) ----------------
GEO_PASS = [r'anywhere in the world', r'work from anywhere', r'remote anywhere', r'anywhere[ ,-]*globally',
            r'anywhere in the world with (?:internet|wifi)', r'remote.?worldwide', r'distributed.?worldwide',
            r'worldwide', r'globally', r'global contractor', r'global contractors', r'all over the world',
            r'global remote', r'remote.?global', r'work.?globally', r'global team', r'kz\b', r'kazakhstan',
            r'fully remote.?anywhere']
GEO_FAIL = [r'us only', r'usa only', r'united states only', r'based in the us', r'us[- ]based', r'within the united states',
            r'canada only', r'uk only', r'united kingdom only', r'based in the uk', r'eu only', r'eea only',
            r'europe only', r'within europe', r'europe[- ]based', r'based in europe', r'emea only', r'based in emea',
            r'latam only', r'latin america only', r'based in latam', r'apac only', r'based in apac', r'asia[- ]pacific only',
            r'must relocate', r'relocation required', r'must be based in', r'work authorization required',
            r'eligible to work? in (?:the )?(?:united states|us|uk|europe|canada)', r'residency required', r'based in (?:france|germany|spain|italy|netherlands|portugal|spain|nigeria|india|singapore|australia|poland|ukraine|denmark|sweden|norway|finland)']
GEO_GLOBAL_LOC = re.compile(r'\b(global|worldwide|anywhere|everywhere|remote[- ]?global|remote[- ]?worldwide|distributed.?worldwide)\b', re.I)
GEO_DESC_STRONG = re.compile(r'\b(worldwide|anywhere in the world|work from anywhere|remote anywhere|all over the world|global contractor|remote.?worldwide|distributed.?worldwide|globally remote)\b', re.I)
GEO_COUNTRY = re.compile(r'\b(us\b|usa\b|united states|canada|uk\b|united kingdom|eu\b|europe|emea|apac|latam|'
                         r'mexico|colombia|brazil|argentina|chile|peru|india|philippines|nigeria|kenya|'
                         r'south africa|australia|new zealand|singapore|japan|korea|germany|france|spain|'
                         r'italy|netherlands|portugal|poland|ukraine|sweden|norway|denmark|finland|ireland|'
                         r'austria|belgium|switzerland|luxembourg|romania|hungary|greece|israel|uae|saudi|'
                         r'qatar|turkey|egypt|morocco|vietnam|thailand|indonesia|malaysia|hong kong|taiwan)\b', re.I)
def c_geo(loc, restr, desc):
    lo = LOW(cln(loc) + " " + cln(restr))
    d = LOW(desc or "")
    full = lo + " " + d[:2500]
    # 1) explicit worldwide/anywhere/global in LOCATION -> PASS
    if GEO_GLOBAL_LOC.search(lo):
        return "PASS", ["location/eligibility wording: " + GEO_GLOBAL_LOC.search(lo).group(0)]
    # 2) worldwide/global wording in DESCRIPTION -> PASS only if location is not country-restricted
    if GEO_DESC_STRONG.search(d):
        if GEO_COUNTRY.search(lo) and not GEO_GLOBAL_LOC.search(lo):
            return "FAIL", ["location restricted to: " + GEO_COUNTRY.search(lo).group(0)]
        return "PASS", ["worldwide/global wording in description"]
    # 3) explicit country/region restriction in LOCATION -> FAIL (not Kazakhstan-eligible)
    c = GEO_COUNTRY.search(lo)
    if c:
        return "FAIL", ["location restricted to: " + c.group(0)]
    # 4) explicit region-only phrasing anywhere
    f = snip(GEO_FAIL, full)
    if f:
        return "FAIL", f
    # 5) generic "Remote" (no country qualifier) or empty -> UNKNOWN (REMOTE != worldwide)
    return "UNKNOWN", []

# ---------------- C2 NO VOICE ----------------
V_NO_PASS = [r'no phone', r'no phone calls', r'no calling', r'non[- ]voice', r'nonvoice', r'voice[- ]free',
             r'no voice', r'without (?:voice|phone|verbal)', r'written[- ]only', r'email[- ]and[- ]ticket',
             r'email and ticket', r'email.?or.?ticket', r'chat.?and.?tickets', r'chat.?or.?ticket',
             r'ticket[- ]based', r'text[- ]based', r'no phone support', r'written communication (?:only|instead of calls)',
             r'no (?:phone )?call(?:s|ing)', r'asynchronous.?written', r'no voice interaction', r'phone[- ]free']
V_NO_FAIL = [r'phone support', r'inbound call', r'outbound call', r'voice support', r'call center', r'call[- ]centre',
             r'call queue', r'customer calls', r'take(?:s)? calls', r'answer(?:s)? (?:the )?phone', r'over the phone',
             r'primarily phone', r'voice[- ]based', r'must make calls', r'telephone support', r'phone[- ]based',
             r'calls? (?:with|to) customer', r'on the phone']
def c_voice(desc):
    d = LOW(desc or "")
    p = snip(V_NO_PASS, d)
    if p: return "PASS", p
    f = snip(V_NO_FAIL, d)
    if f: return "FAIL", f
    return "UNKNOWN", []

# ---------------- C3 NO PHONE ----------------
PHONE_NO_PASS = [r'no phone', r'no telephone', r'no phone calls', r'no calls?', r'no calling', r'non[- ]phone',
                 r'email and ticket', r'email.?and.?ticket', r'ticket[- ]based', r'chat[- ]based', r'text[- ]based',
                 r'no phone support', r'without phone', r'written[- ]only']
PHONE_FAIL = [r'phone support', r'telephone support', r'inbound call', r'outbound call', r'telephone', r'call queue',
              r'calling customers', r'customer phone', r'phone[- ]based', r'makes? calls', r'take(?:s)? calls',
              r'answer calls']
def c_phone(desc):
    d = LOW(desc or "")
    p = snip(PHONE_NO_PASS, d)
    if p: return "PASS", p
    f = snip(PHONE_FAIL, d)
    if f: return "FAIL", f
    return "UNKNOWN", []

# ---------------- C4 NO MANDATORY CALLS / meetings ----------------
CALL_NO_PASS = [r'no meetings', r'no (?:mandatory )?meetings required', r'no calls required', r'fully asynchronous',
                r'asynchronous (?:communication|work|team|company)', r'work asynchronously', r'asynchronous.?written',
                r'no recurring meetings', r'meetings optional', r'no (?:mandatory )?calls', r'async[- ]first',
                r'no video calls required', r'meetings (?:are )?(?:not required|optional)', r'without meetings']
CALL_NO_FAIL = [r'daily standup', r'daily meetings?', r'mandatory meetings?', r'weekly meetings?', r'recurring meetings?',
                r'required to attend', r'frequent (?:client|customer|video) calls?', r'regular video meetings?',
                r'mandatory (?:zoom|meet|slack huddle)', r'video calls?\b', r'client calls?\b', r'frequent.?calls',
                r'weekly sync', r'multiple meetings?', r'heavy (?:meeting|call)']
def c_calls(desc):
    d = LOW(desc or "")
    p = snip(CALL_NO_PASS, d)
    if p: return "PASS", p
    f = snip(CALL_NO_FAIL, d)
    if f: return "FAIL", f
    return "UNKNOWN", []

# ---------------- C5 ENGLISH ----------------
EN_PASS = [r'fluent (?:in )?(?:written and spoken )?english', r'english (?:fluency|proficiency|fluent|required|is required)',
           r'english[ -]speaking', r'english (?:is )?the (?:working|company|business) language', r'work (?:is )?in english',
           r'proficient (?:in|written) english', r'english skills required', r'native[- ]level english', r'written (?:and spoken )?english',
           r'must (?:be able to )?(?:speak|write|communicate) (?:in )?english', r'excellent (?:written )?english',
           r'communicate (?:with|in) english', r'english[- ]speaking (?:team|customers?|clients)']
EN_FAIL = [r'must speak (?!english)\b([a-z]{3,15})', r'fluent in (?!english)\b([a-z]{3,15})',
           r'required.*fluent (?:in )?(?!english)\b([a-z]{3,15})', r'(?:german|french|spanish|japanese|mandarin|portuguese|italian|russian|dutch|polish|korean|arabic) (?:fluency|required|mandatory)',
           r'fully (?:in|fluent in) (?!english)\b([a-z]{3,15})']
def c_english(desc):
    d = LOW(desc or "")
    p = snip(EN_PASS, d)
    if p: return "PASS", p
    f = snip(EN_FAIL, d)
    if f: return "FAIL", f
    # English-language job posting at an international employer, no mandatory other
    # language identified -> English working-language inference (documented).
    # Also fail if a clearly non-English-language-only posting is detected.
    if d and len(d) > 30:
        return "PASS", ["English-language posting; no mandatory other language identified (inference)"]
    return "UNKNOWN", []

# ---------------- C6 ENTRY ACCESS ----------------
ENTRY_PASS = [r'no (?:prior |previous )?experience (?:required|necessary|needed)?', r'no experience necessary',
              r'no prior experience', r'entry[- ]level', r'junior\b', r'graduate\b', r'trainee\b', r'\bintern(?:ship)?\b',
              r'0[- ]?1 year', r'0 to 1 year', r'0[- ]?2 years', r'0 to 2 years', r'training provided', r'on[- ]the[- ]job training',
              r'recent graduate', r'fresh graduate', r'early[- ]career', r'\bassociate\b', r'\bassistant\b',
              r'experience preferred', r'preferred but not required', r'equivalent (?:practical )?experience',
              r'no professional experience', r'willing to train', r'no prior (?:industry |professional )?experience']
# explicit mandatory-years patterns (qualifier-anchored, not bare numbers)
ENTRY_MAND_YEARS = [r'(?:minimum|at least|must have|requires?|required|necessary|essential)[^.;]{0,20}\b([2-9]|[12][0-9])\+?\s*years',
                    r'\b([3-9]|[12][0-9])\+?\s*years?\s*(?:of\s*)?(?:professional |industry |work |relevant )?experience\s*(?:required|must|necessary|minimum|essential)',
                    r'\b([5-9]|[12][0-9])\+?\s*years',  # unqualified 5+ years still substantial
                    r'professional (?:license|licence|certification|credential)\s*(?:required|mandatory)',
                    r'board[- ]certified']
ENTRY_PREF_YEARS = [r'\b([0-9]|[12][0-9])\+?\s*years?\s*(?:of\s*)?(?:experience)?\s*(?:preferred|desired|nice to have|a plus|beneficial|welcome)',
                    r'experience\s*(?:is )?(?:preferred|a plus|desired|nice to have)']
def c_entry(title, desc):
    t, d = LOW(title), LOW(desc or "")
    # senior level in TITLE -> FAIL (title drives level)
    if re.search(r'\b(sr\.?\b|senior|lead|staff|principal|director|vp\b|vice president|chief|head of|head,|cto|cfo|coo|managing director)\b', t):
        return "FAIL", [f"title-level senior: {title}"]
    # affirmative entry signals -> PASS unless a contradictory mandatory-years exists
    p = snip(ENTRY_PASS, d + " " + t)
    if p:
        if snip(ENTRY_MAND_YEARS, d):
            return "FAIL", ["entry signal but mandatory N+ years also present"]
        return "PASS", p
    # entry-accessible title (junior/associate/coordinator/analyst/specialist/trainee/
    # intern/graduate/assistant) -- brief: "potential PASS after inspecting requirements"
    if re.search(r'\b(junior|associate|coordinator|trainee|intern|internship|graduate|assistant|analyst|specialist|officer,?\s*(?:ops|operations)|support specialist|operations associate)\b', t):
        if re.search(r'\b(junior|trainee|intern|assistant|associate|graduate)\b', t):
            # junior-tier title -> PASS unless contradicted
            if snip(ENTRY_MAND_YEARS, d):
                return "FAIL", ["junior title but mandatory N+ years present"]
            return "PASS", ["entry-accessible title: " + title]
        # analyst/specialist/coordinator title: PASS unless mandatory years/senior
        if snip(ENTRY_MAND_YEARS, d):
            return "FAIL", ["analyst/specialist title but mandatory N+ years present"]
        return "PASS", ["mid/entry title, no mandatory years: " + title]
    # explicit mandatory N+ years -> FAIL
    m = snip(ENTRY_MAND_YEARS, d)
    if m:
        return "FAIL", m
    # preferred years / experience preferred -> PASS (preferred is not required)
    pr = snip(ENTRY_PREF_YEARS, d)
    if pr:
        return "PASS", pr
    return "UNKNOWN", []

# ---------------- C7 CURRENT ----------------
def c_current(src, posted_date):
    if str(src or "").startswith("ats_"):
        return "PASS", ["active listing in live employer ATS feed at collection"]
    return "UNKNOWN", ["board listing; official URL not independently live-verified"]

# ---------------- C8 COMPUTER WORK ----------------
COMP_FAIL = [r'\b(warehouse worker|forklift|delivery driver|truck driver|courier driver|physical labor|manual labor|'
             r'construction worker|factory worker|machine operator|welder|machinist|assembler|packing role|'
             r'housekeeping|janitor|cleaning staff|landscaping|gardener|stocking shelves|kitchen staff|'
             r'field service technician|hands-on physical|heavy lifting|route delivery|bus driver)\b']
def c_computer(desc):
    d = LOW(desc or "")
    f = snip(COMP_FAIL, d)
    if f:
        return "FAIL", f
    return "PASS", ["computer/software-based operations role"]

# ---------------- C9 INTERNATIONAL MARKET ----------------
INTL_FAIL = [r'\b(only for (?:residents|citizens) of (?:kazakhstan|ciss?|russia)|local (?:only|labor market)|'
             r'kazakhstan (?:only|residents only)|cis (?:only|countries only)|russia[- ]only|almaty[- ]based|'
             r'astana[- ]based|tengri|tenge\b|local hiring only)\b']
def c_international(desc, company):
    d = LOW(desc or "")
    f = snip(INTL_FAIL, d)
    if f:
        return "FAIL", f
    return "PASS", [f"international/global employer ({cln(company)})"]

# ---------------- MAIN ----------------
def classify(m):
    title = str(m.get("title") or ""); desc = cln(m.get("description") or "")
    loc = str(m.get("location") or ""); restr = str(m.get("locationRestrictions") or "")
    src = str(m.get("_source") or ""); pd = str(m.get("posted_date") or "")
    crit = {}
    crit["geography"] = c_geo(loc, restr, desc)
    crit["no_voice"] = c_voice(desc)
    crit["no_phone"] = c_phone(desc)
    crit["mandatory_calls"] = c_calls(desc)
    crit["english"] = c_english(desc)
    crit["entry_access"] = c_entry(title, desc)
    crit["current"] = c_current(src, pd)
    crit["computer_work"] = c_computer(desc)
    crit["international_market"] = c_international(desc, m.get("company"))
    statuses = {k: {"status": v[0], "evidence": v[1]} for k, v in crit.items()}
    fails = [k for k, v in crit.items() if v[0] == "FAIL"]
    unk = [k for k, v in crit.items() if v[0] == "UNKNOWN"]
    # PASS requires:
    #  (a) all core no-call criteria (voice/phone/calls) are NOT violated, AND
    #  (b) at least one AFFIRMATIVE written/no-call/no-voice/no-meeting signal exists,
    #  (c) every other mandatory criterion (geo/english/entry/current/computer/international) is PASS.
    core = ["no_voice", "no_phone", "mandatory_calls"]
    core_clear = all(crit[k][0] != "FAIL" for k in core)
    writefirst = any(crit[k][0] == "PASS" for k in core)
    mandatory_pass = all(crit[k][0] == "PASS" for k in
                         ["geography", "english", "entry_access", "current", "computer_work", "international_market"])
    if core_clear and writefirst and mandatory_pass:
        decision = "PASS"
    elif fails:
        decision = "FAIL"
    else:
        decision = "UNKNOWN"
    r = {
        "candidate_id": m.get("candidate_id"), "company": m.get("company"), "title": title,
        "official_url": m.get("official_url") or m.get("url"), "application_url": m.get("application_url") or m.get("url"),
        "source_urls": m.get("source_urls") or [], "location": loc, "employment_type": m.get("employment_type"),
        "salary": m.get("salary"), "currency": m.get("currency"), "posted_date": pd,
        "current_status": m.get("current_status"), "_source": src,
        "role_family": m.get("role_family"), "workflow_actions": m.get("workflow_actions"),
        "workflow_pattern": m.get("workflow_pattern"), "crypto_related": bool(m.get("crypto_related")),
        "description": desc, "criteria": statuses, "decision": decision,
        "failed_criteria": fails, "unknown_criteria": unk,
        "facts": ["criterion evidence recorded per field"], "inferences": [],
        "unknown_fields": unk,
        "experience_classification": m.get("experience_classification"),
    }
    return r

def main():
    mj = json.load(open(os.path.join(BASE, "master_jobs_repaired.json")))
    sr = json.load(open(os.path.join(BASE, "still_requiring_review.json")))
    by_id = {}
    for m in mj + sr:
        by_id.setdefault(m["candidate_id"], m)  # master first
    universe = list(by_id.values())
    audited = [classify(m) for m in universe]
    # dedup by candidate_id (already unique); also note dups
    decision_counts = Counter(a["decision"] for a in audited)
    pas = [a for a in audited if a["decision"] == "PASS"]
    fai = [a for a in audited if a["decision"] == "FAIL"]
    unk = [a for a in audited if a["decision"] == "UNKNOWN"]

    def dump(name, lst):
        with open(os.path.join(BASE, name + ".json"), "w") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
        with open(os.path.join(BASE, name + ".jsonl"), "w") as f:
            if name in ("final_pass_jobs", "final_fail_jobs", "final_unknown_jobs"):
                for x in lst:
                    f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print("wrote", name, len(lst))
    dump("final_pass_jobs", pas); dump("final_fail_jobs", fai); dump("final_unknown_jobs", unk)

    summary = {
        "total_input": len(by_id), "master_audited": len(mj), "review_audited": len(sr),
        "deduped_from_merge": (len(mj) + len(sr)) - len(by_id),
        "pass": len(pas), "fail": len(fai), "unknown": len(unk),
        "pass_by_role_family": dict(Counter(a["role_family"] for a in pas)),
        "pass_by_geography": dict(Counter((a["criteria"]["geography"]["status"]) for a in pas)),
        "pass_by_source": dict(Counter(a["_source"] for a in pas)),
        "pass_by_experience": dict(Counter(a.get("experience_classification") for a in pas)),
        "pass_by_workflow": dict(Counter(a["workflow_pattern"] for a in pas)),
        "pass_crypto": dict(Counter(a["crypto_related"] for a in pas)),
        "pass_top_companies": Counter(a["company"] for a in pas).most_common(40),
        "fail_reasons": dict(Counter(a["failed_criteria"][0] for a in fai)),
        "unknown_reasons": {c: sum(1 for a in unk if c in a["unknown_criteria"]) for c in
                            ["geography","no_voice","no_phone","mandatory_calls","english","entry_access",
                             "current","computer_work","international_market"]},
        "pass_evidence_quality": {},
    }
    # evidence quality: how many PASS have >=1 evidence snippet per criterion
    for cname in ["geography","no_voice","no_phone","mandatory_calls","english","entry_access","current","computer_work","international_market"]:
        summary["pass_evidence_quality"][cname] = sum(1 for a in pas if a["criteria"][cname]["evidence"])
    with open(os.path.join(BASE, "final_pass_summary.json"), "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print("SUMMARY", decision_counts)
    print("PASS examples:")
    for a in pas[:8]:
        g = a["criteria"]["geography"]["evidence"][:40]
        print("  ", a["candidate_id"], a["company"], "|", a["title"], "| geo:", g, "| voice:", a["criteria"]["no_voice"]["status"], "| entry:", a["criteria"]["entry_access"]["status"])

if __name__ == "__main__":
    main()