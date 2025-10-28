import asyncio
import aiohttp
from aiohttp_socks import ProxyConnector
from motor.motor_asyncio import AsyncIOMotorClient

from crawler.config import MONGO_URI, TOR_PROXY, DB_NAME
from crawler.lockbit_crawler import lockbit
from crawler.darkleak_crawler import darkleak
from crawler.darknetARMY_crawler import darknetARMY

# -----------------------------------------------------
# TOR 연결 체크
# -----------------------------------------------------
async def wait_for_tor(session):
    test_url = "http://check.torproject.org"
    print("[INFO] Waiting for TOR network to be ready...")
    for i in range(12):  # 12 x 10초 = 2분까지 대기
        try:
            async with session.get(test_url, timeout=10) as resp:
                if resp.status == 200:
                    print("[✅] TOR network is ready.")
                    return True
        except Exception:
            print(f"[WARN] TOR not ready ({i+1}/12), retrying...")
        await asyncio.sleep(10)
    print("[❌] TOR connection failed after 120 seconds.")
    return False

# -----------------------------------------------------
# 개별 크롤러 실행 (에러 격리)
# -----------------------------------------------------
async def safe_run(name, func, db):
    try:
        print(f"\n[🚀] Starting crawler: {name}")
        await func(db, show=True)
        print(f"[✅] Finished: {name}")
    except Exception as e:
        print(f"[❌] {name} failed: {type(e).__name__}: {e}")

# -----------------------------------------------------
# 전체 크롤링 루프
# -----------------------------------------------------
async def main():
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]

    connector = ProxyConnector.from_url(TOR_PROXY)
    headers = {"User-Agent": "Mozilla/5.0"}

    async with aiohttp.ClientSession(connector=connector, headers=headers) as session:
        tor_ok = await wait_for_tor(session)
        if not tor_ok:
            print("[ERROR] TOR is not reachable. Exiting.")
            return

    while True:
        print("\n==============================")
        print("[INFO] 🕵️  Starting full crawler cycle")
        print("==============================")

        # 순차 실행 (LockBit → DarkLeak → DarknetARMY)
        await safe_run("LockBit", lockbit, db)
        await safe_run("DarkLeak", darkleak, db)
        await safe_run("DarknetARMY", darknetARMY, db)

        print("[INFO] ✅ Full cycle complete. Sleeping 1 hour...\n")
        await asyncio.sleep(3600)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[INFO] Manual stop by user.")
