"""Settings for the Amazon.in review scraper."""
from pathlib import Path

BASE_URL = "https://www.amazon.in"

# Search keywords (one per product category)
CATEGORIES = [
    "laptop",
    "desktop pc",
    "mouse",
    "keyboard",
    "lan cable",
    "tv remote",
    "earbuds",
    "headphones",
    "mobile phone",
    "mobile charger",
    "power bank",
    "smart watch",
]

PRODUCTS_PER_CATEGORY = 8

# Going through each star filter gives more reviews (Amazon shows max 10 pages per listing)
# and a balanced mix of ratings for EDA.
STAR_FILTERS = ["one_star", "two_star", "three_star", "four_star", "five_star"]
MAX_PAGES_PER_FILTER = 5

# Daily mode (--daily): newest reviews of the saved products, all star ratings together.
# Stops early on a product as soon as a batch has no new reviews.
DAILY_STAR_FILTERS = ["all_stars"]
DAILY_MAX_PAGES = 5

DELAY_RANGE = (3, 7)          # seconds between page loads
HEADLESS = False              # keep visible so you can handle CAPTCHAs by hand
NAV_TIMEOUT_MS = 45_000

ROOT = Path(__file__).parent
AUTH_FILE = ROOT / "auth" / "state.json"
DATA_DIR = ROOT / "data" / "raw"
JSONL_FILE = DATA_DIR / "amazon_reviews.jsonl"
PROGRESS_FILE = DATA_DIR / "progress.json"
DAILY_PROGRESS_FILE = DATA_DIR / "progress_daily.json"  # resume state for today's --daily run
ASINS_FILE = DATA_DIR / "asins.json"        # products chosen per category, reused on resume
LOG_FILE = DATA_DIR / "scrape.log"
