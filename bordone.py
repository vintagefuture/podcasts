import re
from playwright.sync_api import Playwright, sync_playwright, expect
from dotenv import load_dotenv
import os
import requests
import time
import subprocess
from pathlib import Path

load_dotenv()

username = os.getenv("ILPOST_USER")
password = os.getenv("ILPOST_PASSWORD")


def run(playwright: Playwright) -> None:
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://abbonati.ilpost.it/mio-account/")
    

    # Close the cookies notice
    cookie_btn = page.get_by_role("button", name="Accetta e chiudi")
    cookie_btn.wait_for(state="visible", timeout=10000)
    cookie_btn.click()

    page.wait_for_timeout(2000)  # waits 2 seconds

    cookie_btn = page.get_by_role("button", name="Accetta e chiudi")
    cookie_btn.wait_for(state="visible", timeout=10000)
    cookie_btn.click()

    # Login with email and password
    print("Logging in with username and password...")
    page.get_by_role("textbox", name="Indirizzo email").click()
    page.get_by_role("textbox", name="Indirizzo email").fill(username)
    page.get_by_role("button", name="Continua").click()
    page.get_by_placeholder("Inserisci una password").fill(password)
    page.get_by_role("button", name="Accedi").click()

    # Go to Morning page
    print("Browsing to Tienimi Bordone page...")
    page.wait_for_timeout(2000)  # waits 2 seconds
    page.goto("https://www.ilpost.it/podcasts/tienimi-bordone/")

    # Get most recent item
    episode_url = page.locator("h3[class*='episode-item__title'] a").first.get_attribute("href")
    print(f"Found most recent episode: {episode_url}")

    page.goto(episode_url)
    page.wait_for_timeout(2000)  # waits 2 seconds

    episode_url = page.locator("audio").get_attribute("src")
    print(f"Found mp3 url: {episode_url}")
    
    # Check if this episode has been downloaded already
    if os.path.isfile("lastBordone.txt"):
        with open("lastBordone.txt", "r") as f:
            lastMorning = f.read()
        if lastMorning == episode_url:
            print("Episode is not new, quitting...")
            return False

    print("New episode found!")
    with open("lastBordone.txt", "w") as f:
        f.write(episode_url)

    print("Downloading episode...")
    response = requests.get(episode_url)

    podcasts_dir = Path.home() / "podcasts"
    podcasts_dir.mkdir(parents=True, exist_ok=True)
    with open(podcasts_dir / "Bordone.mp3", "wb") as f:
        f.write(response.content)


    # ---------------------
    context.close()
    browser.close()

    print("Done!")
    return True


if __name__ == "__main__":
    close_time = time.time() + 60 * 60  # 1 hour
    while time.time() < close_time:
        with sync_playwright() as playwright:
            result = run(playwright)
        if result:
            print("New episode downloaded, sending notification...")
            subprocess.run([
                'curl',
                '-u', 'nedo:rutles',
                '-d', 'New episode of Bordone is ready',
                '-H', 'Click: http://192.168.0.91:8010/Bordone.mp3',
                'https://ntfy.piwynd.duckdns.org/newPodcast'
            ], capture_output=True, text=True)
            break
        else:
            print("No new episode found yet, trying again in 5 minutes...")
            time.sleep(300)  # wait 5 minutes before retrying
    else:
        print("No new episode found after 1 hour, giving up.")
