"""
El País Opinion Section Scraper
- Scrapes articles from El País Opinion section (in Spanish)
- Downloads cover images
- Translates headers to English
- Analyzes word frequency
- Supports local and BrowserStack execution
"""

import os
import re
import time
import requests
from collections import Counter

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options as ChromeOptions

# ─── CONFIG ───────────────────────────────────────────────────────────────────

BROWSERSTACK_USERNAME = os.getenv("BROWSERSTACK_USERNAME", "YOUR_BS_USERNAME")
BROWSERSTACK_ACCESS_KEY = os.getenv("BROWSERSTACK_ACCESS_KEY", "YOUR_BS_ACCESS_KEY")

MYMEMORY_API = "https://api.mymemory.translated.net/get"

TARGET_URL = "https://elpais.com/opinion/"
IMAGE_DIR = "article_images"
os.makedirs(IMAGE_DIR, exist_ok=True)

# ─── DRIVER FACTORY ───────────────────────────────────────────────────────────

def get_local_driver():
    """Return a local headless Chrome driver."""
    options = ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--lang=es")
    options.add_argument("--accept-lang=es-ES,es")
    options.add_experimental_option(
        "prefs", {"intl.accept_languages": "es,es_ES"}
    )
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(40)
    return driver


def get_browserstack_driver(cap: dict):
    """Return a RemoteWebDriver connected to BrowserStack."""
    from selenium.webdriver.remote.webdriver import WebDriver as RemoteWebDriver

    bs_url = (
        f"https://{BROWSERSTACK_USERNAME}:{BROWSERSTACK_ACCESS_KEY}"
        "@hub-cloud.browserstack.com/wd/hub"
    )
    options = ChromeOptions()
    options.set_capability("bstack:options", cap)
    driver = RemoteWebDriver(command_executor=bs_url, options=options)
    driver.set_page_load_timeout(60)
    return driver

# ─── TRANSLATION ──────────────────────────────────────────────────────────────

def translate_to_english(text: str) -> str:
    """Translate Spanish text to English using MyMemory free API."""
    try:
        resp = requests.get(
            MYMEMORY_API,
            params={"q": text, "langpair": "es|en"},
            timeout=10,
        )
        data = resp.json()
        translated = data["responseData"]["translatedText"]
        if translated.lower() == text.lower():
            return f"[Translation unavailable] {text}"
        return translated
    except Exception as exc:
        return f"[Error: {exc}] {text}"

# ─── SCRAPING ─────────────────────────────────────────────────────────────────

def accept_cookies(driver):
    """Dismiss GDPR/cookie banner if present."""
    try:
        btn = WebDriverWait(driver, 8).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'aceptar') or contains(@id,'accept')]")
            )
        )
        btn.click()
        time.sleep(1)
    except Exception:
        pass


def download_image(img_url: str, filename: str):
    """Download an image and return local path, or None on failure."""
    if not img_url:
        return None
    try:
        resp = requests.get(img_url, timeout=15, stream=True)
        resp.raise_for_status()
        filepath = os.path.join(IMAGE_DIR, filename)
        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)
        return filepath
    except Exception as exc:
        print(f"    Image download failed: {exc}")
        return None


def scrape_articles(driver) -> list:
    """Open El País Opinion section and scrape first 5 articles."""
    print(f"\nOpening {TARGET_URL} ...")
    driver.get(TARGET_URL)
    accept_cookies(driver)

    WebDriverWait(driver, 20).until(
        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "article"))
    )
    time.sleep(2)

    articles_data = []
    article_elements = driver.find_elements(By.CSS_SELECTOR, "article")[:10]
    links_visited = []

    for art_el in article_elements:
        if len(articles_data) >= 5:
            break

        try:
            a_tag = art_el.find_element(By.CSS_SELECTOR, "h2 a, h3 a, header a")
            title = a_tag.text.strip()
            href = a_tag.get_attribute("href")
        except Exception:
            continue

        if not title or not href or href in links_visited:
            continue
        links_visited.append(href)

        cover_img_url = None
        try:
            img = art_el.find_element(By.CSS_SELECTOR, "img")
            cover_img_url = img.get_attribute("src") or img.get_attribute("data-src")
        except Exception:
            pass

        print(f"  Visiting article {len(articles_data)+1}: {href}")
        try:
            driver.execute_script("window.open(arguments[0]);", href)
            driver.switch_to.window(driver.window_handles[-1])
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "article, .a_c, #article-body"))
            )
            time.sleep(1)

            try:
                full_title = driver.find_element(
                    By.CSS_SELECTOR, "h1.a_t, h1[class*='title'], h1"
                ).text.strip() or title
            except Exception:
                full_title = title

            content = ""
            for sel in ["div.a_c p", "div[class*='article-body'] p", "article p"]:
                paras = driver.find_elements(By.CSS_SELECTOR, sel)
                if paras:
                    content = "\n".join(p.text.strip() for p in paras if p.text.strip())
                    break
            if not content:
                content = "[Content not accessible — may be behind paywall]"

            if not cover_img_url:
                try:
                    cover_img_url = driver.find_element(
                        By.CSS_SELECTOR, "figure img, .a_m img"
                    ).get_attribute("src")
                except Exception:
                    pass

            driver.close()
            driver.switch_to.window(driver.window_handles[0])

        except Exception as exc:
            print(f"    Could not open article: {exc}")
            try:
                driver.close()
            except Exception:
                pass
            driver.switch_to.window(driver.window_handles[0])
            continue

        img_path = None
        if cover_img_url:
            ext = cover_img_url.split(".")[-1].split("?")[0] or "jpg"
            img_path = download_image(cover_img_url, f"article_{len(articles_data)+1}.{ext}")

        articles_data.append({
            "title": full_title,
            "content": content,
            "image_url": cover_img_url,
            "image_path": img_path,
            "url": href,
        })

    return articles_data

# ─── ANALYSIS ─────────────────────────────────────────────────────────────────

STOP_WORDS = {
    "the","a","an","of","in","to","for","and","is","it","on","at","by",
    "as","or","be","that","with","are","was","from","this","its","but",
    "not","we","has","have","their","they","he","she","his","her","our",
    "i","my","me","us","do","did","will","can","so","no","if","up","more",
    "than","into","been","would","could","which","who","what","when",
}

def analyze_headers(translated_headers: list) -> Counter:
    """Return words repeated more than twice across all translated headers."""
    word_counter = Counter()
    for header in translated_headers:
        words = re.findall(r"[a-zA-Z']+", header.lower())
        words = [w.strip("'") for w in words if w not in STOP_WORDS and len(w) > 2]
        word_counter.update(words)
    return Counter({w: c for w, c in word_counter.items() if c > 2})

# ─── MAIN PIPELINE ────────────────────────────────────────────────────────────

def run_pipeline(driver):
    try:
        articles = scrape_articles(driver)

        print("\n" + "="*70)
        print("ARTICLES (in Spanish)")
        print("="*70)

        translated_titles = []
        for i, art in enumerate(articles, 1):
            print(f"\n[Article {i}]")
            print(f"Title   : {art['title']}")
            print(f"Content :\n{art['content'][:500]}{'...' if len(art['content']) > 500 else ''}")
            if art["image_path"]:
                print(f"Image   : saved to {art['image_path']}")
            else:
                print("Image   : not available")

            eng_title = translate_to_english(art["title"])
            translated_titles.append(eng_title)

        print("\n" + "="*70)
        print("TRANSLATED HEADERS (English)")
        print("="*70)
        for i, t in enumerate(translated_titles, 1):
            print(f"  {i}. {t}")

        print("\n" + "="*70)
        print("WORD FREQUENCY ANALYSIS (words appearing > 2 times)")
        print("="*70)
        repeated = analyze_headers(translated_titles)
        if repeated:
            for word, count in repeated.most_common():
                print(f"  '{word}' -> {count} times")
        else:
            print("  No words repeated more than twice across headers.")

    finally:
        driver.quit()


def main_local():
    print("Running locally ...")
    driver = get_local_driver()
    run_pipeline(driver)


if __name__ == "__main__":
    main_local()