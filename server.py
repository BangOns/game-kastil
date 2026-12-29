import asyncio
import base64
import json
import re
import sys

import edge_tts
import websockets
from TikTokLive import TikTokLiveClient
from TikTokLive.events import (
    CommentEvent,
    ConnectEvent,
    FollowEvent,
    GiftEvent,
    JoinEvent,
    LikeEvent,
    ShareEvent,
)

if len(sys.argv) < 2:
    sys.exit("Pakai: python server.py username_tiktok")
USERNAME = "@" + sys.argv[1].lstrip("@")
klien = set()
antrean = asyncio.Queue(maxsize=3)


def kirim(event, data):
    websockets.broadcast(klien, json.dumps({"event": event, "data": data}))


def profil(u, **tambahan):
    foto = u.avatar_thumb.url_list if u.avatar_thumb else []
    return {
        "uniqueId": u.unique_id or str(u.id),
        "nickname": u.nickname,
        "profilePictureUrl": foto[0] if foto else "",
        **tambahan,
    }


def pasang(client):
    @client.on(ConnectEvent)
    async def tersambung(e):
        print("Tersambung ke", USERNAME)

    @client.on(JoinEvent)
    async def masuk(e):
        if not antrean.full():
            nama = re.sub(r"[^\w ]", "", e.user.nickname)[:20]
            antrean.put_nowait(f"Halo {nama or 'kak'}, ketik ikut untuk main!")

    @client.on(CommentEvent)
    async def chat(e):
        kirim("chat", profil(e.user, comment=e.comment))

    @client.on(LikeEvent)
    async def like(e):
        kirim("like", profil(e.user, likeCount=e.count))

    @client.on(ShareEvent)
    async def share(e):
        kirim("share", profil(e.user))

    @client.on(FollowEvent)
    async def follow(e):
        kirim("follow", profil(e.user))

    @client.on(GiftEvent)
    async def gift(e):
        if e.streaking or e.gift is None:
            return
        print("Gift:", e.gift.name, "x", e.repeat_count)
        kirim(
            "gift",
            profil(
                e.user,
                giftName=e.gift.name,
                diamondCount=e.gift.diamond_count,
                repeatCount=e.repeat_count,
            ),
        )


async def dengar_tiktok():
    while True:
        client = TikTokLiveClient(unique_id=USERNAME)
        pasang(client)
        try:
            await client.connect()
        except Exception as e:
            print("Belum tersambung:", type(e).__name__, e)
        await asyncio.sleep(15)


async def buat_suara():
    while True:
        teks = await antrean.get()
        try:
            audio = b""
            async for c in edge_tts.Communicate(teks, "id-ID-GadisNeural").stream():
                if c["type"] == "audio":
                    audio += c["data"]
            kirim("tts", base64.b64encode(audio).decode())
            await asyncio.sleep(8)
        except Exception as e:
            print("TTS gagal:", e)


async def terima_html(ws):
    klien.add(ws)
    try:
        await ws.wait_closed()
    finally:
        klien.discard(ws)


async def main():
    async with websockets.serve(terima_html, "127.0.0.1", 8765):
        print("Server jalan")
        await asyncio.gather(dengar_tiktok(), buat_suara())


asyncio.run(main())
