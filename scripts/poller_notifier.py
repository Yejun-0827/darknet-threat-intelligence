import os
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from scripts.discord_notifier import notify_new_post_async

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://mongo:27017/")
DB_NAME = os.environ.get("DB_NAME", "darknet_crawler")
WATCH_COLLECTIONS = ["lockbit", "darkleak", "darknetARMY"]

# -----------------------------------------------------
# MongoDB Change Stream Watcher
# -----------------------------------------------------
async def watch_collection(col, source):
    print(f"[👀] Watching {source} for new posts...")
    try:
        async with col.watch([{"$match": {"operationType": "insert"}}]) as stream:
            async for change in stream:
                doc = change["fullDocument"]
                title = doc.get("title")
                url = doc.get("url")
                content = doc.get("content", "") or doc.get("content_text", "")
                analysis = doc.get("analysis", {})
                print(f"[🔥] New post detected in {source}: {title}")

                await notify_new_post_async(
                    source, title, url, summary=content[:300], analysis=analysis
                )
    except Exception as e:
        print(f"[ERROR] Watcher error in {source}: {type(e).__name__}: {e}")
        await asyncio.sleep(5)
        await watch_collection(col, source)  # 🔁 재시작 루프

# -----------------------------------------------------
# Main
# -----------------------------------------------------
async def main():
    print("[✅] Connecting to MongoDB...")
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]

    tasks = []
    for name in WATCH_COLLECTIONS:
        col = db[name]
        tasks.append(asyncio.create_task(watch_collection(col, name)))

    print(f"[✅] Watching collections: {', '.join(WATCH_COLLECTIONS)}")
    await asyncio.gather(*tasks)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[INFO] Stopped manually by user.")
