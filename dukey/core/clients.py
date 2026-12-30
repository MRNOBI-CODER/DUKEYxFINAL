"""DUKEY MUSIC v4.0 — Kurigram Bot, Assistant Userbot & PyTgCalls Clients."""
from pyrogram import Client
from pyrogram.enums import ParseMode
from pytgcalls import PyTgCalls

import config
from dukey import get_logger

log = get_logger("dukey.clients")

bot = Client(
    name="DukeyMusicBot",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    bot_token=config.BOT_TOKEN,
    in_memory=True,
    parse_mode=ParseMode.HTML,
    max_concurrent_transmissions=6,
)

assistant = Client(
    name="DukeyAssistant",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    session_string=config.STRING_SESSION,
    in_memory=True,
    no_updates=True,
)

calls = PyTgCalls(assistant)


async def start_clients():
    log.info("Starting DUKEY Bot client...")
    await bot.start()
    bot.id = bot.me.id
    bot.username = bot.me.username
    bot.name = (bot.me.first_name + " " + (bot.me.last_name or "")).strip()
    bot.mention = bot.me.mention
    log.info(f"Bot Online: {bot.name} (@{bot.username})")

    log.info("Starting DUKEY Assistant client...")
    await assistant.start()
    assistant.id = assistant.me.id
    assistant.username = assistant.me.username or ""
    assistant.name = (assistant.me.first_name + " " + (assistant.me.last_name or "")).strip()
    log.info(f"Assistant Online: {assistant.name} (ID: {assistant.id})")

    await calls.start()
    log.info("PyTgCalls 2.2.0 Voice Engine Started.")

    if config.LOGGER_ID:
        try:
            await bot.send_message(
                config.LOGGER_ID,
                (
                    f"<b>⚡ 𝐃ᴜᴋᴇʏ 𝐌ᴜsɪᴄ ᴠ4.0 𝐎ɴʟɪɴᴇ</b>\n\n"
                    f"<blockquote>• <b>𝐁ᴏᴛ:</b> {bot.mention} (<code>@{bot.username}</code>)\n"
                    f"• <b>𝐀ssɪsᴛᴀɴᴛ:</b> {assistant.name} (<code>{assistant.id}</code>)\n"
                    f"• <b>𝐄ɴɢɪɴᴇ:</b> 100% Original • Zero-Copy Core</blockquote>"
                ),
            )
        except Exception as exc:
            log.warning(f"Could not post startup log to LOGGER_ID ({config.LOGGER_ID}): {exc}")


async def stop_clients():
    try:
        await assistant.stop()
    except Exception:
        pass
    try:
        await bot.stop()
    except Exception:
        pass
