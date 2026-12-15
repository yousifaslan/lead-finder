"""Run the whole pipeline in code: scrape -> clean -> Parquet -> database -> alert.

    python pipeline.py add --place "Esenyurt, Istanbul, Turkey" --kind gym    scrape one search, then run
    python pipeline.py run                                                    clean + save + alert the saved data
    python pipeline.py watch --hours 24                                       scrape every saved search again daily
"""
import argparse
import json
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler

import clean
import database
import fetch
import notify
import pipeline_page


def run(place=None, kind=None):
    """Clean every raw file, save to Parquet and SQLite, send the alert, update the pipeline page.
    After a search (place and kind given) the Telegram message is about that search."""
    summary = clean.run()
    table = clean.pd.read_parquet(clean.CLEAN_FILE)
    new = database.save(table, summary)
    if place:
        notify.send(notify.search_message(table, place, kind), notify.search_file(table, place, kind))
    else:
        notify.send(notify.summary_message(summary, new))
    pipeline_page.build()
    return summary


def scrape(place, kind):
    path, count = fetch.fetch(place, kind)
    print(f"Scraped {count:,} results for {kind} in {place} -> {path}")


def refresh():
    """Scrape again every search that was saved before, then run."""
    for path in sorted(fetch.RAW_DIR.glob("*.json")):
        searched = json.loads(path.read_text(encoding="utf-8"))["searched"]
        scrape(searched["place"], searched["type"])
    run()


def main():
    parser = argparse.ArgumentParser(description="Lead Finder pipeline")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="scrape one search and run")
    add.add_argument("--place", required=True)
    add.add_argument("--kind", required=True)
    commands.add_parser("run", help="clean and save the data already scraped")
    watch = commands.add_parser("watch", help="scrape every saved search again on a schedule")
    watch.add_argument("--hours", type=float, default=24)
    args = parser.parse_args()

    Path("data").mkdir(exist_ok=True)
    try:
        if args.command == "watch":
            scheduler = BlockingScheduler()
            scheduler.add_job(refresh, "interval", hours=args.hours)
            print(f"Searching again every {args.hours} hours. Press Ctrl+C to stop.")
            refresh()
            scheduler.start()
            return
        if args.command == "add":
            scrape(args.place, args.kind)
            summary = run(args.place, args.kind.strip().casefold())
        else:
            summary = run()
        print(f"Done: {summary['raw_rows']:,} rows -> {summary['kept']:,} businesses.")
    except (ValueError, RuntimeError) as error:
        print(f"Error: {error}")
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
