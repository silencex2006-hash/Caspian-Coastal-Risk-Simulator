
import asyncio
import re
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://caspian-coastal-risk-simulator-irp4xnscn2dtnpmsdghcaa.streamlit.app/"

# متن‌های اختصاصی داشبورد برای تشخیص آماده بودن
READY_MARKERS = [
    "OCEAN COMMAND CENTER",
    "Caspian Coastal Intelligence",
    "RESEARCH SYSTEM READY",
]

SLEEP_MARKER = re.compile(
    r"This app has gone to sleep",
    re.I
)

async def get_body(page):
    try:
        return await page.locator("body").inner_text()
    except Exception:
        return ""

def is_ready(body):
    return any(marker.lower() in body.lower()
               for marker in READY_MARKERS)

async def main():
    Path("diagnostics").mkdir(exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(
            viewport={"width": 1440, "height": 1000}
        )

        try:
            print("Opening Caspian Coastal Risk Simulator...")

            response = await page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=120000
            )

            print("HTTP:", response.status if response else "Unknown")

            for attempt in range(3):
                print(f"Check attempt {attempt + 1}/3")

                for _ in range(24):
                    await page.wait_for_timeout(5000)
                    body = await get_body(page)

                    if "Source IP address not allowed" in body:
                        raise Exception("GitHub IP is blocked")

                    if is_ready(body):
                        print("SUCCESS: CASPIAN APP IS READY!")
                        return

                    if SLEEP_MARKER.search(body):
                        print("Sleeping app detected.")
                        break

                body = await get_body(page)

                if SLEEP_MARKER.search(body):
                    button = page.get_by_role(
                        "button",
                        name=re.compile(
                            r"Yes, get this app back up|Wake up",
                            re.I
                        )
                    )

                    if await button.count() == 0:
                        raise Exception("Wake Up button not found")

                    print("Clicking Wake Up...")
                    await button.first.click()

                    for _ in range(36):
                        await page.wait_for_timeout(5000)
                        body = await get_body(page)

                        if "Source IP address not allowed" in body:
                            raise Exception("GitHub IP is blocked")

                        if is_ready(body):
                            print("SUCCESS: APP WOKE UP!")
                            return

                else:
                    print("Dashboard marker not found yet.")

                if attempt < 2:
                    await page.reload(
                        wait_until="domcontentloaded",
                        timeout=120000
                    )

            body = await get_body(page)

            Path("diagnostics/page.txt").write_text(
                body, encoding="utf-8"
            )

            await page.screenshot(
                path="diagnostics/error.png",
                full_page=True
            )

            raise Exception("Dashboard readiness could not be confirmed")

        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
