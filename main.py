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
IS_DRAFT = False  # Live publish + Telegram share ke liye False rakhein (Draft ke liye True)
POSTED_FILE = "posted.json"
PROMPT_FILE = "prompt.txt"
MODEL_NAME = "gemini-3.5-flash-lite"

# --- ENV VARIABLES ---
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BLOG_ID = os.environ["BLOGGER_BLOG_ID"]
CLIENT_ID = os.environ["BLOGGER_CLIENT_ID"]
CLIENT_SECRET = os.environ["BLOGGER_CLIENT_SECRET"]
REFRESH_TOKEN = os.environ["BLOGGER_REFRESH_TOKEN"]
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "@FastUpdateByShivam").strip()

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
    "ssc", "upsc", "rrb", "ibps", "sbi", "upsssc", "uppsc", "bpsc", "dsssb", "mppsc", "yojna", "yojana",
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


def load_logo_data_uri():
    files = os.listdir(".")
    img_files = [f for f in files if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
    img_files.sort(key=lambda x: (0 if "logo" in x.lower() else 1, x.lower()))
    if img_files:
        fname = img_files[0]
        ext = fname.lower().rsplit(".", 1)[-1]
        mime = "image/png" if ext == "png" else ("image/webp" if ext == "webp" else "image/jpeg")
        with open(fname, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        print(f"Logo loaded successfully: {fname}")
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
        logo_svg = f'''
  <circle cx="115" cy="92" r="49" fill="#facc15"/>
  <image href="{logo_uri}" xlink:href="{logo_uri}" x="69" y="46" width="92" height="92" clip-path="url(#logoClip)" preserveAspectRatio="xMidYMid slice"/>'''
    else:
        logo_svg = '''
  <circle cx="115" cy="92" r="44" fill="#091512" stroke="#facc15" stroke-width="4"/>
  <text x="115" y="88" text-anchor="middle" fill="#ffffff" font-family="Segoe UI, Arial, sans-serif" font-size="16" font-weight="900">FAST</text>
  <text x="115" y="108" text-anchor="middle" fill="#facc15" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="800">UPDATE</text>'''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1200 630" width="1200" height="630">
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
    <clipPath id="logoClip"><circle cx="115" cy="92" r="46"/></clipPath>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <circle cx="180" cy="260" r="240" fill="#ffffff" fill-opacity="0.04"/>
  <circle cx="1100" cy="120" r="180" fill="#facc15" fill-opacity="0.06"/>
  <rect x="0" y="0" width="18" height="630" fill="url(#accent)"/>
  {logo_svg}
  <text x="185" y="104" fill="#ffffff" font-family="Segoe UI, Arial, sans-serif" font-size="38" font-weight="800">Fast Update <tspan fill="#facc15">by Shivam</tspan></text>
  <text x="80" y="245" fill="#ffffff" font-family="Segoe UI, Noto Sans Devanagari, Arial, sans-serif" font-size="{f1}" font-weight="900">{line1}</text>
  <text x="80" y="335" fill="#f1f5f9" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="{f2}" font-weight="800">{line2}</text>
  <text x="80" y="438" fill="#facc15" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="{f3}" font-weight="900">{highlight}</text>
  <rect x="0" y="510" width="1200" height="5" fill="url(#accent)"/>
  <rect x="0" y="515" width="1200" height="115" fill="#091916"/>
  <text x="65" y="585" fill="#ffffff" font-family="Noto Sans Devanagari, Segoe UI, Arial, sans-serif" font-size="34" font-weight="700">{bottom_date}</text>
  <text x="1135" y="585" text-anchor="end" fill="#fde047" font-family="Segoe UI, Arial, sans-serif" font-size="34" font-weight="800">fastupdatebyshivam.in</text>
</svg>'''

    b64_svg = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (
        f'<div style="text-align:center; margin:24px 0;">'
        f'<img src="data:image/svg+xml;base64,{b64_svg}" alt="{escape(alt_text)}" '
        f'style="width:100%; max-width:820px; height:auto; border-radius:12px; '
        f'box-shadow:0 8px 20px rgba(0,0,0,0.18); display:block; margin:0 auto;" />'
        f'</div>'
    )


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


def send_to_telegram(title, post_url, banner_info):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram credentials missing, skipping Telegram share.")
        return
    if IS_DRAFT or not post_url:
        print("Post Draft mein hai, isliye Telegram par share nahi kiya.")
        return

    highlight = banner_info.get("highlight", "नया सरकारी अपडेट")
    bottom_date = banner_info.get("bottom_date", "पूरी जानकारी और लिंक नीचे देखें")

    msg = (
        f"🚨 <b>{escape(title)}</b>\n\n"
        f"📌 <b>मुख्य अपडेट:</b> {escape(str(highlight))}\n"
        f"📅 <b>तिथि:</b> {escape(str(bottom_date))}\n\n"
        f"👉 <b>पूरी जानकारी और Apply Link:</b>\n{post_url}\n\n"
        f"📢 जुड़ें: @FastUpdateByShivam | 🌐 fastupdatebyshivam.in"
    )
    try:
        tg_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        res = requests.post(
            tg_url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": msg,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=15,
        )
        if res.status_code == 200:
            print("Telegram par successfully share ho gaya!")
        else:
            print(f"Telegram share error: {res.status_code} -> {res.text}")
    except Exception as e:
        print(f"Telegram exception: {e}")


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

    CRITICAL QUALITY, SEO & DESIGN INSTRUCTIONS (MUST FOLLOW 100%):
    1. NO COMPETITOR NAMES: Yeh post sirf `https://fastupdatebyshivam.in` ke liye hai. Kisi bhi dusre portal (FreeJobAlert, SarkariResult, RojgarResult, etc.) ka naam ya link KAHIN BHI mat dalna.
    2. FULL SEO OPTIMIZATION:
       - Primary keyword (jaise Exam/Yojana Name + 2026 + Online Form/Notification/Apply Online) ko `post_title`, first paragraph (pehle 100 words), `<h2>` headings aur FAQs mein naturally include karo.
       - Related Hindi + English LSI keywords (Eligibility, Last Date, Salary, Application Fee, Selection Process, Official Website) use karo.
    3. LONG & DETAILED CONTENT (Minimum 1200+ words):
       - **Clean Intro + Quick Highlights Table:** (Sabse upar koi dark-blue hero box mat lagao, taaki Blogger ka Table of Contents white-on-white na ho. Seedhe clean intro paragraph aur Highlights Table se shuru karo.)
       - **Important Dates (Table)**
       - **Application Fee & Payment Mode (Detailed Table)**
       - **Age Limit & Age Relaxation (Detailed)**
       - **Vacancy Details & Eligibility (Detailed Table)**
       - **Salary, Pay Scale & Gross Salary Breakdown (Detailed Table):** Basic Pay, DA, HRA, TA, Gross Salary aur In-Hand Salary.
       - **Selection Process & Exam Pattern**
       - **How to Apply Online (Step-by-Step)**
       - **IMPORTANT LINKS SECTION (STRICT 2-COLUMN TABLE FORMAT — LEFT NAME, RIGHT BUTTON):**
         Is pure section ko is bold spotlight box mein wrap karo:
         `<div style="background: linear-gradient(135deg, #fffbeb 0%, #eff6ff 100%); border: 3px solid #1e3a8a; border-radius: 14px; padding: 16px; margin: 28px 0; box-shadow: 0 8px 24px rgba(30,58,138,0.18);">`
         Andar bold heading do: `<h2 style="background: #1e3a8a; color: #facc15; padding: 12px 16px; border-radius: 8px; font-size: 20px; font-weight: 800; text-align: center; margin: 0 0 14px 0;">🔗 Important Links (महत्वपूर्ण लिंक्स)</h2>`
         Iske andar STRICTLY ek **2-column HTML Table** banao (`<div style="overflow-x:auto;"><table style="width:100%; border-collapse:collapse; background:#ffffff; border:1px solid #cbd5e1;">`):
         * **Table Header:** Left `<th>` = `विवरण (Important Link Name)` (`width:60%`), Right `<th>` = `क्लिक करें (Action)` (`width:40%; text-align:center;`).
         * **Har Row (`<tr>`):**
           - **Left Column (`<td style="padding:12px 14px; border:1px solid #cbd5e1; font-weight:700; color:#0f172a; font-size:15px;">`):** Yahan link ka naam likho.
           - **Right Column (`<td style="padding:10px 12px; border:1px solid #cbd5e1; text-align:center;">`):** Yahan clickable button lagao (`<a href="URL" target="_blank" rel="noopener noreferrer" style="display:inline-block; min-width:130px; text-align:center; padding:8px 16px; border-radius:6px; font-weight:700; font-size:14px; color:#ffffff !important; text-decoration:none; background:#16a34a; box-shadow:0 2px 6px rgba(0,0,0,0.15);">Click Here</a>`).
           - Alag-alag rows ke buttons ke liye alag bright colors use karo (`#16a34a`, `#dc2626`, `#2563eb`, `#7c3aed`, `#ea580c`).
         * Niche diye gaye `Official Links Found on Page` mein jitne bhi kaam ke links mile hain, **UN SABHI KO** is 2-column table mein alag-alag row mein lagao, aur aakhiri row mein Left = `Latest Sarkari Jobs Update` aur Right = `Click Here` (`https://fastupdatebyshivam.in`) lagao.
       - **6 Detailed FAQs + JSON-LD FAQ Schema.**
    4. FONT & STYLING (Standard 16px Post Font):
       - Main wrapper: `<div style="font-family: 'Noto Sans Devanagari', 'Segoe UI', Roboto, Arial, sans-serif; color: #1e293b; line-height: 1.75; font-size: 16px; max-width: 100%; margin: 0 auto;">`
       - Section Headings (`<h2>`): `background: linear-gradient(90deg, #eff6ff 0%, #ffffff 100%); color: #1e3a8a; border-left: 5px solid #2563eb; padding: 10px 15px; border-radius: 6px; font-size: 20px; font-weight: 800; margin: 26px 0 14px 0;`
       - Tables: Wrap every table in `<div style="overflow-x: auto; margin: 14px 0;">` with `<table style="width: 100%; border-collapse: collapse; border: 1px solid #cbd5e1; font-size: 15px; background: #ffffff;">`, header `th` (`background: #1e3a8a; color: #ffffff; padding: 11px; text-align: left; border: 1px solid #cbd5e1;`), and `td` (`padding: 10px 12px; border: 1px solid #cbd5e1;`).
    5. BANNER TEXT DOUBLE-CHECK:
       - `banner` ke 4 fields chhote, complete aur spelling-checked hon (koi shabd adhoora na ho):
         * `line1`: Max 24 chars
         * `line2`: Max 28 chars
         * `highlight`: Max 22 chars
         * `bottom_date`: Max 30 chars

    Topic: {chosen['title']}
    Official Links Found on Page:
    {json.dumps(official_links, ensure_ascii=False, indent=2)}

    Source Page Content:
    {page_text}

    IMPORTANT OUTPUT FORMAT:
    Sirf ek valid JSON object return karo jisme yeh 4 keys hon (koi extra text ya markdown backticks nahi):
    1. "post_title": SEO optimized Hindi-English Post Title
    2. "labels": ["Latest Jobs" ya "Admit Card" ya "Result", "Sarkari Naukri"]
    3. "banner": {{"line1": "...", "line2": "...", "highlight": "...", "bottom_date": "..."}}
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
    banner_info = post_data.get("banner", {})
    banner_html = build_post_banner_html(banner_info, post_data["post_title"])

    toc_fix_css = (
        "<style>"
        ".toc, #toc, .toc-wrap, .toc-box, [class*='toc'] { background: #f8fafc !important; color: #0f172a !important; border: 1px solid #cbd5e1 !important; border-radius: 10px !important; }"
        ".toc a, #toc a, [class*='toc'] a, [class*='toc'] li, [class*='toc'] span, [class*='toc'] div { color: #1e293b !important; font-size: 18px !important; }"
        "</style>"
    )

    clean_html = re.sub(r"\s*\n\s*", "", post_data["html_content"]).strip()
    final_html = toc_fix_css + insert_banner_in_middle(clean_html, banner_html)

    result = post_to_blogger(post_data["post_title"], final_html, post_data.get("labels", []))
    post_url = result.get("url", "")
    print(f"Blogger par save ho gaya! Post ID: {result.get('id')} | URL: {post_url}")

    # Telegram Channel par auto share
    send_to_telegram(post_data["post_title"], post_url, banner_info)

    posted_urls.append(chosen["url"])
    save_posted(posted_urls)


if __name__ == "__main__":
    main()
