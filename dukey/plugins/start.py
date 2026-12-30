"""DUKEY MUSIC v4.0 — Executive /start, /help, /ping, /stats & Group Logger."""
import time
import psutil
from pyrogram import filters
from pyrogram.errors import UserNotParticipant
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import config
from dukey import START_TIME, get_logger
from dukey.core.buttons import btn, close_markup, start_markup
from dukey.core.clients import bot
from dukey.core.db import (
    add_chat,
    add_user,
    get_all_chats,
    get_all_users,
    get_owner_cfg,
    get_total_plays,
    remove_chat,
)
from dukey.core.fonts import card, df, fmt_duration
from dukey.core.vc import vc

log = get_logger("dukey.start")

_HELP_PAGES = {
    "music": (
        "Music & Video Streaming",
        (
            "<code>/play [song / url]</code> — Stream high-quality audio in VC\n"
            "<code>/vplay [song / url]</code> — Stream 480p video in VC\n"
            "<code>/playforce [query]</code> — Override active stream immediately\n"
            "<code>/vplayforce [query]</code> — Override with video stream\n"
            "<code>/play</code> (reply to audio/video) — Stream Telegram media directly"
        ),
    ),
    "controls": (
        "Voice Chat Controls",
        (
            "<code>/pause</code> • <code>/resume</code> — Pause or resume playback\n"
            "<code>/skip</code> — Jump to next track or Auto-Play\n"
            "<code>/stop</code> / <code>/end</code> — Clear queue and leave VC\n"
            "<code>/queue</code> — View active queue list\n"
            "<code>/loop [off|one|all]</code> — Cycle repeat mode\n"
            "<code>/seek [seconds]</code> — Jump to timestamp\n"
            "<code>/shuffle</code> — Randomize upcoming queue\n"
            "<code>/autoplay [on|off]</code> — Smart taste continuation\n"
            "<code>/join</code> • <code>/leave</code> — Manage Assistant in group"
        ),
    ),
    "dl": (
        "Universal Media Downloader",
        (
            "<code>/dl [link]</code> — Download HD video (YouTube, IG, TikTok, X, FB)\n"
            "<code>/song [name / link]</code> — Download audio track in DM or group\n"
            "<code>/autodl [on|off]</code> — Toggle automatic link detection in DM"
        ),
    ),
    "util": (
        "Inline & Diagnostics",
        (
            "<code>@BotUsername [query]</code> — Instant YouTube search anywhere\n"
            "<code>/ping</code> — Live latency, uptime & server health\n"
            "<code>/stats</code> — Served users, groups & total streams"
        ),
    ),
    "owner": (
        "Owner Control Suite",
        (
            "<code>/owner</code> — Open live Control Center (no restart needed)\n"
            "<code>/setcookies</code> — Upload YouTube cookies.txt live in DM\n"
            "<code>/broadcast [-user|-group|-pin]</code> — Executive broadcast engine\n"
            "<code>/gban</code> • <code>/ungban</code> — Global user access control\n"
            "<code>/leaveall</code> • <code>/restart</code> — Fleet maintenance"
        ),
    ),
}


def _help_home_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                btn(df("🎵 Music"), callback_data="help:music", style="primary"),
                btn(df("🎛 Controls"), callback_data="help:controls", style="primary"),
            ],
            [
                btn(df("⬇ Downloader"), callback_data="help:dl", style="primary"),
                btn(df("⚡ Utility"), callback_data="help:util", style="primary"),
            ],
            [
                btn(df("👑 Owner Suite"), callback_data="help:owner", style="danger"),
                btn(df("✕ Close"), callback_data="ui:close", style="danger"),
            ],
        ]
    )


async def _check_fsub(user_id: int) -> str | None:
    channel = (get_owner_cfg("fsub_channel") or "").strip()
    if not channel or user_id in config.SUDOERS:
        return None
    try:
        target = int(channel) if channel.lstrip("-").isdigit() else channel
        await bot.get_chat_member(target, user_id)
        return None
    except UserNotParticipant:
        if str(channel).startswith("@"):
            return f"https://t.me/{channel.lstrip('@')}"
        try:
            ch = await bot.get_chat(int(channel))
            return ch.invite_link or (f"https://t.me/{ch.username}" if ch.username else config.SUPPORT_CHANNEL)
        except Exception:
            return config.SUPPORT_CHANNEL
    except Exception:
        return None


@bot.on_message(filters.command("start") & filters.private)
async def start_private(_, message: Message):
    uid = message.from_user.id
    if uid in config.BANNED_USERS:
        return
    await add_user(uid)

    if get_owner_cfg("maintenance") and uid not in config.SUDOERS:
        return await message.reply_text(
            card("Maintenance Mode", df("DUKEY MUSIC is currently undergoing scheduled maintenance. Please check back shortly."))
        )

    fsub_url = await _check_fsub(uid)
    if fsub_url:
        return await message.reply_text(
            card("Access Gate", df("Join our official channel first to unlock DUKEY MUSIC, then tap /start again.")),
            reply_markup=InlineKeyboardMarkup([[btn(df("Join Channel"), url=fsub_url, style="success")]]),
        )

    if len(message.command) > 1 and message.command[1] == "help":
        return await help_cmd(_, message)

    caption = (
        f"<b>{df('Hey')} {message.from_user.mention},</b>\n\n"
        f"<blockquote>{df('No lag. No noise. Music that feels like home.')}\n"
        f"<b>{df(config.BOT_NAME)}</b> {df('is live — add me to your group, drop')} <code>/play</code>, "
        f"{df('or type')} <code>@{bot.username}</code> {df('in any chat and feel the beat.')}</blockquote>"
    )
    markup = start_markup(bot.username, is_owner=(uid == config.OWNER_ID))

    media_id = get_owner_cfg("start_media_id")
    media_type = get_owner_cfg("start_media_type")
    if media_id and media_type:
        try:
            if media_type == "photo":
                return await message.reply_photo(media_id, caption=caption, reply_markup=markup)
            if media_type == "video":
                return await message.reply_video(media_id, caption=caption, reply_markup=markup)
            if media_type == "animation":
                return await message.reply_animation(media_id, caption=caption, reply_markup=markup)
        except Exception:
            pass

    await message.reply_text(caption, reply_markup=markup, disable_web_page_preview=True)


@bot.on_message(filters.command("start") & filters.group)
async def start_group(_, message: Message):
    await add_chat(message.chat.id)
    uptime = fmt_duration(int(time.time() - START_TIME))
    await message.reply_text(
        card(
            f"{config.BOT_NAME} Active",
            f"{df('Ready in')} <b>{message.chat.title}</b>\n{df('Uptime')}: <code>{uptime}</code>  •  {df('Use')} <code>/play</code>",
        ),
        reply_markup=InlineKeyboardMarkup(
            [[btn(df("Help & Commands"), url=f"https://t.me/{bot.username}?start=help", style="primary")]]
        ),
    )


@bot.on_message(filters.command("help"))
async def help_cmd(_, message: Message):
    if message.from_user and message.from_user.id in config.BANNED_USERS:
        return
    text = card(
        f"{config.BOT_NAME} Command Hub",
        df("Select a module below to inspect commands and capabilities."),
    )
    await message.reply_text(text, reply_markup=_help_home_markup())


@bot.on_callback_query(filters.regex(r"^help:(\w+)$"))
async def help_cb(_, cq: CallbackQuery):
    section = cq.matches[0].group(1)
    if section == "home":
        text = card(
            f"{config.BOT_NAME} Command Hub",
            df("Select a module below to inspect commands and capabilities."),
        )
        return await cq.message.edit_text(text, reply_markup=_help_home_markup())

    title, body = _HELP_PAGES.get(section, ("Command Hub", df("Module not found.")))
    kb = InlineKeyboardMarkup(
        [
            [
                btn(df("← Back"), callback_data="help:home", style="primary"),
                btn(df("✕ Close"), callback_data="ui:close", style="danger"),
            ]
        ]
    )
    await cq.message.edit_text(card(title, body), reply_markup=kb)
    await cq.answer()


@bot.on_callback_query(filters.regex(r"^ui:close$"))
async def ui_close_cb(_, cq: CallbackQuery):
    try:
        await cq.message.delete()
    except Exception:
        await cq.answer("Closed.", show_alert=False)


@bot.on_message(filters.command("ping"))
async def ping_cmd(_, message: Message):
    t0 = time.perf_counter()
    m = await message.reply_text(df("Measuring engine latency..."))
    ms = round((time.perf_counter() - t0) * 1000, 1)
    uptime = fmt_duration(int(time.time() - START_TIME))
    ram = psutil.virtual_memory().percent
    cpu = psutil.cpu_percent(interval=None)
    await m.edit_text(
        card(
            "Engine Telemetry",
            (
                f"<b>{df('Latency')}:</b> <code>{ms} ms</code>\n"
                f"<b>{df('Uptime')}:</b> <code>{uptime}</code>\n"
                f"<b>{df('Active VCs')}:</b> <code>{len(vc.active_chats())}</code>\n"
                f"<b>{df('System')}:</b> CPU <code>{cpu}%</code>  •  RAM <code>{ram}%</code>"
            ),
        ),
        reply_markup=close_markup(),
    )


@bot.on_message(filters.command("stats"))
async def stats_cmd(_, message: Message):
    users = len(await get_all_users())
    chats = len(await get_all_chats())
    plays = await get_total_plays()
    await message.reply_text(
        card(
            f"{config.BOT_NAME} Analytics",
            (
                f"<b>{df('Served Users')}:</b> <code>{users}</code>\n"
                f"<b>{df('Connected Groups')}:</b> <code>{chats}</code>\n"
                f"<b>{df('Total Streams')}:</b> <code>{plays}</code>\n"
                f"<b>{df('Active Voice Chats')}:</b> <code>{len(vc.active_chats())}</code>"
            ),
        ),
        reply_markup=close_markup(),
    )


@bot.on_message(filters.new_chat_members, group=2)
async def on_bot_joined(_, message: Message):
    if not message.new_chat_members:
        return
    if any(u.id == bot.id for u in message.new_chat_members):
        await add_chat(message.chat.id)
        if config.LOGGER_ID and get_owner_cfg("logger_enabled"):
            link = f"https://t.me/{message.chat.username}" if message.chat.username else None
            kb = InlineKeyboardMarkup([[btn(df("View Group"), url=link, style="primary")]]) if link else None
            try:
                await bot.send_message(
                    config.LOGGER_ID,
                    card(
                        "New Group Connected",
                        f"<b>{df('Title')}:</b> {message.chat.title}\n<b>{df('Chat ID')}:</b> <code>{message.chat.id}</code>",
                    ),
                    reply_markup=kb,
                )
            except Exception:
                pass


@bot.on_message(filters.left_chat_member, group=2)
async def on_bot_left(_, message: Message):
    if message.left_chat_member and message.left_chat_member.id == bot.id:
        await remove_chat(message.chat.id)
        await vc.stop(message.chat.id)
