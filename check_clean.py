"""Checks that the cleaned data is really clean. Run after the pipeline: python check_clean.py"""
import json

import pandas as pd

df = pd.read_parquet("data/clean.parquet")
summary = json.load(open("data/steps.json"))
turkey = ~df["place"].str.contains("Rome")  # all our other searches are in Istanbul

checks = {
    "no row is lost (kept + quarantined = raw)":
        summary["kept"] + summary["quarantined"] == summary["raw_rows"],
    "every business appears only once":
        not df["place_id"].duplicated().any(),
    "phones with + have only digits after it":
        df["phone"].dropna().loc[lambda p: p.str.startswith("+")].str[1:].str.isdigit().all(),
    "no fake phones (6 same digits in a row)":
        not df["phone"].str.match(r".*(\d)\1{5}", na=False).any(),
    "ratings are between 1 and 5, never 0":
        df["rating"].dropna().between(1, 5).all(),
    "no Instagram or Facebook link in the website column":
        not df["website"].str.contains("instagram|facebook", case=False, na=False).any(),
    "no Turkish area is only a postcode":
        not df.loc[turkey, "area"].str.fullmatch(r"\d{5}", na=False).any(),
}

for name, passed in checks.items():
    print("PASS" if passed else "FAIL", name)
print(f"{sum(checks.values())} of {len(checks)} checks passed, {len(df)} rows")
