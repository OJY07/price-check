import os
import re
import smtplib
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

URL = "https://www.amazon.com/dp/B0GR1BY1SZ"
TARGET_PRICE = 1400.0


def get_price() -> float | None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )
        page = context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(5000)  # Let dynamic price elements finish rendering

        print("Page title:", page.title())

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


def send_email(current_price: float):
    sender = os.environ["EMAIL_SENDER"]
    password = os.environ["EMAIL_PASSWORD"]
    recipient = os.environ["EMAIL_RECIPIENT"]

    msg = EmailMessage()
    msg["Subject"] = f"Amazon Price Alert: ${current_price:,.2f} (Under ${TARGET_PRICE:,.0f}!)"
    msg["From"] = sender
    msg["To"] = recipient
    msg.set_content(
        f"The item dropped below ${TARGET_PRICE:,.2f}.\n\n"
        f"Current price: ${current_price:,.2f}\n"
        f"Link: {URL}"
    )

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, password)
        smtp.send_message(msg)


if __name__ == "__main__":
    price = get_price()
    if price is None:
        price = get_price()
    if price is None:
        print("Could not extract price (page layout changed or blocked by CAPTCHA).")
    else:
        print(f"Current price: ${price:,.2f}")
        if price < TARGET_PRICE:
            send_email(price)
            print("Alert email sent!")
