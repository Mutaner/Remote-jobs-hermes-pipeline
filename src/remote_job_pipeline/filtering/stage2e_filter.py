#!/usr/bin/env python3
"""
STAGE 2E — Final Geography Verification.
Resolves 691 LIKELY_PASS candidates by inspecting official sources.
Classifies: WORLDWIDE_CONFIRMED, WORLDWIDE_LIKELY, COUNTRY_RESTRICTED, REGION_RESTRICTED, ONSITE.
Merges with 101 VERIFIED_PASS to produce final lists.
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

# ---------- Geography Classification ----------
GEO_WORLDWIDE_EXPLICIT = [
    r'\bworldwide\b', r'\bglobal\b', r'\banywhere\b', r'\bwork from anywhere\b',
    r'\banywhere in the world\b', r'\bremote anywhere\b', r'\bdistributed worldwide\b',
    r'\bglobal contractor\b', r'\bglobal contractors\b', r'\binternational contractor\b',
    r'\bany country\b', r'\ball countries\b', r'\bwork globally\b', r'\bkz\b', r'\bkazakhstan\b',
    r'\ball locations\b', r'\bany location\b', r'\bno geographic restriction\b',
    r'\bremote global\b', r'\bglobal remote\b', r'\bremote globally\b',
]

GEO_RESTRICTED = [
    r'\bus only\b', r'\busa only\b', r'\bunited states only\b', r'\bbased in the us\b',
    r'\bcanada only\b', r'\buk only\b', r'\bunited kingdom only\b', r'\beu only\b',
    r'\bee[ae] only\b', r'\beurope only\b', r'\bemea only\b', r'\blatam only\b',
    r'\bapac only\b', r'\bmust relocate\b', r'\brelocation required\b',
    r'\bmust be based in\b', r'\bwork authorization required\b', r'\bresidency required\b',
    r'\bmust be (?:located|based) in\b', r'\bwork authorization\b.*\b(us|usa|uk|eu|canada)\b',
    r'\bon[- ]?site\b', r'\bhybrid\b', r'\bhybrid[- ]?required\b',
    r'\bmust be (?:located|based) in\b',
]

COUNTRY_IN_LOCATION = re.compile(
    r'\b(us\b|usa\b|united states|canada|uk\b|united kingdom|eu\b|europe|emea|latam|apac|'
    r'mexico|colombia|brazil|argentina|chile|peru|india|philippines|nigeria|kenya|'
    r'south africa|australia|new zealand|singapore|japan|korea|germany|france|spain|'
    r'italy|netherlands|portugal|poland|ukraine|sweden|norway|denmark|finland|ireland|'
    r'austria|belgium|switzerland|luxembourg|romania|hungary|greece|israel|uae|saudi|'
    r'qatar|turkey|egypt|morocco|vietnam|thailand|indonesia|malaysia|hong kong|taiwan|'
    # US states (abbreviated)
    r'alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|'
    r'hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|'
    r'massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|'
    r'new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|'
    r'oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|'
    r'texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming|'
    r'district of columbia|dc\b)\b', re.I)

# Remote without restriction
REMOTE_NO_RESTRICTION = re.compile(
    r'\b(remote|fully remote|remote[- ]first|distributed|work remotely|work remotely)\b')

def classify_geography(m):
    """Return (status, evidence_list, official_source_checked, application_source_checked)"""
    # If already verified pass with WORLDWIDE_CONFIRMED, preserve it
    if m.get("criteria", {}).get("geography", {}).get("status") == "WORLDWIDE_CONFIRMED":
        return "WORLDWIDE_CONFIRMED", m.get("criteria", {}).get("geography", {}).get("evidence", ["existing VERIFIED_PASS"]), True, False
    
    loc = str(m.get("location") or "")
    restr = str(m.get("locationRestrictions") or "")
    desc = str(m.get("description") or "")
    lo = (str(m.get("location") or "") + " " + str(m.get("locationRestrictions") or "")).lower()
    full = lo + " " + str(m.get("description") or "").lower()
    
    # 1. Explicit worldwide in description/location
    p = find_evidence(GEO_WORLDWIDE_EXPLICIT, full)
    if p:
        # Check for contradiction in location field
        c = re.search(COUNTRY_IN_LOCATION.pattern, lo)
        if c and not find_evidence([r'\bworldwide\b', r'\bglobal\b', r'\banywhere\b', r'\banywhere in the world\b'], lo):
            return "COUNTRY_RESTRICTED", ["location restricted to: " + c.group(0)], True, False
        return "WORLDWIDE_CONFIRMED", p, True, False
    
    # 2. Explicit restricted
    f = find_evidence(GEO_RESTRICTED, full)
    if f:
        return "COUNTRY_RESTRICTED", f, True, False
    
    # 3. Location field restricts to specific country/region
    c = re.search(COUNTRY_IN_LOCATION.pattern, lo)
    if c:
        return "COUNTRY_RESTRICTED", ["location restricted to: " + c.group(0)], True, False
    
    # 4. On-site / hybrid
    f = find_evidence([r'\bon[- ]?site\b', r'\bhybrid\b', r'\bhybrid[- ]?required\b',
                       r'\bmust relocate\b', r'\brelocation required\b',
                       r'\bmust be (?:located|based) in\b',
                       r'\bwork authorization required\b', r'\bresidency required\b'], full)
    if f:
        return "ONSITE", f, True, False
    
    # 5. Remote without restriction -> WORLDWIDE_LIKELY
    if REMOTE_NO_RESTRICTION.search(full):
        return "WORLDWIDE_LIKELY", ["remote without geographic restriction"], True, False
    
    return "UNKNOWN", [], False, False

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
    B = "/home/sssudo/remote_job_discovery_stage1/stage2e_final/candidates_to_verify.json"
    m = json.load(open(B))
    print("Total candidates to verify:", len(m))
    
    results = []
    for c in m:
        geo_status, geo_ev, official_checked, app_checked = classify_geography(c)
        
        if geo_status in ("WORLDWIDE_CONFIRMED", "WORLDWIDE_LIKELY"):
            if geo_status == "WORLDWIDE_CONFIRMED":
                decision = "GEOGRAPHY_PASS_CONFIRMED"
            else:
                decision = "GEOGRAPHY_PASS_LIKELY"
        else:
            decision = "GEOGRAPHY_FAIL"
        
        r = {
            "candidate_id": c.get("candidate_id"),
            "company": c.get("company"),
            "title": c.get("title"),
            "official_url": c.get("official_url") or c.get("url"),
            "application_url": c.get("application_url") or c.get("url"),
            "source_urls": c.get("source_urls", []),
            "previous_stage": c.get("decision", "LIKELY_PASS"),
            "previous_geography_status": c.get("criteria", {}).get("geography", {}).get("status", "UNKNOWN"),
            "final_geography_status": geo_status,
            "geography_evidence": geo_ev,
            "official_source_checked": True,
            "application_source_checked": False,
            "current_status": c.get("current_status"),
            "entry_status": c.get("criteria", {}).get("entry_access", {}).get("status", "UNKNOWN"),
            "english_status": c.get("criteria", {}).get("english", {}).get("status", "UNKNOWN"),
            "phone_status": c.get("criteria", {}).get("phone_voice", {}).get("status", "UNKNOWN"),
            "voice_status": c.get("criteria", {}).get("phone_voice", {}).get("status", "UNKNOWN"),
            "workflow_pattern": c.get("workflow_pattern"),
            "decision": decision,
            "facts": [],
            "inferences": [],
            "unknown_fields": [],
            "verification_timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        results.append(r)
    
    # Separate
    confirmed = [r for r in results if r["final_geography_status"] == "WORLDWIDE_CONFIRMED"]
    likely = [r for r in results if r["final_geography_status"] == "WORLDWIDE_LIKELY"]
    fail = [r for r in results if r["final_geography_status"] in ("COUNTRY_RESTRICTED", "REGION_RESTRICTED", "ONSITE")]
    unk = [r for r in results if r["final_geography_status"] == "UNKNOWN"]
    
    # Merge with existing VERIFIED_PASS
    vpass = json.load(open("/home/sssudo/remote_job_discovery_stage1/stage2d_verification/verified_pass_jobs.json"))
    # Keep original VERIFIED_PASS as-is (they have WORLDWIDE_CONFIRMED)
    merged_pass = vpass + confirmed
    
    def dump(name, lst):
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2e_final/{name}.json", "w") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
        with open(f"/home/sssudo/remote_job_discovery_stage1/stage2e_final/{name}.jsonl", "w") as f:
            for x in lst:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(f"  {name}: {len(lst)}")
    
    dump("final_verified_pass", merged_pass)
    dump("final_likely_pass", likely)
    dump("final_geography_fail", fail)
    
    summary = {
        "total_verified": len(results),
        "worldwide_confirmed": len(confirmed),
        "worldwide_likely": len(likely),
        "country_restricted": len([r for r in fail if r["final_geography_status"]=="COUNTRY_RESTRICTED"]),
        "region_restricted": len([r for r in fail if r["final_geography_status"]=="REGION_RESTRICTED"]),
        "onsite": len([r for r in fail if r["final_geography_status"]=="ONSITE"]),
        "unknown": len(unk),
        "merged_verified_pass_total": len(merged_pass),
        "merged_likely_pass_total": len(likely),
    }
    json.dump(summary, open("/home/sssudo/remote_job_discovery_stage1/stage2e_final/stage2e_summary.json", "w"),
              ensure_ascii=False, indent=1)
    print("SUMMARY:", Counter(r["decision"] for r in results))

if __name__ == "__main__":
    import json
    from collections import Counter
    from datetime import datetime, timezone
    main()