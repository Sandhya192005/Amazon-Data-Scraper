# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Playwright (sync API) scraper that collects tech-product reviews from Amazon.in into raw files for later EDA, cleaning in Databricks and a dashboard. Fields are deliberately kept as raw text (`*_raw` columns); parsing/cleaning happens downstream in Databricks, not here.

## Commands (Windows / PowerShell)

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python login.py                                               # one-time manual sign-in -> auth/state.json
python scraper.py --categories mouse --products 1 --pages 1   # quick smoke test
python scraper.py                                             # full run using config.py
python scraper.py --export-only                               # rebuild the CSV from the JSONL only
python scraper.py --stars one_star five_star                  # limit star filters
python scraper.py --daily                                     # incremental: new reviews since last run
```

There are no tests, linter or build step. Verify changes with the quick smoke-test command (it opens a visible browser and needs a valid `auth/state.json`).

## Architecture

- `config.py` — all tunables (categories = search keywords, products per category, star filters, pages per filter, delays, headless flag) and file paths. CLI flags in `scraper.py` override the category/product/page/star defaults.
- `amz_selectors.py` (imported as `S`) — every CSS selector. When Amazon changes markup, fix it here. Selectors are comma lists: new "arp-review" layout first, old `data-hook` layout as fallback. The helpful-vote count in the new layout is extracted by regex in `parse_review`, not by selector. It is named `amz_selectors` to avoid shadowing the stdlib `selectors` module.
- `scraper.py` flow: for each category → `search_asins` (skips sponsored results) → `product_info` (product page fields) → for each star filter `scrape_reviews`, which opens `/product-reviews/<asin>?filterByStar=…&sortBy=recent` once and clicks "Load more reviews" up to `--pages - 1` times (one "page" ≈ 10 reviews; only new cards past `offset` are parsed each batch). Each review row = product fields + review fields.
- Two modes share the same loop. Full run: each of the 5 star filters, `progress.json` kept until done. `--daily`: `DAILY_STAR_FILTERS` (`all_stars`) with `stop_when_no_new`, which relies on `sortBy=recent` — it stops at the first batch with no unseen `review_id`; progress lives in `progress_daily.json` and resets when its `date` is not today.
- `goto()` detects CAPTCHA / sign-in pages and blocks on `input()` until the user resolves it in the browser — the scraper is interactive by design (`HEADLESS = False`).

## Data & resume state (`data/raw/`, git-ignored)

- `amazon_reviews.jsonl` — append-only source of truth; rows are written after every batch.
- `progress.json` — list of completed `"<asin>|<star_filter>"` keys; a unit is marked done only after its reviews finish, so re-running resumes and skips finished units.
- `asins.json` — products chosen per category on the first search, reused on later runs (Amazon search results change daily, so re-searching would resume onto different products). Delete a category's entry to re-pick its products.
- Dedup is by `review_id`, both at scrape time (seen set loaded from the JSONL) and at export.
- `amazon_today_review_<NNN>.csv` — rows whose `scraped_at` falls on today's local date, written by the same export.
- `amazon_full_reviews_<NNN>.csv` — produced by `export_csv()` from the JSONL (QUOTE_ALL, UTF-8) at the end of every run, including Ctrl+C. `file_number()` gives one number per day: it reuses the newest number if that file was written today, else adds 1. Databricks reads it with `header`, `multiLine` and `escape='"'` options; keep the CSV format compatible with that.
- `scrape.log` — run log.

`auth/state.json` holds the logged-in Amazon session (refreshed at the end of each run); never commit or print it.

## Constraints

Amazon's terms prohibit scraping: keep volume small (respect `DELAY_RANGE`), personal/academic use only, and don't republish raw data.
