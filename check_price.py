import os
import re
import smtplib
from email.message import EmailMessage

import requests
from bs4 import BeautifulSoup


URL = "https://www.amazon.com/dp/B0GR1BY1SZ"
TARGET_PRICE = 1400.0

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def get_price() -> float | None:
    resp = requests.get(URL, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    print("Page title:", soup.title.get_text(strip=True) if soup.title else "No title")

    # Try common Amazon price selectors
    selectors = [
        "span.a-price span.a-offscreen",
        "#priceblock_ourprice",
        "#priceblock_dealprice",
        "span.priceToPay span.a-offscreen",
    ]
    for sel in selectors:
        el = soup.select_one(sel)
        if el and el.get_text(strip=True):
            raw = el.get_text(strip=True)
            match = re.search(r"[\d,]+\.\d{2}", raw)
            if match:
                return float(match.group(0).replace(",", ""))
    return None


def send_email(current_price: float):
    sender = os.environ["EMAIL_SENDER"]
    password = os.environ["EMAIL_PASSWORD"]  # Gmail App Password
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
        print("Could not extract price (page layout changed or blocked by CAPTCHA).")
    else:
        print(f"Current price: ${price:,.2f}")
        if price < TARGET_PRICE:
            send_email(price)
            print("Alert email sent!")
