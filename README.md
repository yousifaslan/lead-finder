# Lead Finder

Find businesses to sell your services to, in any place. A marketing agency, a web designer or any service
seller types a city and country (`Istanbul, Turkey`, `Rome, Italy`) and a business type (`gym`, `dentist`),
presses **Find**, and gets a clean list: name, category, area, phone, website, rating.

The data is scraped from Google Maps, and it is messy. The project cleans it step by step with pandas,
saves it in SQLite and Parquet, and shows it on a web page.

## Quick start (for the teacher)

You need Python 3.10 or newer and Google Chrome.

```bash
git clone https://github.com/yousifaslan/lead-finder.git
cd lead-finder
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:8000**. The demo data (6 searches, 403 businesses) is already in the repo.
Open a demo result at once with these links:

| City, country | Business | Link |
|---|---|---|
| Istanbul, Turkey | gym | http://127.0.0.1:8000/?place=Istanbul%2C%20Turkey&kind=gym |
| Esenyurt, Istanbul, Turkey | gym | http://127.0.0.1:8000/?place=Esenyurt%2C%20Istanbul%2C%20Turkey&kind=gym |
| Kadıköy, Istanbul, Turkey | dentist | http://127.0.0.1:8000/?place=Kad%C4%B1k%C3%B6y%2C%20Istanbul%2C%20Turkey&kind=dentist |
| Rome, Italy | cafe | http://127.0.0.1:8000/?place=Rome%2C%20Italy&kind=cafe |
| Esenyurt | cafe | http://127.0.0.1:8000/?place=Esenyurt&kind=cafe |
| Istanbul | barber shop | http://127.0.0.1:8000/?place=Istanbul&kind=barber%20shop |

To run a **new search**, type a city and country, choose a business and press **Find**.
It scrapes Google Maps live and takes 2–4 minutes; the page shows a timer while it works.

To check the cleaned data: `python check_clean.py` (7 checks, all should say PASS).

## The pipeline

```
1. Scrape     Google Maps in Chrome (Playwright)                fetch.py
2. Clean      pandas steps, no for loops                        clean.py      -> CLEANING_REPORT.md
3. Save       Parquet file + SQLite database                    clean.py, database.py
4. Show       web page (Flask) + matplotlib charts              app.py
5. Alert      Telegram bot message with the new businesses      notify.py
```

`pipeline.py` runs all the steps in code, and can repeat them on a schedule.
`pipeline.html` (link at the bottom of the page) shows the whole journey with real before → after examples.

## How it uses our earlier projects

| Project | What we reuse here |
|---|---|
| Project 1: automation and files | the raw results are saved as files and processed automatically |
| Project 2: scraping, alerts, scheduling | web scraping, Telegram alerts (P2 used ntfy), APScheduler `watch` mode |
| Project 3: database | SQLite with `CREATE TABLE`, `?` placeholders, foreign keys, a history of every run |
| Project 4: data cleaning | pandas cleaning, Parquet, web dashboard with matplotlib charts |

## Dataset

Scraped from Google Maps in December 2026. The demo data has 6 searches, for example **gyms in Istanbul**,
**cafés in Rome** and **dentists in Kadıköy**: 649 raw rows. The raw results are in `data/raw/`.

Some of the mess we found:
- the same business found many times (by "gym" and by "fitness center"): 243 of 649 rows
- phones with a hidden icon and a new line: `\ue0b0\n0533 545 29 08`
- the rating field sometimes holds `Wheelchair accessible entrance`; "No reviews" even for famous cafés
- names in ALL CAPITALS with Turkish letters: `AKBULUT FİTNESS SPOR SALONU`
- the whole address in one text: `Address: …, 34510 Esenyurt/İstanbul `
- Instagram links in the website field; Google tracking (`?utm_source=gmb`) in websites
- chain branches with different names that share one call-centre phone

Every problem and its fix is in **[CLEANING_REPORT.md](CLEANING_REPORT.md)**.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Google Chrome must be installed (the scraper uses it).

## Usage

```bash
python app.py                                               # open http://127.0.0.1:8000 and search
python pipeline.py add --place "Rome, Italy" --kind dentist  # scrape from the command line, then run everything
python pipeline.py run                                      # clean + save + alert the data already scraped
python pipeline.py watch --hours 24                         # scrape every saved search again every 24 hours
python read_parquet.py                                      # read only a few columns and rows from the Parquet file
python check_clean.py                                       # 7 checks that the cleaned data is really clean
```

Write the city and the country (`Rome, Italy`), so phone numbers get the right country code.
A search takes 2–4 minutes.

## Telegram alerts (optional)

After every search the bot sends "Your search is done" and the CSV file.

1. In Telegram, talk to **@BotFather**, send `/newbot`, and copy the token.
2. Create a file called `.env` in this folder with one line (it is in `.gitignore`, so it never goes to GitHub):

```
TELEGRAM_BOT_TOKEN=your-token
```

3. Open your bot in Telegram, press **Start**, send `hi`, then run:

```bash
python notify.py setup    # finds your chat id and saves it in .env
python notify.py test     # sends a test message
```

Anyone else who presses Start in the bot also gets the alerts.
Without a token the alert is only printed and saved in `data/alerts.log`.

## The dashboard

1. Type the city and the country (`Istanbul, Turkey`), choose a business, press **Find**.
2. Three numbers: businesses found, with a phone, with a website.
3. The table lists every business. Tick *Only businesses with a phone*, or press *Download CSV*.
4. Two charts:
   - *What could you sell them?* How many have no website, only Instagram/Facebook, no phone, a rating below 4.
   - *Where are they?* The areas with the most businesses, as horizontal bars so long names fit.

## Project structure

```
fetch.py           scrape Google Maps
clean.py           the cleaning steps + the cleaning report + Parquet
database.py        SQLite: businesses, runs, steps
notify.py          Telegram alert
pipeline.py        runs everything, command line + schedule
charts.py          the 2 matplotlib charts
app.py             the web page (Flask)
templates/         the page HTML
pipeline_page.py   builds pipeline.html
read_parquet.py    reads the Parquet file
check_clean.py     checks the cleaned data
data/raw/          the raw scraped results
```

## Limitations

- Our scraper reads up to 60 results per search word (Google shows about 120 at most), so the data is a sample, not every business in a big city.
- Google may ask for a CAPTCHA if you search a lot; the scraper then stops.
- Google hides review counts from automated browsers, so we do not have them.
- Google can change its page at any time, which can break the scraper.

## Team (Pypeople)

| Name | ID | GitHub |
|---|---|---|
| Yousif Aslan | 2309115995 | @yousifaslan |
| Ghina Abualoul | 2509115252 | @ghinaabualoul |
| Nour Alkhofash | 2509115135 | @nouralkhuffash |
| Mais Abdulkarim | 2509115350 | @maisa7-bit |
| Saleh Almasaadi | 2409115323 | @salehv1 |
