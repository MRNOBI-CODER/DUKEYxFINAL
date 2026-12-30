"""DUKEY MUSIC v4.0 — Playback & Assistant Control Commands."""
from pyrogram import filters
from pyrogram.types import Message

import config
from dukey.core.buttons import close_markup
from dukey.core.clients import assistant, bot
from dukey.core.db import get_chat_settings, set_chat_setting
from dukey.core.fonts import card, df, fmt_duration
from dukey.core.vc import vc
from dukey.plugins.play import _is_admin_or_sudo


@bot.on_message(filters.command("pause") & filters.group)
async def pause_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can pause playback.")))
    ok = await vc.pause(message.chat.id)
    msg = df("Stream paused.") if ok else df("Nothing is currently playing or already paused.")
    await message.reply_text(card("Playback Paused", msg))


@bot.on_message(filters.command("resume") & filters.group)
async def resume_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can resume playback.")))
    ok = await vc.resume(message.chat.id)
    msg = df("Stream resumed.") if ok else df("Stream is not paused.")
    await message.reply_text(card("Playback Resumed", msg))


@bot.on_message(filters.command("skip") & filters.group)
async def skip_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can skip tracks.")))
    nxt = await vc.skip(message.chat.id)
    if nxt:
        await message.reply_text(card("Skipped", f"{df('Now playing')}: <b>{nxt.title[:48]}</b>"))
    else:
        await message.reply_text(card("Queue Completed", df("No more tracks queued. Left Voice Chat.")))


@bot.on_message(filters.command(["stop", "end"]) & filters.group)
async def stop_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can stop playback.")))
    await vc.stop(message.chat.id)
    await message.reply_text(card("Stream Stopped", df("Queue cleared and disconnected from Voice Chat.")))


@bot.on_message(filters.command("queue") & filters.group)
async def queue_cmd(_, message: Message):
    q = vc.queues.get(message.chat.id, [])
    if not q:
        return await message.reply_text(card("Queue Empty", df("No tracks are currently queued.")))
    lines = [f"<b>{df('Now')}:</b> {q[0].title[:42]} (<code>{q[0].duration_str}</code>)"]
    for i, t in enumerate(q[1:16], start=1):
        lines.append(f"<code>{i}.</code> {t.title[:40]} (<code>{t.duration_str}</code>)")
    if len(q) > 16:
        lines.append(f"<i>+{len(q) - 16} more tracks</i>")
    await message.reply_text(card("Active Queue", "\n".join(lines)), reply_markup=close_markup())


@bot.on_message(filters.command("loop") & filters.group)
async def loop_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can change loop mode.")))
    arg = message.command[1].lower() if len(message.command) > 1 else ""
    if arg not in ("off", "one", "all"):
        order = {"off": "one", "one": "all", "all": "off"}
        arg = order.get(vc.loop_mode.get(message.chat.id, "off"), "off")
    vc.loop_mode[message.chat.id] = arg
    await message.reply_text(card("Loop Mode Updated", f"{df('Repeat mode set to')}: <code>{arg.upper()}</code>"))


@bot.on_message(filters.command("seek") & filters.group)
async def seek_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can seek.")))
    if len(message.command) < 2 or not message.command[1].isdigit():
        return await message.reply_text(card("Usage", "<code>/seek [seconds]</code>"))
    sec = int(message.command[1])
    try:
        t = await vc.seek(message.chat.id, sec)
        await message.reply_text(card("Seeked", f"{df('Jumped to')} <code>{fmt_duration(sec)}</code> / <code>{t.duration_str}</code>"))
    except Exception as exc:
        await message.reply_text(card("Seek Error", str(exc)))


@bot.on_message(filters.command("shuffle") & filters.group)
async def shuffle_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can shuffle.")))
    n = await vc.shuffle_queue(message.chat.id)
    msg = df(f"Shuffled {n} upcoming tracks.") if n else df("Need at least 2 upcoming tracks to shuffle.")
    await message.reply_text(card("Queue Shuffled", msg))


@bot.on_message(filters.command("autoplay") & filters.group)
async def autoplay_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can toggle Auto-Play.")))
    cfg = await get_chat_settings(message.chat.id)
    if len(message.command) > 1 and message.command[1].lower() in ("on", "off"):
        val = message.command[1].lower() == "on"
    else:
        val = not cfg.get("autoplay", True)
    await set_chat_setting(message.chat.id, "autoplay", val)
    await message.reply_text(card("Auto-Play", f"{df('Status')}: <code>{'ENABLED' if val else 'DISABLED'}</code>"))


@bot.on_message(filters.command(["join", "userbotjoin"]) & filters.group)
async def join_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can summon the Assistant.")))
    try:
        await vc.ensure_assistant_in_chat(message.chat.id)
        await message.reply_text(card("Assistant Ready", df("DUKEY Assistant is present in this group.")))
    except Exception as exc:
        await message.reply_text(card("Join Failed", str(exc)))


@bot.on_message(filters.command(["leave", "userbotleave"]) & filters.group)
async def leave_cmd(_, message: Message):
    if not await _is_admin_or_sudo(message.chat.id, message.from_user.id):
        return await message.reply_text(card("Admin Only", df("Only group admins can remove the Assistant.")))
    await vc.stop(message.chat.id)
    try:
        await assistant.leave_chat(message.chat.id)
        await message.reply_text(card("Assistant Left", df("Disconnected and left this group.")))
    except Exception as exc:
        await message.reply_text(card("Leave Error", str(exc)))


@bot.on_message(filters.command("leaveall") & filters.user(config.OWNER_ID))
async def leaveall_cmd(_, message: Message):
    left = 0
    m = await message.reply_text(df("Sweeping inactive assistant chats..."))
    async for dialog in assistant.get_dialogs():
        cid = dialog.chat.id
        if cid in (config.LOGGER_ID, message.chat.id) or cid in vc.active_chats():
            continue
        if dialog.chat.type.name in ("GROUP", "SUPERGROUP"):
            try:
                await assistant.leave_chat(cid)
                left += 1
            except Exception:
                pass
    await m.edit_text(card("Assistant Sweep Complete", f"{df('Left inactive groups')}: <code>{left}</code>"))
