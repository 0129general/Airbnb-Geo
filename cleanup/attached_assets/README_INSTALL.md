# Airbnb Address Upgrade Kit (Replit-ready)

This kit contains **copy/paste** snippets and lightweight files to harden your Airbnb address extractor.
It’s designed so you can update your existing Replit project without restructuring it.

## What’s inside
- `app_patch.py` — the **drop-in URL validation & canonicalization block** for `app.py` → `extract()`.
- `scraper_helpers.py` — **robust extraction + reverse geocode + verification** helpers and a complete
  replacement body for `get_airbnb_location_data(url)`.
- `templates_result_insert.html` — a small Jinja block that **surfaces verification confidence** to users.
- `requirements.txt` — ensures required libraries are present (`requests`, `geopy`, `googlemaps`, `bs4`).
- `.env.sample` — optional: add a **Google Maps API key** for higher-accuracy reverse geocoding.
- `test_urls.txt` — a few sample Airbnb URL formats to validate your changes.

## Quick install (5–10 minutes)

1) **Update dependencies** (Replit Shell):
```bash
pip install -U requests geopy googlemaps beautifulsoup4
```

2) **Patch `app.py`** (inside your `extract()` function):
- Find the current Airbnb URL validation block.
- Replace it with the contents of `app_patch.py` (exact copy/paste).

3) **Update `scraper.py`**:
- Add (or confirm) the imports shown near the top of `scraper_helpers.py`.
- Copy/paste the **helpers** (`_session_with_retries`, `canonicalize_airbnb_url`, JSON-LD and __NEXT_DATA__ parsing,
  reverse geocode + proximity verification) anywhere above your existing functions (once only).
- Replace the **entire body** of `get_airbnb_location_data(url)` with the version in `scraper_helpers.py`.

4) **Expose confidence in the UI** (`templates/result.html`):
- Locate where you render the property address/coordinates.
- Paste the block in `templates_result_insert.html` right after that section.

5) **(Optional) Add a Google Maps API key**:
- Create `.env` or set Replit Secrets: `GOOGLE_MAPS_API_KEY=YOUR_KEY`.
  The extractor will automatically use Google first, then fall back to Nominatim.

6) **Restart** your Replit and test with `test_urls.txt`.

## Tuning
- Proximity PASS threshold defaults to **400 meters**. Adjust `_verify_address_proximity(..., threshold_m=400)`
  if you need tighter/looser checks (e.g., 300 for ski towns, 500 for coastlines).

## Notes
- This kit is **non-destructive**: you’re pasting targeted blocks, not replacing your whole app.
- If Airbnb ships a layout change, the `__NEXT_DATA__` walker remains resilient by searching for keys
  (`latitude`, `longitude`, `address`) in any nested structure.
