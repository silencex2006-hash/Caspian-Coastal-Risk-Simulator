
import asyncio
import re
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://caspian-coastal-risk-simulator-irp4xnscn2dtnpmsdghcaa.streamlit.app/"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        try:
            print(f"Opening: {URL}")

            response = await page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=120000
            )

            print(f"HTTP status: {response.status if response else 'Unknown'}")

            for attempt in range(3):
                await page.wait_for_timeout(5000)
                body = await page.locator("body").inner_text()

                Path("diagnostics").mkdir(exist_ok=True)
                Path("diagnostics/page.txt").write_text(
                    body, encoding="utf-8"
                )

                if "Source IP address not allowed" in body:
                    raise Exception("GitHub runner IP is blocked")

                if re.search(r"This app has gone to sleep", body, re.I):
                    print("Sleeping app detected.")

                    button = page.get_by_role(
                        "button",
                        name=re.compile(
                            r"Yes, get this app back up|Wake up",
                            re.I
                        )
                    )

                    if await button.count() > 0:
                        await button.first.click()
                        print("Wake Up button clicked.")

                        for i in range(36):
                            await page.wait_for_timeout(5000)
                            body = await page.locator("body").inner_text()

                            if "Source IP address not allowed" in body:
                                raise Exception("Source IP blocked")

                            if re.search(
                                r"This app has gone to sleep",
                                body,
                                re.I
                            ):
                                continue

                            if re.search(
                                r"Your app is in the oven",
                                body,
                                re.I
                            ):
                                continue

                            if await page.locator(
                                '[data-testid="stAppViewContainer"]'
                            ).count() > 0:
                                print("SUCCESS: App is awake!")
                                return

                        raise Exception("Wake up timeout.")

                    raise Exception("Wake Up button not found.")

                if await page.locator(
                    '[data-testid="stAppViewContainer"]'
                ).count() > 0:
                    print("SUCCESS: App is already awake!")
                    return

                print(f"Retrying... {attempt + 1}/3")

            raise Exception("Could not confirm app status.")

        except Exception:
            await page.screenshot(
                path="diagnostics/error.png",
                full_page=True
            )
            raise

        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
