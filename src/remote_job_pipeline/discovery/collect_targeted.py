#!/usr/bin/env python3
"""STAGE 1.7 — targeted high-precision discovery collector.
Sources: remote-first boards (evidence-focused) + AI/annotation/back-office vendor ATS.
Writes raw JSON per source under targeted_discovery/raw/."""
import json, time, os, re
import requests
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "targeted_discovery", "raw")
os.makedirs(RAW, exist_ok=True)
UA = "Mozilla/5.0 (compatible; HermesResearch/1.0; targeted-discovery)"
H = {"User-Agent": UA, "Accept": "application/json, text/html, */*"}

def nowiso(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def save(name, data, meta):
    with open(os.path.join(RAW, f"{name}.json"), "w") as f:
        json.dump({"source": name, "fetched_at": nowiso(), "meta": meta, "items": data}, f, ensure_ascii=False)
    print(f"  [saved] {name}: {len(data)} items", flush=True)

# ---- Vendor ATS slugs (annotation / data / back-office / support) ----
VENDOR_GH = ["scaleai", "labelbox", "hive", "toloka", "turing", "alt", "galaxy", "invisible"]
VENDOR_LEV = ["appen", "rws"]
VENDOR_ASH = ["spare"]

def fetch_gh(slug):
    try:
        r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true", headers=H, timeout=25)
        if r.status_code == 200:
            j = r.json()
            return [dict(x, _company=slug, _ats="greenhouse", _vendor=1) for x in j.get("jobs", [])]
    except Exception: pass
    return []
def fetch_lev(slug):
    try:
        r = requests.get(f"https://api.lever.co/v0/postings/{slug}?mode=json", headers=H, timeout=25)
        if r.status_code == 200 and isinstance(r.json(), list):
            return [dict(x, _company=slug, _ats="lever", _vendor=1) for x in r.json()]
    except Exception: pass
    return []
def fetch_ash(slug):
    try:
        r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true", headers=H, timeout=25)
        if r.status_code == 200:
            j = r.json()
            return [dict(x, _company=slug, _ats="ashby", _vendor=1) for x in j.get("jobs", [])]
    except Exception: pass
    return []

def collect_vendors():
    alljobs = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = []
        for s in VENDOR_GH: futs.append(ex.submit(fetch_gh, s))
        for s in VENDOR_LEV: futs.append(ex.submit(fetch_lev, s))
        for s in VENDOR_ASH: futs.append(ex.submit(fetch_ash, s))
        for f in as_completed(futs):
            alljobs += f.result()
    if alljobs:
        save("vendor_ats", alljobs, {"slugs": VENDOR_GH + VENDOR_LEV + VENDOR_ASH})

# ---- Boards (evidence-focused) ----
def board_remoteok():
    r = requests.get("https://remoteok.com/api", headers={"User-Agent": UA, "Accept": "application/json"}, timeout=30)
    if r.status_code == 200:
        try: j = r.json()
        except Exception: return []
        if isinstance(j, list) and j:
            start = 0
            for i, it in enumerate(j):
                if isinstance(it, dict) and 'slug' in it and 'date' in it: start = i; break
            return [dict(x, _source="remoteok") for x in j[start:] if isinstance(x, dict)]
    return []

def board_remotive():
    items = []
    for cat in ["data", "customer-support", "crypto", "product", "sales"]:
        try:
            j = requests.get("https://remotive.com/api/remote-jobs", headers=H, timeout=30,
                             params={"limit": 200, "category": cat}).json()
            items += [dict(x, _source="remotive", _cat=cat) for x in j.get("jobs", [])]
        except Exception: pass
        time.sleep(0.8)
    # dedupe by url
    seen=set(); out=[]
    for x in items:
        u=x.get("url","")
        if u in seen: continue
        seen.add(u); out.append(x)
    return out

def board_himalayas():
    items=[]; seen=set()
    queries = ["worldwide","anywhere","no phone","no calls","email support","ticket support","entry level",
               "junior","evaluator","annotator","content reviewer","moderation","operations associate",
               "manual QA","data entry","asynchronous","customer support"]
    for q in queries:
        try:
            j = requests.get("https://himalayas.app/jobs/api", headers=H, timeout=20, params={"search": q}).json()
            for x in j.get("jobs", []):
                key = x.get("guid") or (str(x.get("companyName",""))+"|"+str(x.get("title","")))
                if key in seen: continue
                seen.add(key); x["_source"]="himalayas"; x["_q"]=q; items.append(x)
        except Exception: pass
        time.sleep(0.6)
    return items

def board_weworkremotely():
    import xml.etree.ElementTree as ET
    items=[]
    cats=["remote-other-jobs","remote-customer-support-jobs","remote-customer-success-jobs","remote-data-jobs"]
    for c in cats:
        try:
            r = requests.get(f"https://weworkremotely.com/categories/{c}.rss", headers=H, timeout=20, allow_redirects=True)
            if r.status_code != 200: continue
            root = ET.fromstring(r.content)
            for it in root.findall(".//item"):
                comp = it.findtext(".//{http://weworkremotely.com}company","") or ""
                items.append({"title": it.findtext("title",""), "url": it.findtext("link",""),
                              "description": it.findtext("description","") or "", "company": comp,
                              "location": it.findtext("location",""), "_source":"weworkremotely", "_cat":c})
        except Exception: pass
        time.sleep(0.6)
    return items

def collect_boards():
    for name, fn in [("board_remoteok", board_remoteok), ("board_remotive", board_remotive),
                     ("board_himalayas", board_himalayas), ("board_weworkremotely", board_weworkremotely)]:
        try:
            it = fn()
            if it: save(name, it, {"queries": "evidence-phrase/category"})
        except Exception as e:
            print(f"  [{name}] FAILED {type(e).__name__}", flush=True)
        time.sleep(0.8)

if __name__ == "__main__":
    print("COLLECT VENDORS"); collect_vendors()
    print("COLLECT BOARDS"); collect_boards()
    print("done")