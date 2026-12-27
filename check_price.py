import os
import random
import re
import smtplib
from email.message import EmailMessage

import requests
from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

URL = "https://www.amazon.com/dp/B0GR1BY1SZ"
EMAIL_TARGET = 1600.0
CALL_TARGET = 1400.0

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36",
]


def get_price() -> float | None:
    with Stealth().use_sync(sync_playwright()) as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            locale="en-US",
            viewport={"width": 1920, "height": 1080},
            extra_http_headers={
                "Accept-Language": "en-US,en;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Referer": "https://www.google.com/",
                "DNT": "1",
            },
        )
        page = context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(random.randint(4000, 7000))

        # If Amazon shows the soft "Continue shopping" checkpoint, click it and reload the product URL
        btn = page.get_by_role("button", name="Continue shopping")
        if btn.count() > 0:
            btn.first.click()
            page.wait_for_timeout(random.randint(3000, 5000))
            page.goto(URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(random.randint(4000, 6000))

        title = page.title()
        print("Page title:", title)

        # Safety check: ensure we are on the actual MacBook Air page, not the homepage or a block page
        if "MacBook" not in title:
            browser.close()
            return None

        selectors = [
            "span.a-price span.a-offscreen",
            "#priceblock_ourprice",
            "#priceblock_dealprice",
            "span.priceToPay span.a-offscreen",
        ]
        for sel in selectors:
            loc = page.locator(sel).first
            if loc.count() > 0:
                raw = loc.inner_text().strip()
                match = re.search(r"[\d,]+\.\d{2}", raw)
                if match:
                    browser.close()
                    return float(match.group(0).replace(",", ""))

        browser.close()
    return None


def make_call(current_price: float):
    key = os.environ["IFTTT_WEBHOOK_KEY"]
    url = f"https://maker.ifttt.com/trigger/price_drop/with/key/{key}"
    resp = requests.post(
        url,
        json={"value1": f"${current_price:,.2f}"},
        timeout=15,
    )
    print("IFTTT call triggered:", resp.status_code, resp.text)


def send_email(current_price: float, threshold: float, is_urgent: bool = False):
    sender = os.environ["EMAIL_SENDER"]
    password = os.environ["EMAIL_PASSWORD"]
    recipient = os.environ["EMAIL_RECIPIENT"]

    prefix = "🚨 URGENT " if is_urgent else ""
    msg = EmailMessage()
    msg["Subject"] = f"{prefix}Amazon Price Alert: ${current_price:,.2f} (Under ${threshold:,.0f}!)"
    msg["From"] = sender
    msg["To"] = recipient
    msg.set_content(
        f"The item dropped below ${threshold:,.2f}.\n\n"
        f"Current price: ${current_price:,.2f}\n"
        f"Link: {URL}"
    )

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, password)
        smtp.send_message(msg)


if __name__ == "__main__":
    price = get_price()
    if price is None:
        print("Could not extract price (page layout changed or blocked by CAPTCHA).")
    else:
        print(f"Current price: ${price:,.2f}")
        if price < CALL_TARGET:
            make_call(price)
            send_email(price, CALL_TARGET, is_urgent=True)
            print("Urgent call and email sent (under $1,400)!")
        elif price < EMAIL_TARGET:
            send_email(price, EMAIL_TARGET, is_urgent=False)
            print("Email alert sent (under $1,500)!")
