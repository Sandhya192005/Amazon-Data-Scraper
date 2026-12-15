"""Collect Amazon.in product reviews with Playwright.

Usage:
    python scraper.py                                   # all categories from config.py
    python scraper.py --categories mouse --products 1 --pages 1   # quick test
    python scraper.py --daily                           # new reviews since the last run
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import random
import re
import time
from datetime import datetime, timezone
from urllib.parse import quote_plus

import pandas as pd
from playwright.sync_api import Locator, Page, sync_playwright

import amz_selectors as S
import config

log = logging.getLogger("scraper")


# ---------- helpers ----------
def pause() -> None:
    time.sleep(random.uniform(*config.DELAY_RANGE))


def text_of(root: Page | Locator, selector: str) -> str:
    loc = root.locator(selector).first
    if loc.count() == 0:
        return ""
    return re.sub(r"\s+", " ", loc.text_content(timeout=3000) or "").strip()


def stars_to_float(text: str) -> float | None:
    m = re.search(r"(\d+(?:[.,]\d)?)\s*out of\s*5", text)
    return float(m.group(1).replace(",", ".")) if m else None


def goto(page: Page, url: str) -> None:
    """Open a URL; if Amazon shows a CAPTCHA or sign-in page, wait for the user to deal with it."""
    page.goto(url, wait_until="domcontentloaded", timeout=config.NAV_TIMEOUT_MS)
    while page.locator(S.CAPTCHA).count() > 0 or "/ap/signin" in page.url or (
        "/product-reviews/" in url and page.locator(S.SIGNIN_FORM).count() > 0
    ):
        log.warning("CAPTCHA or sign-in page shown: %s", page.url)
        input(">>> Please solve it / sign in in the browser window, then press Enter here... ")
        page.goto(url, wait_until="domcontentloaded", timeout=config.NAV_TIMEOUT_MS)


# ---------- state ----------
def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def load_progress(daily: bool) -> set[str]:
    """Full run: one list kept until everything is done.
    Daily run: the list only counts for today, so each new day starts over."""
    if daily:
        if config.DAILY_PROGRESS_FILE.exists():
            state = json.loads(config.DAILY_PROGRESS_FILE.read_text(encoding="utf-8"))
            if state.get("date") == today():
                return set(state["done"])
        return set()
    if config.PROGRESS_FILE.exists():
        return set(json.loads(config.PROGRESS_FILE.read_text(encoding="utf-8")))
    return set()


def save_progress(done: set[str], daily: bool) -> None:
    if daily:
        state = {"date": today(), "done": sorted(done)}
        config.DAILY_PROGRESS_FILE.write_text(json.dumps(state, indent=0), encoding="utf-8")
    else:
        config.PROGRESS_FILE.write_text(json.dumps(sorted(done), indent=0), encoding="utf-8")


def load_asin_cache() -> dict[str, list[str]]:
    if config.ASINS_FILE.exists():
        return json.loads(config.ASINS_FILE.read_text(encoding="utf-8"))
    return {}


def save_asin_cache(cache: dict[str, list[str]]) -> None:
    config.ASINS_FILE.write_text(json.dumps(cache, indent=1), encoding="utf-8")


def load_seen_ids() -> set[str]:
    seen = set()
    if config.JSONL_FILE.exists():
        with config.JSONL_FILE.open(encoding="utf-8") as f:
            for line in f:
                try:
                    seen.add(json.loads(line)["review_id"])
                except (json.JSONDecodeError, KeyError):
                    pass
    return seen


def append_rows(rows: list[dict]) -> None:
    with config.JSONL_FILE.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ---------- scraping ----------
def search_asins(page: Page, keyword: str, limit: int) -> list[str]:
    goto(page, f"{config.BASE_URL}/s?k={quote_plus(keyword)}")
    page.wait_for_selector(S.SEARCH_RESULT, timeout=config.NAV_TIMEOUT_MS)
    asins: list[str] = []
    for card in page.locator(S.SEARCH_RESULT).all():
        asin = card.get_attribute("data-asin") or ""
        if not asin or asin in asins or card.locator(S.SPONSORED_MARK).count() > 0:
            continue
        asins.append(asin)
        if len(asins) >= limit:
            break
    log.info("'%s': found %d products %s", keyword, len(asins), asins)
    return asins


def product_info(page: Page, asin: str, category: str) -> dict:
    goto(page, f"{config.BASE_URL}/dp/{asin}")
    try:
        page.wait_for_selector(S.PRODUCT_TITLE, timeout=15_000)
        page.wait_for_load_state("load", timeout=15_000)
    except Exception:
        log.warning("Product page for %s loaded slowly; some fields may be empty", asin)
    rating_el = page.locator(S.PRODUCT_RATING).first
    rating_raw = ""
    if rating_el.count():
        rating_raw = rating_el.get_attribute("title") or text_of(page, S.PRODUCT_RATING)
    return {
        "asin": asin,
        "category": category,
        "product_title": text_of(page, S.PRODUCT_TITLE),
        "brand": text_of(page, S.PRODUCT_BRAND),
        "price_raw": text_of(page, S.PRODUCT_PRICE),
        "product_rating_raw": rating_raw,
        "total_ratings_raw": text_of(page, S.PRODUCT_TOTAL_RATINGS),
        "product_url": f"{config.BASE_URL}/dp/{asin}",
    }


def attr_or_text(root: Locator, selector: str, attr: str) -> str:
    loc = root.locator(selector).first
    if loc.count() == 0:
        return ""
    return (loc.get_attribute(attr) or "").strip() or text_of(root, selector)


def parse_review(card: Locator, product: dict, star_filter: str) -> dict:
    rid = card.get_attribute("data-review-id") or card.get_attribute("id") or ""
    stars_text = attr_or_text(card, S.REVIEW_STARS, "aria-label")
    title = text_of(card, S.REVIEW_TITLE)
    title = re.sub(r"^\s*\d+(?:[.,]\d)?\s*out of 5 stars\s*", "", title).strip()
    helpful = text_of(card, S.HELPFUL)
    if not helpful:
        m = re.search(r"(One person|[\d,]+ people) found this helpful", card.text_content() or "")
        helpful = m.group(0) if m else ""
    return {
        "review_id": rid,
        **product,
        "star_filter": star_filter,
        "reviewer_name": text_of(card, S.REVIEWER_NAME),
        "rating": stars_to_float(stars_text),
        "review_title": title,
        "review_body": text_of(card, S.REVIEW_BODY),
        "review_date_raw": text_of(card, S.REVIEW_DATE),
        "verified_purchase": card.locator(S.VERIFIED).count() > 0,
        "helpful_votes_raw": helpful,
        "variant": attr_or_text(card, S.VARIANT, "aria-label"),
        "has_images": card.locator(S.REVIEW_IMAGES).count() > 0,
        "review_url": f"{config.BASE_URL}/gp/customer-reviews/{rid}" if rid else "",
        "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def scrape_reviews(page: Page, product: dict, star_filter: str, max_pages: int, seen: set[str],
                   stop_when_no_new: bool = False) -> int:
    """Open the review list once, then click "Load more reviews" up to max_pages-1 times
    (one "page" = one batch of ~10 reviews). Reviews are sorted newest first, so with
    stop_when_no_new it stops at the first batch that holds only reviews we already have."""
    asin, total, offset = product["asin"], 0, 0
    url = (f"{config.BASE_URL}/product-reviews/{asin}"
           f"?filterByStar={star_filter}&sortBy=recent&reviewerType=all_reviews")
    goto(page, url)
    try:
        page.wait_for_selector(S.REVIEW, timeout=15_000)
    except Exception:
        log.info("  %s %s: no reviews", asin, star_filter)
        return 0
    for n in range(1, max_pages + 1):
        cards = page.locator(S.REVIEW).all()[offset:]
        offset += len(cards)
        rows = []
        for card in cards:
            row = parse_review(card, product, star_filter)
            if row["review_id"] and row["review_id"] not in seen:
                seen.add(row["review_id"])
                rows.append(row)
        append_rows(rows)
        total += len(rows)
        log.info("  %s %s batch %d: +%d reviews", asin, star_filter, n, len(rows))
        if n == max_pages or not cards or (stop_when_no_new and not rows):
            break
        more = page.locator(S.LOAD_MORE).first
        if more.count() == 0 or not more.is_visible():
            break
        pause()
        more.scroll_into_view_if_needed()
        more.click()
        try:  # wait until new reviews are appended
            page.wait_for_function(
                "([sel, n]) => document.querySelectorAll(sel).length > n",
                arg=[S.REVIEW, offset], timeout=15_000)
        except Exception:
            break
    return total


def file_number() -> int:
    """One number per day: amazon_full_reviews_001.csv, 002, ... If today's files already exist
    (a stopped and resumed run), reuse their number so the same day never makes extra files."""
    nums = {}
    for f in config.DATA_DIR.glob("amazon_full_reviews_*.csv"):
        m = re.fullmatch(r"amazon_full_reviews_(\d+)\.csv", f.name)
        if m:
            nums[int(m.group(1))] = datetime.fromtimestamp(f.stat().st_mtime).date()
    if not nums:
        return 1
    last = max(nums)
    return last if nums[last] == datetime.now().date() else last + 1


def export_csv() -> None:
    """Write amazon_full_reviews_NNN.csv (everything collected so far) and amazon_today_review_NNN.csv
    (only the reviews collected today, for appending to the Databricks table)."""
    if not config.JSONL_FILE.exists():
        log.warning("No data collected yet.")
        return
    df = pd.read_json(config.JSONL_FILE, lines=True, dtype=False)
    df = df.drop_duplicates(subset="review_id")
    n = file_number()
    out = config.DATA_DIR / f"amazon_full_reviews_{n:03d}.csv"
    df.to_csv(out, index=False, encoding="utf-8", quoting=csv.QUOTE_ALL)
    log.info("Wrote %d reviews (%d products) to %s", len(df), df["asin"].nunique(), out)
    local_day = pd.to_datetime(df["scraped_at"], utc=True).dt.tz_convert(datetime.now().astimezone().tzinfo).dt.date
    new = df[local_day == datetime.now().date()]
    if len(new):
        out_new = config.DATA_DIR / f"amazon_today_review_{n:03d}.csv"
        new.to_csv(out_new, index=False, encoding="utf-8", quoting=csv.QUOTE_ALL)
        log.info("Wrote %d reviews collected today to %s", len(new), out_new)


def main() -> None:
    ap = argparse.ArgumentParser(description="Scrape Amazon.in reviews")
    ap.add_argument("--categories", nargs="+", default=config.CATEGORIES)
    ap.add_argument("--products", type=int, default=config.PRODUCTS_PER_CATEGORY)
    ap.add_argument("--pages", type=int)
    ap.add_argument("--stars", nargs="+")
    ap.add_argument("--daily", action="store_true",
                    help="collect only reviews posted since the last run, for the saved products")
    ap.add_argument("--export-only", action="store_true", help="just rebuild the CSV from collected data")
    args = ap.parse_args()
    if args.pages is None:
        args.pages = config.DAILY_MAX_PAGES if args.daily else config.MAX_PAGES_PER_FILTER
    if args.stars is None:
        args.stars = config.DAILY_STAR_FILTERS if args.daily else config.STAR_FILTERS

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(config.LOG_FILE, encoding="utf-8")],
    )
    if args.export_only:
        export_csv()
        return
    if not config.AUTH_FILE.exists():
        raise SystemExit("No saved login. Run:  python login.py")

    done, seen, asin_cache = load_progress(args.daily), load_seen_ids(), load_asin_cache()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=config.HEADLESS)
        context = browser.new_context(storage_state=str(config.AUTH_FILE), locale="en-IN",
                                      viewport={"width": 1366, "height": 900})
        page = context.new_page()
        try:
            for category in args.categories:
                # Search results change from day to day, so reuse the products picked on the
                # first run; otherwise a resumed run would scrape a different set of products.
                cached = asin_cache.get(category, [])
                if len(cached) >= args.products:
                    asins = cached[:args.products]
                    log.info("'%s': using %d saved products", category, len(asins))
                else:
                    try:
                        asins = search_asins(page, category, args.products)
                    except Exception as e:
                        log.error("Search failed for '%s': %s", category, e)
                        continue
                    asin_cache[category] = asins
                    save_asin_cache(asin_cache)
                for asin in asins:
                    todo = [s for s in args.stars if f"{asin}|{s}" not in done]
                    if not todo:
                        continue
                    pause()
                    try:
                        product = product_info(page, asin, category)
                    except Exception as e:
                        log.error("Product page failed for %s: %s", asin, e)
                        continue
                    log.info("[%s] %s", category, product["product_title"][:80])
                    for star in todo:
                        pause()
                        try:
                            scrape_reviews(page, product, star, args.pages, seen,
                                           stop_when_no_new=args.daily)
                            done.add(f"{asin}|{star}")
                            save_progress(done, args.daily)
                        except Exception as e:
                            log.error("Reviews failed for %s %s: %s", asin, star, e)
        except KeyboardInterrupt:
            log.warning("Stopped by user; progress saved.")
        finally:
            context.storage_state(path=str(config.AUTH_FILE))  # keep the session fresh
            browser.close()
            export_csv()


if __name__ == "__main__":
    main()
