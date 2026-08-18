#!/usr/bin/env python3
"""
Stage-1 normalize + classify + dedupe for remote-job discovery.
Recall-first: keep UNKNOWN, reject only on direct evidence.
"""
import json, os, re, glob, hashlib
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")

LOW = lambda s: (s or "").lower()

# ---------------- text helpers ----------------
def clean_html(s):
    s = re.sub(r'<[^>]+>', ' ', s or "")
    s = re.sub(r'&#\d+;|&[a-z]+;', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

def canon_url(u):
    u = (u or "").strip()
    u = re.sub(r'^https?://', '//', u)
    u = re.sub(r'^//(www\.)?', '//', u)
    u = re.sub(r'[#?].*$', '', u).rstrip('/')
    return u

# ---------------- normalization ----------------
def _s(v):
    if isinstance(v, dict):
        v = v.get("name") or v.get("title") or v.get("value") or ""
    if isinstance(v, list):
        v = ", ".join(_s(x) for x in v)
    if v is None:
        v = ""
    return v

def _title_company(title, company):
    """WWR style 'Company: Position' / 'Company/Position' -> split."""
    if not company:
        m = re.match(r'^([^:/]+)[:/]\s*(.+)$', title)
        if m:
            return m.group(2).strip(), m.group(1).strip()
    return title, company

def normalize(item):
    """Return a dict of canonical fields, or None."""
    src = item.get("_source") or item.get("_ats") or item.get("_cat") or "unknown"
    out = {"_source": src}
    # title
    title = _s(item.get("title") or item.get("name") or "")
    out["title"] = clean_html(title)
    # company
    company = _s(item.get("company") or item.get("companyName") or item.get("_company") or "")
    out["title"], company = _title_company(out["title"], company)
    if not company and '/' in out["title"]:
        company = out["title"].split('/')[0].strip()
        out["title"] = out["title"].split('/',1)[1].strip()
    out["company"] = clean_html(company).strip().strip(':')
    # url
    url = _s(item.get("absolute_url") or item.get("url") or item.get("applicationLink") or
             item.get("hostedUrl") or item.get("apply_url") or "")
    out["url"] = url
    # location
    loc = _s(item.get("location"))
    gloc = item.get("locationRestrictions")
    if isinstance(gloc, list):
        gloc = ", ".join(str(x) for x in gloc)
    out["location"] = clean_html(loc)
    out["locationRestrictions"] = _s(gloc) if not isinstance(gloc, list) else ", ".join(str(x) for x in gloc)
    # description
    desc = _s(item.get("content") or item.get("description") or item.get("descriptionPlain") or "")
    out["description"] = clean_html(desc)
    # employment type / compensation
    out["employment_type"] = _s(item.get("employment_type") or item.get("employmentType") or item.get("type"))
    comp = item.get("compensation")
    if isinstance(comp, dict):
        comp = comp.get("compensation") or json.dumps(comp)
    out["compensation"] = _s(comp or item.get("salary"))
    # job id / posted
    out["job_id"] = _s(item.get("id") or item.get("guid") or item.get("jobId"))
    out["posted_date"] = _s(item.get("updated_at") or item.get("pubDate") or item.get("date"))
    if not out["title"] and not out["url"]:
        return None
    if not out["company"]:
        out["company"] = "UNKNOWN_COMPANY"
    return out

# ---------------- classification ----------------
def classify(c):
    title = LOW(c["title"]); desc = LOW(c["description"]); full = title + " " + desc
    facts = []; infs = []; unknown = []
    c["title"] = c["title"] or "(missing)"
    c["company"] = c["company"] or "UNKNOWN_COMPANY"

    # ---- role_family ----
    fam = "UNKNOWN"
    fam_rules = [
        ("AI_OPS", ["ai evaluator","ai trainer","ai reviewer","ai operations","human evaluator",
                    "response grading","ai quality","model evaluation","prompt evaluator","human-in-the-loop",
                    "ai data","reward model","rlhf","annotation quality","ai content review"]),
        ("DATA_OPS", ["data operations","data quality","data validation","data verification","data review",
                      "data processing","data entry","data annotation","data classification","data labeling",
                      "metadata","annotation","labeling","data specialist","data coordinator"]),
        ("CONTENT_OPS", ["content operations","content review","content quality","content qa","content moderator",
                         "content specialist","content reviewer","taxonomy","categorization","editorial operations",
                         "editorial assistant","moderator"]),
        ("TRUST_SAFETY", ["trust & safety","trust and safety","trust &safety","safety operations","platform integrity",
                          "abuse operations","user safety","policy operations","content moderation","integrity operations"]),
        ("FRAUD_RISK", ["fraud operations","fraud analyst","risk operations","risk analyst","transaction review",
                        "transaction monitoring","payment operations","kyc","verification specialist","account review",
                        "dispute operations","chargeback","compliance operations","compliance analyst","aml",
                        "anti-money","onboarding specialist","identity verification","sanctions"]),
        ("RESEARCH_VERIFICATION", ["research operations","research assistant","web research","data research",
                                   "verification specialist","fact checking","fact-checking","company research",
                                   "market research","research coordinator","information verification",
                                   "research analyst","due diligence"]),
        ("QUALITY_TESTING", ["manual qa","qa tester","website tester","application tester","product tester",
                             "localization qa","content qa","usability","test execution","software tester",
                             "quality assurance analyst","qa analyst","game tester"]),
        ("ECOMM_MARKETPLACE", ["catalog specialist","product data","listing operations","marketplace operations",
                               "seller operations","product verification","merchant operations","catalog quality",
                               "product classification","order operations","catalog operations","marketplace integrity"]),
        ("TECH_OPS", ["technical operations","platform operations","integration operations","api operations",
                      "implementation operations","technical operations associate","technical operations specialist",
                      "product operations","devops operations"]),
        ("CUSTOMER_CASE_OPS", ["customer operations","operations associate","operations specialist","operations coordinator",
                               "operations analyst","business operations","revenue operations","service operations",
                               "back office","operational support","operations assistant","case manager","case operations"]),
        ("WRITTEN_SUPPORT", ["product support","technical support","application support","saas support",
                             "developer support","customer support","support operations","support analyst",
                             "support specialist","ticket","help desk","service desk"]),
    ]
    hits = []
    for name, kws in fam_rules:
        if any(k in full for k in kws):
            hits.append(name)
    if hits:
        fam = hits[0]
        c.setdefault("role_family_signals", hits)
    else:
        # title-based fallback to cut UNKNOWN
        tfam = [
            ("AI_OPS", ["ai evaluator","ai trainer","ai reviewer","llm evaluator","prompt evaluator","model evaluator"]),
            ("DATA_OPS", ["data annotator","data analyst","data operator","data entry","data specialist","annotation",
                          "labeler","labeling","data quality","data curator","metadata"]),
            ("CONTENT_OPS", ["content","moderator","editorial","taxonomy","categorizer"]),
            ("TRUST_SAFETY", ["trust","safety","integrity","abuse","policy ops","content moderation"]),
            ("FRAUD_RISK", ["fraud","risk","kyc","compliance","aml","verification","onboarding specialist",
                            "investigator","transaction monitoring","dispute","chargeback","sanctions"]),
            ("RESEARCH_VERIFICATION", ["research","fact-check","fact check","due diligence","analyst, research"]),
            ("QUALITY_TESTING", ["qa","tester","quality","test","usability","bug"]),
            ("ECOMM_MARKETPLACE", ["catalog","marketplace","seller","merchant","listing","product data","ecommerce","e-commerce"]),
            ("TECH_OPS", ["technical operations","platform ops","integration","implementation specialist","product ops","devops"]),
            ("CUSTOMER_CASE_OPS", ["operations","coordinator","associate","specialist, operations","back office","case management","case manager","process coordinator"]),
            ("WRITTEN_SUPPORT", ["support","help desk","service desk","success specialist","client services"]),
        ]
        for name, kws in tfam:
            if any(k in title for k in kws):
                fam = name; break
    c["role_family"] = fam

    # ---- workflow verbs (descriptive) ----
    verbs = ["review","verify","process","classify","validate","investigate","moderate","reconcile",
             "monitor","update","document","check","categorize","research","test","inspect","audit",
             "label","annotate","triage","analyze","escalate"]
    c["workflow"] = [v for v in verbs if v in full]

    # ---- experience ----
    exp = "UNKNOWN"; exp_ev = ""
    if re.search(r'\b(senior|lead|staff|principal|head of|director|chief|manager of|vp |vice president)\b', title):
        exp = "EXPERIENCE_REQUIRED"; exp_ev = f"title level: {title}"
    m = re.search(r'(\d+)\+?\s*(?:years|yrs)', full)
    if m:
        yrs = int(m.group(1))
        if yrs >= 2:
            exp = "EXPERIENCE_REQUIRED"; exp_ev = f"explicit {yrs}+ years"
        else:
            exp = "ENTRY_LEVEL"; exp_ev = f"explicit ~{yrs} year"
    entry_re = re.compile(r'\b(no experience|entry[- ]level|junior|graduate|trainee|early career|recent graduate|fresh graduate|0[- ]?1 year|0 to 1 year|0-2 years|intern|internship)\b')
    if entry_re.search(full):
        if exp == "EXPERIENCE_REQUIRED":
            exp_ev = (exp_ev + " ;entry-signal:" + entry_re.search(full).group(0)).strip()
        else:
            exp = "ENTRY_LEVEL"; exp_ev = "entry signal: " + entry_re.search(full).group(0)
    if "experience required" in full or ("minimum of" in full and "years" in full):
        exp = "EXPERIENCE_REQUIRED"; exp_ev += " ;min-years wording"
    # title-level entry indicator (only when not already EXPERIENCE_REQUIRED)
    if exp != "EXPERIENCE_REQUIRED":
        tm = re.search(r'\b(associate|junior|coordinator|assistant|trainee|analyst|specialist|entry[- ]level)\b', title)
        if tm:
            exp = "ENTRY_LEVEL"; exp_ev = (exp_ev + " ;title-entry:" + tm.group(0)).strip(" ;")
    c["experience_classification"] = exp
    c["experience_evidence"] = exp_ev.strip(" ;")

    # ---- english ----
    eng = "ENGLISH_LIKELY"
    eng_ev = []
    if re.search(r'\b(fluent|proficient|native|professional|business)\s+(in\s+)?english\b|\benglish\s+(fluent|proficiency|required|proficiency level)\b', full):
        eng = "ENGLISH_CONFIRMED"; eng_ev.append("explicit english requirement")
    langs = re.findall(r'\b(?:speak|speaking|fluent in|native in)\s+([a-z]{2,15})', full)
    other = [l for l in langs if l not in ("english","eng")]
    if other:
        eng = "OTHER_LANGUAGE_REQUIRED"; eng_ev.append("other language: "+",".join(other[:3]))
    if "description in english" not in full and len(desc) < 30:
        eng = "LANGUAGE_UNKNOWN"; eng_ev.append("no description")
    c["english_classification"] = eng
    c["english_evidence"] = "; ".join(eng_ev)

    # ---- no-call / voice ----
    voice = "UNKNOWN"; v_ev = []
    neg = ["phone support","inbound call","outbound call","customer call","sales call","cold call",
           "video call","call center","call-centre","call center","take calls","answer phones","voice support",
           "live chat attendant","phone queue","over the phone","on the phone"]
    pos = ["no phone","non-voice","chat only","email only","ticket only","text-based","written communication",
           "asynchronous","async","written","no calls","no phone calls","no meetings","documentation",
           "email","ticket","queue","case management"]
    if any(k in full for k in pos):
        voice = "LIKELY_NO_VOICE"; v_ev.append("written/async/ticket signals")
    if any(k in full for k in neg):
        voice = "VOICE_REQUIRED"; v_ev.append("phone/call signals")
        if any(k in full for k in pos):
            voice = "OVERLAP"; v_ev.append("mixed signals")
    c["no_call_classification"] = voice
    c["no_call_evidence"] = "; ".join(v_ev)

    # ---- async ----
    async_ = "UNKNOWN"; a_ev = []
    if any(k in full for k in ["asynchronous","async","no meetings","flexible schedule","own pace",
                               "self-directed","independent work","documented processes","written processes",
                               "ticket queue","workflow"]) :
        async_ = "LIKELY_ASYNC"; a_ev.append("async/independent signals")
    if any(k in full for k in ["daily meetings","mandatory meetings","frequent meetings","standup","daily standup",
                               "on-call","real-time","live chat","immediate"]) :
        async_ = "LIKELY_SYNC"; a_ev.append("meetings/real-time signals")
    c["async_classification"] = async_
    c["async_evidence"] = "; ".join(a_ev)

    # ---- geography / remote ----
    loc = LOW(c["location"]) + " " + LOW(c["locationRestrictions"]) + " " + desc[:1500]
    geo = "UNKNOWN"; geo_ev = []
    if re.search(r'\b(worldwide|work from anywhere|remote anywhere|anywhere in the world|global remote|100% remote|fully remote|anywhere in (the )?world|remote global|globally remote)\b', loc):
        geo = "WORLDWIDE"; geo_ev.append("worldwide/anywhere wording")
    elif re.search(r'\b(remote|distributed|work from home|wfh|home based)\b', loc):
        geo = "REMOTE"; geo_ev.append("remote wording")
    m = re.search(r'\b(?:remote|based|located) in ([A-Za-z ]{2,30})\b|remote[—-]?\s*([A-Za-z]{2,6})\b', desc)
    if re.search(r'\b(us only|united states only|usa only|must reside in|must be based in|work authorization|eligible to work)\b', loc):
        geo = "COUNTRY_SPECIFIC"; geo_ev.append("country restriction wording")
    # regional blocks
    for region in [("emea","EMEA"),("latam","LATAM"),("apac","APAC"),("europe","Europe"),("north america","North America"),
                   ("middle east","Middle East"),("africa","Africa"),("uk","UK"),("latin america","LATAM")]:
        if region[0] in loc:
            geo = "REGIONAL"; geo_ev.append("region: "+region[1])
    if not geo_ev and re.search(r'\b(remote|worldwide|global|distributed|anywhere)\b', loc):
        geo = "REMOTE"; geo_ev.append("remote-ish wording")
    c["geography_classification"] = geo
    c["geography_evidence"] = "; ".join(geo_ev)
    c["remote_status"] = geo
    c["location"] = item_loc(c)

    # ---- salary ----
    sal = "UNKNOWN"; cur = ""; ptype = ""
    comp = c.get("compensation") or ""
    comp_l = LOW(comp)
    m = re.search(r'\$\s?([\d,]+)\s*(?:-\s*\$?\s?([\d,]+))?\s*(per year|/yr|annually|year|annual|/hour|per hour|/hr|/month|per month)?', comp_l)
    if m:
        sal = "SALARY_RANGE" if m.group(2) else "SALARY_CONFIRMED"
        cur = "USD"; ptype = (m.group(3) or "annual")
        c["salary_amount"] = f"{m.group(1)}-{m.group(2)}" if m.group(2) else m.group(1)
    for ccy, sym in [("EUR","€"),("GBP","£"),("USDT","USDT"),("USDC","USDC")]:
        if sym in comp or f" {ccy} " in (" "+comp_l+" "):
            cur = ccy
    if not m:
        if re.search(r'\b(\$|usd)\b', comp_l):
            sal = "SALARY_UNKNOWN"; cur = "USD"
    c["salary"] = comp or ""
    c["currency"] = cur
    c["payment_type"] = ptype
    c["salary_classification"] = sal

    # ---- crypto ----
    crypto = any(k in full for k in ["crypto","blockchain","web3","defi","stablecoin","nft","bitcoin",
                                     "ethereum","solana","token","wallet","exchange","usdt","usdc","ledger",
                                     "cryptocurrency","coin","dex","smart contract","treasury","chainalysis"])
    c["crypto_related"] = crypto
    c["crypto_evidence"] = [k for k in ["crypto","blockchain","web3","defi","wallet","token","exchange","usdt","stablecoin"] if k in full]

    # ---- candidate advantages ----
    adv = []
    if re.search(r'\b(llm|gpt|claude|large language|ai model|prompt|agent|ai agent)\b', full): adv.append("llm/ai")
    if re.search(r'\b(linux|debian|command line|cli|terminal|bash)\b', full): adv.append("linux/cli")
    if crypto: adv.append("crypto")
    if re.search(r'\b(api|sql|excel|spreadsheet|browser|web|saas)\b', full): adv.append("digital_tools")
    c["candidate_advantages"] = adv

    # ---- rejection (conservative, direct evidence only) ----
    rej = "KEEP"; rej_reason = ""; rej_ev = ""
    if re.search(r'\b(sales development|account executive|business development|sdr\b|bdr\b|recruiter|recruiting'
                 r'|talent acquisition|marketing manager|growth marketing|content marketing|social media'
                 r'|seo specialist|ppc\b|demand gen|influencer|advertising|affiliate|partnership(s)? manager'
                 r'|sales engineer|solutions engineer|field marketing|product marketing|email marketing'
                 r'|lifecycle marketing|campaign manager|brand manager|media buyer|growth (specialist|analyst|manager|marketer|lead))\b', title):
        rej = "REJECT"; rej_reason = "SALES_RECRUITING_MARKETING"; rej_ev = f"title: {title}"
    elif re.search(r'\b(senior software engineer|staff software engineer|principal engineer|engineering manager'
                   r'|software engineer|software developer|software development|backend engineer|back-end engineer'
                   r'|frontend engineer|front-end engineer|full-stack|full stack|stack engineer|devops engineer|sre\b'
                   r'|site reliability|platform engineer|ml engineer|machine learning engineer|infrastructure engineer'
                   r'|security engineer|data scientist|data engineer|analytics engineer|quantitative|rust engineer'
                   r'|golang engineer|distributed systems engineer|application engineer|mobile engineer|ios engineer'
                   r'|android engineer|web developer|game developer|cloud engineer|network engineer'
                   r'|hardware engineer|cad engineer|penetration tester|bug bounty|embedded engineer)\b', title):
        rej = "REJECT"; rej_reason = "SOFTWARE_ENGINEERING_ONLY"; rej_ev = f"title: {title}"
    on_site = re.search(r'\b(on ?site only|required to be in office|must work in the office|in the office \d+ days|mandatory.*office|hybrid.*office.*required|relocation required|must relocate)\b', full)
    if on_site and not re.search(r'\b(remote|worldwide|work from home|distributed|anywhere)\b', full):
        rej = "REJECT"; rej_reason = "ON_SITE_ONLY"; rej_ev = on_site.group(0)
    c["rejection_status"] = rej
    c["rejection_reason"] = rej_reason
    c["rejection_evidence"] = rej_ev
    return c

def item_loc(c):
    loc = c.get("location") or ""
    if isinstance(loc, dict):
        loc = loc.get("name","")
    return loc or c.get("locationRestrictions") or ""

# ---------------- pipeline ----------------
def load_raw():
    recs = []
    for f in sorted(glob.glob(os.path.join(RAW, "*.json"))):
        try:
            with open(f) as fh:
                d = json.load(fh)
        except Exception as e:
            print("skip", f, e); continue
        src = d.get("source")
        for it in d.get("items", []):
            r = normalize(it)
            if r:
                r["_raw_source_file"] = os.path.basename(f)
                r["_source"] = src
                recs.append(r)
    return recs

def dedupe(recs):
    by_url = {}
    for r in recs:
        cu = canon_url(r["url"]) if r["url"] else ""
        if cu:
            by_url.setdefault(cu, []).append(r)
    unique = []
    used_url = set()
    # merge by url -> keep first, add sources
    url_records = {}
    for r in recs:
        cu = canon_url(r["url"]) if r["url"] else ""
        if cu:
            if cu in url_records:
                url_records[cu]["_all_sources"] = list(set(url_records[cu].get("_all_sources",[])+[r["_source"]]))
            else:
                url_records[cu] = r
                r["_all_sources"] = [r["_source"]]
    missing_url = [r for r in recs if not r["url"]]
    # merge missing-url by company+title
    merged = list(url_records.values())
    seen_key = {}
    for r in missing_url:
        k = hashlib.md5((LOW(r["company"])+"|"+LOW(r["title"])).encode()).hexdigest()
        if k in seen_key:
            continue
        seen_key[k]=1; merged.append(r)
    # assign ids
    for i, r in enumerate(merged):
        r["candidate_id"] = f"S1-{i+1:05d}"
        r["discovered_date"] = TODAY
        r["source_urls"] = list(dict.fromkeys([r["url"]] if r["url"] else []))
        r.setdefault("_all_sources", [r["_source"]])
        r["discovery_sources"] = r["_all_sources"]
        r["official_verification"] = "VERIFIED" if ("ashby" in r["_source"] or "greenhouse" in r["_source"] or "lever" in r["_source"]) else "AGGREGATOR_ONLY"
        r["application_url"] = r["url"]
        r["official_url"] = r["url"]
    return merged

def main():
    recs = load_raw()
    print(f"Raw normalized: {len(recs)}")
    raw_by_src = {}
    for r in recs:
        raw_by_src[r["_source"]] = raw_by_src.get(r["_source"],0)+1
    masters = []
    for r in recs:
        try:
            masters.append(classify(dict(r)))
        except Exception as e:
            print("classify err", e)
    masters = dedupe(masters)
    kept = [m for m in masters if m["rejection_status"] != "REJECT"]
    rejected = [m for m in masters if m["rejection_status"] == "REJECT"]
    review = [m for m in kept if sum(1 for f in ["no_call_classification","geography_classification",
                                                 "experience_classification","async_classification"] if m[f]=="UNKNOWN") >= 2]
    # craft final schema
    def finalize(m):
        base = m
        return base
    kept = [finalize(m) for m in kept]
    rejected = [finalize(m) for m in rejected]
    review = [finalize(m) for m in review]

    with open(os.path.join(BASE,"master_jobs.json"),"w") as f: json.dump(kept,f,ensure_ascii=False,indent=1)
    with open(os.path.join(BASE,"master_jobs.jsonl"),"w") as f:
        for m in kept: f.write(json.dumps(m,ensure_ascii=False)+"\n")
    with open(os.path.join(BASE,"rejected_jobs.json"),"w") as f: json.dump(rejected,f,ensure_ascii=False,indent=1)
    with open(os.path.join(BASE,"jobs_requiring_review.json"),"w") as f: json.dump(review,f,ensure_ascii=False,indent=1)

    src_cov = {"discovered_date":TODAY,"raw_items_per_source":raw_by_src,"raw_total":len(recs),
               "unique_total":len(masters),"kept":len(kept),"rejected":len(rejected),"review":len(review)}
    with open(os.path.join(BASE,"source_coverage.json"),"w") as f: json.dump(src_cov,f,ensure_ascii=False,indent=1)

    # summary stats for report
    from collections import Counter
    stats = {
      "role_family": Counter(m["role_family"] for m in kept),
      "geo": Counter(m["geography_classification"] for m in kept),
      "exp": Counter(m["experience_classification"] for m in kept),
      "voice": Counter(m["no_call_classification"] for m in kept),
      "async": Counter(m["async_classification"] for m in kept),
      "english": Counter(m["english_classification"] for m in kept),
      "salary": Counter(m["salary_classification"] for m in kept),
      "crypto": Counter(m["crypto_related"] for m in kept),
      "rej_reason": Counter(m["rejection_reason"] for m in rejected),
      "verification": Counter(m["official_verification"] for m in kept),
      "sources_kept": Counter(m["_source"] for m in kept),
      "top_companies": Counter(m["company"] for m in kept).most_common(40),
    }
    with open(os.path.join(BASE,"_summary.json"),"w") as f: json.dump(stats,f,ensure_ascii=False,indent=1)
    print("\n=== SUMMARY ===")
    print("raw", len(recs), "unique", len(masters), "kept", len(kept), "rejected", len(rejected), "review", len(review))
    for k,v in stats.items():
        print(k, dict(v.most_common(12)) if isinstance(v,Counter) else v)

if __name__ == "__main__":
    main()