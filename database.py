"""Step 3: save the clean data in SQLite (like Project 3) and keep a history of every run."""
import sqlite3
from datetime import datetime

import pandas as pd

DB_FILE = "data/leads.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at      TEXT    NOT NULL,
    raw_rows    INTEGER NOT NULL,
    kept        INTEGER NOT NULL,
    quarantined INTEGER NOT NULL,
    new         INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS steps (
    run_id      INTEGER NOT NULL REFERENCES runs(id),
    position    INTEGER NOT NULL,
    title       TEXT    NOT NULL,
    changed     INTEGER NOT NULL,
    rows_before INTEGER NOT NULL,
    rows_after  INTEGER NOT NULL
);
"""


def connect():
    connection = sqlite3.connect(DB_FILE, autocommit=True)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(SCHEMA)
    return connection


def save(clean, summary):
    """Replace the businesses table, log the run and its steps. Returns the businesses that are new since last time."""
    with connect() as db:
        known = set()
        if db.execute("SELECT name FROM sqlite_master WHERE name = 'businesses'").fetchone():
            known = {row[0] for row in db.execute("SELECT place_id FROM businesses")}
        first_run = not known
        clean.to_sql("businesses", db, if_exists="replace", index=False)
        db.execute("CREATE INDEX IF NOT EXISTS search ON businesses (place, kind)")
        new = clean.loc[~clean["place_id"].isin(known) & ~first_run]
        cursor = db.execute(
            "INSERT INTO runs (run_at, raw_rows, kept, quarantined, new) VALUES (?, ?, ?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M"), summary["raw_rows"], summary["kept"],
             summary["quarantined"], len(new)))
        db.executemany(
            "INSERT INTO steps VALUES (?, ?, ?, ?, ?, ?)",
            [(cursor.lastrowid, n, s["title"], s["changed"], s["rows_before"], s["rows_after"])
             for n, s in enumerate(summary["steps"], start=1)])
    return new


def load(sql="SELECT * FROM businesses", params=()):
    """Read a query into a DataFrame (the dashboard uses this)."""
    with connect() as db:
        return pd.read_sql_query(sql, db, params=params)
