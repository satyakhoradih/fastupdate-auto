import os
import json
import time
import requests
from urllib.parse import urlparse
from bs4 import BeautifulSoup

# --- Environment Variables (GitHub Secrets) ---
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
BLOGGER_BLOG_ID = os.environ.get("BLOGGER_BLOG_ID")
BLOGGER_CLIENT_ID = os.environ.get("BLOGGER_CLIENT_ID")
BLOGGER_CLIENT_SECRET = os.environ.get("BLOGGER_CLIENT_SECRET")
BLOGGER_REFRESH_TOKEN = os.environ.get("BLOGGER_REFRESH_TOKEN")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

H = "https://"
G_API = ".".join(["www", "googleapis", "com"])
G_OAUTH = ".".join(["oauth2", "googleapis", "com"])
G_GEMINI = ".".join(["generativelanguage", "googleapis", "com"])
G_INDEX = ".".join(["indexing", "googleapis", "com"])
TG_API = ".".join(["api", "telegram", "org"])
TG_CH = H + ".".join(["t", "me"]) + "/FastUpdateByShivam"
MY_SITE = H + ".".join(["www", "fastupdatebyshivam", "in"])

SOURCES = [
    H + ".".join(["www", "sarkariresult", "com"]) + "/",
    H + ".".join(["www", "rojgarresult", "com"]) + "/",
    H + ".".join(["sarkarijobfind", "com"]) + "/",
    H + ".".join(["www", "allgovernmentjobs", "in"]) + "/",
    H + ".".join(["www", "freejobalert", "com"]) + "/"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def get_google_access_token():
    url = f"{H}{G_OAUTH}/token"
    payload = {
        "client_id": BLOGGER_CLIENT_ID,
        "client_secret": BLOGGER_CLIENT_SECRET,
        "refresh_token": BLOGGER_REFRESH_TOKEN,
        "grant_type": "refresh_token",
    }
    resp = requests.post(url, data=payload, timeout=20)
    resp.raise_for_status()
    return resp.json()["access_token"]


def get_existing_titles(access_token):
    url = f"{H}{G_API}/blogger/v3/blogs/{BLOGGER_BLOG_ID}/posts?maxResults=50&fields=items(title)"
    headers = {"Authorization": f"Bearer {access_token}"}
    resp = requests.get(url, headers=headers, timeout=20)
    if resp.status_code == 200:
        items = resp.json().get("items", [])
        return [item.get("title", "").lower() for item in items]
    return []


def fetch_latest_notification(existing_titles):
    """सिर्फ़ असली भर्ती/एडमिट कार्ड/रिजल्ट का पोस्ट लिंक निकालता है (होमपेज या पोर्टल नाम इग्नोर करता है)।"""
    banned_words = [
        "freejobalert", "sarkariresult", "sarkari result", "rojgarresult",
        "sarkarijobfind", "allgovernmentjobs", "android app", "ios app",
        "whatsapp", "telegram", "youtube", "privacy", "contact", "disclaimer",
        "government jobs |", "latest jobs |", "home", "about us", "syllabus"
    ]
    keywords = ["online form", "recruitment", "vacancy", "admit card", "result", "bharti", "answer key", "exam"]

    for src in SOURCES:
        try:
            r = requests.get(src, headers=HEADERS, timeout=15)
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                title = " ".join(a.get_text(strip=True).split())
                href = a["href"].strip()
                t_low = title.lower()

                if not href.startswith("http") or len(title) < 22 or len(title) > 130:
                    continue

                # होमपेज या कैटेगरी पेज को बाहर करें
                parsed = urlparse(href)
                path = parsed.path.strip("/")
                if len(path) < 10 or href.rstrip("/") == src.rstrip("/"):
                    continue

                if any(b in t_low for b in banned_words):
                    continue

                if any(k in t_low for k in keywords):
                    if not any(t_low[:22] in ex for ex in existing_titles):
                        return title, href
        except Exception as e:
            print(f"Source error ({src}): {e}")
    return None, None


def scrape_details(url):
    """नोटिफिकेशन पेज का टेक्स्ट और अंदर मौजूद असली ऑफिशियल सरकारी लिंक निकालता है।"""
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")

        # असली ऑफिशियल लिंक (.gov.in, .nic.in, .org.in, .ac.in, .pdf) निकालें
        official_links = []
        skip_domains = ["sarkariresult", "freejobalert", "rojgarresult", "sarkarijobfind", "allgovernmentjobs", "t.me", "whatsapp", "youtube", "facebook", "twitter", "instagram"]
        for a in soup.find_all("a", href=True):
            h = a["href"].strip()
            txt = a.get_text(strip=True)
            if h.startswith("http") and not any(sd in h.lower() for sd in skip_domains):
                if any(ext in h.lower() for ext in [".gov.", ".nic.", ".org.", ".ac.", ".pdf", "apply", "reg", "exam", "admit"]):
                    official_links.append(f"{txt}: {h}")
            if len(official_links) >= 5:
                break

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        raw_text = soup.get_text(separator="\n", strip=True)[:5500]
        return raw_text, official_links
    except Exception as e:
        print(f"Scrape error: {e}")
        return "", []


def generate_seo_post(topic, raw_text, official_links):
    gemini_url = f"{H}{G_GEMINI}/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    links_str = "\n".join(official_links) if official_links else f"Official Website: {MY_SITE}"

    svg_banner = """
    <div style="text-align:center;margin:20px 0;">
      <svg width="100%" height="90" viewBox="0 0 600 90" xmlns="http://www.w3.org/2000/svg" style="max-width:600px;border-radius:10px;box-shadow:0 4px 10px rgba(0,0,0,0.12);">
        <defs><linearGradient id="fg" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" style="stop-color:#0f2027"/><stop offset="50%" style="stop-color:#203a43"/><stop offset="100%" style="stop-color:#2c5364"/></linearGradient></defs>
        <rect width="600" height="90" fill="url(#fg)" rx="10"/>
        <text x="50%" y="42%" dominant-baseline="middle" text-anchor="middle" fill="#ffffff" font-family="Arial, sans-serif" font-size="24" font-weight="bold">FastUpdateByShivam</text>
        <text x="50%" y="74%" dominant-baseline="middle" text-anchor="middle" fill="#ffd700" font-family="Arial, sans-serif" font-size="14">सरकारी नौकरी • एडमिट कार्ड • रिजल्ट • सबसे तेज़ अपडेट</text>
      </svg>
    </div>
    """

    prompt = f"""
    आप FastUpdateByShivam ({MY_SITE}) के लिए एक अनुभवी हिंदी-अंग्रेज़ी (Hinglish) सरकारी नौकरी राइटर हैं।
    नीचे दी गई भर्ती/अपडेट की जानकारी के आधार पर एक क्लीन, SEO-फ्रेंडली HTML आर्टिकल लिखें।

    टॉपिक: {topic}
    सोर्स डेटा: {raw_text}
    ऑफिशियल लिंक्स:
    {links_str}

    सख्त नियम (इनका पालन अनिवार्य है):
    1. आर्टिकल में कहीं भी FreeJobAlert, SarkariResult, RojgarResult या किसी अन्य जॉब पोर्टल का नाम या लिंक बिल्कुल न लिखें। केवल आधिकारिक विभाग और FastUpdateByShivam का नाम लिखें।
    2. केवल HTML बॉडी कंटेंट दें (कोई ```html या markdown टैग न लगाएँ)।
    3. पूरे पोस्ट का बेस फॉन्ट साइज 16px (`style="font-size:16px;line-height:1.7;"`) रखें।
    4. सभी HTML टेबल 100% मोबाइल-रिस्पॉन्सिव होनी चाहिए ताकि दाईं तरफ़ से बिल्कुल न कटें। हर `<table>` टैग में यही स्टाइल लगाएँ:
       `style="width:100%;border-collapse:collapse;table-layout:fixed;word-wrap:break-word;font-size:15px;margin:15px 0;"`
       और हर `<th>` / `<td>` में `style="padding:10px;border:1px solid #ddd;word-break:break-word;"` लगाएँ।
    5. आर्टिकल का क्रम बिल्कुल यही होना चाहिए:
       - **पहला सेक्शन (परिचय / Intro):** इस भर्ती/एडमिट कार्ड/रिजल्ट के बारे में 2–3 लाइन का संक्षिप्त परिचय।
       - **दूसरा सेक्शन (Table of Contents - TOC):** परिचय (Intro) के ठीक तुरंत बाद एक क्लीन TOC बॉक्स बनाएँ (`#highlights`, `#dates`, `#fees`, `#eligibility`, `#links`)।
       - **तीसरा सेक्शन (Highlights Table):** TOC बॉक्स के ठीक नीचे `id="highlights"` हेडिंग के साथ मुख्य जानकारी की 2-कॉलम Highlights टेबल बनाएँ।
       - **चौथा सेक्शन (विस्तृत जानकारी):** Important Dates (`id="dates"`), Application Fee (`id="fees"`), और Eligibility/Vacancy Details (`id="eligibility"`)।
       - **मिडल बैनर:** विस्तृत जानकारी के बीच में यह मिडल बैनर शामिल करें: {svg_banner}
       - **आखिरी सेक्शन (Important Links):** सबसे नीचे `id="links"` हेडिंग के साथ 2-कॉलम की टेबल बनाएँ (Column 1: 60% width, Column 2: 40% width)। इसमें ऊपर दिए गए ऑफिशियल लिंक्स, Official Website, और Telegram ({TG_CH}) का लिंक दें।
    6. JSON में आउटपुट दें: {{"title": "SEO Title", "labels": ["Latest Job"], "html": "Full HTML content", "summary": "2-line Hindi summary for Telegram"}}
    """

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    resp = requests.post(gemini_url, json=payload, timeout=60)
    resp.raise_for_status()
    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)


def publish_to_blogger(access_token, title, html_content, labels):
    url = f"{H}{G_API}/blogger/v3/blogs/{BLOGGER_BLOG_ID}/posts/"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    body = {
        "kind": "blogger#post",
        "title": title,
        "content": html_content,
        "labels": labels
    }
    resp = requests.post(url, headers=headers, json=body, timeout=30)
    resp.raise_for_status()
    return resp.json().get("url")


def submit_to_google_indexing(access_token, post_url):
    url = f"{H}{G_INDEX}/v3/urlNotifications:publish"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    payload = {
        "url": post_url,
        "type": "URL_UPDATED"
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=20)
    if resp.status_code == 200:
        print(f"✅ Google Indexing Submitted: {post_url}")
    else:
        print(f"⚠️ Google Indexing Error ({resp.status_code}): {resp.text}")


def send_to_telegram(title, summary, post_url):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    url = f"{H}{TG_API}/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    msg = (
        f"📢 <b>{title}</b>\n\n"
        f"{summary}\n\n"
        f"🔗 <b>पूरी जानकारी व अप्लाई लिंक:</b>\n{post_url}\n\n"
        f"📲 जुड़ें: @FastUpdateByShivam"
    )
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": msg,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    resp = requests.post(url, json=payload, timeout=20)
    if resp.status_code == 200:
        print("✅ Telegram Shared Successfully!")
    else:
        print(f"⚠️ Telegram Error: {resp.text}")


def main():
    print("🚀 Starting FastUpdate Automation...")
    access_token = get_google_access_token()
    existing_titles = get_existing_titles(access_token)

    topic, source_url = fetch_latest_notification(existing_titles)
    if not topic:
        print("ℹ️ कोई नई अपडेट नहीं मिली।")
        return

    print(f"📌 Found New Update: {topic} ({source_url})")
    raw_text, official_links = scrape_details(source_url)
    post = generate_seo_post(topic, raw_text, official_links)

    post_url = publish_to_blogger(
        access_token,
        post["title"],
        post["html"],
        post.get("labels", ["Latest Job"])
    )
    print(f"✅ Published on Blogger: {post_url}")

    time.sleep(3)
    submit_to_google_indexing(access_token, post_url)
    send_to_telegram(post["title"], post.get("summary", ""), post_url)


if __name__ == "__main__":
    main()
    
