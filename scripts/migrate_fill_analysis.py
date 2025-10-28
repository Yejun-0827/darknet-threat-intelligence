# scripts/migrate_fill_analysis.py
import os
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

# 몽고 연결정보: 환경변수 없으면 기본값
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://mongo:27017/")
DB_NAME   = os.environ.get("DB_NAME", "darknet_crawler")

from crawler.analysis_utils import analyze_quick
from scripts.discord_notifier import notify_new_post_async

TARGET_COLLECTIONS = ["darknetARMY", "lockbit", "darkleak"]

async def fill_collection(db, name: str, notify: bool = False):
    coll = db[name]
    cursor = coll.find({"$or": [{"analysis": {"$exists": False}}, {"analysis": None}]})
    count = 0
    async for doc in cursor:
        title = doc.get("title") or doc.get("title(target)") or ""
        content = doc.get("content") or doc.get("content_text") or ""
        analysis = analyze_quick(content, title=title)
        await coll.update_one({"_id": doc["_id"]}, {"$set": {"analysis": analysis}})
        count += 1

        if notify:
            try:
                await notify_new_post_async(
                    source=name,
                    title=title[:200] or "(no title)",
                    url=doc.get("url") or doc.get("post_url") or "",
                    summary=None,
                    analysis=analysis
                )
            except Exception as e:
                print(f"[WARN] notify failed: {e}")

    print(f"[DONE] {name}: updated {count} docs")

async def main():
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]
    notify = os.environ.get("DISCORD_WEBHOOK_URL") is not None
    for name in TARGET_COLLECTIONS:
        await fill_collection(db, name, notify=notify)

if __name__ == "__main__":
    asyncio.run(main())
