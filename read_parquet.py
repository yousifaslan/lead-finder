"""Bonus: read only what we need from the Parquet file.

CSV must be read whole. Parquet stores each column separately, so we can load
only 4 columns and only the rows we want (businesses with a phone in one search),
without reading the rest.

    python read_parquet.py "Rome, Italy"
"""
import sys
import time

import pandas as pd
import pyarrow.dataset as ds

FILE = "data/clean.parquet"
place = sys.argv[1] if len(sys.argv) > 1 else "Rome, Italy"

start = time.perf_counter()
everything = pd.read_parquet(FILE)
full_time = time.perf_counter() - start

start = time.perf_counter()
needed = pd.read_parquet(FILE, columns=["name", "phone", "area", "rating"],
                         filters=(ds.field("place") == place) & ds.field("phone").is_valid())
small_time = time.perf_counter() - start

print(f"Whole file : {everything.shape[0]:,} rows x {everything.shape[1]} columns  ({full_time * 1000:.0f} ms)")
print(f"Only needed: {needed.shape[0]:,} rows x {needed.shape[1]} columns  ({small_time * 1000:.0f} ms)\n")
print(needed.head(10).to_string(index=False))
