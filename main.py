import os
import json
import re
from urllib.parse import urljoin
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

# --- ENV VARIABLES ---
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BLOG_ID = os.environ["BLOGGER_BLOG_ID"]
CLIENT_ID = os.environ["BLOGGER_CLIENT_ID"]
CLIENT_SECRET = os.environ["BLOGGER_CLIENT_SECRET"]
REFRESH_TOKEN = os.environ["BLOGGER_REFRESH_TOKEN"]


def load_posted():
    if os.path.exists(POSTED_FILE):
        with open(POSTED_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_posted(posted_list):
    with open(POSTED_FILE, "w", encoding="utf-8") as f:
        json.dump(posted_list[-500:], f, indent=2)


def fetch_new_links(posted_urls):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    }
    new_items = []
    seen = set()
    for url in SOURCE_URLS:
        try:
            res = requests.get(url, headers=headers, timeout=15)
            print(f"Scanned {url} -> Status: {res.status_code}")
            if res.status_code != 200:
                continue
            soup = BeautifulSoup(res.text, "html.parser")
            for a in soup.find_all("a", href=True):
                title = a.get_text(" ", strip=True)
                full_url = urljoin(url, a["href"])
                if (
                    len(title) > 15
                    and full_url.startswith("http")
                    and full_url not in posted_urls
                    and full_url not in seen
                ):
                    seen.add(full_url)
                    new_items.append({"title": title, "url": full_url})
        except Exception as e:
            print(f"Error scanning {url}: {e}")
    return new_items[:40]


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
    candidates = fetch_new_links(posted_urls)
    client = genai.Client(api_key=GEMINI_API_KEY)

    if candidates:
        pick_prompt = f"""
        Niche diye gaye latest sarkari job/admit card/result links mein se SIRF 1 sabse zyada searchable aur high-demand update chuno (jaise SSC, Railway, UP Police, UPSSSC, Banking, Board Result/Admit Card).
        Sirf valid JSON return karo: {{"title": "...", "url": "..."}}
        Links: {json.dumps(candidates, ensure_ascii=False)}
        """
        pick_res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=pick_prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        chosen = extract_json(pick_res.text)
    else:
        print("Direct scraping se link nahi mila, Gemini Search se latest update khoj rahe hain...")
        search_prompt = f"""
        Aaj ki sabse latest aur sabse zyada searchable Indian Sarkari Naukri, Admit Card ya Result update khojo jo in URLs/topics mein pehle se na ho: {json.dumps(posted_urls[-20:], ensure_ascii=False)}.
        Sirf valid JSON return karo: {{"title": "...", "url": "official ya reliable source URL"}}
        """
        pick_res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=search_prompt,
            config=types.GenerateContentConfig(tools=[{"google_search": {}}]),
        )
        chosen = extract_json(pick_res.text)

    print(f"Selected topic: {chosen['title']} -> {chosen['url']}")

    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        master_rules = f.read()

    article_prompt = f"""
    {master_rules}

    Source Link: {chosen['url']}
    Topic: {chosen['title']}

    IMPORTANT OUTPUT FORMAT:
    Sirf ek valid JSON object return karo jisme yeh 3 keys hon (koi extra text ya markdown backticks nahi):
    1. "post_title": SEO optimized Hindi-English Post Title
    2. "labels": ["Latest Jobs" ya "Admit Card" ya "Result", "Sarkari Naukri"]
    3. "html_content": Pura Blogger HTML code (single line mein, bina kisi newline ya empty line ke, bina html/head/body/H1 tag ke).
    """
    gen_res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=article_prompt,
        config=types.GenerateContentConfig(tools=[{"google_search": {}}]),
    )

    post_data = extract_json(gen_res.text)
    clean_html = re.sub(r"\s*\n\s*", "", post_data["html_content"]).strip()

    result = post_to_blogger(post_data["post_title"], clean_html, post_data.get("labels", []))
    print(f"Blogger par save ho gaya! Post ID: {result.get('id')}")

    posted_urls.append(chosen["url"])
    save_posted(posted_urls)


if __name__ == "__main__":
    main()
