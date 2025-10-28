import re
from urllib.parse import urljoin
from datetime import datetime

import aiohttp
from aiohttp_socks import ProxyConnector
from bs4 import BeautifulSoup

from .config import TOR_PROXY
from .analysis_utils import analyze_quick
from scripts.discord_notifier import notify_new_post_async


MAX_PAGES = 3


async def fetch_page(session, url):
    """기본 페이지 GET"""
    try:
        async with session.get(url, timeout=60) as response:
            response.raise_for_status()
            return await response.text()
    except Exception as e:
        print(f"[ERROR] fetch_page(): {e}")
        return None


async def login_simple(session, username, password):
    """DarknetARMY 로그인"""
    login_url = "http://qeei4m7a2tve6ityewnezvcnf647onsqbmdbmlcw4y5pr6uwwfwa35yd.onion/member.php?action=login"

    payload = {"username": username, "password": password, "remember": "yes"}
    print(f"[INFO] Logging in as '{username}' ...")

    try:
        async with session.post(login_url, data=payload, timeout=60) as resp:
            text = await resp.text()
            print(f"[DEBUG] Login status code: {resp.status}")
            if resp.status in (200, 302) and ("logout" in text.lower() or username.lower() in text.lower()):
                print("[INFO] ✅ Login successful.")
                return True
            else:
                print("[WARN] ⚠️ Login may have failed. Check credentials or form fields.")
                return False
    except Exception as e:
        print(f"[ERROR] login_simple() failed: {e}")
        return False


async def process_page(db, session, base_url, show):
    """게시판 페이지 순회 및 상세 파싱"""
    collection = db["darknetARMY"]
    url = base_url
    page_count = 0

    while True:
        if page_count >= MAX_PAGES:
            print(f"[INFO] Reached max pages ({MAX_PAGES}). Stopping crawl.")
            break

        page_count += 1
        print(f"\n[INFO] Crawling page #{page_count}: {url}")

        html_content = await fetch_page(session, url)
        if not html_content:
            print("[ERROR] Failed to get HTML content. Stopping.")
            break

        soup = BeautifulSoup(html_content, "html.parser")
        threads = soup.find_all("tr", class_="inline_row")

        if not threads:
            print("[WARN] No threads found on this page.")
            break

        for thread in threads:
            title_tag = thread.find("span", class_="subject_new")
            if not title_tag:
                continue

            link_tag = title_tag.find("a")
            title = link_tag.get_text(strip=True) if link_tag else "Untitled"
            detail_href = link_tag.get("href") if link_tag else None
            author = (
                thread.find("span", class_="author smalltext").get_text(strip=True)
                if thread.find("span", class_="author smalltext")
                else "Unknown"
            )
            post_time = (
                thread.find("span", class_="forum-display__thread-date").get_text(strip=True)
                if thread.find("span", class_="forum-display__thread-date")
                else "N/A"
            )

            content_text = ""
            if detail_href:
                try:
                    detail_url = urljoin(base_url, detail_href)
                    detail_html = await fetch_page(session, detail_url)
                    if detail_html:
                        dsoup = BeautifulSoup(detail_html, "html.parser")
                        bodies = dsoup.select("div.post_body.scaleimages")
                        merged = []

                        for body in bodies[:2]:
                            for bad in body.select(".quote, .signature, blockquote"):
                                bad.decompose()
                            txt = body.get_text(" ", strip=True)
                            if txt:
                                merged.append(txt)

                        code_previews = [
                            cb.get_text(" ", strip=True)
                            for cb in dsoup.select("div.codeblock div.body")
                        ]

                        if merged or code_previews:
                            parts = []
                            if merged:
                                parts.append(" ".join(merged))
                            if code_previews:
                                parts.append("\n[code preview]\n" + "\n".join(code_previews))
                            content_text = "\n".join(parts).strip()
                        else:
                            content_text = "N/A"
                except Exception as e:
                    print(f"[WARN] Detail fetch failed: {e}")

            # MongoDB 문서 구조
            doc = {
                "title": title,
                "author": author,
                "posted_time": post_time,
                "content_text": content_text,
                "collected_at": datetime.utcnow(),
            }

            # 중복 방지
            if await collection.find_one({"title": title, "posted_time": post_time}):
                continue

            # 자동 분석 + Discord 알림
            doc["analysis"] = analyze_quick(content_text, title)
            try:
                obj = await collection.insert_one(doc)
                if show:
                    print(f"[+] Inserted: {title} ({obj.inserted_id})")
                await notify_new_post_async(
                    "DarknetARMY", title, detail_href or "", content_text[:300], doc["analysis"]
                )
            except Exception as e:
                print(f"[ERROR] Insert or notify failed: {e}")

        # 페이지네이션 처리
        next_page = soup.find("a", class_="pagination_next")
        if next_page and "href" in next_page.attrs:
            url = urljoin(base_url, next_page["href"])
        else:
            print("[INFO] Last page reached. Crawling complete.")
            break


async def darknetARMY(db, show=False):
    """메인 엔트리"""
    base_url = "http://qeei4m7a2tve6ityewnezvcnf647onsqbmdbmlcw4y5pr6uwwfwa35yd.onion/Forum-Databases"

    connector = ProxyConnector.from_url(TOR_PROXY)
    headers = {"User-Agent": "Mozilla/5.0"}

    async with aiohttp.ClientSession(connector=connector, headers=headers) as session:
        logged_in = await login_simple(session, "banana2525", "1oerdnEhfg*30%2")
        if not logged_in:
            print("[ERROR] Login failed. Exiting crawler.")
            return

        await process_page(db, session, base_url, show)
        print("[DONE] DarknetARMY crawler finished.")
