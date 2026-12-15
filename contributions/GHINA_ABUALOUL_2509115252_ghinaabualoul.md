# Ghina Abualoul · 2509115252 · @ghinaabualoul

## My role
Wrote the code of the project together with Yousif.

## What I contributed
- Cleaning steps in `clean.py`, tested on the real scraped data.
- Fixed the area in `split_address`: when an address has no neighbourhood name, the area is now the district (`34488 Başakşehir/İstanbul` → `Başakşehir`), not the postcode.
- `check_clean.py`: 7 checks that the cleaned data is really clean (no row lost, no copies, clean phones, ratings 1 to 5, no postcode as an area).
- The cleaning report (`CLEANING_REPORT.md`) and the pipeline page (`pipeline_page.py`).

## Commits
- Update Ghina's contribution
- Use the district as the area when there is no neighbourhood
- Explain the district fallback in the cleaning report
- Add checks that the cleaned data is really clean

## What I learned
How to find problems in real data, and that a fix must be tested on all rows because it can break other rows.
