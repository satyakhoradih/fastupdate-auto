import os
import json
import time
import requests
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

SOURCES = [
    H + ".".join(["www", "sarkariresult", "com"]) + "/",
    H + ".".join(["www", "freejobalert", "com"]) + "/",
    H + ".".join(["www", "rojgarresult", "com"]) + "/",
    H + ".".join(["sarkarijobfind", "com"]) + "/",
    H + ".".join(["www", "allgovernmentjobs", "in"]) + "/"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def get_google_access_token():
    """OAuth Refresh Token से नया Access Token (Blogger + Indexing दोनों के लिए) प्राप्त करता है।"""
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
    """डुप्लीकेट पोस्ट से बचने के लिए ब्लॉग के हालिया टाइटल्स लाता है।"""
    url = f"{H}{G_API}/blogger/v3/blogs/{BLOGGER_BLOG_ID}/posts?maxResults=50&fields=items(title)"
    headers = {"Authorization": f"Bearer {access_token}"}
    resp = requests.get(url, headers=headers, timeout=20)
    if resp.status_code == 200:
        items = resp.json().get("items", [])
        return [item.get("title", "").lower() for item in items]
    return []


def fetch_latest_notification(existing_titles):
    """सोर्स वेबसाइट्स से नई सरकारी नौकरी/रिजल्ट/एडमिट कार्ड अपडेट निकालता है।"""
    ignore_words = ["android app", "ios app", "whatsapp", "telegram", "youtube", "privacy", "contact", "disclaimer", "home"]
    keywords = ["online form", "recruitment", "vacancy", "admit card", "result", "bharti", "answer key"]

    for src in SOURCES:
        try:
            r = requests.get(src, headers=HEADERS, timeout=15)
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                title = a.get_text(strip=True)
                href = a["href"]
                t_low = title.lower()
                if len(title) > 25 and href.startswith("http"):
                    if any(ig in t_low for ig in ignore_words):
                        continue
                    if any(k in t_low for k in keywords):
                        if not any(t_low[:25] in ex for ex in existing_titles):
                            return title, href
        except Exception as e:
            print(f"Source error ({src}): {e}")
    return None, None


def scrape_details(url):
    """नोटिफिकेशन पेज का मुख्य टेक्स्ट निकालता है।"""
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return soup.get_text(separator="\n", strip=True)[:6000]
    except Exception as e:
        print(f"Scrape error: {e}")
        return ""


def generate_seo_post(topic, raw_text, source_url):
    """Gemini API से SEO-स्ट्रक्चर्ड HTML पोस्ट जनरेट करता है।"""
    gemini_url = f"{H}{G_GEMINI}/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"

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
    आप FastUpdateByShivam के लिए एक अनुभवी हिंदी-अंग्रेज़ी (Hinglish) सरकारी नौकरी राइटर हैं।
    नीचे दी गई जानकारी के आधार पर एक क्लीन, SEO-फ्रेंडली HTML आर्टिकल लिखें:

    टॉपिक: {topic}
    सोर्स डेटा: {raw_text}

    नियम और सटीक क्रम (सख्ती से पालन करें):
    1. केवल HTML बॉडी कंटेंट दें (कोई ```html या markdown टैग न लगाएँ)।
    2. पूरे पोस्ट का बेस फॉन्ट साइज 16px (`style="font-size:16px;line-height:1.7;"`) रखें।
    3. आर्टिकल का क्रम बिल्कुल यही होना चाहिए:
       - **पहला सेक्शन (परिचय / Intro):** जॉब/अपडेट के बारे में 2–3 लाइन का संक्षिप्त और आकर्षक परिचय।
       - **दूसरा सेक्शन (Table of Contents - TOC):** परिचय (Intro) के ठीक तुरंत बाद एक क्लीन TOC बॉक्स बनाएँ। इसमें `#highlights`, `#dates`, `#fees`, `#eligibility`, `#links` के सही एंकर लिंक हों।
       - **तीसरा सेक्शन (Highlights Table):** TOC बॉक्स के ठीक नीचे `id="highlights"` हेडिंग के साथ मुख्य जानकारी की एक रिस्पॉन्सिव Highlights टेबल बनाएँ (भर्ती बोर्ड, पद का नाम, कुल पद, आवेदन मोड, आधिकारिक वेबसाइट आदि)।
       - **चौथा सेक्शन (विस्तृत जानकारी):** Important Dates (`id="dates"`), Application Fee (`id="fees"`), और Eligibility/Vacancy Details (`id="eligibility"`)।
       - **मिडल बैनर:** विस्तृत जानकारी के बीच में यह मिडल बैनर जरूर शामिल करें: {svg_banner}
       - **आखिरी सेक्शन (Important Links):** सबसे नीचे `id="links"` हेडिंग के साथ 2-कॉलम की रिस्पॉन्सिव HTML टेबल बनाएँ (Column 1: Action, Column 2: Click Here लिंक — सोर्स लिंक: {source_url} और Telegram: {TG_CH})।
    4. JSON में आउटपुट दें: {{"title": "SEO Title", "labels": ["Latest Job", "Sarkari Result"], "html": "Full HTML content", "summary": "2-line Hindi summary for Telegram"}}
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
    """Blogger API v3 पर पोस्ट लाइव करता है।"""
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
    post_data = resp.json()
    return post_data.get("url")


def submit_to_google_indexing(access_token, post_url):
    """Google Search Console Indexing API को तुरंत इंडेक्सिंग रिक्वेस्ट भेजता है।"""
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
    """Telegram Channel पर ऑटो-शेयर करता है।"""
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

    print(f"📌 Found New Update: {topic}")
    raw_text = scrape_details(source_url)
    post = generate_seo_post(topic, raw_text, source_url)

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
    
