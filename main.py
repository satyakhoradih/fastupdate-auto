import os
import json
import re
import time
import random
import base64
from datetime import datetime, timezone
from html import escape
from urllib.parse import urljoin, urlparse
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from bs4 import BeautifulSoup
from google import genai
from google.genai import types

# --- MOBILE & PC COPY-SAFE DOMAIN HELPERS ---
H = "https://"
G_API = ".".join(["www", "googleapis", "com"])
G_OAUTH = ".".join(["oauth2", "googleapis", "com"])
G_INDEX = ".".join(["indexing", "googleapis", "com"])
TG_API = ".".join(["api", "telegram", "org"])
MY_SITE = H + ".".join(["fastupdatebyshivam", "in"])
TG_CH = H + ".".join(["t", "me"]) + "/FastUpdateByShivam"

# --- SETTINGS ---
SOURCE_URLS = [
    H + ".".join(["www", "sarkariresult", "com"]) + "/",
    H + ".".join(["www", "freejobalert", "com"]) + "/",
    H + ".".join(["www", "rojgarresult", "com"]) + "/",
    H + ".".join(["sarkarijobfind", "com"]) + "/",
    H + ".".join(["www", "jobrojgar", "com"]) + "/",
    H + ".".join(["officialsarkariresult", "com"]) + "/",
    H + ".".join(["allgovernmentjobs", "in"]) + "/",
    H + ".".join(["jobsarkari", "com"]) + "/",
]
IS_DRAFT = False  # Live publish + Auto-Update + Telegram + Indexing ke liye False
POSTED_FILE = "posted.json"
PROMPT_FILE = "prompt.txt"

# Best quality Hindi + SEO ke liye gemini-2.5-flash primary model
MODEL_NAME = "gemini-2.5-flash"
FALLBACK_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-3.5-flash-lite",
]
STANDARD_LINK_TYPES = [
    "Apply Online", "Online Registration", "Candidate Login", "Application Status",
    "Correction Form", "Download Official Notification", "Download Short Notification",
    "Download Official Notice", "Download Corrigendum", "Check Vacancy Details",
    "Check Syllabus", "Check Exam Pattern", "Check Exam Date", "Check Exam City",
    "Download Admit Card", "Download Answer Key", "Download Final Answer Key",
    "Download Response Sheet", "Raise Objection", "Check Result", "Download Result PDF",
    "Download Score Card", "Download Cut Off", "Download Merit List",
    "Download Selection List", "Download Interview Letter", "Download DV Letter",
    "Download Joining Letter", "Download Exam Calendar", "Download Application Form",
    "Check Beneficiary List", "Check Payment Status", "Official Website",
]
# --- ENV VARIABLES ---
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BLOG_ID = os.environ["BLOGGER_BLOG_ID"]
CLIENT_ID = os.environ["BLOGGER_CLIENT_ID"]
CLIENT_SECRET = os.environ["BLOGGER_CLIENT_SECRET"]
REFRESH_TOKEN = os.environ["BLOGGER_REFRESH_TOKEN"]
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

BAD_TITLE_WORDS = [
    "freejobalert", "sarkariresult", "sarkari result", "rojgarresult",
    "sarkarijobfind", "jobrojgar", "allgovernmentjobs", "jobsarkari",
    "home", "contact", "about", "privacy", "disclaimer", "telegram",
    "whatsapp", "instagram", "facebook", "youtube", "click here",
    "read more", "view all", "latest jobs", "all india govt jobs",
    "state govt jobs", "bank jobs", "railway jobs", "police jobs",
    "android app", "ios app",
]

GOOD_JOB_WORDS = [
    "recruitment", "vacancy", "admit card", "result", "online form",
    "answer key", "merit list", "notification", "bharti", "constable",
    "clerk", "officer", "teacher", "assistant", "engineer", "apprentice",
    "ssc", "upsc", "rrb", "ibps", "sbi", "rbi", "upsssc", "uppsc",
    "bpsc", "bssc", "jssc", "jpsc", "rpsc", "rsmssb", "cgpsc", "mppsc",
    "dsssb", "hssc", "hpsc", "ukpsc", "uksssc", "kvs", "nvs", "emrs",
    "ctet", "tet", "police", "railway", "bank", "pcs", "yojana",
]

# High-Search Focus Area Keywords (Inko sabse zyada priority milegi)
PRIORITY_FOCUS_WORDS = [
    "ssc", "upsc", "ibps", "sbi", "rbi", "nabard", "lic", "rrb", "railway", "rpf",
    "central", "india post", "gds", "army", "navy", "airforce", "agniveer", "bsf", "crpf", "cisf", "itbp",
    "teacher", "teaching", "ctet", "uptet", "stet", "btet", "reet", "htet", "dsssb", "kvs", "nvs", "emrs", "tgt", "pgt", "prt",
    "uttar pradesh", "up police", "upsssc", "uppsc", "up ", "allahabad", "lucknow",
    "bihar", "bpsc", "bssc", "csbc", "patna",
    "jharkhand", "jssc", "jpsc", "ranchi",
    "rajasthan", "rpsc", "rsmssb", "rssb", "jaipur",
    "chhattisgarh", "cgpsc", "cgvyapam", "cg ",
    "madhya pradesh", "mppsc", "mpesb", "mp ", "vyapam",
    "delhi", "chandigarh", "haryana", "hssc", "hpsc", "cet",
    "uttarakhand", "ukpsc", "uksssc", "jammu", "kashmir", "jkssb", "ladakh", "puducherry",
    "pcs", "psc", "constable", "sub inspector", "si ", "lekhpal", "patwari", "vdo", "clerk", "po ",
]

SKIP_LINK_DOMAINS = [
    "t.me", "telegram", "whatsapp.com", "chat.whatsapp", "facebook.com",
    "instagram.com", "twitter.com", "x.com", "youtube.com", "youtu.be",
    "play.google.com", "sarkariresult", "freejobalert", "rojgarresult",
    "sarkarijobfind", "jobrojgar", "allgovernmentjobs", "jobsarkari",
    "google.com/search", "pinterest.com", "linkedin.com",
]

STOP_WORDS = {
    "recruitment", "vacancy", "vacancies", "online", "form", "apply", "admit",
    "card", "result", "results", "answer", "key", "exam", "date", "dates",
    "notification", "bharti", "latest", "sarkari", "jobs", "job", "update",
    "download", "pdf", "merit", "list", "notice", "new", "out", "released",
    "2023", "2024", "2025", "2026", "2027", "for", "and", "the", "of", "in", "to", "by",
    "corrigendum", "syllabus", "cutoff", "cut", "off", "score", "scorecard", "posts", "post"
}


def generate_with_retry(client, model, contents, config, max_retries=2, wait_seconds=30):
    """Agar main model busy (503) ho, to backup models par automatically switch karta hai."""
    models_to_try = [model] + [m for m in FALLBACK_MODELS if m != model]
    last_error = None

    for current_model in models_to_try:
        for attempt in range(1, max_retries + 1):
            try:
                print(f"🤖 Trying model: {current_model} (Attempt {attempt}/{max_retries})")
                return client.models.generate_content(
                    model=current_model,
                    contents=contents,
                    config=config,
                )
            except Exception as e:
                last_error = e
                print(f"⚠️ {current_model} Error: {e}")
                if attempt < max_retries:
                    time.sleep(wait_seconds)
        print(f"🔄 Switching from {current_model} to next backup model...")

    raise last_error


def load_posted():
    if os.path.exists(POSTED_FILE):
        with open(POSTED_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_posted(posted_list):
    with open(POSTED_FILE, "w", encoding="utf-8") as f:
        json.dump(posted_list[-500:], f, indent=2)


def is_valid_job_link(title, full_url, base_url):
    t_low = title.lower()
    if len(title) < 25 or len(title) > 150:
        return False
    if any(bad in t_low for bad in BAD_TITLE_WORDS):
        return False
    if not any(good in t_low for good in GOOD_JOB_WORDS):
        return False

    parsed = urlparse(full_url)
    path = parsed.path.strip("/")
    if not path or len(path) < 12:
        return False
    if full_url.rstrip("/") == base_url.rstrip("/"):
        return False
    if any(x in path.lower() for x in ["category/", "tag/", "page/", "author/", "state-government-jobs", "latest-notifications"]):
        return False
    return True


def score_job_priority(title):
    """Focus Area (Central, Banks, SSC, UPSC, Teaching, UP, Bihar, MP, RJ, HR, UK, Delhi, CG, JH, UTs) ko high score deta hai."""
    t_low = " " + title.lower() + " "
    score = 0
    for kw in PRIORITY_FOCUS_WORDS:
        if kw in t_low:
            score += 3
    if any(x in t_low for x in ["admit card", "result", "answer key", "online form"]):
        score += 2
    if "offline" in t_low or "walk-in" in t_low or "contract" in t_low:
        score -= 2
    return score


def fetch_best_new_link(posted_urls):
    """Sabhi sources ko randomly scan karke Focus Area ki sabse high-search bharti chunta hai."""
    shuffled_urls = SOURCE_URLS.copy()
    random.shuffle(shuffled_urls)
    candidates = []
    scanned_ok = 0

    for url in shuffled_urls:
        try:
            res = requests.get(url, headers=HEADERS, timeout=15)
            print(f"Scanned {url} -> Status: {res.status_code}")
            if res.status_code != 200:
                continue
            scanned_ok += 1
            soup = BeautifulSoup(res.text, "html.parser")
            for tag in soup(["header", "nav", "footer", "aside"]):
                tag.decompose()

            for a in soup.find_all("a", href=True):
                title = " ".join(a.get_text(" ", strip=True).split())
                full_url = urljoin(url, a["href"])
                if full_url in posted_urls:
                    continue
                if is_valid_job_link(title, full_url, url):
                    p_score = score_job_priority(title)
                    candidates.append({"title": title, "url": full_url, "score": p_score})

            # 3 working sources scan ho jayein aur high-priority job mil jaye to aage badhein
            if scanned_ok >= 3 and any(c["score"] >= 3 for c in candidates):
                break
        except Exception as e:
            print(f"Error scanning {url}: {e}")

    if not candidates:
        return None

    # Highest priority score wali bharti chunein
    candidates.sort(key=lambda x: x["score"], reverse=True)
    top_pick = candidates[0]
    print(f"🎯 Best Pick (Priority Score {top_pick['score']}): {top_pick['title']}")
    return {"title": top_pick["title"], "url": top_pick["url"]}


def fetch_page_data(url):
    """Page ka text aur andar maujood sabhi EXACT official links (Apply, PDF, Admit Card, Official Site) nikalta hai."""
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        official_links = []
        seen_hrefs = set()
        source_domain = urlparse(url).netloc.replace("www.", "")

        # Pehle tables ke andar ke links nikalen (wahan exact label + link hota hai)
        all_anchors = soup.select("table a[href]") + soup.find_all("a", href=True)

        for a in all_anchors:
            href = a["href"].strip()
            text = " ".join(a.get_text(" ", strip=True).split())
            if not href.startswith("http") or href in seen_hrefs:
                continue
            h_low = href.lower()
            if source_domain in h_low or any(skip in h_low for skip in SKIP_LINK_DOMAINS):
                continue

            label = text
            if len(label) < 5 or any(x in label.lower() for x in ["click here", "download", "apply", "link", "visit", "server"]):
                parent_tr = a.find_parent("tr")
                if parent_tr:
                    row_text = " ".join(parent_tr.get_text(" ", strip=True).split())
                    cleaned = row_text.replace(text, "").strip(" :-|")
                    if cleaned and len(cleaned) >= 4:
                        label = f"{cleaned} ({text})" if text else cleaned

            seen_hrefs.add(href)
            official_links.append({"label": label[:90], "url": href})
            if len(official_links) >= 25:
                break

        text = soup.get_text("\n", strip=True)
        return text[:13000], official_links
    except Exception as e:
        print(f"Page read error: {e}")
        return "", []

def verify_url_working(url):
    if not url or not str(url).startswith(("http://", "https://")):
        return False
    u_low = url.lower()
    if any(skip in u_low for skip in SKIP_LINK_DOMAINS) or "fastupdatebyshivam" in u_low:
        return False
    try:
        res = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True, stream=True, verify=False)
        status = res.status_code
        res.close()
        if status < 400:
            return True
        if status == 403 and any(d in u_low for d in [".gov.in", ".nic.in", ".edu.in", ".org.in", ".ac.in"]):
            return True
        print(f"❌ Dead/Invalid Link skipped ({status}): {url}")
        return False
    except Exception as e:
        print(f"❌ Unreachable Link skipped: {url} ({e})")
        return False

def extract_years(text):
    return set(re.findall(r"\b(202[3-9])\b", str(text)))
def research_and_verify_official_links(client, title, page_text, extracted_links):
    research_prompt = f"""
    You are an Official Indian Government Job Link Researcher.
    Topic: {title}
    Already Extracted Links: {json.dumps(extracted_links, ensure_ascii=False)}
    Page Snippet: {page_text[:4000]}
    ALLOWED STANDARD LINK LABELS (Pick ONLY genuinely APPLICABLE ones):
    {json.dumps(STANDARD_LINK_TYPES, ensure_ascii=False)}

    STRICT INSTRUCTIONS:
    1. MANDATORY LINKS FOR RECRUITMENT POSTS: Always find and include exact official URLs for:
       - "Apply Online" (or "Online Registration") at #1 position
       - "Download Official Notification"
       - "Check Syllabus" / "Check Exam Pattern" (if available as official PDF/page)
       - "Official Website"
       Use Google Search if any of these are missing from Extracted Links.
    2. NO JUNK LINKS: NEVER include useless labels like "View Age Eligibility" or "View Physical Standards".
    3. Use ONLY official domains (.gov.in, .nic.in, .org.in, .edu.in, official bank/board/exam portals). No competitor sites.
    4. Return ONLY a JSON array: [{{"label": "Exact label from ALLOWED STANDARD LINK LABELS", "url": "https://..."}}]
    """
    verified_links = []
    seen_urls = set()
    junk_words = ["view age", "view physical", "view eligibility"]

    try:
        res = generate_with_retry(
            client=client,
            model=MODEL_NAME,
            contents=research_prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.1,
                max_output_tokens=2048,
            ),
            max_retries=2,
            wait_seconds=20,
        )
        raw = res.text.strip()
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        candidates = json.loads(match.group(0)) if match else json.loads(raw)
        for item in candidates:
            lbl = str(item.get("label", "")).strip()
            u = str(item.get("url", "")).strip()
            if not lbl or not u or u in seen_urls:
                continue
            if any(jw in lbl.lower() for jw in junk_words):
                continue
            is_mandatory = any(k in lbl.lower() for k in ["apply", "registration", "notification", "syllabus", "official website"])
            if verify_url_working(u) or (is_mandatory and u.startswith("http") and not any(s in u.lower() for s in SKIP_LINK_DOMAINS)):
                seen_urls.add(u)
                verified_links.append({"label": lbl, "url": u})
    except Exception as e:
        print(f"⚠️ Link research fallback: {e}")

    if len(verified_links) < 2:
        for item in extracted_links:
            lbl = str(item.get("label", "Official Link")).strip()
            u = item.get("url", "").strip()
            if any(jw in lbl.lower() for jw in junk_words):
                continue
            if u and u not in seen_urls and verify_url_working(u):
                seen_urls.add(u)
                verified_links.append({"label": lbl, "url": u})

    print(f"✅ Total Verified Applicable Links: {len(verified_links)}")
    return verified_links
    
def get_core_tokens(text):
    words = re.findall(r"[a-zA-Z0-9]+", str(text).lower())
    return {w for w in words if len(w) >= 2 and w not in STOP_WORDS}


def find_candidate_post(new_title, existing_posts):
    new_tokens = get_core_tokens(new_title)
    new_years = extract_years(new_title)
    if len(new_tokens) < 2:
        return None

    best_match = None
    best_score = 0.0

    for post in existing_posts:
        old_title = post.get("title", "")
        old_years = extract_years(old_title)

        if new_years and old_years and new_years.isdisjoint(old_years):
            continue

        old_tokens = get_core_tokens(old_title)
        if not old_tokens:
            continue
        common = new_tokens.intersection(old_tokens)
        min_len = min(len(new_tokens), len(old_tokens))
        score = len(common) / min_len if min_len > 0 else 0.0

        if len(common) >= 2 and score >= 0.65 and score > best_score:
            best_score = score
            best_match = post

    return best_match


def get_post_plain_text(token, post_id):
    url = f"{H}{G_API}/blogger/v3/blogs/{BLOG_ID}/posts/{post_id}?fields=title,published,content"
    headers = {"Authorization": f"Bearer {token}"}
    res = requests.get(url, headers=headers, timeout=20)
    if res.status_code == 200:
        data = res.json()
        soup = BeautifulSoup(data.get("content", ""), "html.parser")
        plain = soup.get_text(" ", strip=True)[:2500]
        return data.get("published", ""), plain
    return "", ""


def verify_same_recruitment_with_ai(client, new_title, new_text, old_title, old_published, old_text):
    check_prompt = f"""
    You are a strict Indian Govt Job Verification Expert. Compare the OLD BLOG POST and NEW UPDATE below.
    Determine with 100% accuracy whether the NEW UPDATE belongs to the EXACT SAME recruitment cycle (e.g., its Admit Card, Answer Key, Result, Exam Date, or Corrigendum) OR if it is a NEW/DIFFERENT recruitment.

    EXTREME RULES:
    1. YEAR CHECK: If old recruitment is 2025 and new is 2026, `is_same_recruitment` MUST be `false`.
    2. SAME YEAR DIFFERENT RECRUITMENT: If both are from the same year (e.g., 2026), but Post Name, Total Vacancies, Advertisement Number, or Online Apply Dates are different, it is a NEW recruitment -> `is_same_recruitment: false`.
    3. UPDATE CHECK: Return `true` ONLY if it is 100% confirmed to be the exact same recruitment cycle's Admit Card / Answer Key / Result / Exam Date / Last Date Extension.

    OLD POST:
    Title: {old_title}
    Published: {old_published}
    Content Snippet: {old_text}

    NEW UPDATE:
    Title: {new_title}
    Content Snippet: {new_text[:2500]}

    Return ONLY valid JSON:
    {{"is_same_recruitment": true or false, "reason": "1-line reason"}}
    """
    try:
        res = generate_with_retry(
            client=client,
            model=MODEL_NAME,
            contents=check_prompt,
            config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=200),
            max_retries=2,
            wait_seconds=30,
        )
        verdict = extract_json(res.text)
        print(f"🔍 AI Verification Result: {verdict}")
        return bool(verdict.get("is_same_recruitment", False))
    except Exception as e:
        print(f"⚠️ Verification error (defaulting to New Post for safety): {e}")
        return False


def detect_update_labels(title, existing_labels, new_labels):
    t_low = title.lower()
    merged = list(existing_labels or []) + list(new_labels or [])

    if "admit card" in t_low or "hall ticket" in t_low:
        merged.append("Admit Card")
    if "answer key" in t_low:
        merged.append("Answer Key")
    if "result" in t_low or "merit list" in t_low or "scorecard" in t_low:
        merged.append("Result")
    if "exam date" in t_low or "exam schedule" in t_low:
        merged.append("Exam Date")
    if "notice" in t_low or "corrigendum" in t_low:
        merged.append("Latest Update")

    seen = set()
    final_labels = []
    for lbl in merged:
        clean = str(lbl).strip()
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            final_labels.append(clean)
    return final_labels[:10]


def load_logo_data_uri():
    img_files = []
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                img_files.append(os.path.join(root, f))

    img_files.sort(key=lambda x: (0 if "logo" in os.path.basename(x).lower() else 1, x.lower()))
    if img_files:
        fpath = img_files[0]
        ext = fpath.lower().rsplit(".", 1)[-1]
        mime = "image/png" if ext == "png" else ("image/webp" if ext == "webp" else "image/jpeg")
        with open(fpath, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        print(f"Logo loaded successfully: {fpath}")
        return f"data:{mime};base64,{b64}"
    print("WARNING: Repo mein koi bhi logo image file (.jpg/.png) nahi mili!")
    return None


def clean_banner_text(text, max_chars):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= max_chars:
        return text
    words = text.split(" ")
    out = ""
    for w in words:
        if len(out) + len(w) + (1 if out else 0) <= max_chars:
            out = f"{out} {w}".strip()
        else:
            break
    return out or text[:max_chars]


def build_post_banner_html(banner_info, alt_text):
    line1 = escape(clean_banner_text(banner_info.get("line1", "SARKARI NAUKRI 2026"), 28))
    line2 = escape(clean_banner_text(banner_info.get("line2", "नई भर्ती अपडेट"), 32))
    highlight = escape(clean_banner_text(banner_info.get("highlight", "ऑनलाइन आवेदन"), 26))
    bottom_date = escape(clean_banner_text(banner_info.get("bottom_date", "आवेदन प्रक्रिया शुरू"), 36))

    f1 = 62 if len(line1) <= 20 else 50
    f2 = 52 if len(line2) <= 22 else 42
    f3 = 58 if len(highlight) <= 20 else 46

    logo_uri = load_logo_data_uri()
    if logo_uri:
        logo_svg = (
            f'<circle cx="115" cy="92" r="49" fill="#facc15"/>'
            f'<image href="{logo_uri}" x="69" y="46" width="92" height="92" '
            f'clip-path="url(#logoClip)" preserveAspectRatio="xMidYMid slice"/>'
        )
    else:
        logo_svg = (
            '<circle cx="115" cy="92" r="44" fill="#091512" stroke="#facc15" stroke-width="4"/>'
            '<text x="115" y="88" text-anchor="middle" fill="#ffffff" font-family="Segoe UI, Arial, sans-serif" font-size="16" font-weight="900">FAST</text>'
            '<text x="115" y="108" text-anchor="middle" fill="#facc15" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="800">UPDATE</text>'
        )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" role="img" aria-label="{escape(alt_text)}" '
        f'style="width:100%; max-width:820px; height:auto; border-radius:12px; box-shadow:0 8px 20px rgba(0,0,0,0.18); display:block; margin:0 auto;">'
        '<defs>'
        '<linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#0f2924"/>'
        '<stop offset="55%" stop-color="#173b34"/>'
        '<stop offset="100%" stop-color="#0b1f1b"/>'
        '</linearGradient>'
        '<linearGradient id="accent" x1="0%" y1="0%" x2="100%" y2="0%">'
        '<stop offset="0%" stop-color="#facc15"/>'
        '<stop offset="100%" stop-color="#eab308"/>'
        '</linearGradient>'
        '<clipPath id="logoClip"><circle cx="115" cy="92" r="46"/></clipPath>'
        '</defs>'
        '<rect width="1200" height="630" fill="url(#bg)"/>'
        '<circle cx="180" cy="260" r="240" fill="#ffffff" fill-opacity="0.04"/>'
        '<circle cx="1100" cy="120" r="180" fill="#facc15" fill-opacity="0.06"/>'
        '<rect x="0" y="0" width="18" height="630" fill="url(#accent)"/>'
        f'{logo_svg}'
        '<text x="185" y="104" fill="#ffffff" font-family="Segoe UI, Arial, sans-serif" font-size="38" font-weight="800">Fast Update <tspan fill="#facc15">by Shivam</tspan></text>'
        f'<text x="80" y="245" fill="#ffffff" font-family="Segoe UI, Noto Sans Devanagari, Arial, sans-serif" font-size="{f1}" font-weight="900">{line1}</text>'
        f'<text x="80" y="335" fill="#f1f5f9" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="{f2}" font-weight="800">{line2}</text>'
        f'<text x="80" y="438" fill="#facc15" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="{f3}" font-weight="900">{highlight}</text>'
        '<rect x="0" y="510" width="1200" height="5" fill="url(#accent)"/>'
        '<rect x="0" y="515" width="1200" height="115" fill="#091916"/>'
        f'<text x="65" y="585" fill="#ffffff" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="34" font-weight="700">{bottom_date}</text>'
        '<text x="1135" y="585" text-anchor="end" fill="#fde047" font-family="Segoe UI, Arial, sans-serif" font-size="34" font-weight="800">fastupdatebyshivam.in</text>'
        '</svg>'
    )

    return f'<div style="text-align:center; margin:24px 0;">{svg}</div>'


def insert_banner_in_middle(html_content, banner_html):
    if "<!--POST_BANNER-->" in html_content:
        return html_content.replace("<!--POST_BANNER-->", banner_html, 1)
    h2_matches = list(re.finditer(r"<h2\b", html_content, flags=re.IGNORECASE))
    if len(h2_matches) >= 3:
        pos = h2_matches[2].start()
        return html_content[:pos] + banner_html + html_content[pos:]
    elif len(h2_matches) >= 2:
        pos = h2_matches[1].start()
        return html_content[:pos] + banner_html + html_content[pos:]
    return html_content + banner_html


def get_google_access_token():
    res = requests.post(
        f"{H}{G_OAUTH}/token",
        data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "refresh_token": REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=15,
    )
    res.raise_for_status()
    return res.json()["access_token"]


def get_recent_blogger_posts(token):
    url = f"{H}{G_API}/blogger/v3/blogs/{BLOG_ID}/posts?maxResults=100&fields=items(id,title,url,labels)"
    headers = {"Authorization": f"Bearer {token}"}
    res = requests.get(url, headers=headers, timeout=20)
    if res.status_code == 200:
        return res.json().get("items", [])
    return []


def post_to_blogger(token, title, html_content, labels):
    url = f"{H}{G_API}/blogger/v3/blogs/{BLOG_ID}/posts/?isDraft={'true' if IS_DRAFT else 'false'}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "kind": "blogger#post",
        "title": title,
        "content": html_content,
        "labels": labels,
    }
    res = requests.post(url, headers=headers, json=payload, timeout=20)
    res.raise_for_status()
    return res.json()


def update_blogger_post(token, post_id, title, html_content, labels):
    url = f"{H}{G_API}/blogger/v3/blogs/{BLOG_ID}/posts/{post_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "title": title,
        "content": html_content,
        "labels": labels,
        "published": now_iso,
    }
    res = requests.patch(url, headers=headers, json=payload, timeout=20)
    res.raise_for_status()
    return res.json()


def submit_to_google_indexing(token, post_url):
    url = f"{H}{G_INDEX}/v3/urlNotifications:publish"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {"url": post_url, "type": "URL_UPDATED"}
    res = requests.post(url, headers=headers, json=payload, timeout=20)
    if res.status_code == 200:
        print(f"✅ Google Indexing Submitted: {post_url}")
    else:
        print(f"⚠️ Google Indexing Error ({res.status_code}): {res.text}")


def send_to_telegram(title, summary, post_url, is_update=False):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    url = f"{H}{TG_API}/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    badge = "🔄 <b>नया अपडेट (UPDATED):</b>" if is_update else "📢 <b>नई भर्ती / अपडेट:</b>"
    msg = (
        f"{badge}\n<b>{escape(title)}</b>\n\n"
        f"{escape(summary)}\n\n"
        f"🔗 <b>पूरी जानकारी व लिंक:</b>\n{post_url}\n\n"
        f"📲 जुड़ें: @FastUpdateByShivam"
    )
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": msg,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    res = requests.post(url, json=payload, timeout=20)
    if res.status_code == 200:
        print("✅ Telegram Shared Successfully!")
    else:
        print(f"⚠️ Telegram Error: {res.text}")


def extract_json(text):
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    return json.loads(text)


def main():
    posted_urls = load_posted()
    chosen = fetch_best_new_link(posted_urls)
    if not chosen:
        print("Koi naya valid job/result update nahi mila.")
        return

    print(f"Selected topic: {chosen['title']} -> {chosen['url']}")
    page_text, official_links = fetch_page_data(chosen["url"])

    if len(page_text) < 400:
        print("Page par paryapt data nahi mila, skip kar rahe hain.")
        posted_urls.append(chosen["url"])
        save_posted(posted_urls)
        return

    client = genai.Client(api_key=GEMINI_API_KEY)
    token = get_google_access_token()
    existing_posts = get_recent_blogger_posts(token)
    official_links = research_and_verify_official_links(client, chosen["title"], page_text, official_links)

    # Layer 1 + Layer 2 Strict Verification
    candidate = find_candidate_post(chosen["title"], existing_posts)
    matched_post = None
    if candidate:
        print(f"🔎 Potential match mila: '{candidate['title']}' — Ab Year, Pad aur Dates verify kar rahe hain...")
        old_pub, old_plain = get_post_plain_text(token, candidate["id"])
        is_same = verify_same_recruitment_with_ai(
            client, chosen["title"], page_text, candidate["title"], old_pub, old_plain
        )
        if is_same:
            matched_post = candidate
            print(f"🔄 Confirmed SAME Recruitment! Updating Post ID: {matched_post['id']}")
        else:
            print("🆕 Verified as DIFFERENT/NEW Recruitment! Creating a fresh post.")

    if matched_post:
        update_note = (
            f"UPDATE INSTRUCTION: A post already exists for this recruitment ('{matched_post['title']}'). "
            f"Now a fresh update ('{chosen['title']}') has arrived. Highlight this new update (Admit Card / Answer Key / Result / Notice) "
            f"in the Post Title, Intro Paragraph, and place the new update links at the VERY TOP of the Important Links table."
        )
    else:
        update_note = ""

    master_rules = ""
    if os.path.exists(PROMPT_FILE):
        with open(PROMPT_FILE, "r", encoding="utf-8") as f:
            master_rules = f.read()

    article_prompt = f"""
    {master_rules}
    {update_note}

    You are a Senior Indian Government Job SEO Editor writing for `{MY_SITE}`.
    Write a 100% original, deeply researched, highly searchable, publication-grade article in **PURE, ERROR-FREE DEVANAGARI HINDI (देवनागरी हिंदी)** with key English exam terms in brackets.

    STRICT QUALITY, LANGUAGE, SEO & DESIGN RULES (MUST FOLLOW 100%):
    1. PURE DEVANAGARI HINDI ONLY:
       - Write EVERY paragraph, bullet, table cell, and FAQ in natural, grammatically correct **Devanagari Hindi** (e.g., "आवेदन प्रक्रिया शुरू हो चुकी है", "महत्वपूर्ण तिथियाँ (Important Dates)", "आवेदन शुल्क (Application Fee)").
       - NEVER write Romanized Hindi/Hinglish (like "ne jari kiya hai" or "aavedan karein"). Zero spelling mistakes!
    2. NO COMPETITOR NAMES:
       - Never mention FreeJobAlert, SarkariResult, RojgarResult, or any other job portal anywhere in the post.
    3. NO MANUAL TOC BOX:
       - Do NOT create a manual Table of Contents box (`<div id="toc">`), because the Blogger theme automatically generates a clean TOC right after the intro paragraph from your `<h2>` headings.
   4. MANDATORY BILINGUAL IMPORTANT LINKS & SITE/TELEGRAM PLACEMENT:
       - In the Important Links 2-column table, write EVERY link name in **Bilingual format (Hindi + English in brackets)** — e.g., `ऑनलाइन आवेदन करें (Apply Online)`, `आधिकारिक अधिसूचना (Download Official Notification)`, `सिलेबस एवं परीक्षा पैटर्न (Check Syllabus & Exam Pattern)`, `आधिकारिक वेबसाइट (Official Website)`.
       - For any recruitment/form post, `ऑनलाइन आवेदन करें (Apply Online)` MUST be the **1st row** with a bright green button (`आवेदन करें`).
       - NEVER include `{MY_SITE}` or `{TG_CH}` inside the Important Links table, and NEVER put them in the header.
       - Instead, naturally place `{MY_SITE}` and Telegram (`{TG_CH}`) links **2 to 3 times inside the middle paragraphs** (for example, after Vacancy/Eligibility and after Selection Process as a short helpful note in Hindi).
       - At the VERY BOTTOM of the post (after the FAQs section), add a clean **Footer Box** (`background:#f8fafc; border:2px solid #1e3a8a; border-radius:10px; padding:14px; margin-top:24px; text-align:center;`) with 2 buttons: `📲 टेलीग्राम चैनल से जुड़ें (Join Telegram)` -> `{TG_CH}` and `🌐 लेटेस्ट सरकारी जॉब्स (FastUpdate Home)` -> `{MY_SITE}`.
    5. COMPLETE SEO & 1200+ WORDS:
       - Include primary keyword (Exam/Department Name + Year + Online Form / Admit Card / Result / Notification) naturally in `post_title`, first 100 words, headings, and FAQs.
       - Include related Hindi + English LSI keywords (Eligibility, Last Date, Salary, Syllabus, Selection Process, Official Website).
    6. VIBRANT MULTI-COLOUR HEADINGS & MODERN CARD DESIGN (EXACT ORDER):
       - Main wrapper: `<div style="font-family: 'Noto Sans Devanagari', 'Segoe UI', Roboto, Arial, sans-serif; color: #1e293b; line-height: 1.8; font-size: 16px; max-width: 100%; margin: 0 auto;">`
       - **1st Section — Clean Intro Paragraph:** 3-4 lines of crisp, engaging Devanagari Hindi intro inside a soft highlight card (`background:#f8fafc; border-left:5px solid #2563eb; padding:14px 16px; border-radius:8px; margin-bottom:18px;`). No dark hero box at top.
       - **2nd Section — Quick Highlights:**
         `<h2 style="background:linear-gradient(90deg,#1e3a8a,#2563eb); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">📋 संक्षिप्त विवरण (Quick Highlights)</h2>` (2-column table)
       - **3rd Section — Important Dates:**
         `<h2 style="background:linear-gradient(90deg,#065f46,#10b981); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">📅 महत्वपूर्ण तिथियाँ (Important Dates)</h2>` (Table)
       - **4th Section — Application Fee:**
         `<h2 style="background:linear-gradient(90deg,#9a3412,#ea580c); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">💰 आवेदन शुल्क (Application Fee)</h2>` (Table + Payment Mode)
       - **5th Section — Age Limit:**
         `<h2 style="background:linear-gradient(90deg,#5b21b6,#7c3aed); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">👤 आयु सीमा एवं छूट (Age Limit & Relaxation)</h2>`
       - **6th Section — Vacancy & Eligibility:**
         `<h2 style="background:linear-gradient(90deg,#115e59,#0d9488); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">📊 पदों का विवरण एवं योग्यता (Vacancy & Eligibility)</h2>` (Detailed Table)
       - **7th Section — Salary & Pay Scale:**
         `<h2 style="background:linear-gradient(90deg,#9f1239,#e11d48); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">💸 वेतनमान एवं भत्ते (Salary & Pay Scale)</h2>` (Table)
       - **8th Section — Selection Process:**
         `<h2 style="background:linear-gradient(90deg,#3730a3,#4f46e5); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">✅ चयन प्रक्रिया (Selection Process)</h2>`
       - **9th Section — How to Apply / Download:**
         `<h2 style="background:linear-gradient(90deg,#075985,#0284c7); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">📝 आवेदन / डाउनलोड कैसे करें (How to Apply)</h2>` (Step-by-step numbered list)
       - **10th Section — IMPORTANT LINKS SPOTLIGHT BOX (STRICT 2-COLUMN TABLE):**
         Wrap in: `<div style="background:linear-gradient(135deg,#fffbeb 0%,#eff6ff 100%); border:3px solid #1e3a8a; border-radius:14px; padding:16px; margin:28px 0; box-shadow:0 8px 24px rgba(30,58,138,0.16);">`
         Heading: `<h2 style="background:#1e3a8a; color:#facc15; padding:12px 16px; border-radius:8px; font-size:20px; font-weight:800; text-align:center; margin:0 0 14px 0;">🔗 महत्वपूर्ण लिंक्स (Important Links)</h2>`
         2-column table (`table-layout:fixed; word-wrap:break-word; width:100%; border-collapse:collapse; background:#ffffff;`):
         Left `<th>` (60%): `विवरण (Important Link)`, Right `<th>` (40%, center): `लिंक (Action)`.
         Right column buttons with bright colours (`#16a34a` Apply, `#dc2626` Notification PDF, `#2563eb` Admit Card/Result, `#7c3aed` Official Website, `#0284c7` Telegram, `#ea580c` FastUpdate Home).
       - **11th Section — 6 Detailed FAQs + JSON-LD FAQ Schema:**
         `<h2 style="background:linear-gradient(90deg,#92400e,#d97706); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">❓ अक्सर पूछे जाने वाले सवाल (FAQs)</h2>`
    7. TABLE STYLING (100% MOBILE FIT):
       - Wrap every table in `<div style="overflow-x:auto; margin:14px 0;">` with `<table style="width:100%; border-collapse:collapse; table-layout:fixed; word-wrap:break-word; border:1px solid #cbd5e1; font-size:15px; background:#ffffff;">`, `th` (`background:#f1f5f9; color:#0f172a; padding:10px 12px; text-align:left; border:1px solid #cbd5e1; font-weight:700;`), `td` (`padding:10px 12px; border:1px solid #cbd5e1; word-break:break-word;`).
    8. BANNER TEXT (Clean & Complete):
       - `line1`: Max 24 chars (English Exam/Board Name + Year)
       - `line2`: Max 28 chars (Pure Devanagari Hindi Post/Update Name)
       - `highlight`: Max 22 chars (Total Posts / Status in Hindi/English)
       - `bottom_date`: Max 30 chars (Short Last Date in Hindi)

    Topic: {chosen['title']}
    Official Links Found on Page (USE ONLY THESE EXACT URLs):
    {json.dumps(official_links, ensure_ascii=False, indent=2)}

    Source Page Content:
    {page_text}

    IMPORTANT OUTPUT FORMAT:
    Return ONLY a valid JSON object with these 5 keys (no markdown backticks, no extra text):
    1. "post_title": SEO optimized Hindi-English Post Title
    2. "labels": ["Latest Jobs" or "Admit Card" or "Result" or "Answer Key", "Sarkari Naukri", State/Board Name]
    3. "summary": 2-line pure Devanagari Hindi summary for Telegram channel
    4. "banner": {{"line1": "...", "line2": "...", "highlight": "...", "bottom_date": "..."}}
    5. "html_content": Complete Blogger HTML code (single line, no newlines, no html/head/body/H1 tags).
    """

    gen_res = generate_with_retry(
        client=client,
        model=MODEL_NAME,
        contents=article_prompt,
        config=types.GenerateContentConfig(
            max_output_tokens=8192,
            temperature=0.35,
        ),
        max_retries=2,
        wait_seconds=30,
    )

    post_data = extract_json(gen_res.text)
    banner_html = build_post_banner_html(post_data.get("banner", {}), post_data["post_title"])

    toc_fix_css = (
        "<style>"
        ".toc, #toc, .toc-wrap, .toc-box, [class*='toc'] { background: #f8fafc !important; color: #0f172a !important; border: 1px solid #cbd5e1 !important; border-radius: 10px !important; }"
        ".toc a, #toc a, [class*='toc'] a, [class*='toc'] li, [class*='toc'] span, [class*='toc'] div { color: #1e293b !important; font-size: 16px !important; }"
        "</style>"
    )

    clean_html = re.sub(r"\s*\n\s*", "", post_data["html_content"]).strip()
    final_html = toc_fix_css + insert_banner_in_middle(clean_html, banner_html)

    if matched_post:
        final_labels = detect_update_labels(
            chosen["title"],
            matched_post.get("labels", []),
            post_data.get("labels", [])
        )
        result = update_blogger_post(
            token,
            matched_post["id"],
            post_data["post_title"],
            final_html,
            final_labels
        )
        post_url = result.get("url") or matched_post.get("url")
        print(f"🔄 Purani post UPDATE ho gayi aur TOP par aa gayi! URL: {post_url} | Labels: {final_labels}")
    else:
        final_labels = detect_update_labels(chosen["title"], [], post_data.get("labels", []))
        result = post_to_blogger(token, post_data["post_title"], final_html, final_labels)
        post_url = result.get("url")
        print(f"✅ Nayi post PUBLISH ho gayi! Post ID: {result.get('id')} | URL: {post_url}")

    if not IS_DRAFT and post_url:
        time.sleep(3)
        submit_to_google_indexing(token, post_url)
        send_to_telegram(
            post_data["post_title"],
            post_data.get("summary", post_data["post_title"]),
            post_url,
            is_update=bool(matched_post)
        )

    posted_urls.append(chosen["url"])
    save_posted(posted_urls)


if __name__ == "__main__":
    main()
