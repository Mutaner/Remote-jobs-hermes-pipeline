#!/usr/bin/env python3
"""STAGE 1.7 — process targeted raw into master, high-potential, rejected; dedup vs existing."""
import json, os, re, glob, sys, hashlib

BASE = os.path.dirname(os.path.abspath(__file__))
TD = os.path.join(BASE, "targeted_discovery")
sys.path.insert(0, BASE)
import repair_stage15 as R  # reuse evidence classifiers

LOW = lambda s: (s or "").lower()
def clean(s):
    s = re.sub(r'<[^>]+>', ' ', s or "")
    return re.sub(r'\s+', ' ', s).strip()
def canon(u):
    if not u: return ""
    u = re.sub(r'^https?://', '', str(u)).strip().rstrip('/')
    u = re.sub(r'^www\.', '', u); u = re.sub(r'[#?].*$', '', u)
    return u

def _s(v):
    if isinstance(v, dict): v = v.get("name") or v.get("title") or v.get("value") or ""
    if isinstance(v, list): v = ", ".join(_s(x) for x in v)
    return "" if v is None else v

def normalize(item):
    src = item.get("_source") or item.get("_ats") or item.get("_company") or "unknown"
    company = clean(_s(item.get("company") or item.get("companyName") or item.get("_company") or ""))
    title = clean(_s(item.get("title") or item.get("text") or item.get("name") or ""))
    url = _s(item.get("absolute_url") or item.get("url") or item.get("applicationLink")
             or item.get("hostedUrl") or item.get("apply_url") or "")
    loc = _s(item.get("location")); restr = item.get("locationRestrictions")
    if isinstance(restr, list): restr = ", ".join(str(x) for x in restr)
    desc = clean(_s(item.get("content") or item.get("description") or item.get("descriptionPlain") or ""))
    comp = _s(item.get("compensation") or item.get("salary"))
    return {"_source": src, "company": company or "UNKNOWN_COMPANY", "title": title, "url": url,
            "location": clean(loc), "locationRestrictions": _s(restr), "description": desc,
            "employment_type": _s(item.get("employment_type") or item.get("employmentType") or item.get("type")),
            "salary": comp, "job_id": _s(item.get("id") or item.get("guid") or item.get("jobId")),
            "posted_date": _s(item.get("updated_at") or item.get("pubDate") or item.get("date")),
            "crypto_related": False}

def classify(r):
    title = str(r["title"] or ""); desc = clean(r["description"] or "")
    loc = r["location"]; restr = r.get("locationRestrictions") or ""
    # experience / geography / voice / phone / meeting / async / english / workflow / current
    exp, exp_ev = R.refine_experience(title, desc)
    geo, geo_ev = R.refine_geography(loc, restr, desc)
    nv, nv_ev = R.refine_no_voice(desc)
    ph, ph_ev = R.refine_phone(desc)
    mt, mt_ev = R.refine_meeting(desc)
    ay, ay_ev = R.refine_async(desc)
    en, en_ev = R.refine_english(desc)
    acts = R.workflow_actions(desc)
    wp = R.workflow_pattern(title, "UNKNOWN", acts, desc)
    acc = R.accessibility(exp, wp, title, desc)
    cs, cs_ev = R.current_status(r["_source"], r["posted_date"])
    full = desc + " " + title
    crypto = bool(re.search(r'\b(crypto|blockchain|web3|defi|stablecoin|bitcoin|ethereum|solana|token|wallet|usdt|usdc|exchange|cryptocurrency|nft)\b', full, re.I))
    r.update({
        "experience_classification": exp, "experience_evidence": exp_ev,
        "geography_classification": geo, "geography_evidence": geo_ev,
        "no_voice_classification": nv, "no_voice_evidence": nv_ev,
        "phone_status": ph, "phone_evidence": ph_ev,
        "meeting_status": mt, "meeting_evidence": mt_ev,
        "async_classification": ay, "async_evidence": ay_ev,
        "english_classification": en, "english_evidence": en_ev,
        "workflow_actions": acts, "workflow_pattern": wp,
        "candidate_accessibility": acc,
        "current_status": cs, "current_status_evidence": cs_ev,
        "crypto_related": crypto,
    })
    # ---- 7 high-potential dimensions (strong signals) ----
    dims = {}
    dims["worldwide_anywhere"] = geo in ("WORLDWIDE", "ANYWHERE_REMOTE", "GLOBAL_REMOTE") or bool(
        re.search(r'\b(worldwide|anywhere in the world|work from anywhere|global contractor|global remote|anywhere)\b', desc, re.I))
    dims["entry_no_exp"] = exp in ("NO_EXPERIENCE_REQUIRED", "ENTRY_ACCESSIBLE") or bool(
        re.search(r'\b(no experience|entry[- ]level|junior|graduate|trainee|intern|training provided|no prior experience)\b', full, re.I))
    dims["no_phone_calls"] = nv == "NO_VOICE_EXPLICIT" or ph == "NO_PHONE_EXPLICIT" or bool(
        re.search(r'\b(no phone|no calls|no calling|no voice|email only|email and ticket|ticket only|chat only|written only|written communication only|text[- ]based|non[- ]voice|no phone calls)\b', desc, re.I))
    dims["written_ticket"] = bool(re.search(r'\b(ticket|zendesk|intercom|email support|chat support|written|help desk|service desk|ticketing|inbox|email and ticket|email only|written communication)\b', desc, re.I)) or wp in ("WRITTEN_SUPPORT",)
    dims["async_no_meetings"] = ay in ("ASYNC_EXPLICIT", "ASYNC_LIKELY") or mt == "NO_MANDATORY_MEETINGS_EXPLICIT" or bool(
        re.search(r'\b(asynchronous|async|no meetings|no recurring meetings|work asynchronously|no meetings required)\b', desc, re.I))
    dims["english"] = en in ("ENGLISH_CONFIRMED", "ENGLISH_LIKELY")
    dims["computer_work"] = wp != "UNKNOWN"
    r["signal_dimensions"] = dims
    r["strong_signal_count"] = sum(1 for v in dims.values() if v)
    # high-potential pre-filter: >=3 strong dimensions AND not an obvious non-target
    NON_TARGET = re.compile(r'\b(warehouse|forklift|delivery driver|inventory associate|security service technician|'
                            r'service technician|account manager|account executive|sales development|recruit\w*|'
                            r'forward deployed (?:engineer|research scientist|territory)|deployment lead|'
                            r'machine learning engineer|data scientist|software engineer|backend engineer|'
                            r'devops engineer|security engineer|game developer|warehouse|stock|cashier|'
                            r'barista|kitchen|warehouse|voice recording|audio recording|voice specialist|'
                            r'audio annotation|transcription|voice actor|voice artist|recording specialist)\b', re.I)
    r["high_potential"] = (r["strong_signal_count"] >= 3
                           and not NON_TARGET.search(title)
                           and not NON_TARGET.search(desc)
                           and nv != "VOICE_EXPLICIT")
    return r

def main():
    # load existing universe for dedup
    ex = json.load(open(os.path.join(TD, "_existing_universe.json")))
    ex_urls = set(ex["urls"])
    ex_ct = {(k[0], k[1]) for k in ex["ct_keys"]}

    raw_all = []
    for f in glob.glob(os.path.join(TD, "raw", "*.json")):
        try: d = json.load(open(f))
        except Exception: continue
        for it in d.get("items", []):
            n = normalize(it)
            if n and (n["title"] or n["url"]):
                raw_all.append(n)
    print("raw normalized:", len(raw_all))

    processed = [classify(r) for r in raw_all]

    # dedup within + against existing
    by_url = {}; order = []
    ct_seen = {}
    for r in processed:
        u = canon(r["url"])
        if u:
            cu = u
            if cu in ex_urls: 
                r["_exists"] = True
            if cu in by_url: continue
            by_url[cu] = r; order.append(r)
        else:
            k = (LOW(r["company"]), LOW(r["title"]))
            if k in ex_ct: r["_exists"] = True
            kk = hashlib.md5((k[0]+"|"+k[1]+"|"+LOW(r["location"])).encode()).hexdigest()[:16]
            if kk in by_url: continue
            by_url[kk]=r; order.append(r)
    masters = [r for r in order if not r.get("_exists")]
    dup = [r for r in order if r.get("_exists")]

    rejected = [r for r in masters if R.hard_reject(r["title"], r["description"], r["location"])[0] == "TRUE_REJECT"]
    kept = [r for r in masters if R.hard_reject(r["title"], r["description"], r["location"])[0] != "TRUE_REJECT"]
    high = [r for r in kept if r["high_potential"]]
    for i, r in enumerate(kept): r["candidate_id"] = f"T17-{i+1:05d}"
    for i, r in enumerate(dup): r["candidate_id"] = f"T17D-{i+1:05d}"

    def dump(name, lst):
        with open(os.path.join(TD, name + ".json"), "w") as f: json.dump(lst, f, ensure_ascii=False, indent=1)
        if name in ("targeted_master_jobs", "merged_stage1_7_candidates"):
            with open(os.path.join(TD, name + ".jsonl"), "w") as f:
                for x in lst: f.write(json.dumps(x, ensure_ascii=False) + "\n")
    dump("targeted_raw_jobs", processed)
    dump("targeted_master_jobs", kept)
    dump("targeted_high_potential", high)
    dump("targeted_rejected", rejected)
    dump("merged_stage1_7_candidates", kept)  # genuinely new, deduped

    sc = {
        "discovered": raw_all.__len__(), "unique_after_intra_dedup": len(order),
        "duplicates_vs_existing": len(dup), "new_master": len(kept), "high_potential": len(high),
        "rejected": len(rejected),
        "raw_by_source": {s: sum(1 for r in processed if r["_source"]==s) for s in set(r["_source"] for r in processed)},
        "source_kept": {s: sum(1 for r in kept if r["_source"]==s) for s in set(r["_source"] for r in kept)},
    }
    json.dump(sc, open(os.path.join(TD, "targeted_source_coverage.json"), "w"), ensure_ascii=False, indent=1)
    print("new master:", len(kept), "| high_potential:", len(high), "| rejected:", len(rejected),
          "| dups vs existing:", len(dup), "| raw:", len(processed))

if __name__ == "__main__":
    main()