import os
import aiohttp
import asyncio
import traceback

WEBHOOK = os.environ.get("DISCORD_WEBHOOK_URL")

# -------------------------------------------------------
# 안전한 Discord Webhook 전송 함수
# -------------------------------------------------------
async def notify_new_post_async(source, title, url, summary=None, analysis=None):
    if not WEBHOOK:
        print("[WARN] DISCORD_WEBHOOK_URL not set, skipping notify")
        return

    # ✅ 제목/내용 길이 제한 방어
    title = (title or "(no title)")[:250]
    summary = (summary or "")[:1800]
    url = url or ""

    # ---------------------------------------------------
    # 1️⃣ Embed 데이터 생성 (분석 결과가 있을 때만)
    # ---------------------------------------------------
    embeds = []
    if analysis and isinstance(analysis, dict):
        fields = []

        def add(name, value):
            if value is None or value == "" or str(value).lower() == "none":
                return
            fields.append({
                "name": name,
                "value": str(value)[:1024],
                "inline": True
            })

        # 필드 채우기
        add("Country", ", ".join(analysis.get("country", [])) if isinstance(analysis.get("country"), list) else analysis.get("country"))
        add("Threat Group", analysis.get("threat_group"))
        add("Victim Scope", analysis.get("victim_scope"))
        add("Purpose", analysis.get("attack_purpose"))
        add("Industry", analysis.get("industry"))

        pii = analysis.get("pii_indicators", {})
        add("PII (email/phone)", f"{pii.get('emails',0)}/{pii.get('phones',0)}")
        add("Confidence", analysis.get("confidence"))

        embeds.append({
            "title": f"[{source}] {title}",
            "url": url,
            "description": summary,
            "fields": fields[:25],
            "color": 0x5865F2  # Discord 블루
        })

    # ---------------------------------------------------
    # 2️⃣ Payload 구성 (Embed or Text fallback)
    # ---------------------------------------------------
    if embeds:
        payload = {"embeds": embeds}
    else:
        # 분석이 없거나 embeds가 비어있으면 fallback
        fallback_text = f"**[{source}] {title}**\n{url}\n{summary}"
        payload = {"content": fallback_text[:1900]}

    # ---------------------------------------------------
    # 3️⃣ 전송 시도
    # ---------------------------------------------------
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(WEBHOOK, json=payload, timeout=20) as resp:
                if resp.status in (200, 204):
                    print(f"[OK] Discord notified: {title}")
                else:
                    text = await resp.text()
                    print(f"[WARN] Discord webhook failed ({resp.status}): {text}")
    except Exception as e:
        print(f"[ERROR] Discord notify exception: {type(e).__name__}: {e}")
        traceback.print_exc()
