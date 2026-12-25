import os
import json
import re
import base64
from html import escape
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from google import genai
from google.genai import types

# --- SETTINGS ---
SOURCE_URLS = [
    "https://www.sarkariresult.com/",
    "https://www.freejobalert.com/",
    "https://www.rojgarresult.com/",
    "https://sarkarijobfind.com/",
    "https://www.jobrojgar.com/",
    "https://officialsarkariresult.com/",
    "https://allgovernmentjobs.in/",
    "https://jobsarkari.com/",
]
IS_DRAFT = True  # Direct publish ke liye False karein
POSTED_FILE = "posted.json"
PROMPT_FILE = "prompt.txt"
MODEL_NAME = "gemini-3.5-flash-lite"

# --- ENV VARIABLES ---
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BLOG_ID = os.environ["BLOGGER_BLOG_ID"]
CLIENT_ID = os.environ["BLOGGER_CLIENT_ID"]
CLIENT_SECRET = os.environ["BLOGGER_CLIENT_SECRET"]
REFRESH_TOKEN = os.environ["BLOGGER_REFRESH_TOKEN"]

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
]

GOOD_JOB_WORDS = [
    "recruitment", "vacancy", "admit card", "result", "online form",
    "answer key", "merit list", "notification", "bharti", "constable",
    "clerk", "officer", "teacher", "assistant", "engineer", "apprentice",
    "ssc", "upsc", "rrb", "ibps", "sbi", "upsssc", "uppsc", "bpsc", "dsssb", "mppsc",
]

SKIP_LINK_DOMAINS = [
    "t.me", "telegram", "whatsapp.com", "chat.whatsapp", "facebook.com",
    "instagram.com", "twitter.com", "x.com", "youtube.com", "youtu.be",
    "play.google.com", "sarkariresult", "freejobalert", "rojgarresult",
    "sarkarijobfind", "jobrojgar", "allgovernmentjobs", "jobsarkari",
]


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


def fetch_first_new_link(posted_urls):
    for url in SOURCE_URLS:
        try:
            res = requests.get(url, headers=HEADERS, timeout=15)
            print(f"Scanned {url} -> Status: {res.status_code}")
            if res.status_code != 200:
                continue
            soup = BeautifulSoup(res.text, "html.parser")
            for tag in soup(["header", "nav", "footer", "aside"]):
                tag.decompose()

            for a in soup.find_all("a", href=True):
                title = a.get_text(" ", strip=True)
                full_url = urljoin(url, a["href"])
                if full_url in posted_urls:
                    continue
                if is_valid_job_link(title, full_url, url):
                    return {"title": title, "url": full_url}
        except Exception as e:
            print(f"Error scanning {url}: {e}")
    return None


def fetch_page_data(url):
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        official_links = []
        seen_hrefs = set()
        source_domain = urlparse(url).netloc.replace("www.", "")

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            text = a.get_text(" ", strip=True)
            if not href.startswith("http") or href in seen_hrefs:
                continue
            h_low = href.lower()
            if source_domain in h_low or any(skip in h_low for skip in SKIP_LINK_DOMAINS):
                continue

            # Table row ka label bhi uthayein agar button par sirf "Click Here" likha ho
            label = text
            if len(label) < 4 or "click here" in label.lower():
                parent_tr = a.find_parent("tr")
                if parent_tr:
                    row_text = parent_tr.get_text(" ", strip=True)
                    label = row_text.replace(text, "").strip(" :-|") or text

            seen_hrefs.add(href)
            official_links.append(f"{label[:80]}: {href}")

        text = soup.get_text("\n", strip=True)
        return text[:12000], official_links[:30]
    except Exception as e:
        print(f"Page read error: {e}")
        return "", []


def build_post_banner_html(banner_info, alt_text):
    line1 = escape(str(banner_info.get("line1", "SARKARI NAUKRI 2026"))[:32])
    line2 = escape(str(banner_info.get("line2", "नई भर्ती अपडेट"))[:34])
    highlight = escape(str(banner_info.get("highlight", "ऑनलाइन आवेदन"))[:28])
    bottom_date = escape(str(banner_info.get("bottom_date", "आवेदन प्रक्रिया शुरू"))[:38])

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f2924"/>
      <stop offset="55%" stop-color="#173b34"/>
      <stop offset="100%" stop-color="#0b1f1b"/>
    </linearGradient>
    <linearGradient id="accent" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#facc15"/>
      <stop offset="100%" stop-color="#eab308"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <circle cx="180" cy="260" r="240" fill="#ffffff" fill-opacity="0.04"/>
  <circle cx="1100" cy="120" r="180" fill="#facc15" fill-opacity="0.06"/>
  <rect x="0" y="0" width="18" height="630" fill="url(#accent)"/>
  <circle cx="115" cy="92" r="42" fill="#091512" stroke="#facc15" stroke-width="4"/>
  <text x="115" y="88" text-anchor="middle" fill="#ffffff" font-family="Segoe UI, Arial, sans-serif" font-size="16" font-weight="900">FAST</text>
  <text x="115" y="108" text-anchor="middle" fill="#facc15" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="800">UPDATE</text>
  <text x="180" y="102" fill="#ffffff" font-family="Segoe UI, Arial, sans-serif" font-size="38" font-weight="800">Fast Update <tspan fill="#facc15">by Shivam</tspan></text>
  <text x="80" y="245" fill="#ffffff" font-family="Segoe UI, Noto Sans Devanagari, Arial, sans-serif" font-size="68" font-weight="900">{line1}</text>
  <text x="80" y="340" fill="#f1f5f9" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="56" font-weight="800">{line2}</text>
  <text x="80" y="445" fill="#facc15" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="64" font-weight="900">{highlight}</text>
  <rect x="0" y="510" width="1200" height="5" fill="url(#accent)"/>
  <rect x="0" y="515" width="1200" height="115" fill="#091916"/>
  <text x="65" y="585" fill="#ffffff" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="34" font-weight="700">{bottom_date}</text>
  <text x="1135" y="585" text-anchor="end" fill="#fde047" font-family="Segoe UI, Arial, sans-serif" font-size="34" font-weight="800">fastupdatebyshivam.in</text>
</svg>'''

    b64_svg = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (
        f'<div style="text-align:center; margin:0 0 22px 0;">'
        f'<img src="data:image/svg+xml;base64,{b64_svg}" alt="{escape(alt_text)}" '
        f'style="width:100%; max-width:820px; height:auto; border-radius:12px; '
        f'box-shadow:0 8px 20px rgba(0,0,0,0.18); display:block; margin:0 auto;" />'
        f'</div>'
    )


def get_blogger_access_token():
    res = requests.post(
        "https://oauth2.googleapis.com/token",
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


def post_to_blogger(title, html_content, labels):
    token = get_blogger_access_token()
    url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/?isDraft={'true' if IS_DRAFT else 'false'}"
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


def extract_json(text):
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    return json.loads(text)


def main():
    posted_urls = load_posted()
    chosen = fetch_first_new_link(posted_urls)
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

    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        master_rules = f.read()

    article_prompt = f"""
    {master_rules}

    CRITICAL QUALITY & DESIGN INSTRUCTIONS (MUST FOLLOW 100%):
    1. NO COMPETITOR NAMES: Yeh post sirf `https://fastupdatebyshivam.in` ke liye hai. Kisi bhi dusre portal (FreeJobAlert, SarkariResult, RojgarResult, etc.) ka naam ya link KAHIN BHI mat dalna.
    2. LONG & DETAILED CONTENT (Minimum 1200+ words): Short summary bilkul mat likhna! Har section ko poori gehrai (detail) se likho:
       - **Attractive Intro + Quick Highlights Card:** Department, Post Name, Total Vacancies, Qualification, Last Date, Job Location, Official Website.
       - **Important Dates (Table):** Notification Date, Apply Start, Last Date, Fee Last Date, Correction Date, Exam/Admit Card Date.
       - **Application Fee & Payment Mode (Detailed Table):** General, OBC, EWS, SC, ST, Female, PwBD sabki fee alag-alag + Payment Mode (UPI/Debit/Credit/Net Banking) + Refund rules (agar ho).
       - **Age Limit & Age Relaxation (Detailed):** Minimum Age, Maximum Age, Cut-off Date, aur Category-wise relaxation (OBC 3 years, SC/ST 5 years, PwBD 10 years etc.).
       - **Vacancy Details & Eligibility (Detailed Table):** Post-wise aur Category-wise posts + poori Educational Qualification, Experience, Physical Standard (agar lagu ho).
       - **Salary, Pay Scale & Gross Salary Breakdown (VERY IMPORTANT):** Pay Level / Basic Pay ke sath DA, HRA, TA, Medical aur other allowances samjhao, aur estimated **Gross Salary** aur **In-Hand Salary** ka clear table/breakdown do.
       - **Selection Process & Exam Pattern:** Har stage ko detail mein samjhao.
       - **How to Apply Online (Step-by-Step):** 6-8 clear numbered steps.
       - **ALL IMPORTANT LINKS TABLE (VERY IMPORTANT):** Sirf 2 buttons (Apply/Notification) par mat rukna! Niche diye gaye `Official Links Found on Page` mein jitne bhi kaam ke links mile hain (jaise Apply Online, New Registration, Candidate Login, Download Notification PDF, Syllabus, Exam Pattern, Admit Card, Result, Answer Key, Correction Link, Official Website), **UN SABHI KO** alag-alag rows aur stylish colorful buttons ke sath Important Links table mein lagao! Plus aakhiri row mein `Latest Sarkari Jobs Update` ka link `https://fastupdatebyshivam.in` lagao.
       - **6 Detailed FAQs:** Har FAQ ko styled box mein likho + niche JSON-LD FAQ schema add karo.

    3. ULTRA-PROFESSIONAL INLINE CSS DESIGN (Mobile Responsive):
       - Main wrapper: `<div style="font-family: 'Noto Sans Devanagari', 'Segoe UI', Roboto, Arial, sans-serif; color: #1e293b; line-height: 1.75; font-size: 16px; max-width: 100%; margin: 0 auto;">`
       - Section Headings (`<h2>`): `background: linear-gradient(90deg, #eff6ff 0%, #ffffff 100%); color: #1e3a8a; border-left: 5px solid #2563eb; padding: 10px 15px; border-radius: 6px; font-size: 20px; font-weight: 700; margin: 26px 0 14px 0;`
       - Tables: Wrap every table in `<div style="overflow-x: auto; margin: 14px 0;">` with `<table style="width: 100%; border-collapse: collapse; border: 1px solid #cbd5e1; font-size: 15px; background: #ffffff;">`, header `th` with `background: #1e3a8a; color: #ffffff; padding: 11px; text-align: left; border: 1px solid #cbd5e1;`, and `td` with `padding: 10px 12px; border: 1px solid #cbd5e1;`.
       - Buttons in Important Links: `display: inline-block; background: linear-gradient(135deg, #2563eb, #1d4ed8); color: #ffffff !important; padding: 8px 18px; border-radius: 25px; text-decoration: none; font-weight: 600; font-size: 14px;` (green `#16a34a` for Apply/Registration, red `#dc2626` for Notification/PDF, orange `#ea580c` for Admit Card/Result/Syllabus, purple `#7c3aed` for FastUpdate Home).
       - Highlight/Alert Boxes: `background: #fefce8; border: 1px solid #fde047; border-left: 5px solid #eab308; padding: 14px; border-radius: 8px; margin: 16px 0;`
       - FAQ Cards: `background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; margin-bottom: 10px;`

    Topic: {chosen['title']}
    Official Links Found on Page:
    {json.dumps(official_links, ensure_ascii=False, indent=2)}

    Source Page Content:
    {page_text}

    IMPORTANT OUTPUT FORMAT:
    Sirf ek valid JSON object return karo jisme yeh 4 keys hon (koi extra text ya markdown backticks nahi):
    1. "post_title": SEO optimized Hindi-English Post Title
    2. "labels": ["Latest Jobs" ya "Admit Card" ya "Result", "Sarkari Naukri"]
    3. "banner": {{"line1": "Short English Exam Name & Year (e.g. MPPSC 2027)", "line2": "Short Hindi Exam/Post Name (e.g. राज्य सेवा परीक्षा)", "highlight": "Total Posts ya Status Hindi mein (e.g. 361 पद ya एडमिट कार्ड जारी)", "bottom_date": "Short Apply/Last Date Hindi mein (e.g. आवेदन 26 दिसंबर 2026 से)"}}
    4. "html_content": Pura Blogger HTML code (single line mein, bina kisi newline ke, bina html/head/body/H1 tag ke).
    """

    client = genai.Client(api_key=GEMINI_API_KEY)
    gen_res = client.models.generate_content(
        model=MODEL_NAME,
        contents=article_prompt,
        config=types.GenerateContentConfig(
            max_output_tokens=8192,
            temperature=0.4,
        ),
    )

    post_data = extract_json(gen_res.text)
    banner_html = build_post_banner_html(post_data.get("banner", {}), post_data["post_title"])
    clean_html = banner_html + re.sub(r"\s*\n\s*", "", post_data["html_content"]).strip()

    result = post_to_blogger(post_data["post_title"], clean_html, post_data.get("labels", []))
    print(f"Blogger par save ho gaya! Post ID: {result.get('id')}")

    posted_urls.append(chosen["url"])
    save_posted(posted_urls)


if __name__ == "__main__":
    main()
