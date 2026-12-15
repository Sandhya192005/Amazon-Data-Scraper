"""One-time login: opens a real browser, you sign in by hand, the session is saved."""
from playwright.sync_api import sync_playwright

import config


def main() -> None:
    config.AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(locale="en-IN")
        page = context.new_page()
        page.goto(f"{config.BASE_URL}/gp/sign-in.html")
        print("\nLog in to Amazon.in in the opened browser (including OTP if asked).")
        input("When you can see your name at the top of the Amazon page, press Enter here... ")
        context.storage_state(path=str(config.AUTH_FILE))
        print(f"Session saved to {config.AUTH_FILE}")
        browser.close()


if __name__ == "__main__":
    main()
