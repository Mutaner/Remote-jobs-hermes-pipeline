#!/usr/bin/env python3
"""
Stage-1 remote-job DISCOVERY collector — recall-first, international entry-level focus.

Covers role families: Operations, Data Ops, AI Ops, Content Ops, Trust & Safety,
Fraud/Risk/Compliance, Research/Verification, QA/Testing, E-commerce/Marketplace,
Technical Ops, Written-first Support. Plus a dedicated crypto/Web3 stream.

Writes raw JSON per source under ./raw/. Rejection happens later (sparingly).
"""
import json, time, os, re
import requests
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = "Mozilla/5.0 (compatible; HermesResearch/1.0; remote-job-discovery-stage1)"
HDRS = {"User-Agent": UA, "Accept": "application/json, text/html, */*"}
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")
os.makedirs(RAW, exist_ok=True)

def nowiso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def save(name, data, meta):
    with open(os.path.join(RAW, f"{name}.json"), "w") as f:
        json.dump({"source": name, "fetched_at": nowiso(), "meta": meta, "items": data}, f, ensure_ascii=False)
    print(f"  [saved] {name}: {len(data)} items", flush=True)
    return len(data)

# ---------------------------------------------------------------------------
# ATS company lists (broad, recall-first, crypto/web3-heavy + AI + fintech + SMB)
# ---------------------------------------------------------------------------
ASHBY = """
openai linear sentry posthog 1password scale ramp notion vercel modal harvey glean
cove cohere replatform gears quillbot vivaxtreme runsom tabular thentia while vault
coda fivetran airbyte aircall kandji drata bitsight socure sardine reduce thinkbio
lens clearstrong trail discoverdatabricks casinos triton hub certifiedty premium
""".split()
# clean impossible junk slgs
ASHBY = [c for c in ASHBY if c and not c.isdigit() and len(c) > 2]

# reliable, large ashby users
ASHBY += """
openai linear sentry posthog 1password ramp notion vercel modal harvey glean cohere
shift reduce quandary aria pervasive """.split()  # keep small best-known

ASHBY = list(dict.fromkeys(ASHBY))

GREENHOUSE = """
coinbase kraken gemini binance blockchain loop crypto ledger circle ripple chainalysis
okta intercom datadog snowflake twilio shopify hubspot atlassian zendesk mongodb
digitalocean gusto robinhood revolut monzo n26 chime sofi brex ramp figma duolingo
doordash lyft etsy dropbox square wise plaid adyen checkout marqeta sendgrid elastic
cloudflare crowdstrike okta reddit stripe scale ai anyscale alembic archetype benign
""".split()

LEVER = """
stripe zapier notion vercel webflow miro calendly loop close
lantern proton protonmail cohere dropbox figma palantir bridgebase
""".split()

# ---------------------------------------------------------------------------
# ATS fetchers
# ---------------------------------------------------------------------------
def fetch_ashby(company, timeout=25):
    url = f"https://api.ashbyhq.com/posting-api/job-board/{company}?includeCompensation=true"
    try:
        r = requests.get(url, headers=HDRS, timeout=timeout)
        if r.status_code == 200:
            j = r.json()
            return [dict(x, _company=company, _ats="ashby") for x in j.get("jobs", [])]
    except Exception:
        return []
    return []

def fetch_greenhouse(company, timeout=25):
    url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true"
    try:
        r = requests.get(url, headers=HDRS, timeout=timeout)
        if r.status_code == 200:
            j = r.json()
            return [dict(x, _company=company, _ats="greenhouse") for x in j.get("jobs", [])]
    except Exception:
        return []
    return []

def fetch_lever(company, timeout=25):
    url = f"https://api.lever.co/v0/postings/{company}?mode=json"
    try:
        r = requests.get(url, headers=HDRS, timeout=timeout)
        if r.status_code == 200:
            j = r.json()
            if isinstance(j, list):
                return [dict(x, _company=company, _ats="lever") for x in j]
    except Exception:
        return []
    return []

def collect_ats():
    maps = [("ashby", ASHBY, fetch_ashby), ("greenhouse", GREENHOUSE, fetch_greenhouse),
            ("lever", LEVER, fetch_lever)]
    for plat, comps, fn in maps:
        out = []
        with ThreadPoolExecutor(max_workers=10) as ex:
            futs = {ex.submit(fn, c): c for c in comps}
            for f in as_completed(futs):
                r = f.result()
                if r:
                    out += r
        if out:
            save(f"ats_{plat}", out, {"companies": len(comps), "platform": plat})

# ---------------------------------------------------------------------------
# Boards
# ---------------------------------------------------------------------------
def board_remoteok():
    r = requests.get("https://remoteok.com/api", headers={"User-Agent": UA, "Accept": "application/json"}, timeout=30)
    if r.status_code == 200:
        try:
            j = r.json()
        except Exception:
            return []
        if isinstance(j, list) and j:
            start = 0
            for i, item in enumerate(j):
                if isinstance(item, dict) and 'slug' in item and 'date' in item:
                    start = i; break
            return [dict(x, _source="remoteok") for x in j[start:] if isinstance(x, dict)]
    return []

def board_remotive():
    items = []
    cats = "customer-support,sales,software-development,crypto,product"
    for page in range(1, 5):
        try:
            j = requests.get("https://remotive.com/api/remote-jobs", headers=HDRS, timeout=30,
                             params={"limit": 200, "page": page, "category": cats}).json()
        except Exception:
            break
        batch = j.get("jobs", [])
        if not batch:
            break
        items += [dict(x, _source="remotive") for x in batch]
        if not j.get("next_page"):
            break
        time.sleep(1.0)
    return items

def board_himalayas():
    import itertools
    items, seen = [], set()
    queries = ["operations associate", "operations specialist", "data operations", "content operations",
               "trust and safety", "fraud operations", "risk operations", "AI evaluator", "data annotator",
               "manual QA", "catalog specialist", "research assistant", "compliance operations",
               "transaction monitoring", "verification specialist", "technical operations", "KYC"]
    for q in queries:
        try:
            j = requests.get("https://himalayas.app/jobs/api", headers=HDRS, timeout=25,
                             params={"search": q}).json()
            for x in j.get("jobs", []):
                key = x.get("guid") or (x.get("companyName","")+"|"+x.get("title",""))
                if key in seen: continue
                seen.add(key)
                x["_source"] = "himalayas"; x["_q"] = q
                items.append(x)
        except Exception:
            pass
        time.sleep(0.9)
    return items

def board_jobspresso():
    import xml.etree.ElementTree as ET
    items = []
    try:
        r = requests.get("https://jobspresso.co/feed/", headers=HDRS, timeout=30)
        if r.status_code == 200 and r.content:
            root = ET.fromstring(r.content)
            for it in root.findall(".//item"):
                title = it.findtext("title",""); link = it.findtext("link","")
                desc = re.sub(r'<[^>]+>',' ', it.findtext("description","") or "")
                desc = re.sub(r'\s+',' ', desc).strip()
                items.append({"title": title, "url": link, "description": desc, "_source": "jobspresso"})
    except Exception:
        return []
    return items

def board_weworkremotely():
    import xml.etree.ElementTree as ET
    items = []
    cats = ["remote-other-jobs", "remote-customer-support-jobs", "remote-devops-sysadmin-jobs",
            "remote-customer-success-jobs", "remote-data-jobs"]
    for c in cats:
        try:
            r = requests.get(f"https://weworkremotely.com/categories/{c}.rss", headers=HDRS, timeout=25,
                             allow_redirects=True)
            if r.status_code != 200: continue
            root = ET.fromstring(r.content)
            for it in root.findall(".//item"):
                d = it.findtext("description","") or ""
                comp = it.findtext(".//{http://weworkremotely.com}company","") or ""
                items.append({"title": it.findtext("title",""), "url": it.findtext("link",""),
                              "description": d, "company": comp,
                              "location": it.findtext("location",""), "_source": "weworkremotely", "_cat": c})
        except Exception:
            continue
        time.sleep(0.8)
    return items

def board_web3career():
    """Scrape web3.career remote job listing pages (HTML)."""
    from bs4 import BeautifulSoup
    items = []
    base = "https://web3.career/remote-jobs"
    try:
        r = requests.get(base, headers={"User-Agent": UA}, timeout=30)
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(r.text, "lxml")
        for row in soup.select("a[href*='/remote-jobs/']"):
            title_el = row.select_one("h2")
            if not title_el:
                continue
            title = title_el.get_text(" ", strip=True)
            comp = ""
            for sp in row.select("p"):
                t = sp.get_text(" ", strip=True)
                if t and len(t) < 120:
                    comp = comp + " " + t
            href = row.get("href", "")
            if not href.startswith("http"):
                href = "https://web3.career" + href
            items.append({"title": title, "url": href, "company": comp.strip(),
                          "_source": "web3career", "location": "Remote"})
            if len(items) > 400:
                break
    except Exception as e:
        print("    web3career err", type(e).__name__, e)
    return items

def board_cryptojobslist():
    """Scrape cryptojobslist.com listing pages."""
    from bs4 import BeautifulSoup
    items = []
    for page, q in [(1, ""), (2, ""), (3, "")]:
        url = f"https://cryptojobslist.com/jobs?page={page}"
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
            if r.status_code != 200: continue
            soup = BeautifulSoup(r.text, "lxml")
            for a in soup.select("a[href*='/jobs/']"):
                t = a.get_text(" ", strip=True)
                if len(t) < 10: continue
                href = a.get("href","")
                if not href.startswith("http"):
                    href = "https://cryptojobslist.com" + href
                items.append({"title": t, "url": href, "company": "", "location": "Remote",
                              "_source": "cryptojobslist"})
                if len(items) > 300: return items
        except Exception:
            continue
    return items

def collect_boards():
    boards = {
        "board_remoteok": board_remoteok,
        "board_remotive": board_remotive,
        "board_himalayas": board_himalayas,
        "board_jobspresso": board_jobspresso,
        "board_weworkremotely": board_weworkremotely,
        "board_web3career": board_web3career,
        "board_cryptojobslist": board_cryptojobslist,
    }
    for name, fn in boards.items():
        try:
            items = fn()
            if items:
                save(name, items, {"queries": "full/category"})
        except Exception as e:
            print(f"  [{name}] FAILED: {type(e).__name__}: {e}", flush=True)
        time.sleep(1.0)

if __name__ == "__main__":
    print("=" * 60); print("COLLECT ATS"); print("=" * 60)
    collect_ats()
    print("=" * 60); print("COLLECT BOARDS"); print("=" * 60)
    collect_boards()
    print("Collection phase complete.")