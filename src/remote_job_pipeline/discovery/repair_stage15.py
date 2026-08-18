#!/usr/bin/env python3
"""
STAGE 1.5 — Recall recovery, audit, and dataset repair.
Audits existing remote-job dataset; recovers false negatives; repairs
classifications (experience, geography, no-voice/phone/meeting, async, english,
workflow, accessibility, current-status); re-deduplicates; produces repaired
outputs. Original files are NOT modified.
"""
import json, os, re, glob, hashlib
from datetime import datetime, timezone
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
LOW = lambda s: (s or "").lower()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def clean(s):
    s = re.sub(r'<[^>]+>', ' ', s or "")
    return re.sub(r'\s+', ' ', s).strip()

def canon_url(u):
    u = (u or "").strip()
    u = re.sub(r'^https?://', '//', u)
    u = re.sub(r'^//(www\.)?', '//', u)
    u = re.sub(r'[#?].*$', '', u).rstrip('/')
    return u

def find_evidence(patterns, text):
    """Return list of distinct matched evidence snippets."""
    out = []
    for p in patterns:
        m = re.search(p, text)
        if m:
            snip = clean(m.group(0))
            if snip and snip not in out:
                out.append(snip)
    return out

SR = r"(\d{1,2})\+?\s*(?:years?|yrs)"

# ---------------------------------------------------------------------------
# TASK 2 — EXPERIENCE
# ---------------------------------------------------------------------------
SENIOR_TITLE = re.compile(r'\b(senior|lead|staff|principal|director|chief|head of|head,?|vp\b|vice president|cto|cfo|coo|cmo)\b')
EXPLICIT_NOEXP = re.compile(r'\b(no (?:prior |previous )?experience (?:required|necessary|needed)?|no experience necessary|no prior experience|zero experience|no previous experience|does not require.*experience)\b', re.I)
ENTRY_WORDS = re.compile(r'\b(entry[- ]level|recent graduate|fresh graduate|junior|graduate|trainee|associate|inter(n|nship)|0[- ]?1 year|0 to 1 year|1 year|starting position|no 2\+|early[- ]career)\b', re.I)
REQ_QUAL = re.compile(r'\b(required|must have|minimum|at least|necessary|essential|must possess|required to have|you (?:must|need)|mandatory)\b', re.I)
PREF_QUAL = re.compile(r'\b(preferred|preferred but not required|desired|nice to have|nice-to-have|beneficial|a plus|a plus|advantage|ideal(?: candidate)? has|plus\.?|is a plus|welcome)\b', re.I)
MAND_EXP = re.compile(SR + r'(?:\s*(?:of|in|relevant|professional|industry|work|hands-on) experience)?[\s\S]{0,6}?', re.I)
VAGUE_EXP = re.compile(r'\b(experience in a fast-paced|attention to detail|fast-paced environment|detail[- ]?oriented|strong attention)\b', re.I)

def refine_experience(title, desc):
    t, d = LOW(title), LOW(desc)
    ev = []
    # senior by title
    if SENIOR_TITLE.search(t):
        return "SENIOR_LEVEL", [f"title:{title}"]
    # vague phrases never count as mandatory years
    # explicit no experience
    if EXPLICIT_NOEXP.search(d):
        return "NO_EXPERIENCE_REQUIRED", find_evidence([r'no (?:prior |previous )?experience[^.;]*'], d)
    # entry signal words (strong)
    em = ENTRY_WORDS.search(t + " " + d)
    if em:
        # if also mandatory years >=3 elsewhere, prefer mandatory
        years = [int(x) for x in re.findall(SR, d)]
        if years and max(years) >= 3 and REQ_QUAL.search(d):
            return "EXPERIENCE_MANDATORY", [f"title:{title}", f"years {max(years)}+ required"]
        return "ENTRY_ACCESSIBLE", [f"entry-signal:{em.group(0)}"]
    # any explicit N years
    yvals = [int(x) for x in re.findall(SR, d)]
    if yvals:
        mx = max(yvals)
        req = REQ_QUAL.search(d); pref = PREF_QUAL.search(d)
        if pref and not req:
            return "EXPERIENCE_PREFERRED", [f"{mx}+ years preferred"]
        if req:
            return "EXPERIENCE_MANDATORY", [f"{mx}+ years required"]
        # unqualified "N years" -> gate on value
        if mx >= 4:
            return "EXPERIENCE_MANDATORY", [f"{mx} years (unqualified)"]
        if mx >= 2:
            return "EXPERIENCE_PREFERRED", [f"{mx} years"]
        return "ENTRY_ACCESSIBLE", [f"~{mx} year"]
    # "experience preferred/required" without years
    reqw = re.search(r'\bexperience (?:is )?(?:required|necessary)\b', d) or re.search(r'\b(required|must have)\b.*\bexperience\b', d)
    prefw = re.search(r'\bexperience (?:is )?(?:preferred|a plus|desired|beneficial|nice to have)\b', d) or re.search(r'\b(?:level of )?experience (?:preferred|preferred but not required)\b', d)
    if prefw:
        return "EXPERIENCE_PREFERRED", ["experience preferred"]
    if reqw:
        return "EXPERIENCE_MANDATORY", ["experience required (no years)"]
    # "equivalent practical experience accepted" -> not reject
    if re.search(r'\bequivalent (practical )?experience (?:accepted|is (?:also )?(?:accepted|fine)|will be considered)\b', d):
        return "EXPERIENCE_PREFERRED", ["equivalent practical experience accepted"]
    if re.search(r'\bno (?:prior )?experience\b|\b(?:we|you)\s+will be trained\b|\btraining provided\b|\bon[- ]the[- ]job training\b', d):
        return "ENTRY_ACCESSIBLE", ["training provided / no experience"]
    return "UNKNOWN", []

# ---------------------------------------------------------------------------
# TASK 5 — GEOGRAPHY
# ---------------------------------------------------------------------------
def refine_geography(loc, restrictions, desc):
    txt = LOW(clean(loc) + " " + clean(restrictions) + " " + desc[:2500])
    geo_word = LOW(clean(loc) + " " + clean(restrictions))
    ev = []
    # ANYWHERE
    if re.search(r'\b(anywhere in the world\b|work from anywhere\b|remote anywhere\b|anywhere,? (?:globally|in the world)|from anywhere\b|100% remote.*(?:world|global)|eligible.?anywhere\b)', txt):
        return "ANYWHERE_REMOTE", ["anywhere/global-anywhere wording"]
    if re.search(r'\b(remote.?worldwide\b|worldwide remote\b|distributed (?:team )?worldwide\b)', txt):
        return "WORLDWIDE", ["worldwide remote"]
    if re.search(r'\b(worldwide\b|all over the world\b)', txt):
        return "WORLDWIDE", ["worldwide"]
    if re.search(r'\b(global contractor\b|global contractors\b|globally\b|global remote\b|remote.?global\b|work.?globally\b|global (?:team|role|company)\b)', txt):
        return "GLOBAL_REMOTE", ["global wording"]
    # region / country restrictions
    for pat, label in [(r'\b(europe only|based in europe|european union|eu only|europe[- ]based|within europe)\b','EU_ONLY'),
                       (r'\b(emea only|emea[- ]based|within emea|based in emea)\b','EMEA_ONLY'),
                       (r'\b(latam only|latam[- ]based|latin america only|based in latam)\b','LATAM_ONLY'),
                       (r'\b(apac only|apac[- ]based|within apac|based in apac|asia[- ]pacific only)\b','APAC_ONLY'),
                       (r'\b(us only|usa only|united states only|based in the us|based in us|within the united states|us[- ]based only|work authorization)\b','US_ONLY'),
                       (r'\b(europe\b|emea\b|latam\b|apac\b|north america\b|south america\b|latin america\b|asia[- ]pacific\b|middle east\b|dach\b|benelux\b|scandinavi\w+\b|nordics\b)\b','REGION_RESTRICTED'),
                       (r'\b(uk only|based in the uk|united kingdom only|uk[- ]based|britain only)\b','UK_ONLY')]:
        m = re.search(pat, geo_word or txt)
        if m:
            return label, [m.group(0)]
    if re.search(r'\b(remote|work from home|wfh|remote[- ]first|distributed|home[- ]based|100% remote|fully remote)\b', geo_word):
        return "UNKNOWN", ["remote (no geography qualifier)"]  # REMOTE != worldwide
    if re.search(r'\b(remote|worldwide|global|distributed|anywhere)\b', txt) and not loc.strip():
        return "UNKNOWN", ["remote in description, no location qualifier"]
    return "UNKNOWN", []

KAZ_YES = {"WORLDWIDE","GLOBAL_REMOTE","ANYWHERE_REMOTE"}
def kazakhstan(geo):
    if geo in KAZ_YES: return "KAZAKHSTAN_ELIGIBLE"
    if geo in ("REMOTE",) or "UNKNOWN" in geo: return "UNKNOWN"
    return "NOT_KAZAKHSTAN_ELIGIBLE"

# ---------------------------------------------------------------------------
# TASK 6 — NO-VOICE / PHONE / MEETING
# ---------------------------------------------------------------------------
def refine_no_voice(desc):
    d = LOW(desc)
    strong_pos = [r'no phone', r'no calls', r'no phone calls', r'no calling', r'non[- ]voice', r'nonvoice',
                  r'written[- ]only', r'email[- ]and[- ]ticket', r'email and ticket', r'chat and tickets',
                  r'email or ticket', r'text[- ]based', r'no call[sed]* required', r'written[- ]first']
    strong_neg = [r'phone support', r'inbound call', r'outbound call', r'call center', r'call[- ]centre',
                  r'take calls', r'answer (?:the )?phone', r'voice support', r'phone queue', r'cold calls?',
                  r'over the phone', r'phone[- ]based', r'primarily phone', r'must make calls', r'makes sales calls',
                  r'customer calls?', r'phone shift']
    likeneg = [r'\b(support|success|help)\b[^.;]{0,40}\b(calls?|phone)\b', r'\b(calls?|phone)\b[^.;]{0,40}\b(support|success)\b',
               r'incoming calls?', r'handle calls?', r'live chat', r'voice']
    em = find_evidence(strong_pos, d)
    ev_neg = find_evidence(strong_neg, d)
    if em:
        return "NO_VOICE_EXPLICIT", em
    if ev_neg:
        return "VOICE_EXPLICIT", ev_neg
    written_first = any(re.search(p, d) for p in [r'\b(email|ticket|chat|written|documentation|zendesk|intercom|slack)\b',
                                                  r'\bticket[- ]based\b', r'\bwritten communication\b', r'\btext[- ]based\b'])
    if written_first:
        lev = "WRITTEN_FIRST"
        if any(re.search(p, d) for p in likeneg):
            return "WRITTEN_FIRST", ["written/ticketed communication present (calls uncertain)"]
        return "WRITTEN_FIRST", ["written/ticketed communication present"]
    if any(re.search(p, d) for p in likeneg):
        return "VOICE_LIKELY_REQUIRED", ["call/chat signals present"]
    return "UNKNOWN", []

def refine_phone(desc):
    d = LOW(desc)
    if re.search(r'\b(no phone|non[- ]voice|no calls|no phone calls|written[- ]only|email and ticket|text[- ]based)\b', d):
        return "NO_PHONE_EXPLICIT", ["no-phone wording"]
    if re.search(r'\b(phone support|inbound call|outbound call|call center|take calls|answer phone|voice support|phone[- ]based|must make calls|cold call)\b', d):
        return "PHONE_EXPLICITLY_REQUIRED", ["phone/call wording"]
    return "PHONE_UNCLEAR", []

def refine_meeting(desc):
    d = LOW(desc)
    if re.search(r'\b(no (?:mandatory )?meetings|no meetings|meetings (?:are )?optional|minimal meetings|meetings optional|asynchronous|async|async[- ]first|no calls|independent work)\b', d):
        return "NO_MANDATORY_MEETINGS_EXPLICIT", ["async/no-mandatory-meetings wording"]
    if re.search(r'\b(daily (?:standup|meetings?|sync)|mandatory meetings|required (?:to attend|meetings)|weekly (?:meeting|sync)|stand.?up\b|frequent meetings|video calls?\b)\b', d):
        return "MEETINGS_REQUIRED", ["meetings/standup wording"]
    if re.search(r'\b(meet(?:ings|ing)?s? with the team|team (?:meeting|sync)|1:1|one[- ]on[- ]one|sync\b)\b', d):
        return "MEETING_FREQUENCY_UNCLEAR", ["meetings mentioned, frequency/optionality unclear"]
    return "UNKNOWN", []

# ---------------------------------------------------------------------------
# ASYNC
# ---------------------------------------------------------------------------
def refine_async(desc):
    d = LOW(desc)
    if re.search(r'\basynchronous|work asynchronously|\bno meetings\b|\bno calls\b|\bown (?:schedule|pace|timing)\b|\bflexible hours\b|\basync[- ]first\b', d):
        return "ASYNC_EXPLICIT", ["asynchronous/self-paced wording"]
    if re.search(r'\b(real[- ]time\b|live chat\b|immediate (?:response|reply)|on[- ]call\b|24/7\b|shift work\b|simultaneous|must respond (?:immediately|right away))\b', d):
        return "SYNC_EXPLICIT", ["real-time/on-call/live wording"]
    if re.search(r'\b(ticket[- ]based|queue[- ]based|case[- ]based|independent work|self[- ]directed|documented processes|written processes|workflow\b)\b', d):
        return "ASYNC_LIKELY", ["queue/independent workflow signals"]
    if re.search(r'\b(daily standup|daily meetings|frequent meetings|collaborative real[- ]time|heavy collaboration|immediate)\b', d):
        return "SYNC_LIKELY", ["meetings/collaboration signals"]
    return "UNKNOWN", []

# ---------------------------------------------------------------------------
# ENGLISH
# ---------------------------------------------------------------------------
def refine_english(desc):
    d = LOW(desc)
    if re.search(r'\b(fluent (?:in )?english|english (?:fluency|proficiency|fluent|required|is required|must be fluent|working language)|proficient in english|native[- ]level english|excellent english)\b', d):
        return "ENGLISH_CONFIRMED", ["explicit english requirement"]
    other = [l for l in re.findall(r'\b(speaking?\s+of\s+|fluent in |fluent (?:in|in) )([a-z]{2,15})\b', d) if l[1] not in ("english","eng")]
    if other:
        mand = re.search(r'\b(must speak|required.*fluent|mandatory.*language|fluently in)\b', d)
        if mand:
            return "OTHER_LANGUAGE_REQUIRED", ["mandatory other language: "+other[0][1]]
        return "ENGLISH_LIKELY", ["translated/other-language mentions present"]
    return "ENGLISH_LIKELY", ["English description"]

# ---------------------------------------------------------------------------
# TASK 8 — WORKFLOW
# ---------------------------------------------------------------------------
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
    (r'\bscan\w*', 'scan'), (r'\bnote\w* (?:on|in|in )', 'note-taking'),
    (r'\bsummariz\w*', 'summarize'), (r'\bquery\b', 'query'), (r'\bmatch\w*', 'match'),
]
def workflow_actions(desc):
    d = LOW(desc)
    acts = []
    # verb+object windows
    for pat, label in ACTION_PATTERNS:
        if re.search(pat, d) and label not in acts:
            acts.append(label)
    # richer verb+object phrases
    for v in ["review","verify","process","classify","validate","investigate","moderate","reconcile",
              "monitor","update","document","check","research","test","categorize","audit","label",
              "annotate","resolve","triage","configure","maintain","handle","respond","enter"]:
        m = re.search(r'\b'+v+r'[a-z]*\s+(?:the\s+|user\s+|customer\s+|transaction\s+|account\s+|case\s+|ticket\s+|data\s+|content\s+|document\s+|dispute\s+|records\s+|request\s+|queue\s+)?([a-z]{2,30}\b)', d)
        if m and re.search(r'\b'+v+r'\b', d):
            pass
    return acts

def workflow_pattern(title, fam, acts, desc):
    d = LOW(desc); t = LOW(title); a = set(acts)
    # weighted keyword patterns -> score candidates, pick best
    patterns = {
        "TRANSACTION_REVIEW": ["fraud","kyc","aml","sanction","dispute","chargeback","reconcil",
                               "identity verification","transaction monitoring","payment ops",
                               "card dispute","checkout review","risk review","fraud review","onboarding review"],
        "QA_TESTING": ["quality assurance","qa analyst","qa engineer","qa tester","tester","test plan",
                       "test case","test execution","manual testing","regression test","usability test",
                       "uat","functional testing","acceptance testing","release testing"],
        "CONTENT_REVIEW": ["moderat","editorial","content review","content operations","content quality",
                           "taxonomy","categoriz","metadata","content specialist","content curator","publish"],
        "WRITTEN_SUPPORT": ["ticket","zendesk","intercom","help desk","service desk","support queue",
                            "email support","chat support","ticketing","inbox","customer inbox"],
        "DATA_REVIEW": ["data entry","data annotation","annotat","data curation","data quality","data validation",
                        "data processing","data review","classif","labeling"],
        "RESEARCH_VERIFICATION": ["fact-check","due diligence","web research","verify information",
                                  "information verification","source verification","background research"],
        "CASE_REVIEW": ["case management","case review","case investigations","claim review","case analysis"],
        "MONITORING": ["incident","noc","surveillance","security monitoring","real-time monitoring","alert triage","duty manager"],
        "TECHNICAL_OPERATIONS": ["technical operations","implementation specialist","integration specialist",
                                 "configuration","deploy","saas admin","workflow automation","internal tools",
                                 "administer","technical operations associate"],
        "DOCUMENT_PROCESSING": ["documentation","transcript","written procedures","document processing","sop",
                                "records management","report writing","technical writer"],
        "CATALOG_OPERATIONS": ["catalog specialist","listing","product data","merchant","seller","marketplace ops"],
    }
    best = None; bestn = 0
    for pat, kws in patterns.items():
        n = sum(1 for k in kws if k in d or k in t)
        # minimally require the role-family-appropriate signal or workflow actions
        if n > bestn:
            best, bestn = pat, n
    if best and bestn >= 1:
        return best
    # fallback via role family / workflow actions
    if 'annotate' in a or 'label' in a: return "DATA_REVIEW"
    if 'moderate' in a: return "CONTENT_REVIEW"
    if 'test' in a or 'validate' in a: return "QA_TESTING"
    if 'reconcile' in a or 'investigate' in a: return "TRANSACTION_REVIEW"
    if 'research' in a: return "RESEARCH_VERIFICATION"
    if 'monitor' in a: return "MONITORING"
    if 'configure' in a: return "TECHNICAL_OPERATIONS"
    if 'document' in a: return "DOCUMENT_PROCESSING"
    return "UNKNOWN"

# ---------------------------------------------------------------------------
# TASK 9 — ACCESSIBILITY
# ---------------------------------------------------------------------------
def accessibility(exp, workflow_pattern, title, desc):
    if exp in ("NO_EXPERIENCE_REQUIRED","ENTRY_ACCESSIBLE"):
        return "HIGH"
    if exp == "SENIOR_LEVEL":
        return "LOW"
    if exp == "EXPERIENCE_MANDATORY":
        d = LOW(desc)
        yrs = [int(x) for x in re.findall(SR, d)]
        if yrs and max(yrs) >= 4:
            return "LOW"
        return "MEDIUM"
    if exp == "EXPERIENCE_PREFERRED":
        return "MEDIUM"
    # UNKNOWN experience but clear procedural workflow
    if workflow_pattern in ("DATA_REVIEW","QA_TESTING","DOCUMENT_PROCESSING","CATALOG_OPERATIONS","WRITTEN_SUPPORT"):
        return "HIGH"
    return "UNKNOWN"

# ---------------------------------------------------------------------------
# TASK 14 — CURRENT STATUS
# ---------------------------------------------------------------------------
def current_status(src, posted_date):
    s = LOW(src or "")
    if s.startswith("ats_"):
        # pulled live from employer ATS feed on discovered_date -> open now
        return "CURRENT_LIKELY", ["live employer ATS feed (collected today)"]
    # board
    pd = str(posted_date or "")
    if pd:
        m = re.search(r'(\d{4})-(\d{2})', pd)
        if m:
            from datetime import date
            posted = date(int(m.group(1)), int(m.group(2)), 1)
            days = (date.today() - posted).days
            if days > 150:
                return "STALE", [f"posted {pd}, ~{days}d old"]
            if days > 75:
                return "CURRENT_LIKELY", [f"posted ~{days}d ago"]
            return "CURRENT_LIKELY", [f"posted ~{days}d ago"]
    return "CURRENT_LIKELY", ["recent board listing"]

# ---------------------------------------------------------------------------
# TASK 10 / RECOVERY — refined hard rejection (RECALL-first)
# ---------------------------------------------------------------------------
PURE_SWE_TITLE = re.compile(r'\b((senior|staff|principal|lead|distinguished|member of technical staff|software|backend|back-end|frontend|front-end|full[ -]stack|fullstack|ml|machine learning|devops|site reliability|infrastructure|data|analytics|platform|cloud|security|mobile|ios|android|systems|application|graphics|computer vision|nlp|distributed systems|rust|golang|embedded|game|hardware|cad|firmware|network|quant)\s*(engineer|developer|architect|programmer|scientist))\b', re.I)
PURE_SWE_TITLE2 = re.compile(r'\b(engineer|developer|programmer|engineering manager|technical lead|tech lead)\b', re.I)
PURE_SWE_FUNC = re.compile(r'\b(software developer|write code|programming (?:in|knowledge)|coding (?:in|ability|required)|develop (?:and maintain|software|web|application)|build (?:software|features|applications|back)|engineering (?:team|work)|codebase|write (?:and maintain)?\s?code|contribute code|shipping code|sprints)\b', re.I)
CUSTOMER_ENG_TITLE = re.compile(r'\b(forward[- ]deployed|solutions|field|customer[- ]facing|implementation|integration|technical (?:account|success|support)|forward deployed|professional services|enablement|developer relations|devrel|technical consultant)\b', re.I)
SALES_TITLE = re.compile(r'\b(account executive|sales (?:development|representative|associate|consultant|engineer)|business development|sdr\b|bdr\b|recruit(?:er|ing)|talent (?:acquisition|partner)|marketing\b|growth (?:marketing|manager|lead|specialist|analyst)|brand manager|campaign manager|affiliate|media buyer|seo\b|ppc\b|demand gen|product marketing|advertising|partnerships (?:manager|lead))\b', re.I)
ON_SITE_REQ = re.compile(r'\b(on.?site only|required to be in the office|must work (?:from )?in the office|required in the office|in[- ]office (?:for|giving) \d+|mandator\w+ .{0,15}office|must relocate|relocation required|on[- ]site role\b|this role (?:is|will be) on[- ]site|office[- ]based role|full[- ]time.?on[- ]site|onsite\b)\b', re.I)
REMOTE_WORD = re.compile(r'\b(remote|worldwide|global|work from (?:home|anywhere)|distributed|anywhere|fully remote|100% remote|remote[- ]first)\b', re.I)
HIRING_SCAM = re.compile(r'\b(unpaid|commission[- ]only|pay to apply|crypto[- ]sign[- ]up|scam|pyramid|mlm [)]|invest? \$\w+)\b')

def hard_reject(title, desc, location):
    """Return (TRUE_REJECT, reason, evidence) or (FALSE_NEGATIVE, ...) recall-first."""
    t, d, lo = LOW(title), LOW(desc), LOW(location or "")
    lt = t  # lowercased title for all matching
    ev = []
    # 1) clear sales/marketing/recruiting by title (commercial)
    if SALES_TITLE.search(t):
        return ("TRUE_REJECT","SALES_MARKETING_RECRUITING",[title])
    if re.search(r'\bsales\b', t) and not re.search(r'\b(operations\w*|ops\b|analyst|support|coordinator|associate|admin|enablement|revops|revenue)\b', t):
        return ("TRUE_REJECT","SALES_MARKETING_RECRUITING",[title])
    if re.search(r'\bsocial media\b', t):
        return ("TRUE_REJECT","SALES_MARKETING_RECRUITING",[title])
    if re.search(r'\bunpaid\b|commission[- ]only\b', d):
        return ("TRUE_REJECT","UNPAID",["commission/unspecified pay"])
    # 2) on-site mandatory AND no remote anywhere
    om = ON_SITE_REQ.search(t+" "+d+" "+lo)
    if om and not REMOTE_WORD.search(t+" "+d+" "+lo):
        return ("TRUE_REJECT","ON_SITE_ONLY",[om.group(0)])
    # 3) unmistakable software-engineering title -> reject on CORE title (before
    #    comma/dash/team qualifier). Recover only when the CORE itself is support/
    #    customer-facing (then it belongs to the written-support target).
    CORE = re.split(r'[,(\[|]| - |–|: ', lt)[0].strip()
    SWE_CORE = re.compile(r'\b((?:software|software development|backend|back[- ]end|frontend|front[- ]end|full[- ]stack|fullstack|'
                          r'ml\b|machine learning|data|analytics|platform|cloud|infrastructure|security|systems|'
                          r'mobile|ios|android|application|app\b|distributed systems|rust|golang|embedded|game|'
                          r'hardware|firmware|network|graphics|computer vision|nlp|quant)\s*'
                          r'(?:engineer|developer|architect|programmer|scientist)|'
                          r'(?:engineering manager|engineering director|engineering lead|technical lead|tech lead|site reliability|site reliability engineering|\bdevops\b|\bsre\b|platform engineering|data engineering))\b', re.I)
    SUPPORT_OVERRIDE = re.compile(r'\b(support|solutions?|success|customer|forward[- ]deployed|advocate|'
                                  r'relations|devrel|enablement|implementation|integration|consultant|'
                                  r'escalat(?:ion|ions?)|helpdesk|service desk|trainer)\b', re.I)
    SENIOR_ENG = re.compile(r'\b(principal|staff|senior|distinguished)\b.*\b(engineer|developer)\b', re.I)
    if SWE_CORE.search(CORE):
        if SUPPORT_OVERRIDE.search(CORE):
            return ("FALSE_NEGATIVE","CUSTOMER_FACING_OR_SUPPORT_ENGINEERING",[title])
        return ("TRUE_REJECT","SOFTWARE_ENGINEERING",[title,"unmistakable engineering core title"])
    # 4) generic engineer/developer core not caught above
    if re.search(r'\b(engineer|developer)\b', CORE):
        if SENIOR_ENG.search(CORE) or re.search(r'\b(principal|staff|senior|distinguished|technical lead|tech lead)\b', CORE):
            return ("TRUE_REJECT","SOFTWARE_ENGINEERING",[title,"senior/staff engineering"])
        if SUPPORT_OVERRIDE.search(CORE) or re.search(r'\bescalat\w*|helpdesk|service desk', CORE):
            return ("FALSE_NEGATIVE","SUPPORT_ENGINEERING",[title])
        if PURE_SWE_FUNC.search(d) or re.search(r'\bengineering\b', lt):
            return ("TRUE_REJECT","SOFTWARE_ENGINEERING",[title,"engineering function"])
        return ("FALSE_NEGATIVE","AMBIGUOUS_ENGINEERING_TITLE",[title])
    # 5) discipline found after a comma/dash leadership core (e.g. "Manager, Site Reliability Engineering")
    if SWE_CORE.search(lt) and re.match(r'^\s*(manager|head|lead|director|staff|principal|senior|vp|vice president|engineering|site)\b', CORE):
        return ("TRUE_REJECT","SOFTWARE_ENGINEERING",[title,"engineering discipline in title"])
    return ("FALSE_NEGATIVE", "", [])

# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def build():
    mj = json.load(open(os.path.join(BASE,"master_jobs.json")))
    rj = json.load(open(os.path.join(BASE,"rejected_jobs.json")))
    rv_ids = {m.get("candidate_id") for m in json.load(open(os.path.join(BASE,"jobs_requiring_review.json")))}

    kept = []
    recovered = []
    confirmed_rejected = []
    stale = []

    # re-audit previously-kept master records
    for m in mj:
        rec = process_one(m, in_master=True)
        status = rec["current_status"]
        if status in ("STALE","CLOSED"):
            stale.append(rec)
        else:
            kept.append(rec)

    # re-audit previously-rejected records
    for m in rj:
        t = m.get("title") or ""; d = m.get("description") or ""; lo = m.get("location") or ""
        old_reason = m.get("rejection_reason")
        dec, reason, evid = hard_reject(t, d, lo)
        if dec == "TRUE_REJECT":
            m = process_one(m, in_master=False, recovery="TRUE_REJECT")
            m["recovery_decision"]="CONFIRMED_REJECT"; m["recovery_reason"]=reason or old_reason
            m["previous_decision"]="REJECT"
            confirmed_rejected.append(m)
        else:
            # recovered false negative
            m = process_one(m, in_master=True, recovery="RECOVERED")
            m["previous_decision"]="REJECT"
            m["recovery_decision"]="RECOVERED"
            m["recovery_reason"]=reason or ("re-audit: no longer clear reject; purged as false negative")
            status = m["current_status"]
            if status in ("STALE","CLOSED"):
                stale.append(m)
            else:
                kept.append(m)
                recovered.append(m)

    # re-deduplicate
    kept = dedupe(kept)

    # split review
    still_review = [m for m in kept if review_score(m) >= 4]

    # stats
    stats = compute_stats(kept, confirmed_rejected, recovered, still_review, stale)

    # write outputs
    write(BASE,"master_jobs_repaired.json", kept)
    write(BASE,"master_jobs_repaired.jsonl", [json.dumps(m,ensure_ascii=False) for m in kept])
    write(BASE,"recovered_false_negatives.json", recovered)
    write(BASE,"confirmed_rejected_jobs.json", confirmed_rejected)
    write(BASE,"still_requiring_review.json", still_review)
    write(BASE,"stale_or_closed_jobs.json", stale)
    write(BASE,"source_coverage_repaired.json", stats["source_coverage"])
    return stats, kept, confirmed_rejected, recovered, still_review, stale

def review_score(m):
    return sum(1 for f in ["experience_classification","geography_classification","no_voice_classification",
                           "phone_status","meeting_status","async_classification","candidate_accessibility",
                           "workflow_pattern"] if m.get(f) in ("UNKNOWN",) )

def process_one(m, in_master, recovery=None):
    r = dict(m)
    title = str(r.get("title") or ""); desc = clean(r.get("description") or "")
    loc = str(r.get("location") or ""); restr = str(r.get("locationRestrictions") or "")
    src = r.get("_source") or ""; pd = r.get("posted_date") or ""
    # FACT/INFERENCE/UNKNOWN scaffolding
    facts=[]; infer=[]; unk=[]
    # experience
    exp, exp_ev = refine_experience(title, desc)
    r["experience_classification"]=exp; r["experience_evidence"]=exp_ev
    # geography
    geo, geo_ev = refine_geography(loc, restr, desc)
    r["geography_classification"]=geo; r["geography_evidence"]=geo_ev
    r["kazakhstan_eligibility"]=kazakhstan(geo)
    # no-voice / phone / meeting / async
    nv, nv_ev = refine_no_voice(desc); r["no_voice_classification"]=nv; r["no_voice_evidence"]=nv_ev
    ph, ph_ev = refine_phone(desc); r["phone_status"]=ph; r["phone_evidence"]=ph_ev
    mt, mt_ev = refine_meeting(desc); r["meeting_status"]=mt; r["meeting_evidence"]=mt_ev
    ay, ay_ev = refine_async(desc); r["async_classification"]=ay; r["async_evidence"]=ay_ev
    # english
    en, en_ev = refine_english(desc); r["english_classification"]=en; r["english_evidence"]=en_ev
    # workflow
    acts = workflow_actions(desc)
    fam = r.get("role_family") or "UNKNOWN"
    wp = workflow_pattern(title, fam, acts, desc)
    r["workflow_actions"]=acts; r["workflow_pattern"]=wp
    # accessibility
    r["candidate_accessibility"]=accessibility(exp, wp, title, desc)
    # current
    cs, cs_ev = current_status(src, pd); r["current_status"]=cs; r["current_status_evidence"]=cs_ev
    # previous decision
    r.setdefault("previous_decision","KEPT" if in_master else "REJECT")
    if recovery and not r.get("recovery_decision"):
        r["recovery_decision"]=recovery
    if not r.get("recovery_reason"):
        r["recovery_reason"]=""
    # facts/inferences/unknown
    if exp != "UNKNOWN": facts.append(f"experience_classified:{exp}")
    if geo != "UNKNOWN": facts.append(f"geography:{geo}")
    if nv == "NO_VOICE_EXPLICIT": facts.append("explicit no-voice")
    if nv == "VOICE_EXPLICIT": facts.append("explicit voice required")
    if wp != "UNKNOWN": infer.append(f"workflow appears {wp}")
    for f_ in ["phone_status","meeting_status","async_classification","current_status"]:
        if r.get(f_) in ("UNKNOWN",): unk.append(f_)
    r["facts"]=facts; r["inferences"]=infer; r["unknown_fields"]=unk
    return r

def dedupe(records):
    by_url = {}
    for r in records:
        u = canon_url(r.get("url") or r.get("application_url") or "")
        if u:
            by_url.setdefault(u, []).append(r)
    keep = {}
    order = []
    for r in records:
        u = canon_url(r.get("url") or r.get("application_url") or "")
        if u:
            if u in keep:
                keep[u]["_all_sources"] = list(set(keep[u].get("_all_sources",[])+[r.get("_source","")]))
                for sf in ["source_urls","discovery_sources"]:
                    base=keep[u].get(sf,[])
                    for x in (r.get(sf) or []):
                        if x not in base: base.append(x)
                    keep[u][sf]=base
                continue
            keep[u] = r
            order.append(u)
        else:
            k = hashlib.md5((LOW(r.get("company",""))+"|"+LOW(r.get("title",""))).encode()).hexdigest()[:16]
            if k in keep:
                continue
            keep[k]=r
            order.append(k)
    # reindex ids
    out=[]
    for i,u in enumerate(order):
        r=keep[u]; r["candidate_id"]=f"R15-{i+1:05d}"; out.append(r)
    return out

def write(base, name, obj):
    with open(os.path.join(base,name),"w") as f:
        if name.endswith(".jsonl"):
            for line in obj: f.write(line+"\n")
        else:
            json.dump(obj,f,ensure_ascii=False,indent=1)
    print("wrote", name, len(obj) if isinstance(obj,list) else "ok")

def compute_stats(kept, confirmed, recovered, review, stale):
    kee = {"SALES_MARKETING_RECRUITING":0,"SOFTWARE_ENGINEERING":0,"ON_SITE_ONLY":0,"UNPAID":0}
    from collections import Counter as C
    return {
        "source_coverage": {
            "discovered_date": TODAY,
            "kept": len(kept), "recovered": len(recovered), "confirmed_rejected": len(confirmed),
            "still_review": len(review), "stale": len(stale),
            "recovered_by_reason": dict(C(m["recovery_reason"] for m in recovered)),
            "confirmed_rejected_by_source": dict(C(m.get("_source") for m in confirmed)),
        },
        "counts": {
            "kept": len(kept), "recovered": len(recovered), "confirmed_rejected": len(confirmed),
            "still_review": len(review), "stale": len(stale)
        },
        "kept_counter": {
            "exp": dict(C(m["experience_classification"] for m in kept)),
            "geo": dict(C(m["geography_classification"] for m in kept)),
            "kaz": dict(C(m["kazakhstan_eligibility"] for m in kept)),
            "voice": dict(C(m["no_voice_classification"] for m in kept)),
            "phone": dict(C(m["phone_status"] for m in kept)),
            "meeting": dict(C(m["meeting_status"] for m in kept)),
            "async": dict(C(m["async_classification"] for m in kept)),
            "english": dict(C(m["english_classification"] for m in kept)),
            "access": dict(C(m["candidate_accessibility"] for m in kept)),
            "workflow_pattern": dict(C(m["workflow_pattern"] for m in kept)),
            "crypto": dict(C(bool(m.get("crypto_related")) for m in kept)),
            "role_family": dict(C(m["role_family"] for m in kept)),
            "source": dict(C(m.get("_source") for m in kept)),
            "current": dict(C(m["current_status"] for m in kept)),
            "verification": dict(C(m.get("official_verification") for m in kept)),
            "top_companies": C(m.get("company") for m in kept).most_common(30),
        },
        "confirmed_rejected_counter": dict(C(m["recovery_reason"] for m in confirmed)),
    }

if __name__ == "__main__":
    stats, kept, cr, rec, sr, st = build()
    print("kept", len(kept), "recovered", len(rec), "confirmed_rejected", len(cr),
          "still_review", len(sr), "stale", len(st))
    print(json.dumps(stats["kept_counter"]["exp"], indent=0))