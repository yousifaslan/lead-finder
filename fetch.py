"""Step 1: scrape the businesses of one type in one place from Google Maps.

You type a city and country ("Istanbul, Turkey" or "Rome, Italy") and a business type ("gym", "dentist").
Chrome opens Google Maps in the background, scrolls the list of results like a person,
then opens each business once to read its phone, website and address.
The raw answer is saved as JSON in data/raw/, exactly as it came. It stops if Google asks for a CAPTCHA.
"""
import json
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

RAW_DIR = Path("data/raw")

# Country names people type -> country code (used later for the phone numbers).
COUNTRIES = {"turkey": "tr", "türkiye": "tr", "turkiye": "tr", "italy": "it", "italia": "it",
             "germany": "de", "deutschland": "de", "united kingdom": "gb", "uk": "gb", "england": "gb",
             "france": "fr", "spain": "es", "españa": "es", "netherlands": "nl", "usa": "us",
             "united states": "us", "uae": "ae", "united arab emirates": "ae", "dubai": "ae",
             "saudi arabia": "sa", "egypt": "eg", "greece": "gr", "portugal": "pt", "austria": "at"}
# A second word for some types: more businesses, and the same business found twice (cleaned later).
MORE_WORDS = {"gym": "fitness center", "cafe": "coffee shop", "hairdresser": "barber", "bar": "pub",
              "restaurant": "food", "beauty salon": "nail salon", "dentist": "dental clinic"}
SUGGESTIONS = ["gym", "cafe", "restaurant", "dentist", "hairdresser", "beauty salon", "bakery",
               "car repair", "real estate agency", "hotel", "pharmacy", "lawyer", "clinic", "school"]


def find_country(place):
    """'Istanbul, Turkey' -> 'tr'. Empty when no country is written."""
    text = place.casefold()
    found = [code for name, code in COUNTRIES.items() if re.search(rf"\b{re.escape(name)}\b", text)]
    return found[0] if found else ""


def check(page):
    if "/sorry/" in page.url or page.query_selector("text=unusual traffic"):
        raise RuntimeError("Google asked for a CAPTCHA, so we stopped. Try again later.")


def scroll_results(page, word, place, limit):
    """Search Google Maps and read the cards in the result list."""
    page.goto(f"https://www.google.com/maps/search/{quote(word + ' in ' + place)}?hl=en", timeout=60000)
    reject = page.query_selector('button:has-text("Reject all")')        # cookie banner: reject
    if reject:
        reject.click()
    check(page)
    try:
        page.wait_for_selector('div[role="feed"]', timeout=20000)
    except Exception:
        return []                                       # no list (no results, or one exact place)
    feed = page.query_selector('div[role="feed"]')
    for _ in range(20):                                 # scroll until the end of the list or enough places
        feed.evaluate("list => list.scrollBy(0, 4000)")
        time.sleep(1.5)
        if page.query_selector("text=You've reached the end of the list") or \
                len(page.query_selector_all('div[role="feed"] a[href*="/maps/place/"]')) >= limit:
            break
    cards = []
    for card in page.query_selector_all('div[role="feed"] > div > div[jsaction]')[:limit]:
        link = card.query_selector('a[href*="/maps/place/"]')
        stars = card.query_selector('span[role="img"]')
        if link:
            cards.append({"name": link.get_attribute("aria-label"), "url": link.get_attribute("href"),
                          "stars": stars.get_attribute("aria-label") if stars else None,
                          "card": card.inner_text(), "word": word})
    return cards


def read_place(page, url):
    """Open one business and read the details that are not in the list."""
    page.goto(url + "&hl=en", timeout=60000)
    check(page)
    try:
        page.wait_for_selector("h1", timeout=15000)
    except Exception:
        return {}

    def attribute(selector, name):
        element = page.query_selector(selector)
        return element.get_attribute(name) if element else None

    phone = page.query_selector('button[data-item-id^="phone:tel:"]')
    category = page.query_selector('button[jsaction*="category"]')
    return {"phone_shown": phone.inner_text() if phone else None,
            "website": attribute('a[data-item-id="authority"]', "href"),
            "address": attribute('button[data-item-id="address"]', "aria-label"),
            "category": category.inner_text() if category else None,
            "closed": "Permanently closed" in page.inner_text("body")}


def fetch(place, kind, limit=60, progress=print):
    """Scrape the businesses of `kind` in `place` and save the raw JSON. Returns (path, number of rows).
    `progress` is called with a short text at each stage, so the web page can show what is happening."""
    from playwright.sync_api import sync_playwright
    place, kind = place.strip(), kind.strip().casefold()
    if not place or not kind:
        raise ValueError("Type a place and a business type.")
    words = [kind] + ([MORE_WORDS[kind]] if kind in MORE_WORDS else [])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(locale="en-US")
        found = []
        for word in words:
            progress(f"Searching Google Maps for '{word}' in {place}…")
            found += scroll_results(page, word, place, limit)
        details = {}
        urls = list(dict.fromkeys(card["url"] for card in found))    # each different business once
        for number, url in enumerate(urls, start=1):
            progress(f"Reading business {number} of {len(urls)}…")
            details[url] = read_place(page, url)
            time.sleep(1)
        browser.close()
    if not found:
        raise ValueError(f"Google Maps found no {kind} in {place}. Check the spelling.")
    data = {"elements": [{**card, **details.get(card["url"], {})} for card in found],
            "searched": {"place": place, "type": kind, "country": find_country(place),
                         "downloaded": datetime.now().strftime("%Y-%m-%d %H:%M")}}
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w]+", "_", f"{place}_{kind}".casefold()).strip("_")
    path = RAW_DIR / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path, len(found)
