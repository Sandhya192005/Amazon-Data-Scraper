"""All CSS selectors in one place: if Amazon changes its markup, fix it here.

Review pages: Amazon.in moved to a new layout ("arp-review", Dec 2026). The old data-hook
selectors are kept after the comma as a fallback.
"""

# Search results page
SEARCH_RESULT = 'div[data-component-type="s-search-result"][data-asin]'
SPONSORED_MARK = '.puis-sponsored-label-text, span:text-is("Sponsored")'

# Product page
PRODUCT_TITLE = "#productTitle"
PRODUCT_BRAND = "#bylineInfo"
PRODUCT_PRICE = "#corePriceDisplay_desktop_feature_div .a-price-whole, .a-price .a-price-whole"
PRODUCT_RATING = "#acrPopover"
PRODUCT_TOTAL_RATINGS = "#acrCustomerReviewText"

# Review page (new layout first, old layout as fallback)
REVIEW = 'article.arp-review, div[data-hook="review"], li[data-hook="review"]'
REVIEWER_NAME = "span.a-profile-name"
REVIEW_STARS = '.arp-stars [role="img"], i[data-hook="review-star-rating"], i[data-hook="cmps-review-star-rating"]'
REVIEW_TITLE = '.arp-review-title-content, [data-hook="review-title"]'
REVIEW_BODY = '.arp-review-body, span[data-hook="review-body"]'
REVIEW_DATE = '.arp-review-date, span[data-hook="review-date"]'
VERIFIED = '.arp-verified, span[data-hook="avp-badge"], span[data-hook="avp-badge-linkless"]'
HELPFUL = 'span[data-hook="helpful-vote-statement"]'   # old layout; new layout: text regex in scraper
VARIANT = '.arp-review-variation a, a[data-hook="format-strip"], span[data-hook="format-strip-linkless"]'
REVIEW_IMAGES = '[class*="arp-review-image"], [class*="arp-review-media"], .review-image-tile'
LOAD_MORE = 'button[data-testid="arp-load-more-reviews"]'
NEXT_PAGE = "li.a-last a"   # old layout

# Signs that Amazon wants a human
CAPTCHA = 'form[action*="validateCaptcha"], #captchacharacters'
SIGNIN_FORM = 'form[name="signIn"], #ap_email, #ap_email_login'
