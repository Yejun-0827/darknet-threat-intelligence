import asyncio
from datetime import datetime
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

from .config import TOR_PROXY
from .analysis_utils import analyze_quick
from scripts.discord_notifier import notify_new_post_async

async def lockbit(db, show=False):
    col = db["lockbit"]
    base = "http://lockbit3olp7oetlc4tl5zydnoluphh7fvdt5oa6arcp2757r7xkutid.onion"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, proxy={"server": TOR_PROXY})
        page = await browser.new_page()
        try:
            print("[INFO] Crawling LockBit site...")
            
             # ✅ 페이지 로드 대기 방식 변경
            await page.goto(base, timeout=90000, wait_until="networkidle")
            await page.wait_for_selector("a.post-block", timeout=120000)

            # ✅ 페이지 안정화 대기 (추가 대기)
            await asyncio.sleep(5)

            # ✅ DOM 확보
            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            for a in soup.find_all("a", class_="post-block"):
                title = a.find("div", class_="post-title").get_text(strip=True)
                content = a.find("div", class_="post-block-text").get_text(strip=True)
                url = base + a.get("href")
                posted_at = a.find("div", class_="updated-post-date").get_text(strip=True)

                if await col.find_one({"title": title}):
                    continue

                doc = {
                    "title": title,
                    "author": "LockBit",
                    "content": content,
                    "url": url,
                    "posted_at": posted_at,
                    "collected_at": datetime.utcnow(),
                }

                # --- 자동분석 + 알림 ---
                doc["analysis"] = analyze_quick(content, title)
                await col.insert_one(doc)
                await notify_new_post_async("LockBit", title, url, content[:300], doc["analysis"])

                if show:
                    print(f"[+] Inserted: {title}")

        except Exception as e:
            print("[ERROR] LockBit crawl error:", e)
        finally:
            await browser.close()
            print("[INFO] Browser closed.")

if __name__ == "__main__":
    from pymongo import MongoClient
    client = MongoClient("mongodb://mongo:27017/")
    db = client["darknet_crawler"]
    asyncio.run(lockbit(db, show=True))
