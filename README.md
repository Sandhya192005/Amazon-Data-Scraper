# Amazon.in review scraper (Playwright)

This tool collects reviews of tech products from Amazon.in, for later EDA, cleaning in Databricks and a dashboard.

## Setup
```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python login.py          # sign in by hand once; the session is saved to auth/state.json
```

## Run
```powershell
python scraper.py --categories mouse --products 1 --pages 1   # quick test
python scraper.py                                             # full run (config.py)
python scraper.py --export-only                               # rebuild CSV only
```
You can stop with Ctrl+C at any time. Running it again resumes from `data/raw/progress.json`.
If Amazon shows a CAPTCHA or sign-in page, the script pauses. Handle it in the browser, then press Enter.

## Output: `data/raw/amazon_reviews_<date>.csv`
| column | notes |
|---|---|
| review_id, asin, category | keys |
| product_title, brand, price_raw, product_rating_raw, total_ratings_raw, product_url | product info (raw text, clean in Databricks) |
| star_filter | which star filter the review came from |
| reviewer_name, rating (1–5), review_title, review_body | review |
| review_date_raw | e.g. "Reviewed in India on 5 March 2025": parse the country and the date |
| verified_purchase, has_images | booleans |
| helpful_votes_raw | e.g. "12 people found this helpful" / "One person found this helpful" |
| variant | colour/size text |
| review_url, scraped_at | metadata |

Databricks: upload the CSV to a Volume, then read it with
`spark.read.option("header", True).option("multiLine", True).option("escape", '"').csv(path)`.

Amazon's terms of use do not allow scraping. Keep the volume small, use it only for personal or academic work, and don't republish the raw data.
