"""DUKEY MUSIC v4.0 — Strictly Owner-Only /owner Control Center, /setcookies & /broadcast."""
import asyncio
import os
import sys
import time
from pyrogram import filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import config
from dukey.core.buttons import btn
from dukey.core.clients import bot
from dukey.core.db import (
    add_gban,
    add_sudo,
    get_all_chats,
    get_all_users,
    get_owner_cfg,
    remove_gban,
    remove_sudo,
    reset_owner_cfg,
    set_owner_cfg,
)
from dukey.core.fonts import card, df
from dukey.media.youtube import get_valid_cookie_file

_PENDING_INPUT: dict[int, tuple[str, float]] = {}


def _owner_home_kb() -> InlineKeyboardMarkup:
    cfg = get_owner_cfg()
    maint = "ON" if cfg.get("maintenance") else "OFF"
    log_s = "ON" if cfg.get("logger_enabled") else "OFF"
    ap_s = "ON" if cfg.get("default_autoplay") else "OFF"
    dl_s = "ON" if cfg.get("default_autodl") else "OFF"
    btn_style = (cfg.get("owner_btn_style") or "danger").upper()
    return InlineKeyboardMarkup(
        [
            [
                btn(df("🖼 Set Start Media"), callback_data="owner:ask:start_media", style="primary"),
                btn(df("🗑 Clear Media"), callback_data="owner:reset:start_media", style="danger"),
            ],
            [
                btn(df("🏷 Bot Name"), callback_data="owner:ask:bot_name", style="primary"),
                btn(df("🔒 Force-Sub"), callback_data="owner:ask:fsub_channel", style="primary"),
            ],
            [
                btn(df("👑 Owner Btn Text"), callback_data="owner:ask:owner_btn_text", style="primary"),
                btn(df(f"🎨 Btn Color: {btn_style}"), callback_data="owner:cycle:btn_style", style="primary"),
            ],
            [
                btn(df("📢 Support Channel"), callback_data="owner:ask:support_channel", style="primary"),
                btn(df("💬 Support Chat"), callback_data="owner:ask:support_chat", style="primary"),
            ],
            [
                btn(df(f"🛠 Maint: {maint}"), callback_data="owner:toggle:maintenance", style="danger" if maint == "ON" else "success"),
                btn(df(f"📡 Logger: {log_s}"), callback_data="owner:toggle:logger_enabled", style="success" if log_s == "ON" else "danger"),
            ],
            [
                btn(df(f"♾ AutoPlay: {ap_s}"), callback_data="owner:toggle:default_autoplay", style="success" if ap_s == "ON" else "default"),
                btn(df(f"⬇ AutoDL: {dl_s}"), callback_data="owner:toggle:default_autodl", style="success" if dl_s == "ON" else "default"),
            ],
            [
                btn(df("🧹 Clean Cache"), callback_data="owner:clean_cache", style="primary"),
                btn(df("♻ Factory Reset"), callback_data="owner:factory_reset", style="danger"),
            ],
            [
                btn(df("🔄 Restart Bot"), callback_data="owner:restart_confirm", style="danger"),
                btn(df("✕ Close"), callback_data="ui:close", style="danger"),
            ],
        ]
    )


def _owner_summary_text() -> str:
    cfg = get_owner_cfg()
    cookie_ok = "ACTIVE" if get_valid_cookie_file() else "NOT SET"
    return card(
        "DUKEY Owner Control Center",
        (
            f"<b>{df('Brand')}:</b> <code>{cfg.get('bot_name')}</code>\n"
            f"<b>{df('Force-Sub')}:</b> <code>{cfg.get('fsub_channel') or 'OFF'}</code>\n"
            f"<b>{df('YouTube Cookies')}:</b> <code>{cookie_ok}</code>\n"
            f"<b>{df('Sudoers')}:</b> <code>{len(config.SUDOERS)}</code>  •  <b>{df('GBanned')}:</b> <code>{len(config.BANNED_USERS)}</code>"
        ),
    )


@bot.on_message(filters.command(["owner", "panel", "control", "ownerpanel"]))
async def owner_panel_cmd(_, message: Message):
    if not message.from_user or message.from_user.id != config.OWNER_ID:
        return await message.reply_text(card("Restricted", df("This Control Center is locked to the Bot Owner.")))
    await message.reply_text(_owner_summary_text(), reply_markup=_owner_home_kb())


@bot.on_callback_query(filters.regex(r"^owner:(.+)$"))
async def owner_cb(_, cq: CallbackQuery):
    if cq.from_user.id != config.OWNER_ID:
        return await cq.answer("Owner-only Control Center.", show_alert=True)

    parts = cq.matches[0].group(1).split(":")
    action = parts[0]

    if action == "home":
        await cq.message.edit_text(_owner_summary_text(), reply_markup=_owner_home_kb())
        return await cq.answer()

    if action == "toggle":
        key = parts[1]
        new_val = not bool(get_owner_cfg(key))
        await set_owner_cfg(key, new_val)
        await cq.message.edit_text(_owner_summary_text(), reply_markup=_owner_home_kb())
        return await cq.answer(f"Updated {key}: {'ON' if new_val else 'OFF'}")

    if action == "cycle" and parts[1] == "btn_style":
        cycle = {"danger": "primary", "primary": "success", "success": "default", "default": "danger"}
        nxt = cycle.get((get_owner_cfg("owner_btn_style") or "danger").lower(), "danger")
        await set_owner_cfg("owner_btn_style", nxt)
        await cq.message.edit_text(_owner_summary_text(), reply_markup=_owner_home_kb())
        return await cq.answer(f"Owner Button Color: {nxt.upper()}")

    if action == "reset" and parts[1] == "start_media":
        await set_owner_cfg("start_media_id", "")
        await set_owner_cfg("start_media_type", "")
        await cq.message.edit_text(_owner_summary_text(), reply_markup=_owner_home_kb())
        return await cq.answer("Start media cleared.")

    if action == "ask":
        field = parts[1]
        _PENDING_INPUT[cq.from_user.id] = (field, time.time() + 60)
        prompt = (
            df("Send a Photo, Video, or GIF now (60s window). Send 'cancel' to abort.")
            if field == "start_media"
            else df(f"Send the new value for {field} now (60s window). Send 'off' to clear or 'cancel' to abort.")
        )
        await cq.message.reply_text(card("Awaiting Owner Input", prompt))
        return await cq.answer()

    if action == "clean_cache":
        removed = 0
        for folder in ("cache", "downloads"):
            if not os.path.isdir(folder):
                continue
            for fn in os.listdir(folder):
                try:
                    os.remove(os.path.join(folder, fn))
                    removed += 1
                except OSError:
                    pass
        await cq.answer(f"Cleaned {removed} temporary files.", show_alert=True)
        return

    if action == "factory_reset":
        await reset_owner_cfg()
        await cq.message.edit_text(_owner_summary_text(), reply_markup=_owner_home_kb())
        return await cq.answer("All owner settings reset to defaults.", show_alert=True)

    if action == "restart_confirm":
        kb = InlineKeyboardMarkup(
            [
                [
                    btn(df("✓ Confirm Restart"), callback_data="owner:restart_now", style="danger"),
                    btn(df("← Cancel"), callback_data="owner:home", style="primary"),
                ]
            ]
        )
        await cq.message.edit_text(card("Restart Engine?", df("Active Voice Chats will disconnect during restart.")), reply_markup=kb)
        return await cq.answer()

    if action == "restart_now":
        await cq.message.edit_text(card("Restarting", df("DUKEY MUSIC engine is restarting...")))
        os.execv(sys.executable, [sys.executable, "-m", "dukey"])


@bot.on_message(filters.private & filters.user(config.OWNER_ID), group=-1)
async def owner_live_input(_, message: Message):
    pending = _PENDING_INPUT.get(message.from_user.id)
    if not pending:
        return
    field, expires = pending
    if time.time() > expires:
        _PENDING_INPUT.pop(message.from_user.id, None)
        return
    if message.text and message.text.startswith("/"):
        return

    _PENDING_INPUT.pop(message.from_user.id, None)
    if message.text and message.text.strip().lower() == "cancel":
        await message.reply_text(card("Cancelled", df("No changes were saved.")))
        message.stop_propagation()
        return

    if field == "start_media":
        if message.photo:
            await set_owner_cfg("start_media_id", message.photo.file_id)
            await set_owner_cfg("start_media_type", "photo")
        elif message.video:
            await set_owner_cfg("start_media_id", message.video.file_id)
            await set_owner_cfg("start_media_type", "video")
        elif message.animation:
            await set_owner_cfg("start_media_id", message.animation.file_id)
            await set_owner_cfg("start_media_type", "animation")
        else:
            await message.reply_text(card("Invalid Media", df("Please send a Photo, Video, or GIF.")))
            message.stop_propagation()
            return
        await message.reply_text(card("Updated", df("Start banner media updated live.")), reply_markup=_owner_home_kb())
        message.stop_propagation()
        return

    val = (message.text or "").strip()
    if val.lower() == "off":
        val = ""
    await set_owner_cfg(field, val)
    await message.reply_text(card("Updated", f"<code>{field}</code> → <code>{val or 'CLEARED'}</code>"), reply_markup=_owner_home_kb())
    message.stop_propagation()


@bot.on_message(filters.command("setcookies") & filters.private & filters.user(config.OWNER_ID))
async def setcookies_cmd(_, message: Message):
    rep = message.reply_to_message
    doc = (rep.document if rep and rep.document else None) or message.document
    if not doc:
        return await message.reply_text(
            card(
                "Live Cookie Upload",
                df("Reply to a Netscape cookies.txt file with /setcookies to activate YouTube downloads instantly without redeploying."),
            )
        )
    os.makedirs("cookies", exist_ok=True)
    target = os.path.join("cookies", "live_cookies.txt")
    await (rep or message).download(file_name=target)
    if get_valid_cookie_file():
        await message.reply_text(card("Cookies Activated", df("Valid Netscape cookies.txt saved. YouTube downloads are now unlocked live.")))
    else:
        try:
            os.remove(target)
        except OSError:
            pass
        await message.reply_text(card("Invalid Cookie File", df("File does not look like Netscape HTTP Cookie Format.")))


@bot.on_message(filters.command("broadcast") & filters.user(config.OWNER_ID))
async def broadcast_cmd(_, message: Message):
    raw_args = message.command[1:]
    flags = {a.lower() for a in raw_args if a.startswith("-")}
    body_tokens = [a for a in raw_args if not a.startswith("-")]
    text_body = " ".join(body_tokens).strip()
    rep = message.reply_to_message

    if not rep and not text_body:
        return await message.reply_text(
            card(
                "DUKEY Broadcast Engine",
                (
                    "<code>/broadcast [-user] [-group] [-pin] [message]</code>\n"
                    f"{df('Or reply to any message/media. Default sends to both groups & users.')}"
                ),
            )
        )

    send_users = ("-user" in flags) or (("-user" not in flags) and ("-group" not in flags))
    send_groups = ("-group" in flags) or (("-user" not in flags) and ("-group" not in flags))
    pin_msg = "-pin" in flags

    targets = []
    if send_groups:
        targets.extend(await get_all_chats())
    if send_users:
        targets.extend(await get_all_users())
    targets = list(dict.fromkeys(targets))

    status = await message.reply_text(card("Broadcasting", f"{df('Dispatching to')} <code>{len(targets)}</code> {df('destinations...')}"))
    sent, failed, pinned = 0, 0, 0
    for cid in targets:
        try:
            if rep:
                m = await rep.copy(cid)
            else:
                m = await bot.send_message(cid, card(f"{config.BOT_NAME} Notice", text_body))
            sent += 1
            if pin_msg and cid < 0:
                try:
                    await m.pin(disable_notification=True)
                    pinned += 1
                except Exception:
                    pass
            await asyncio.sleep(0.06)
        except Exception:
            failed += 1

    await status.edit_text(
        card(
            "Broadcast Complete",
            (
                f"<b>{df('Delivered')}:</b> <code>{sent}</code>\n"
                f"<b>{df('Pinned')}:</b> <code>{pinned}</code>\n"
                f"<b>{df('Failed')}:</b> <code>{failed}</code>"
            ),
        )
    )


@bot.on_message(filters.command(["addsudo", "delsudo", "gban", "ungban"]) & filters.user(config.OWNER_ID))
async def access_control_cmd(_, message: Message):
    cmd = message.command[0].lower()
    target_id = None
    if message.reply_to_message and message.reply_to_message.from_user:
        target_id = message.reply_to_message.from_user.id
    elif len(message.command) > 1 and message.command[1].isdigit():
        target_id = int(message.command[1])
    if not target_id:
        return await message.reply_text(card("Usage", f"<code>/{cmd} [user_id]</code> {df('or reply to a user.')}"))

    if cmd == "addsudo":
        await add_sudo(target_id)
        label = f"Added <code>{target_id}</code> to Sudoers."
    elif cmd == "delsudo":
        await remove_sudo(target_id)
        label = f"Removed <code>{target_id}</code> from Sudoers."
    elif cmd == "gban":
        await add_gban(target_id)
        label = f"Globally restricted <code>{target_id}</code>."
    else:
        await remove_gban(target_id)
        label = f"Lifted restriction for <code>{target_id}</code>."
    await message.reply_text(card("Access Updated", label))


@bot.on_message(filters.command("restart") & filters.user(config.OWNER_ID))
async def restart_cmd(_, message: Message):
    await message.reply_text(card("Restarting", df("DUKEY MUSIC engine is rebooting...")))
    os.execv(sys.executable, [sys.executable, "-m", "dukey"])
