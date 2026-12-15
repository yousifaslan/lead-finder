"""Step 2: clean the raw Google Maps data step by step with pandas (no for loops over rows).

Every fix is one function in STEPS. Each one says what the problem was, what it caused and how we fix it.
The runner counts what every step changed, keeps removed rows in a quarantine file (nothing is lost),
checks that every raw row is accounted for, and writes the cleaning report and the Parquet file.
"""
import json
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw")
CLEAN_FILE = Path("data/clean.parquet")
QUARANTINE_FILE = Path("data/quarantine.csv")
STEPS_FILE = Path("data/steps.json")
REPORT_FILE = Path("CLEANING_REPORT.md")

# Country code -> phone calling code. A country not listed gets no conversion.
CALLING_CODES = {"tr": "90", "it": "39", "de": "49", "gb": "44", "fr": "33", "es": "34", "nl": "31",
                 "us": "1", "ae": "971", "sa": "966", "eg": "20", "gr": "30", "pt": "351", "at": "43"}
# Digits after the calling code that a real phone number has, per country.
PHONE_DIGITS = {"tr": (10, 10), "it": (6, 11), "de": (6, 13), "gb": (10, 10), "fr": (9, 9), "es": (9, 9),
                "nl": (9, 9), "us": (10, 10), "ae": (8, 9)}
# Country names as Google writes them at the end of an address -> country code.
ADDRESS_COUNTRIES = {"Türkiye": "tr", "Turkey": "tr", "Italy": "it", "Italia": "it", "Germany": "de",
                     "United Kingdom": "gb", "UK": "gb", "France": "fr", "Spain": "es", "Netherlands": "nl",
                     "United States": "us", "USA": "us", "United Arab Emirates": "ae", "Greece": "gr"}


def load_raw():
    """Read every raw JSON file into one table: one row per business found."""
    tables = []
    for path in sorted(RAW_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        table = pd.json_normalize(data["elements"])
        searched = data["searched"]
        tables.append(table.assign(place=searched["place"], kind=searched["type"],
                                   country=searched["country"], downloaded=searched["downloaded"]))
    return pd.concat(tables, ignore_index=True)


def plain(text):
    """Text -> a key for comparing: no accents, Turkish ı -> i, lower case, single spaces."""
    return (text.str.normalize("NFKD").str.replace(r"[̀-ͯ]", "", regex=True)
            .str.replace("ı", "i").str.casefold().str.replace(r"\s+", " ", regex=True).str.strip())


# ---------------------------------------------------------------- the cleaning steps
# Each step gets the table and returns (new table, number of cells or rows changed, removed rows or None).

def id_and_location(df):
    """The business id and its location are hidden inside the Google link:
    .../data=!4m7!3m6!1s0x14b55f056360731d:0x705711c713412553!8m2!3d41.0188714!4d28.6712674..."""
    parts = df["url"].str.extract(r"!1s(?P<place_id>0x[0-9a-f]+:0x[0-9a-f]+).*?!3d(?P<lat>-?[\d.]+)!4d(?P<lon>-?[\d.]+)")
    df = df.assign(place_id=parts["place_id"], lat=pd.to_numeric(parts["lat"]), lon=pd.to_numeric(parts["lon"]))
    return df, int(parts["place_id"].notna().sum()), None


def remove_found_twice(df):
    """The same business comes back from two searches ('gym' and 'fitness center'), or from scraping again."""
    twice = df.duplicated(subset=["place_id"])
    return df.loc[~twice], int(twice.sum()), df.loc[twice].assign(reason="found twice")


def quarantine_no_name(df):
    """A business with no name cannot be contacted or recognised."""
    nameless = df["name"].isna() | df["name"].str.strip().eq("")
    return df.loc[~nameless], int(nameless.sum()), df.loc[nameless].assign(reason="no name")


def remove_closed(df):
    """Google still lists businesses that have closed for good."""
    closed = df["closed"].eq(True) | df["card"].str.contains("Permanently closed", na=False)
    return df.loc[~closed], int(closed.sum()), df.loc[closed].assign(reason="permanently closed")


def fix_capitals(df):
    """Names in ALL CAPITALS: 'AKBULUT FİTNESS SPOR SALONU'. Nuance: in Turkish, 'I' is the capital of 'ı',
    so Python's .title() gives a wrong letter. We change İ -> i and I -> ı first, but only for names that
    have Turkish capitals: 'WHITE FITNESS' is English and would become 'Whıte Fıtness'."""
    name = df["name"].str.strip().str.replace(r"\s{2,}", " ", regex=True)
    shouting = name.str.isupper() & name.str.len().gt(4)
    # Only names with Turkish capitals (İ Ş Ğ) get the Turkish rule: 'WHITE FITNESS' is English.
    turkish = df["country"].eq("tr") & name.str.contains("[İŞĞ]", na=False)
    lower = name.where(~turkish, name.str.replace("I", "ı").str.replace("İ", "i")).str.lower()
    fixed = name.where(~shouting, lower.str.title())
    return df.assign(name=fixed, name_key=plain(fixed)), int(shouting.sum()), None


GENERIC = (r"^((the|il|la|bar|cafe|caffe|coffee|kahve|kafe|gym|fitness|spor|salonu|club|studio|center|\d+) )*"
           r"(bar|cafe|caffe|coffee|kahve|kafe|gym|fitness|spor salonu|club|studio|center)$")


def find_chains(df):
    """Brands with several branches (MACFit, Starbucks). Their branch names differ ('MACFit Esenyurt Cumhuriyet',
    'MACFit Akbatı'), but they all link to the same website. So: the same website domain 2+ times in one search,
    or the exact same name 3+ times (unless it is a generic name like 'Fitness Club')."""
    key = df["name_key"].str.replace(r"\bcaff?e\b", "cafe", regex=True)
    domain = df["website"].str.extract(r"https?://(?:www\.)?([^/?#]+)", expand=False).str.lower()
    domain = domain.where(~domain.str.contains(r"instagram|facebook|wa\.me|linktr|google", na=True))
    same_site = domain.groupby([df["place"], df["kind"], domain]).transform("size").ge(2)
    same_name = key.groupby([df["place"], df["kind"], key]).transform("size").ge(3) & ~key.str.match(GENERIC)
    chain = same_site.reindex(df.index, fill_value=False) | same_name
    return df.assign(chain=chain), int(chain.sum()), None


def split_address(df):
    """One address text: 'Address: Olcay Point Residence, Yeşilkent, Nazım Hikmet Blv. No: 57 K, 34510 Esenyurt/İstanbul '.
    The label, the postcode and the neighbourhood are all inside it."""
    text = df["address"].str.removeprefix("Address: ").str.strip()
    postcode = text.str.extract(r"\b(\d{5})\b", expand=False)
    # The neighbourhood is the last part with no numbers that is not a street, a building or a country.
    parts = text.str.split(", ").explode()
    name_only = ~parts.str.contains(r"\d|\b(?:Cd|Cad|Sk|Sok|Blv|Bulvar|Caddesi|Sokak|Via|Viale|Piazza|Largo|"
                                    r"Residence|Plaza|Merkezi|Üstü|Sokağı|Caddesi|Bulvarı|Italy|Türkiye|Turkey)\b", case=False, na=True)
    neighbourhood = parts[name_only].groupby(level=0).last()
    # 'Talatpaşa Mh. Fatih Sultan Mehmet CD. No:3' -> 'Talatpaşa'
    # 'Adnan Kahveci Mahallesi' -> 'Adnan Kahveci' (names can have two words)
    mahalle = text.str.extract(r"((?:[A-ZÇĞİÖŞÜ][\wçğıöşü]+ )?[A-ZÇĞİÖŞÜ][\wçğıöşü]+) (?:Mah(?:allesi)?|Mh)\b",
                               expand=False)
    # No neighbourhood name: use the district after the postcode ('34488 Başakşehir/İstanbul' -> 'Başakşehir').
    district = text.str.extract(r"\b\d{5} ([^/,\d]+?)(?:/|\s*$)", expand=False).str.strip()
    # Rome addresses have no neighbourhood or district: the postcode zone (00186) is the area.
    area = mahalle.fillna(neighbourhood.reindex(df.index)).fillna(district).fillna(postcode)
    df = df.assign(address=text, postcode=postcode, area=area)
    return df, int(text.notna().sum()), None


def country_from_address(df):
    """We need the country for the phone numbers. When the user did not type it ('Rome' instead of
    'Rome, Italy'), Google often writes it at the end of the address."""
    names = "|".join(sorted(ADDRESS_COUNTRIES, key=len, reverse=True))
    written = df["address"].str.extract(rf",\s*({names})\s*$", expand=False).map(ADDRESS_COUNTRIES)
    missing = df["country"].eq("")
    df = df.assign(country=df["country"].where(~missing, written.fillna("")))
    return df, int((missing & written.notna()).sum()), None


def rating_number(df):
    """The rating must come from the card text ('5.0\ue88e'), because the 'stars' element Google gives is
    sometimes something else ('Wheelchair accessible entrance'). Nuance: 'No reviews' stays MISSING, not 0:
    even famous cafés show 'No reviews' to a scraper, so 0 would be wrong and pull the average down."""
    rating = pd.to_numeric(df["card"].str.extract(r"\n([1-5][.,]\d)\D", expand=False).str.replace(",", "."),
                           errors="coerce")
    wrong = df["stars"].notna() & ~df["stars"].str.contains("stars", na=False)
    return df.assign(rating=rating).drop(columns=["stars", "reviews"], errors="ignore"), int(wrong.sum()), None





def hours_from_card(df):
    """The list card hides the opening hours in its last line: 'Open · Closes 11 PM', 'Open 24 hours',
    'Temporarily closed'. We keep two clear columns."""
    df = df.assign(open_24h=df["card"].str.contains("Open 24 hours", na=False),
                   temporarily_closed=df["card"].str.contains("Temporarily closed", na=False))
    return df.drop(columns=["card"]), int(df["open_24h"].sum() + df["temporarily_closed"].sum()), None


def tidy_category(df):
    """Categories in mixed case and languages: 'Gym', 'gym', 'Spor salonu', 'Fitness center'."""
    category = df["category"].str.strip().str.lower()
    changed = df["category"].notna() & category.ne(df["category"])
    return df.assign(category=category), int(changed.sum()), None


def standard_phones(df):
    """One format for every phone: '\\ue0b0\\n0533 545 29 08' (with a hidden icon), '(0212) 560 11 13',
    '06 679 8515'. All become '+' + country code + number."""
    code = df["country"].map(CALLING_CODES)
    digits = df["phone_shown"].str.replace(r"[^\d+]", "", regex=True).str.replace(r"^00", "+", regex=True)
    has_plus = digits.str.startswith("+", na=False)
    # Nuance: Italy keeps the leading 0 of landlines after +39 (06 = Rome). Other countries drop it.
    national = digits.where(df["country"].eq("it"), digits.str.removeprefix("0"))
    # A country with no known calling code is left as it is, like a unit with no conversion factor.
    phone = digits.where(has_plus | code.isna(), "+" + code + national)
    return df.assign(phone=phone).drop(columns=["phone_shown"]), int(phone.notna().sum()), None


def fake_phones(df):
    """Filler numbers like '+905555555555': one digit repeated 6 or more times."""
    fake = df["phone"].str.contains(r"(?:0{6,}|1{6,}|2{6,}|3{6,}|4{6,}|5{6,}|6{6,}|7{6,}|8{6,}|9{6,})", na=False)
    return df.assign(phone=df["phone"].where(~fake)), int(fake.sum()), None


def check_phone_length(df):
    """A number that is too short or too long cannot be called.
    Nuance: Turkish '444 8 464' company lines are real with only 7 digits, so they are kept."""
    code = df["country"].map(CALLING_CODES)
    digits = df["phone"].str.len() - 1 - code.str.len()
    ranges = pd.DataFrame(PHONE_DIGITS, index=["low", "high"]).T     # one row per country
    low, high = df["country"].map(ranges["low"]), df["country"].map(ranges["high"])
    company_line = df["phone"].str.match(r"^\+90444\d{4}$", na=False)
    # Only numbers from the searched country are checked (a foreign number is left as it is).
    known = "|".join(sorted(set(CALLING_CODES.values()), key=len, reverse=True))
    home = df["phone"].str.extract(rf"^\+({known})", expand=False).eq(code)
    bad = home & low.notna() & ~digits.between(low, high) & ~company_line
    return df.assign(phone=df["phone"].where(~bad)), int(bad.sum()), None


def same_phone_twice(df):
    """Two different listings with the same phone are usually one business listed twice
    ('Anatomy Fitness Club' and 'Anatomy Fitness 7/24'). Chains are skipped: their call centre number repeats."""
    twice = df["phone"].notna() & ~df["chain"] & df.duplicated(subset=["place", "kind", "phone"])
    return df.loc[~twice], int(twice.sum()), df.loc[twice].assign(reason="same phone as another listing")


def standard_websites(df):
    """Websites with Google tracking ('?utm_source=gmb'), 'http://' vs 'https://', capitals in the domain."""
    url = df["website"].str.strip().str.replace(r"[?&]utm_[^&]*", "", regex=True).str.rstrip("?&")
    url = url.str.replace(r"^http://", "https://", regex=True)
    url = url.str.replace(r"^(https://[^/]+)", lambda m: m.group(1).lower(), regex=True)
    changed = url.notna() & url.ne(df["website"])
    return df.assign(website=url), int(changed.sum()), None


def social_is_not_website(df):
    """An Instagram or Facebook page is put in the website field. It is not a real website,
    so we move it to its own column (an agency could sell these businesses a real website)."""
    social = df["website"].str.contains(r"instagram\.com|facebook\.com|wa\.me|linktr\.ee", case=False, na=False)
    df = df.assign(social=df["website"].where(social), website=df["website"].where(~social))
    return df, int(social.sum()), None


def final_columns(df):
    """Keep the columns the app and the database need, in a clear order."""
    columns = ["place_id", "name", "category", "area", "address", "postcode", "phone", "website", "social",
               "rating", "open_24h", "temporarily_closed", "chain", "lat", "lon",
               "place", "kind", "country", "downloaded"]
    return df[columns], df.shape[1] - len(columns), None


STEPS = [
    ("Read the id and location from the link", id_and_location,
     "Google gives no id or coordinates column; they are hidden inside the place link.",
     "Without an id we cannot find duplicates; without coordinates no map.",
     "`str.extract` with named groups pulls `place_id`, `lat` and `lon` out of the link; `pd.to_numeric`."),
    ("Remove businesses found twice", remove_found_twice,
     "We search two words per type ('gym' and 'fitness center'); many businesses come back from both.",
     "The same gym would be counted and called twice.",
     "`duplicated(subset=['place_id'])`. The id is unique per business, so a repeated id is the same place."),
    ("Quarantine businesses with no name", quarantine_no_name,
     "Some results have no name.", "We cannot contact or recognise them.",
     "Mask with `isna()`, move those rows to the quarantine file with the reason."),
    ("Remove permanently closed businesses", remove_closed,
     "Google still lists businesses marked 'Permanently closed'.", "Calling a business that does not exist.",
     "`eq(True)` on the closed flag, `str.contains` on the card text; those rows go to quarantine."),
    ("Fix names in ALL CAPITALS", fix_capitals,
     "`AKBULUT FİTNESS SPOR SALONU`: shouting names.", "Ugly in a sales list; the same name in two cases groups wrong.",
     "`str.isupper()` finds them, `str.title()` fixes them. Nuance: Turkish needs `I`→`ı` and `İ`→`i` first, "
     "otherwise `'FİTNESS'.title()` gives a wrong letter."),
    ("Find chains", find_chains,
     "Big brands have many branches with different names: `MACFit Esenyurt Cumhuriyet`, `MACFit Akbatı`.",
     "A marketing agency sells to small businesses, not to MACFit's head office. Branches also share one "
     "call-centre phone, so they would be wrongly removed as duplicates.",
     "`str.extract` the website domain; `groupby(...).transform('size')` counts it: the same domain 2+ times = "
     "one brand with branches. Nuance: Instagram/Facebook links are not a brand's site, and generic names like "
     "`Fitness Club` are many different small businesses."),
    ("Split the address", split_address,
     "One text: `Address: Talatpaşa, 1015. Sk. no:126, 34510 Esenyurt/İstanbul ` (a label and a space at the end).",
     "No postcode or neighbourhood to group by.",
     "`str.removeprefix`, `str.strip`, `str.extract` for the postcode; `str.split` + `explode` + `groupby().last()` "
     "finds the last part that is not a street or building. Nuance: Rome addresses have no neighbourhood, so "
     "the postcode zone (`00186`) is the area."),
    ("Country from the address", country_from_address,
     "The phone format depends on the country, but the user may type only `Rome`.",
     "Phones could not get their country code.",
     "`str.extract` the country name at the end of the address and `map` it to a code; only where it is missing."),
    ("Ratings from the card text", rating_number,
     "The `stars` field is sometimes not a rating at all: `Wheelchair accessible entrance`. The real rating is "
     "in the card text as `5.0` followed by a star icon.",
     "Text where a number should be; ratings that cannot be sorted or averaged.",
     "`str.extract` the number from the card, `pd.to_numeric(errors='coerce')`. Nuance: `No reviews` stays "
     "missing, NOT 0: even famous cafés like Tazza d'Oro show `No reviews` to a scraper, so 0 would be false."),
    ("Opening hours from the card", hours_from_card,
     "The hours are free text in the card: `Open · Closes 11 PM`, `Open 24 hours`, `Temporarily closed`.",
     "Cannot filter.", "`str.contains` → `open_24h` and `temporarily_closed` (True/False)."),
    ("Tidy categories", tidy_category,
     "`Gym`, `gym`, `Fitness center` in mixed case.", "The same category counted as two.",
     "`str.strip().str.lower()`."),
    ("One phone format", standard_phones,
     "`\\ue0b0\\n0533 545 29 08` (a hidden icon and a new line), `(0212) 560 11 13`, `06 679 8515`.",
     "The same number looks different; it cannot be dialled from abroad or compared.",
     "Keep digits with `str.replace`, `00`→`+`, add the country code with `map`. Nuance: Italy keeps the 0 "
     "after +39 (Rome is +39 06…). A country we do not know is left alone, like a unit with no conversion factor."),
    ("Remove fake phones", fake_phones,
     "Filler numbers like `+905555555555`.", "The business looks reachable but is not.",
     "A regex for one digit repeated 6+ times with `str.contains`; those become missing."),
    ("Reject phones with the wrong length", check_phone_length,
     "Numbers that are too short or too long for their country.", "A sales call to a wrong number.",
     "Count the digits after the country code and compare with the country's range. "
     "Nuance: Turkish `444 8 464` company lines have 7 digits and are kept."),
    ("Remove listings with the same phone", same_phone_twice,
     "One business listed twice under two names with one phone.", "Counted and called twice.",
     "`duplicated(subset=['place', 'kind', 'phone'])` after the phones share one format. Chains are skipped."),
    ("One website format", standard_websites,
     "Google adds tracking (`?utm_source=gmb`); `http` and `https`; capitals in the domain.",
     "The same site looks different; ugly links in the list.",
     "Regex `str.replace` removes `utm_` parts, `http`→`https`, the domain is lower-cased."),
    ("Instagram or Facebook is not a website", social_is_not_website,
     "Many businesses put an Instagram or Facebook link as their website.",
     "They look like they have a website, but they do not.",
     "`str.contains` finds them; they move to a `social` column."),
    ("Keep the final columns", final_columns,
     "Working columns (the link, the raw texts) are not needed any more.", "A cluttered table.",
     "Select the final columns in a clear order."),
]

# Which column to show before -> after examples for, per step.
SHOW = {"fix_capitals": "name", "split_address": "address", "rating_number": "stars",
        "tidy_category": "category", "standard_phones": "phone_shown", "fake_phones": "phone",
        "check_phone_length": "phone", "standard_websites": "website", "social_is_not_website": "website",
        "country_from_address": "country"}
RENAMED = {"stars": "rating", "phone_shown": "phone"}


def examples(before, after, step, removed):
    """Up to 4 real examples of what a step did: before -> after, or the names of removed rows."""
    if removed is not None and len(removed):
        return [[str(n), "removed: " + r] for n, r in removed[["name", "reason"]].fillna("(no name)").head(4).values]
    column = SHOW.get(step.__name__)
    if step.__name__ == "find_chains":
        return [[n, "chain"] for n in after.loc[after["chain"], "name"].drop_duplicates().head(4)]
    if column is None or column not in before:
        return []
    old = before[column].reindex(after.index).astype("string")
    new = after[RENAMED.get(column, column)].astype("string")
    differ = old.notna() & old.ne(new.fillna("(missing)"))
    picked = pd.DataFrame({"old": old, "new": new.fillna("(missing)")})[differ].drop_duplicates("old")
    return picked.head(4).values.tolist()


def run():
    """Run every step, keep what each one changed, and save the results."""
    raw = load_raw()
    df, quarantine, log = raw, [], []
    for title, step, problem, effect, fix in STEPS:
        before, old = len(df), df
        df, changed, removed = step(df)
        if removed is not None and len(removed):
            quarantine.append(removed)
        log.append({"title": title, "problem": problem, "effect": effect, "fix": fix,
                    "rows_before": before, "rows_after": len(df), "changed": int(changed),
                    "examples": examples(old, df, step, removed)})
    removed = pd.concat(quarantine) if quarantine else pd.DataFrame()
    # Every raw row is either kept or in quarantine, and each business appears once.
    assert len(df) + len(removed) == len(raw), "rows went missing"
    assert df["place_id"].is_unique
    df = df.reset_index(drop=True)
    df.to_parquet(CLEAN_FILE, index=False)
    removed.to_csv(QUARANTINE_FILE, index=False)
    summary = {"raw_rows": len(raw), "raw_columns": raw.shape[1], "kept": len(df), "quarantined": len(removed),
               "with_phone": int(df["phone"].notna().sum()), "with_website": int(df["website"].notna().sum()),
               "steps": log}
    STEPS_FILE.write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    write_report(summary)
    return summary


def write_report(summary):
    """CLEANING_REPORT.md: every problem and its fix, with the numbers from this run."""
    lines = ["# Cleaning report", "",
             f"Raw data: **{summary['raw_rows']:,} rows** scraped from Google Maps.",
             f"After cleaning: **{summary['kept']:,} businesses kept**, **{summary['quarantined']:,} in quarantine** "
             "(`data/quarantine.csv`, with the reason).", "",
             "Every step below is one function in `clean.py`. The numbers come from the last run.", ""]
    for number, s in enumerate(summary["steps"], start=1):
        lines += [f"## {number}. {s['title']}",
                  f"- **Problem:** {s['problem']}",
                  f"- **What it caused:** {s['effect']}",
                  f"- **Fix:** {s['fix']}",
                  f"- **Result:** {s['changed']:,} changed · rows {s['rows_before']:,} → {s['rows_after']:,}"]
        lines += [f"  - `{old}` → `{new}`".replace("\n", "\\n") for old, new in s["examples"]] + [""]
    lines += ["## Checks",
              f"- Every raw row is either kept or in quarantine: {summary['kept']:,} + {summary['quarantined']:,} "
              f"= {summary['raw_rows']:,}.",
              "- Each business appears once (`place_id` is unique)."]
    REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    result = run()
    print(f"{result['raw_rows']} raw -> {result['kept']} kept, {result['quarantined']} quarantined")
    for s in result["steps"]:
        print(f"  {s['changed']:>6}  {s['title']}")
