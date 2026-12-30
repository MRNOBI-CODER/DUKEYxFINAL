"""DUKEY MUSIC v4.0 — Entry Point."""
import asyncio
import importlib
import sys

from compat import ensure_event_loop

ensure_event_loop()

from pyrogram import idle

import config
from dukey import get_logger
from dukey.core.clients import start_clients, stop_clients
from dukey.core.db import init_db
from dukey.core.vc import heroku_memory_sweeper, vc
from dukey.plugins import PLUGIN_MODULES

log = get_logger("dukey.main")


async def main():
    missing = [
        name
        for name, val in (
            ("API_ID", config.API_ID),
            ("API_HASH", config.API_HASH),
            ("BOT_TOKEN", config.BOT_TOKEN),
            ("MONGO_DB_URI", config.MONGO_DB_URI),
            ("STRING_SESSION", config.STRING_SESSION),
            ("OWNER_ID", config.OWNER_ID),
        )
        if not val
    ]
    if missing:
        log.error(f"Missing required environment variables: {', '.join(missing)}")
        sys.exit(1)

    await init_db()
    await start_clients()

    for mod in PLUGIN_MODULES:
        importlib.import_module(mod)
    log.info(f"Loaded {len(PLUGIN_MODULES)} original DUKEY plugin modules.")

    vc.register_handlers()
    sweeper = asyncio.create_task(heroku_memory_sweeper())

    log.info("DUKEY MUSIC v4.0 is live and ready.")
    await idle()

    sweeper.cancel()
    await stop_clients()
    log.info("DUKEY MUSIC v4.0 stopped cleanly.")


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(main())
