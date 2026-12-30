"""DUKEY MUSIC v4.0 — /play, /vplay, /playforce & Interactive Player Callbacks."""
import os
import time
from pyrogram import filters
from pyrogram.types import CallbackQuery, Message

import config
from dukey import get_logger
from dukey.core.buttons import player_markup
from dukey.core.clients import bot
from dukey.core.db import add_chat, get_chat_settings, get_owner_cfg, set_chat_setting
from dukey.core.fonts import card, df, fmt_duration
from dukey.core.vc import Track, vc
from dukey.media.youtube import yt_engine

log = get_logger("dukey.play")


async def _is_admin_or_sudo(chat_id: int, user_id: int) -> bool:
    if user_id in config.SUDOERS:
        return True
    try:
        m = await bot.get_chat_member(chat_id, user_id)
        return getattr(m.status, "name", str(m.status)).upper() in ("OWNER", "ADMINISTRATOR", "CREATOR")
    except Exception:
        return False


@bot.on_message(filters.command(["play", "p", "vplay", "vp", "playforce", "vplayforce"]) & filters.group)
async def play_handler(_, message: Message):
    if not message.from_user or message.from_user.id in config.BANNED_USERS:
        return
    if get_owner_cfg("maintenance") and message.from_user.id not in config.SUDOERS:
        return await message.reply_text(card("Maintenance", df("Streaming is paused for maintenance.")))

    await add_chat(message.chat.id)
    cmd = message.command[0].lower()
    is_video = cmd in ("vplay", "vp", "vplayforce")
    force = cmd in ("playforce", "vplayforce")
    if force and not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Permission Required", df("Only group admins can use force play.")))

    requester = message.from_user.mention
    uid = message.from_user.id

    # Case 1: Replied Telegram audio / video / voice
    rep = message.reply_to_message
    if rep and (rep.audio or rep.voice or rep.video or rep.document):
        media = rep.audio or rep.voice or rep.video or rep.document
        status = await message.reply_text(df("Preparing Telegram media stream..."))
        os.makedirs("downloads", exist_ok=True)
        dl_path = await rep.download(file_name=os.path.join("downloads", f"tg_{rep.id}_{getattr(media, 'file_unique_id', 'm')}"))
        title = getattr(media, "title", None) or getattr(media, "file_name", None) or "Telegram Media"
        dur = int(getattr(media, "duration", 0) or 0)
        track = Track(
            vid="local",
            title=title[:60],
            channel="Telegram Audio",
            duration_sec=dur,
            duration_str=fmt_duration(dur) if dur else "0:00",
            thumb="",
            url=config.SUPPORT_CHANNEL,
            file_path=dl_path,
            requester=requester,
            user_id=uid,
            is_video=bool(rep.video or is_video),
        )
        try:
            state, pos = await vc.play_or_queue(message.chat.id, track, force=force)
            if state == "queued":
                await status.edit_text(
                    card("Added To Queue", f"<b>{df('Track')}:</b> {track.title}\n<b>{df('Position')}:</b> <code>#{pos}</code>")
                )
            else:
                await status.delete()
        except Exception as exc:
            await status.edit_text(card("Playback Error", str(exc)))
        return

    # Case 2: Text query or YouTube URL
    if len(message.command) < 2:
        return await message.reply_text(
            card("Usage", f"<code>/{cmd} [song name or YouTube URL]</code>\n{df('Or reply to an audio/video file.')}")
        )

    query = message.text.split(None, 1)[1].strip()
    status = await message.reply_text(df("Searching DUKEY catalog..."))
    results = await yt_engine.search(query, limit=1)
    if not results:
        return await status.edit_text(card("No Match Found", df("Could not locate any playable track for that query.")))

    item = results[0]
    if item["duration_sec"] and item["duration_sec"] > config.DURATION_LIMIT_SEC:
        return await status.edit_text(
            card("Duration Limit", df(f"Tracks longer than {config.DURATION_LIMIT_MIN} minutes are restricted."))
        )

    await status.edit_text(df(f"Fetching stream for {item['title'][:36]}..."))
    dl_path = await yt_engine.download(item["vid"], is_video=is_video)
    if not dl_path:
        return await status.edit_text(
            card(
                "Stream Fetch Blocked",
                df("YouTube blocked the server download. Owner can upload fresh cookies live via /setcookies in DM or set YTPROXY_URL."),
            )
        )

    track = Track(
        vid=item["vid"],
        title=item["title"],
        channel=item["channel"],
        duration_sec=item["duration_sec"],
        duration_str=item["duration_str"],
        thumb=item["thumb"],
        url=item["url"],
        file_path=dl_path,
        requester=requester,
        user_id=uid,
        is_video=is_video,
    )
    try:
        state, pos = await vc.play_or_queue(message.chat.id, track, force=force)
        if state == "queued":
            await status.edit_text(
                card(
                    "Queued Track",
                    (
                        f"<b>{df('Track')}:</b> <a href='{track.url}'>{track.title[:48]}</a>\n"
                        f"<b>{df('Duration')}:</b> <code>{track.duration_str}</code>  •  <b>{df('Position')}:</b> <code>#{pos}</code>\n"
                        f"<b>{df('Requested By')}:</b> {requester}"
                    ),
                ),
                disable_web_page_preview=True,
            )
        else:
            await status.delete()
    except Exception as exc:
        await status.edit_text(card("Playback Error", str(exc)))


@bot.on_callback_query(filters.regex(r"^vc:(\w+):(-?\d+)$"))
async def vc_button_cb(_, cq: CallbackQuery):
    action = cq.matches[0].group(1)
    chat_id = int(cq.matches[0].group(2))
    uid = cq.from_user.id

    if action == "timer":
        cur = vc.current(chat_id)
        if not cur:
            return await cq.answer("Nothing is streaming.", show_alert=True)
        elapsed = fmt_duration(int(time.time() - cur.started_at))
        return await cq.answer(f"Elapsed: {elapsed} / {cur.duration_str}", show_alert=False)

    if action == "queue":
        q = vc.queues.get(chat_id, [])
        if not q:
            return await cq.answer("Queue is empty.", show_alert=True)
        lines = [f"1. {q[0].title[:34]} (Live)"]
        for idx, t in enumerate(q[1:8], start=2):
            lines.append(f"{idx}. {t.title[:34]}")
        return await cq.answer("\n".join(lines), show_alert=True)

    if not await _is_admin_or_sudo(chat_id, uid):
        return await cq.answer("Only group admins can control playback.", show_alert=True)

    cur = vc.current(chat_id)
    if not cur and action != "autoplay":
        return await cq.answer("No active stream.", show_alert=True)

    if action == "toggle":
        if chat_id in vc.paused:
            await vc.resume(chat_id)
            note = "Resumed playback."
        else:
            await vc.pause(chat_id)
            note = "Paused playback."
    elif action == "skip":
        nxt = await vc.skip(chat_id)
        note = f"Skipped to: {nxt.title[:28]}" if nxt else "Queue finished."
        return await cq.answer(note, show_alert=False)
    elif action == "stop":
        await vc.stop(chat_id)
        return await cq.answer("Stream stopped & VC left.", show_alert=False)
    elif action == "loop":
        order = {"off": "one", "one": "all", "all": "off"}
        new_mode = order.get(vc.loop_mode.get(chat_id, "off"), "off")
        vc.loop_mode[chat_id] = new_mode
        note = f"Loop mode: {new_mode.upper()}"
    elif action == "autoplay":
        cfg = await get_chat_settings(chat_id)
        new_val = not cfg.get("autoplay", True)
        await set_chat_setting(chat_id, "autoplay", new_val)
        note = f"Auto-Play: {'ON' if new_val else 'OFF'}"
    else:
        return await cq.answer()

    if cur:
        cfg = await get_chat_settings(chat_id)
        elapsed = fmt_duration(int(time.time() - cur.started_at))
        try:
            await cq.message.edit_reply_markup(
                player_markup(
                    chat_id=chat_id,
                    bot_username=bot.username,
                    elapsed=elapsed,
                    total=cur.duration_str,
                    is_paused=chat_id in vc.paused,
                    loop_mode=vc.loop_mode.get(chat_id, "off"),
                    autoplay=cfg.get("autoplay", True),
                )
            )
        except Exception:
            pass
    await cq.answer(note, show_alert=False)
