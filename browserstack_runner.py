"""
Runs scraper.py across 5 parallel BrowserStack sessions (desktop + mobile).
Before running, set your credentials:
    Windows:   set BROWSERSTACK_USERNAME=your_username
               set BROWSERSTACK_ACCESS_KEY=your_key
    Mac/Linux: export BROWSERSTACK_USERNAME="your_username"
               export BROWSERSTACK_ACCESS_KEY="your_key"
"""

import os
import threading
from scraper import get_browserstack_driver, run_pipeline

CAPABILITIES = [
    # Desktop 1: Windows 11 / Chrome
    {
        "bstack:options": {
            "os": "Windows",
            "osVersion": "11",
            "browserVersion": "latest",
            "sessionName": "Win11 Chrome - El Pais Scraper",
            "projectName": "El Pais Opinion Scraper",
            "buildName": "Build 1",
        }
    },
    # Desktop 2: macOS Ventura / Safari
    {
        "bstack:options": {
            "os": "OS X",
            "osVersion": "Ventura",
            "browserVersion": "latest",
            "sessionName": "macOS Safari - El Pais Scraper",
            "projectName": "El Pais Opinion Scraper",
            "buildName": "Build 1",
        }
    },
    # Desktop 3: Windows 10 / Firefox
    {
        "bstack:options": {
            "os": "Windows",
            "osVersion": "10",
            "browserVersion": "latest",
            "sessionName": "Win10 Firefox - El Pais Scraper",
            "projectName": "El Pais Opinion Scraper",
            "buildName": "Build 1",
        }
    },
    # Mobile 1: iPhone 14 / Safari
    {
        "bstack:options": {
            "deviceName": "iPhone 14",
            "osVersion": "16",
            "realMobile": "true",
            "sessionName": "iPhone 14 - El Pais Scraper",
            "projectName": "El Pais Opinion Scraper",
            "buildName": "Build 1",
        }
    },
    # Mobile 2: Samsung Galaxy S23 / Chrome
    {
        "bstack:options": {
            "deviceName": "Samsung Galaxy S23",
            "osVersion": "13.0",
            "realMobile": "true",
            "sessionName": "Galaxy S23 - El Pais Scraper",
            "projectName": "El Pais Opinion Scraper",
            "buildName": "Build 1",
        }
    },
]


def run_on_browserstack(cap: dict, thread_id: int):
    session_name = cap["bstack:options"]["sessionName"]
    print(f"\n[Thread {thread_id}] Starting: {session_name}")
    try:
        driver = get_browserstack_driver(cap["bstack:options"])
        run_pipeline(driver)
        print(f"[Thread {thread_id}] Session completed successfully.")
    except Exception as exc:
        print(f"[Thread {thread_id}] Session failed: {exc}")


def main_browserstack():
    print("Launching 5 parallel BrowserStack sessions ...\n")
    threads = []
    for i, cap in enumerate(CAPABILITIES, 1):
        t = threading.Thread(target=run_on_browserstack, args=(cap, i), daemon=True)
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    print("\nAll BrowserStack sessions finished.")


if __name__ == "__main__":
    main_browserstack()