# Cleaning report

Raw data: **649 rows** scraped from Google Maps.
After cleaning: **403 businesses kept**, **246 in quarantine** (`data/quarantine.csv`, with the reason).

Every step below is one function in `clean.py`. The numbers come from the last run.

## 1. Read the id and location from the link
- **Problem:** Google gives no id or coordinates column; they are hidden inside the place link.
- **What it caused:** Without an id we cannot find duplicates; without coordinates no map.
- **Fix:** `str.extract` with named groups pulls `place_id`, `lat` and `lon` out of the link; `pd.to_numeric`.
- **Result:** 649 changed · rows 649 → 649

## 2. Remove businesses found twice
- **Problem:** We search two words per type ('gym' and 'fitness center'); many businesses come back from both.
- **What it caused:** The same gym would be counted and called twice.
- **Fix:** `duplicated(subset=['place_id'])`. The id is unique per business, so a repeated id is the same place.
- **Result:** 243 changed · rows 649 → 406
  - `Teras Cafe` → `removed: found twice`
  - `Nazem Cafe` → `removed: found twice`
  - `Qubba Concep Esenkent` → `removed: found twice`
  - `Coffee House Esenyurt` → `removed: found twice`

## 3. Quarantine businesses with no name
- **Problem:** Some results have no name.
- **What it caused:** We cannot contact or recognise them.
- **Fix:** Mask with `isna()`, move those rows to the quarantine file with the reason.
- **Result:** 0 changed · rows 406 → 406

## 4. Remove permanently closed businesses
- **Problem:** Google still lists businesses marked 'Permanently closed'.
- **What it caused:** Calling a business that does not exist.
- **Fix:** `eq(True)` on the closed flag, `str.contains` on the card text; those rows go to quarantine.
- **Result:** 0 changed · rows 406 → 406

## 5. Fix names in ALL CAPITALS
- **Problem:** `AKBULUT FİTNESS SPOR SALONU`: shouting names.
- **What it caused:** Ugly in a sales list; the same name in two cases groups wrong.
- **Fix:** `str.isupper()` finds them, `str.title()` fixes them. Nuance: Turkish needs `I`→`ı` and `İ`→`i` first, otherwise `'FİTNESS'.title()` gives a wrong letter.
- **Result:** 48 changed · rows 406 → 406
  - `VEEN CAFE LOUNGE` → `Veen Cafe Lounge`
  - `YEMEN KAHVESİ ESENYURT` → `Yemen Kahvesi Esenyurt`
  - `CAFE NORİA & 101` → `Cafe Noria & 101`
  - `MEYDAN CAFE&RESTAURANT` → `Meydan Cafe&Restaurant`

## 6. Find chains
- **Problem:** Big brands have many branches with different names: `MACFit Esenyurt Cumhuriyet`, `MACFit Akbatı`.
- **What it caused:** A marketing agency sells to small businesses, not to MACFit's head office. Branches also share one call-centre phone, so they would be wrongly removed as duplicates.
- **Fix:** `str.extract` the website domain; `groupby(...).transform('size')` counts it: the same domain 2+ times = one brand with branches. Nuance: Instagram/Facebook links are not a brand's site, and generic names like `Fitness Club` are many different small businesses.
- **Result:** 33 changed · rows 406 → 406
  - `Coffy Esenyurt Ardıçlı` → `chain`
  - `Esenyurt City Center Coffy` → `chain`
  - `Nevada Coffee` → `chain`
  - `Vens Coffee Co Beylikdüzü` → `chain`

## 7. Split the address
- **Problem:** One text: `Address: Talatpaşa, 1015. Sk. no:126, 34510 Esenyurt/İstanbul ` (a label and a space at the end).
- **What it caused:** No postcode or neighbourhood to group by.
- **Fix:** `str.removeprefix`, `str.strip`, `str.extract` for the postcode; `str.split` + `explode` + `groupby().last()` finds the last part that is not a street or building. When there is no neighbourhood name, the district after the postcode is used (`34488 Başakşehir/İstanbul` → `Başakşehir`). Rome addresses have neither, so the postcode zone (`00186`) is the area.
- **Result:** 406 changed · rows 406 → 406
  - `Address: Pınar, Ahmet Arif Cd. 229/A, 34517 Esenyurt/İstanbul ` → `Pınar, Ahmet Arif Cd. 229/A, 34517 Esenyurt/İstanbul`
  - `Address: Coffee House, Bağlarçeşme, 1109. Sk. 3/A, 34517 Esenyurt/İstanbul ` → `Coffee House, Bağlarçeşme, 1109. Sk. 3/A, 34517 Esenyurt/İstanbul`
  - `Address: Pınar, 34517 Esenyurt/İstanbul ` → `Pınar, 34517 Esenyurt/İstanbul`
  - `Address: Talatpaşa, Fatih Sultan Mehmet Cd. No:1, 34513 Esenyurt/İstanbul ` → `Talatpaşa, Fatih Sultan Mehmet Cd. No:1, 34513 Esenyurt/İstanbul`

## 8. Country from the address
- **Problem:** The phone format depends on the country, but the user may type only `Rome`.
- **What it caused:** Phones could not get their country code.
- **Fix:** `str.extract` the country name at the end of the address and `map` it to a code; only where it is missing.
- **Result:** 0 changed · rows 406 → 406

## 9. Ratings from the card text
- **Problem:** The `stars` field is sometimes not a rating at all: `Wheelchair accessible entrance`. The real rating is in the card text as `5.0` followed by a star icon.
- **What it caused:** Text where a number should be; ratings that cannot be sorted or averaged.
- **Fix:** `str.extract` the number from the card, `pd.to_numeric(errors='coerce')`. Nuance: `No reviews` stays missing, NOT 0: even famous cafés like Tazza d'Oro show `No reviews` to a scraper, so 0 would be false.
- **Result:** 111 changed · rows 406 → 406
  - `4.8 stars` → `4.8`
  - `4.7 stars` → `4.7`
  - `3.9 stars` → `3.9`
  - `4.3 stars` → `4.3`

## 10. Opening hours from the card
- **Problem:** The hours are free text in the card: `Open · Closes 11 PM`, `Open 24 hours`, `Temporarily closed`.
- **What it caused:** Cannot filter.
- **Fix:** `str.contains` → `open_24h` and `temporarily_closed` (True/False).
- **Result:** 21 changed · rows 406 → 406

## 11. Tidy categories
- **Problem:** `Gym`, `gym`, `Fitness center` in mixed case.
- **What it caused:** The same category counted as two.
- **Fix:** `str.strip().str.lower()`.
- **Result:** 405 changed · rows 406 → 406
  - `Patisserie` → `patisserie`
  - `Cafe` → `cafe`
  - `Lounge bar` → `lounge bar`
  - `Coffee shop` → `coffee shop`

## 12. One phone format
- **Problem:** `\ue0b0\n0533 545 29 08` (a hidden icon and a new line), `(0212) 560 11 13`, `06 679 8515`.
- **What it caused:** The same number looks different; it cannot be dialled from abroad or compared.
- **Fix:** Keep digits with `str.replace`, `00`→`+`, add the country code with `map`. Nuance: Italy keeps the 0 after +39 (Rome is +39 06…). A country we do not know is left alone, like a unit with no conversion factor.
- **Result:** 343 changed · rows 406 → 406
  - `\n0541 507 97 56` → `05415079756`
  - `\n0533 911 46 60` → `05339114660`
  - `\n0543 277 20 70` → `05432772070`
  - `\n0531 320 22 22` → `05313202222`

## 13. Remove fake phones
- **Problem:** Filler numbers like `+905555555555`.
- **What it caused:** The business looks reachable but is not.
- **Fix:** A regex for one digit repeated 6+ times with `str.contains`; those become missing.
- **Result:** 1 changed · rows 406 → 406
  - `+905540999999` → `(missing)`

## 14. Reject phones with the wrong length
- **Problem:** Numbers that are too short or too long for their country.
- **What it caused:** A sales call to a wrong number.
- **Fix:** Count the digits after the country code and compare with the country's range. Nuance: Turkish `444 8 464` company lines have 7 digits and are kept.
- **Result:** 0 changed · rows 406 → 406

## 15. Remove listings with the same phone
- **Problem:** One business listed twice under two names with one phone.
- **What it caused:** Counted and called twice.
- **Fix:** `duplicated(subset=['place', 'kind', 'phone'])` after the phones share one format. Chains are skipped.
- **Result:** 3 changed · rows 406 → 403
  - `Dejavu Cafe Hookah` → `removed: same phone as another listing`
  - `THE BARBER HOUSE | Adnan Taş Erkek Kuaförü` → `removed: same phone as another listing`
  - `Deniz İnce - Diş Hekimi` → `removed: same phone as another listing`

## 16. One website format
- **Problem:** Google adds tracking (`?utm_source=gmb`); `http` and `https`; capitals in the domain.
- **What it caused:** The same site looks different; ugly links in the list.
- **Fix:** Regex `str.replace` removes `utm_` parts, `http`→`https`, the domain is lower-cased.
- **Result:** 86 changed · rows 403 → 403
  - `http://www.yemenkahvesi.com.tr/` → `https://www.yemenkahvesi.com.tr/`
  - `http://www.esengardencafe.com.tr/` → `https://www.esengardencafe.com.tr/`
  - `http://www.bonissimo.com/` → `https://www.bonissimo.com/`
  - `http://instagram.com/black8prime` → `https://instagram.com/black8prime`

## 17. Instagram or Facebook is not a website
- **Problem:** Many businesses put an Instagram or Facebook link as their website.
- **What it caused:** They look like they have a website, but they do not.
- **Fix:** `str.contains` finds them; they move to a `social` column.
- **Result:** 17 changed · rows 403 → 403
  - `https://wa.me/905315422942` → `(missing)`
  - `https://instagram.com/black8prime` → `(missing)`
  - `https://www.instagram.com/gua.akbati/` → `(missing)`
  - `https://www.instagram.com/whiteefitness?igsh=b2o4bXd2MTZnYTZh` → `(missing)`

## 18. Keep the final columns
- **Problem:** Working columns (the link, the raw texts) are not needed any more.
- **What it caused:** A cluttered table.
- **Fix:** Select the final columns in a clear order.
- **Result:** 4 changed · rows 403 → 403

## Checks
- Every raw row is either kept or in quarantine: 403 + 246 = 649.
- Each business appears once (`place_id` is unique).
