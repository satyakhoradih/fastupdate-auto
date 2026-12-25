import os
import json
import re
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from google import genai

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
    "ssc", "upsc", "rrb", "ibps", "sbi", "upsssc", "uppsc", "bpsc", "dsssb",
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
    # Homepage ya chhote category URLs ko skip karein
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
            # Header, nav aur footer ke links hata dein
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

        # Official aur important links nikalna
        official_links = []
        source_domain = urlparse(url).netloc
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            text = a.get_text(" ", strip=True)
            if href.startswith("http") and source_domain not in href:
                if any(k in href.lower() for k in [".gov.in", ".nic.in", ".org.in", ".pdf", "apply", "reg", "online", "exam"]):
                    official_links.append(f"{text}: {href}")

        text = soup.get_text("\n", strip=True)
        return text[:9000], official_links[:15]
    except Exception as e:
        print(f"Page read error: {e}")
        return "", []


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

    STRICT RULES:
    1. Yeh post sirf `fastupdatebyshivam.in` ke liye likhni hai. Kisi bhi competitor portal (jaise FreeJobAlert, SarkariResult, RojgarResult, etc.) ka naam ya link post mein KAHIN BHI mat dalna.
    2. Niche diye gaye Source Page Content se saari asli details (Important Dates, Application Fee, Age Limit, Vacancy Details, Eligibility, Selection Process) nikal kar apni bhasha mein detailed, unique aur high-quality Hindi-English (bracketed English) post likho.
    3. Important Links table mein SIRF niche diye gaye Official Links (ya official website) ka use karo.

    Topic: {chosen['title']}
    Official Links Found on Page:
    {json.dumps(official_links, ensure_ascii=False, indent=2)}

    Source Page Content:
    {page_text}

    IMPORTANT OUTPUT FORMAT:
    Sirf ek valid JSON object return karo jisme yeh 3 keys hon (koi extra text ya markdown backticks nahi):
    1. "post_title": SEO optimized Hindi-English Post Title
    2. "labels": ["Latest Jobs" ya "Admit Card" ya "Result", "Sarkari Naukri"]
    3. "html_content": Pura Blogger HTML code (prompt.txt ke pure design, colored tables, borders, aur FAQs ke sath, single line mein, bina html/head/body/H1 tag ke).
    """

    client = genai.Client(api_key=GEMINI_API_KEY)
    gen_res = client.models.generate_content(
        model=MODEL_NAME,
        contents=article_prompt,
    )

    post_data = extract_json(gen_res.text)
    clean_html = re.sub(r"\s*\n\s*", "", post_data["html_content"]).strip()

    result = post_to_blogger(post_data["post_title"], clean_html, post_data.get("labels", []))
    print(f"Blogger par save ho gaya! Post ID: {result.get('id')}")

    posted_urls.append(chosen["url"])
    save_posted(posted_urls)


if __name__ == "__main__":
    main()
