import os
import json
import re
import time
import random
import base64
import subprocess
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime, timezone
from html import escape
from urllib.parse import urljoin, urlparse, quote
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

# Fast & active primary model
MODEL_NAME = "gemini-3.5-flash-lite"
FALLBACK_MODELS = [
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

            if scanned_ok >= 3 and any(c["score"] >= 3 for c in candidates):
                break
        except Exception as e:
            print(f"Error scanning {url}: {e}")

    if not candidates:
        return None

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


def is_post_fresh_and_valid(client, title, page_text):
    """Check karta hai ki update aaj se max 2-3 din purana hai ya nahi, aur exam/last date nikal to nahi chuki."""
    today_str = datetime.now().strftime("%d %B %Y")
    fresh_prompt = f"""
    Today's Date: {today_str}
    You are a strict Indian Govt Job Freshness & Expiry Checker.
    Analyze the Title and Page Text below and decide whether to ALLOW or REJECT this post.

    STRICT RULES:
    1. MAX 3 DAYS FRESHNESS: The latest update, release date, or post update date on this page MUST be within the last 3 days from {today_str} (today, yesterday, 2 days ago, or 3 days ago). If the latest update/release is older than 3 days, return "REJECT".
    2. EXPIRED ADMIT CARD / EXAM CITY: If this is an Admit Card, Hall Ticket, or Exam City post and the Exam Date has ALREADY PASSED (before {today_str}), return "REJECT" immediately!
    3. EXPIRED ONLINE FORM: If this is a Recruitment / Online Form post and the Application Last Date has ALREADY PASSED (before {today_str}), return "REJECT" immediately!
    4. ALLOW ONLY if there is a genuine, confirmed update/release within the last 3 days from {today_str} AND the relevant Exam Date / Last Date is NOT expired.

    Title: {title}
    Page Text:
    {page_text[:3500]}

    Return ONLY valid JSON:
    {{"status": "ALLOW" or "REJECT", "reason": "1-line reason with exact date found"}}
    """
    try:
        res = generate_with_retry(
            client=client,
            model=MODEL_NAME,
            contents=fresh_prompt,
            config=types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=150,
                response_mime_type="application/json",
            ),
            max_retries=2,
            wait_seconds=20,
        )
        verdict = extract_json(res.text)
        print(f"⏱️ 3-Day Freshness Check: {verdict}")
        return str(verdict.get("status", "REJECT")).strip().upper() == "ALLOW"
    except Exception as e:
        print(f"⚠️ Freshness check error (skipping to be safe): {e}")
        return False


def verify_url_working(url):
    if not url or not str(url).startswith(("http://", "https://")):
        return False
    u_low = url.lower()
    if any(skip in u_low for skip in SKIP_LINK_DOMAINS) or "fastupdatebyshivam" in u_low:
        return False
    is_gov = any(d in u_low for d in [".gov.in", ".nic.in", ".edu.in", ".org.in", ".ac.in"])
    try:
        res = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True, stream=True, verify=False)
        status = res.status_code
        res.close()
        if status < 400:
            return True
        if status == 403 and is_gov:
            return True
        print(f"❌ Dead/Invalid Link skipped ({status}): {url}")
        return False
    except Exception as e:
        if is_gov:
            print(f"⚠️ Govt site timeout from US server, keeping official link: {url}")
            return True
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
    if len(new_tokens) < 2:
        return None
    best_match, best_score = None, 0.0
    for post in existing_posts:
        old_tokens = get_core_tokens(post.get("title", ""))
        if not old_tokens:
            continue
        common = new_tokens.intersection(old_tokens)
        score = len(common) / min(len(new_tokens), len(old_tokens))
        if len(common) >= 2 and score >= 0.60 and score > best_score:
            best_score, best_match = score, post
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
    Compare OLD POST and NEW PAGE using 7 PARAMETERS:
    1. Organization/Board, 2. Post Name, 3. Total Vacancies, 4. Start Date, 5. Closing Date, 6. Advt No., 7. Current Stage (Form/Admit Card/Answer Key/Result/Notice).

    RULES (Choose ONE action):
    - "SKIP_DUPLICATE": Most parameters (Board, Post, Vacancies, Start/Closing Dates) MATCH (even if title says 2026 vs 2027) AND there is NO new update/stage.
    - "UPDATE_EXISTING": Same recruitment (parameters match) AND there IS a genuinely NEW update (Admit Card, Exam Date, Answer Key, Result, Extended Date, Corrigendum).
    - "CREATE_NEW": Different recruitment (different Vacancies, Dates, or Post).

    OLD POST: Title: {old_title} | Published: {old_published} | Text: {old_text}
    NEW PAGE: Title: {new_title} | Text: {new_text[:3000]}
    Return ONLY JSON: {{"action": "SKIP_DUPLICATE" or "UPDATE_EXISTING" or "CREATE_NEW", "reason": "1-line"}}
    """
    try:
        res = generate_with_retry(
            client=client, model=MODEL_NAME, contents=check_prompt,
            config=types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=200,
                response_mime_type="application/json",
            ),
            max_retries=2, wait_seconds=30,
        )
        verdict = extract_json(res.text)
        print(f"🔍 7-Parameter Check: {verdict}")
        return str(verdict.get("action", "CREATE_NEW")).strip().upper()
    except Exception as e:
        print(f"⚠️ Check error: {e}")
        return "CREATE_NEW"


def detect_update_labels(title, existing_labels, new_labels):
    """Post ke type ke hisaab se sirf wahi EXACT category label lagata hai (wrong/duplicate category hata deta hai)."""
    t_low = f" {str(title).lower()} "

    # 1. Title ke aadhar par priority wise sirf EK sahi category tay karein
    if any(k in t_low for k in ["final result", "merit list", "scorecard", "score card", "cutoff", "cut off", "selection list"]):
        primary_cat = "Result"
    elif any(k in t_low for k in ["admit card", "hall ticket", "exam city", "call letter", "interview letter"]):
        primary_cat = "Admit Card"
    elif any(k in t_low for k in ["answer key", "response sheet", "objection"]):
        primary_cat = "Answer Key"
    elif any(k in t_low for k in ["result", "marks"]):
        primary_cat = "Result"
    elif any(k in t_low for k in ["syllabus", "exam pattern"]):
        primary_cat = "Syllabus"
    elif any(k in t_low for k in ["admission", "counselling", "counseling", "seat allotment", "entrance"]):
        primary_cat = "Admission"
    elif any(k in t_low for k in ["scholarship", "chhatravritti"]):
        primary_cat = "Scholarship"
    elif any(k in t_low for k in ["exam date", "exam schedule", "exam calendar", "calendar"]):
        primary_cat = "Exam Date"
    else:
        primary_cat = "Latest Jobs"

    # Sabhi galat/generic labels block karein taaki Result/Admit Card galti se 'Sarkari Naukri' ya 'Latest Jobs' mein na jayein
    blocked_labels = {
        "sarkari naukri", "govt job", "govt jobs", "government job", "government jobs",
        "latest job", "latest jobs", "latest update", "latest updates", "new update", "update",
        "online form", "offline form", "recruitment", "vacancy", "vacancies", "bharti", "jobs", "job",
        "notification", "result", "results", "admit card", "answer key", "syllabus",
        "admission", "scholarship", "exam date", "exam schedule", "exam calendar",
        "सरकारी नौकरी", "नवीनतम नौकरी", "नवीनतम अपडेट", "परीक्षा परिणाम", "प्रवेश पत्र", "उत्तर कुंजी",
    }

    final_labels = [primary_cat]
    seen = {primary_cat.lower()}

    # Optional: Board/State ka sirf 1 clean label (jaise "Punjab Police", "SSC", "RPSC")
    # Agar sirf primary category label hi chahiye (koi Board/State label nahi), to niche wala 'for' loop hata dein
    for lbl in (new_labels or []):
        clean = str(lbl).strip()
        if not clean:
            continue
        low = clean.lower()
        if low in blocked_labels or low in seen:
            continue
        final_labels.append(clean)
        seen.add(low)
        break

    return final_labels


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


def get_topic_image_prompt(alt_text):
    t = str(alt_text).lower()
    if any(k in t for k in ["police", "si ", "sub inspector", "constable", "daroga", "rpf", "cisf", "bsf", "crpf"]):
        scene = "confident Indian Police Sub-Inspector officer in khaki uniform with peaked cap and two stars on shoulder, Indian police station and tricolor flag softly blurred in background"
    elif any(k in t for k in ["teacher", "tgt", "pgt", "prt", "tet", "ctet", "shikshak", "kvs", "nvs", "emrs"]):
        scene = "professional Indian school teacher standing in a bright modern classroom with blackboard and students softly blurred in background"
    elif any(k in t for k in ["railway", "rrb", "ntpc", "alp", "group d", "loco"]):
        scene = "modern Indian Railways Vande Bharat express train at a clean railway station, bright dramatic morning lighting"
    elif any(k in t for k in ["bank", "ibps", "sbi", "rbi", "clerk", "po "]):
        scene = "modern Indian corporate bank building and professional young Indian banking officer working on laptop"
    elif any(k in t for k in ["army", "navy", "airforce", "agniveer", "nda", "cds"]):
        scene = "proud Indian Army soldiers in uniform with Indian national flag flying high in golden sunlight"
    elif any(k in t for k in ["yojana", "kisan", "pm ", "awas", "ration", "pension", "mahila", "scholarship", "chhatravritti"]):
        if any(m in t for m in ["mahila", "ladli", "beti", "women", "lakhpati"]):
            scene = "smiling rural Indian women holding official scheme passbook in warm sunlight, vibrant government welfare theme"
        elif any(k in t for k in ["kisan", "farmer", "fasal", "krishi"]):
            scene = "happy Indian farmer in lush green agricultural field during golden sunrise, government agriculture scheme theme"
        else:
            scene = "smiling Indian college students holding books and laptop on campus, bright educational scholarship theme"
    else:
        scene = "Indian government recruitment exam hall and proud young Indian graduate holding official appointment file with India Gate softly blurred in background"

    return (
        f"High-CTR professional YouTube/News thumbnail background photo for an Indian government update: {scene}. "
        "Ultra-realistic editorial photography, sharp focus on left and center, clean dark gradient space on top-right corner, "
        "vibrant cinematic lighting, 16:9 widescreen, NO text, NO letters, NO watermark."
    )


def save_and_push_banner_image(img_pil, slug_text):
    os.makedirs("banners", exist_ok=True)
    safe_slug = re.sub(r"[^a-z0-9]+", "-", str(slug_text).lower()).strip("-")[:45] or "update"
    fname = f"{safe_slug}-{int(time.time())}.jpg"
    fpath = os.path.join("banners", fname)
    img_pil.convert("RGB").save(fpath, "JPEG", quality=88, optimize=True)

    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if repo:
        try:
            subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=False)
            subprocess.run(["git", "config", "user.email", "github-actions[bot]@users.noreply.github.com"], check=False)
            subprocess.run(["git", "add", fpath], check=True)
            subprocess.run(["git", "commit", "-m", f"Add banner {fname}"], check=False)
            subprocess.run(["git", "push"], check=True)
            img_url = f"https://raw.githubusercontent.com/{repo}/main/banners/{fname}"

            # GitHub raw URL ke live hone ka wait karein (taaki Blogger homepage thumbnail pakka uthaye)
            for _ in range(5):
                time.sleep(3)
                try:
                    chk = requests.head(img_url, headers=HEADERS, timeout=8, allow_redirects=True)
                    if chk.status_code == 200:
                        print(f"✅ Banner image verified LIVE (200 OK) on GitHub: {img_url}")
                        return img_url
                except Exception:
                    pass

            print(f"✅ Banner image pushed to GitHub: {img_url}")
            return img_url
        except Exception as e:
            print(f"⚠️ Git push banner error: {e}")
    return None


def load_bold_font(size):
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def build_post_banner_html(banner_info, alt_text):
    W, H_IMG = 1200, 630
    bg_img = None

    # 1. HD FLUX model se topic photo generate karein aur watermark crop karein
    try:
        img_prompt = get_topic_image_prompt(alt_text)
        seed = random.randint(1, 999999)
        pollinations_url = (
            f"https://image.pollinations.ai/prompt/{quote(img_prompt)}"
            f"?width=1280&height=760&model=flux&nologo=true&enhance=true&seed={seed}"
        )
        img_res = requests.get(pollinations_url, headers=HEADERS, timeout=60)
        if img_res.status_code == 200 and len(img_res.content) > 10000:
            raw_img = Image.open(BytesIO(img_res.content)).convert("RGBA")
            # Niche ke 70px crop karein taaki koi watermark na bache
            rw, rh = raw_img.size
            cropped = raw_img.crop((0, 0, rw, max(100, rh - 70)))
            bg_img = cropped.resize((W, H_IMG), Image.Resampling.LANCZOS)
            print("🎨 HD FLUX Topic Image generated & watermark cropped!")
        else:
            print(f"⚠️ Pollinations status {img_res.status_code}, using clean fallback.")
    except Exception as e:
        print(f"⚠️ AI Image fallback: {e}")

    if bg_img is None:
        bg_img = Image.new("RGBA", (W, H_IMG), (15, 41, 36, 255))

    # 2. Left side par dark gradient overlay lagayein taaki text ekdum sharp dikhe
    overlay = Image.new("RGBA", (W, H_IMG), (0, 0, 0, 0))
    ov_draw = ImageDraw.Draw(overlay)
    for x in range(W):
        if x < 540:
            alpha = 215
        elif x < 880:
            alpha = int(215 * (1 - (x - 540) / 340))
        else:
            alpha = 0
        ov_draw.line([(x, 0), (x, H_IMG)], fill=(10, 25, 22, alpha))
    bg_img = Image.alpha_composite(bg_img, overlay)

    draw = ImageDraw.Draw(bg_img)

    # Left accent bar (Yellow)
    draw.rectangle([(0, 0), (16, H_IMG)], fill=(250, 204, 21, 255))

    # 3. Recruitment Text (Clean Bold English + Numbers — Zero Matra Bug)
    eng_title = re.sub(r"[^\x00-\x7F]+", " ", str(alt_text))
    eng_title = re.sub(r"\s+", " ", eng_title).strip(" -:|") or "SARKARI NAUKRI UPDATE 2026"
    line1 = clean_banner_text(banner_info.get("line1", eng_title), 24).upper()
    line2 = clean_banner_text(eng_title, 34)
    raw_hl = re.sub(r"[^\x00-\x7F]+", " ", str(banner_info.get("highlight", "APPLY ONLINE"))).strip(" :-|")
    if not raw_hl or raw_hl.isdigit():
        raw_hl = f"TOTAL POSTS: {raw_hl}" if raw_hl.isdigit() else "APPLY ONLINE"
    highlight = clean_banner_text(raw_hl, 24).upper()

    f_brand = load_bold_font(28)
    f_line1 = load_bold_font(54 if len(line1) <= 18 else 44)
    f_line2 = load_bold_font(34 if len(line2) <= 26 else 28)
    f_badge = load_bold_font(34)
    f_foot = load_bold_font(28)

    # Top Brand Tag (wider box so 'M' never cuts)
    draw.rounded_rectangle([(52, 42), (485, 92)], radius=10, fill=(250, 204, 21, 255))
    draw.text((70, 52), "FAST UPDATE BY SHIVAM", font=f_brand, fill=(10, 25, 22, 255))

    # Main Recruitment Heading
    draw.text((54, 145), line1, font=f_line1, fill=(255, 255, 255, 255))
    draw.text((54, 235), line2, font=f_line2, fill=(226, 232, 240, 255))

    # Yellow Highlight Pill (Vacancy / Status)
    draw.rounded_rectangle([(52, 325), (620, 398)], radius=12, fill=(250, 204, 21, 255))
    draw.text((74, 342), highlight, font=f_badge, fill=(15, 23, 42, 255))

    # Bottom Dark Strip
    draw.rectangle([(0, H_IMG - 86), (W, H_IMG)], fill=(9, 25, 22, 240))
    draw.rectangle([(0, H_IMG - 90), (W, H_IMG - 86)], fill=(250, 204, 21, 255))
    draw.text((52, H_IMG - 60), "LATEST GOVT JOB & EXAM UPDATE", font=f_foot, fill=(255, 255, 255, 255))
    draw.text((W - 385, H_IMG - 60), "fastupdatebyshivam.in", font=f_foot, fill=(250, 204, 21, 255))

    # 4. Right side mein BADA gol logo lagayein (170x170 px)
    img_files = []
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "banners"]
        for f in files:
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                img_files.append(os.path.join(root, f))
    img_files.sort(key=lambda x: (0 if "logo" in os.path.basename(x).lower() else 1, x.lower()))

    if img_files:
        try:
            logo = Image.open(img_files[0]).convert("RGBA")
            logo_size = 170
            logo = logo.resize((logo_size, logo_size), Image.Resampling.LANCZOS)

            mask = Image.new("L", (logo_size, logo_size), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, logo_size, logo_size), fill=255)

            border = 8
            ring_size = logo_size + border * 2
            ring = Image.new("RGBA", (ring_size, ring_size), (0, 0, 0, 0))
            ImageDraw.Draw(ring).ellipse((0, 0, ring_size, ring_size), fill=(250, 204, 21, 255))
            ring.paste(logo, (border, border), mask)

            bg_img.paste(ring, (W - ring_size - 32, 28), ring)
            print(f"✅ Large Logo placed on Right Side: {img_files[0]}")
        except Exception as e:
            print(f"⚠️ Logo paste error: {e}")

    # 5. GitHub par save & push karke asli <img> tag + top thumbnail tag return karein
    img_url = save_and_push_banner_image(bg_img, alt_text)
    if img_url:
        visible_banner = (
            f'<div class="separator" style="clear:both; text-align:center; margin:20px 0;">'
            f'<a href="{img_url}" style="margin-left:1em; margin-right:1em;">'
            f'<img border="0" src="{img_url}" alt="{escape(alt_text)}" width="1200" height="630" '
            f'style="width:100%; max-width:820px; height:auto; border-radius:12px; box-shadow:0 8px 20px rgba(0,0,0,0.18); display:block; margin:0 auto;" />'
            f'</a></div>'
        )
        top_thumb = (
            f'<div class="separator" style="display:none;">'
            f'<a href="{img_url}"><img border="0" src="{img_url}" alt="{escape(alt_text)}" width="1200" height="630" /></a>'
            f'</div>'
        )
        return visible_banner, top_thumb
    return "", ""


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
        return json.loads(match.group(0), strict=False)
    return json.loads(text, strict=False)


def main():
    MAX_POSTS_PER_RUN = 2  # Har run mein maximum 2 posts publish/update hongi
    posts_done = 0
    failed_this_run = set()

    posted_urls = load_posted()
    client = genai.Client(api_key=GEMINI_API_KEY)
    token = get_google_access_token()
    existing_posts = get_recent_blogger_posts(token)

    # Max 15 attempts taaki 2 fresh posts mil sakein aur error hone par agla link try ho
    for attempt in range(1, 16):
        if posts_done >= MAX_POSTS_PER_RUN:
            print(f"🎉 Target poora hua! Is run mein {posts_done} posts publish/update ho chuki hain.")
            break

        print(f"\n🔄 --- Attempt {attempt}/15 (Published: {posts_done}/{MAX_POSTS_PER_RUN}) ---")
        chosen = fetch_best_new_link(posted_urls + list(failed_this_run))
        if not chosen:
            print("Koi naya valid job/result update nahi mila.")
            break

        print(f"Selected topic: {chosen['title']} -> {chosen['url']}")
        page_text, official_links = fetch_page_data(chosen["url"])

        if len(page_text) < 400:
            print("Page par paryapt data nahi mila, agla link check kar rahe hain...")
            posted_urls.append(chosen["url"])
            save_posted(posted_urls)
            continue

        cur_yr = datetime.now().year
        if str(cur_yr) not in page_text and str(cur_yr + 1) not in page_text:
            print(f"⏭️ Dead/Purana post skip kiya: {chosen['title']} — Agla link check kar rahe hain...")
            posted_urls.append(chosen["url"])
            save_posted(posted_urls)
            continue

        # Strict 2-3 Day Freshness & Expired Exam/Last-Date Check
        if not is_post_fresh_and_valid(client, chosen["title"], page_text):
            print(f"⏭️ Purana (>3 din) ya Expired Exam/Date post skip kiya: {chosen['title']}")
            posted_urls.append(chosen["url"])
            save_posted(posted_urls)
            continue

        # Layer 1 + Layer 2 Strict Verification
        candidate = find_candidate_post(chosen["title"], existing_posts)
        matched_post = None
        if candidate:
            print(f"🔎 Match mila: '{candidate['title']}' — 7 parameters check ho rahe hain...")
            old_pub, old_plain = get_post_plain_text(token, candidate["id"])
            action = verify_same_recruitment_with_ai(
                client, chosen["title"], page_text, candidate["title"], old_pub, old_plain
            )
            if action == "SKIP_DUPLICATE":
                print("⏭️ EXACT DUPLICATE (Same Dates/Vacancy, koi naya update nahi) — Agla link check kar rahe hain...")
                posted_urls.append(chosen["url"])
                save_posted(posted_urls)
                continue
            elif action == "UPDATE_EXISTING":
                matched_post = candidate
                print(f"🔄 Confirmed NEW UPDATE! Updating Post ID: {matched_post['id']}")
            else:
                print("🆕 Verified DIFFERENT Recruitment! Creating fresh post.")

        official_links = research_and_verify_official_links(client, chosen["title"], page_text, official_links)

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
           - **7th Section — Salary, Basic Pay & Gross Salary:**
             `<h2 style="background:linear-gradient(90deg,#9f1239,#e11d48); color:#ffffff; padding:11px 16px; border-radius:8px; font-size:19px; font-weight:800; margin:24px 0 12px 0;">💸 वेतनमान एवं ग्रॉस सैलरी (Salary & Gross Salary)</h2>` (Detailed Table MUST include: **मूल वेतन (Basic Pay)**, **पे लेवल (Pay Level)**, **भत्ते (DA, HRA, TA Allowances)**, **अनुमानित ग्रॉस सैलरी (Estimated Gross Salary)**, और **इन-हैंड सैलरी (In-Hand Salary)**)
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
           - `highlight`: Max 22 chars (STRICTLY IN ENGLISH ONLY, NO Hindi/Devanagari. For ANY Recruitment/Vacancy post, you MUST write the exact vacancy count like "TOTAL POSTS: 1458" or "1458 VACANCIES". Only use "ADMIT CARD OUT" / "RESULT OUT" / "ANSWER KEY OUT" if it is NOT a vacancy post or if total posts are genuinely not given in the notice.)
           - `bottom_date`: Max 30 chars (Short Last Date in Hindi)

        Topic: {chosen['title']}
        Official Links Found on Page (USE ONLY THESE EXACT URLs):
        {json.dumps(official_links, ensure_ascii=False, indent=2)}

        Source Page Content:
        {page_text}

        IMPORTANT OUTPUT FORMAT:
        Return ONLY a valid JSON object with these 5 keys (no markdown backticks, no extra text):
        1. "post_title": SEO optimized Hindi-English Post Title
        2. "labels": [EXACTLY ONE matching category from: "Latest Jobs" | "Result" | "Admit Card" | "Answer Key" | "Admission" | "Syllabus" | "Scholarship" | "Exam Date", plus optionally 1 short Board/State name. NEVER add "Sarkari Naukri" or multiple category labels!]
        3. "summary": 2-line pure Devanagari Hindi summary for Telegram channel
        4. "banner": {{"line1": "...", "line2": "...", "highlight": "...", "bottom_date": "..."}}
        5. "html_content": Complete Blogger HTML code (single line, no newlines, no html/head/body/H1 tags).
        """

        try:
            gen_res = generate_with_retry(
                client=client,
                model=MODEL_NAME,
                contents=article_prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=16384,
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
                max_retries=2,
                wait_seconds=30,
            )
            post_data = extract_json(gen_res.text)
        except Exception as e:
            print(f"⚠️ API / JSON Error (script crash nahi hogi, agli post try kar rahe hain): {e}")
            failed_this_run.add(chosen["url"])
            time.sleep(10)
            continue

        banner_html, top_thumb_html = build_post_banner_html(post_data.get("banner", {}), post_data["post_title"])

        toc_fix_css = (
            "<style>"
            ".toc, #toc, .toc-wrap, .toc-box, [class*='toc'] { background: #f8fafc !important; color: #0f172a !important; border: 1px solid #cbd5e1 !important; border-radius: 10px !important; }"
            ".toc a, #toc a, [class*='toc'] a, [class*='toc'] li, [class*='toc'] span, [class*='toc'] div { color: #1e293b !important; font-size: 16px !important; }"
            "</style>"
        )

        clean_html = re.sub(r"\s*\n\s*", "", post_data["html_content"]).strip()
        final_html = top_thumb_html + toc_fix_css + insert_banner_in_middle(clean_html, banner_html)

        try:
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
        except Exception as e:
            print(f"⚠️ Blogger Publish Error (agli post try kar rahe hain): {e}")
            failed_this_run.add(chosen["url"])
            continue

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
        posts_done += 1
        existing_posts = get_recent_blogger_posts(token)
        time.sleep(5)


if __name__ == "__main__":
    main()
