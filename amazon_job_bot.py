import os
import json
import time
import requests
from pathlib import Path
from playwright.sync_api import sync_playwright

AMAZON_JOBS_URL = os.environ["AMAZON_JOBS_URL"]
DISCORD_WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]

CHECK_EVERY_SECONDS = int(os.getenv("CHECK_EVERY_SECONDS", "300"))
SEEN_FILE = Path("seen_amazon_jobs.json")

BAKERSFIELD_KEYWORDS = [
    "bakersfield",
    "93301", "93304", "93305", "93306", "93307",
    "93308", "93309", "93311", "93312", "93313", "93314"
]


def load_seen():
    if SEEN_FILE.exists():
        return set(json.loads(SEEN_FILE.read_text()))
    return set()


def save_seen(seen):
    SEEN_FILE.write_text(json.dumps(list(seen), indent=2))


def send_message(message):
    response = requests.post(
        DISCORD_WEBHOOK_URL,
        json={
            "username": "Amazon Job Bot",
            "content": message
        },
        timeout=10
    )
    response.raise_for_status()


def send_discord_alert(title, link):
    data = {
        "username": "Amazon Job Bot",
        "embeds": [
            {
                "title": title,
                "url": link,
                "description": "🚨 New Amazon job found in Bakersfield",
                "color": 16753920
            }
        ]
    }

    response = requests.post(DISCORD_WEBHOOK_URL, json=data, timeout=10)
    response.raise_for_status()


def is_bakersfield_job(title, link):
    combined = f"{title} {link}".lower()
    return any(keyword in combined for keyword in BAKERSFIELD_KEYWORDS)


def get_jobs():
    jobs = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        page = browser.new_page()
        page.goto(AMAZON_JOBS_URL, wait_until="networkidle", timeout=60000)

        links = page.locator("a").all()

        for item in links:
            title = item.inner_text().strip()
            href = item.get_attribute("href")

            if not title or not href:
                continue

            if "job" not in href.lower():
                continue

            if href.startswith("/"):
                href = "https://hiring.amazon.com" + href

            if is_bakersfield_job(title, href):
                jobs.append({"title": title, "link": href})

        browser.close()

    unique = {}
    for job in jobs:
        unique[job["link"]] = job

    return list(unique.values())


def main():
    seen = load_seen()
    first_check = True

    print("Amazon Discord bot started.")
    send_message("✅ Amazon Job Bot started and is checking for Bakersfield jobs.")

    while True:
        try:
            jobs = get_jobs()
            print(f"Found {len(jobs)} Bakersfield jobs.")

            if first_check and len(jobs) == 0:
                send_message("❌ Bot is running. No Amazon jobs found in Bakersfield right now.")

            for job in jobs:
                if job["link"] not in seen:
                    send_discord_alert(job["title"], job["link"])
                    seen.add(job["link"])

            save_seen(seen)
            first_check = False

        except Exception as e:
            print("Error:", e)
            send_message(f"⚠️ Bot error: {e}")

        time.sleep(CHECK_EVERY_SECONDS)


if __name__ == "__main__":
    main()