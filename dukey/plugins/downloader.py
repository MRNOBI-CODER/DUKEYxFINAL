"""DUKEY MUSIC v4.0 — Universal Auto-Link & /dl /song Downloader."""
import asyncio
import os
import re
import time
import yt_dlp
from pyrogram import filters
from pyrogram.types import Message

import config
from dukey.core.clients import bot
from dukey.core.db import get_chat_settings, set_chat_setting
from dukey.core.fonts import card, df
from dukey.media.youtube import get_valid_cookie_file, yt_engine

_URL_RE = re.compile(r"(https?://(?:www\.)?(?:youtube\.com|youtu\.be|instagram\.com|tiktok\.com|twitter\.com|x\.com|facebook\.com|fb\.watch|soundcloud\.com|reddit\.com|pinterest\.com|vimeo\.com)[^\s]+)", re.I)


def _dl_media_sync(url: str, audio_only: bool = False) -> tuple[str | None, str]:
    os.makedirs("downloads", exist_ok=True)
    tag = f"dl_{int(time.time() * 1000)}"
    opts = {
        "format": "bestaudio[ext=m4a]/bestaudio/best" if audio_only else "best[height<=1080][ext=mp4]/best[height<=1080]/best",
        "outtmpl": os.path.join("downloads", f"{tag}.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "geo_bypass": True,
        "nocheckcertificate": True,
        "max_filesize": 48 * 1024 * 1024,
    }
    ck = get_valid_cookie_file()
    if ck:
        opts["cookiefile"] = ck
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = ydl.prepare_filename(info)
        title = (info or {}).get("title") or "DUKEY Media"
        if os.path.isfile(path):
            return path, title
    return None, "DUKEY Media"


@bot.on_message(filters.command(["dl", "video", "vdl"]))
async def dl_cmd(_, message: Message):
    if not message.from_user or message.from_user.id in config.BANNED_USERS:
        return
    if len(message.command) < 2:
        return await message.reply_text(card("Downloader Usage", "<code>/dl [video URL]</code>"))
    url = message.command[1].strip()
    m = await message.reply_text(df("Downloading HD media..."))
    try:
        path, title = await asyncio.to_thread(_dl_media_sync, url, False)
        if not path:
            return await m.edit_text(card("Download Failed", df("Could not fetch media from this link.")))
        await message.reply_video(path, caption=card("DUKEY Downloader", f"<b>{title[:60]}</b>"))
        await m.delete()
        try:
            os.remove(path)
        except OSError:
            pass
    except Exception as exc:
        await m.edit_text(card("Download Error", str(exc)[:220]))


@bot.on_message(filters.command("song"))
async def song_cmd(_, message: Message):
    if not message.from_user or message.from_user.id in config.BANNED_USERS:
        return
    if len(message.command) < 2:
        return await message.reply_text(card("Song Download", "<code>/song [song name or YouTube URL]</code>"))
    query = message.text.split(None, 1)[1].strip()
    m = await message.reply_text(df("Searching & extracting audio..."))
    res = await yt_engine.search(query, limit=1)
    if not res:
        return await m.edit_text(card("Not Found", df("No matching audio track found.")))
    item = res[0]
    path = await yt_engine.download(item["vid"], is_video=False)
    if not path:
        return await m.edit_text(card("Download Blocked", df("YouTube blocked server download. Owner can upload cookies via /setcookies.")))
    await message.reply_audio(
        path,
        title=item["title"][:60],
        performer=item["channel"][:48],
        duration=item["duration_sec"],
        caption=card("DUKEY Audio", f"<b>{item['title'][:54]}</b>"),
    )
    await m.delete()


@bot.on_message(filters.command("autodl"))
async def autodl_toggle(_, message: Message):
    cfg = await get_chat_settings(message.chat.id)
    if len(message.command) > 1 and message.command[1].lower() in ("on", "off"):
        val = message.command[1].lower() == "on"
    else:
        val = not cfg.get("autodl", True)
    await set_chat_setting(message.chat.id, "autodl", val)
    await message.reply_text(card("Auto-Link Downloader", f"{df('Status')}: <code>{'ENABLED' if val else 'DISABLED'}</code>"))


@bot.on_message(filters.private & filters.text & ~filters.regex(r"^/"), group=3)
async def dm_auto_link(_, message: Message):
    if not message.from_user or message.from_user.id in config.BANNED_USERS:
        return
    m_url = _URL_RE.search(message.text or "")
    if not m_url:
        return
    cfg = await get_chat_settings(message.chat.id)
    if not cfg.get("autodl", True):
        return
    status = await message.reply_text(df("Link detected — fetching HD media..."))
    try:
        path, title = await asyncio.to_thread(_dl_media_sync, m_url.group(1), False)
        if not path:
            return await status.edit_text(card("Auto-DL Failed", df("Could not extract media from this link.")))
        await message.reply_video(path, caption=card("DUKEY Auto-DL", f"<b>{title[:60]}</b>"))
        await status.delete()
        try:
            os.remove(path)
        except OSError:
            pass
    except Exception as exc:
        await status.edit_text(card("Auto-DL Error", str(exc)[:200]))
