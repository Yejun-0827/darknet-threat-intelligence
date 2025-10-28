import re
import aiohttp
from bs4 import BeautifulSoup
from datetime import datetime
from urllib.parse import urljoin
from aiohttp_socks import ProxyConnector

from .config import TOR_PROXY
from .analysis_utils import analyze_quick
from scripts.discord_notifier import notify_new_post_async

async def fetch(session, url):
    async with session.get(url, timeout=120) as r:
        r.raise_for_status()
        return await r.text()

async def darkleak(db, show=False):
    col = db["darkleak"]
    base = "http://qeei4m7a2tve6ityewnezvcnf647onsqbmdbmlcw4y5pr6uwwfwa35yd.onion"
    url = base + "/Forum-Sellers-Place"
    connector = ProxyConnector.from_url(TOR_PROXY)
    headers = {"User-Agent": "Mozilla/5.0"}

    async with aiohttp.ClientSession(connector=connector, headers=headers) as s:
        html = await fetch(s, url)
        soup = BeautifulSoup(html, "html.parser")
        threads = soup.find_all("tr", class_="inline_row")

        for tr in threads:
            subj = tr.find("span", class_="subject_new")
            if not subj: continue
            a = subj.find("a")
            if not a: continue

            title = a.get_text(strip=True)
            detail = urljoin(base, a["href"])
            dhtml = await fetch(s, detail)
            dsoup = BeautifulSoup(dhtml, "html.parser")

            # 본문 + 코드 블록 추출
            bodies = dsoup.select("div.post_body.scaleimages")[:2]
            merged = []
            for b in bodies:
                for bad in b.select(".quote, .signature, blockquote"):
                    bad.decompose()
                merged.append(" ".join(b.stripped_strings))
            codeblocks = [
                " ".join(c.stripped_strings)
                for c in dsoup.select("div.codeblock div.body")
            ]
            content = "\n".join(merged[:2])
            if codeblocks:
                content += "\n[code snippet]\n" + "\n".join(codeblocks[:2])

            if await col.find_one({"title": title}):
                continue

            doc = {
                "title": title,
                "author": "DarkLeak",
                "url": detail,
                "content": content or "N/A",
                "collected_at": datetime.utcnow(),
            }

            doc["analysis"] = analyze_quick(content, title)
            await col.insert_one(doc)
            await notify_new_post_async("DarkLeak", title, detail, content[:300], doc["analysis"])

            if show:
                print(f"[+] Inserted: {title}")
