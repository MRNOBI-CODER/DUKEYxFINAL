"""DUKEY MUSIC v4.0 — Async MongoDB Layer with RAM Caching."""
from motor.motor_asyncio import AsyncIOMotorClient

import config
from dukey import get_logger

log = get_logger("dukey.db")

_mongo_client = AsyncIOMotorClient(config.MONGO_DB_URI)
mongodb = _mongo_client["DUKEY_MUSIC_V4"]

users_col = mongodb["users"]
chats_col = mongodb["chats"]
settings_col = mongodb["chat_settings"]
owner_col = mongodb["owner_config"]
sudo_col = mongodb["sudoers"]
gban_col = mongodb["gbanned"]
stats_col = mongodb["play_stats"]

_OWNER_DEFAULTS = {
    "bot_name": config.BOT_NAME,
    "owner_btn_text": config.OWNER_BTN_TEXT,
    "owner_btn_url": config.OWNER_BTN_URL,
    "owner_btn_style": config.OWNER_BTN_STYLE,
    "support_channel": config.SUPPORT_CHANNEL,
    "support_chat": config.SUPPORT_CHAT,
    "fsub_channel": config.FSUB_CHANNEL,
    "start_media_id": "",
    "start_media_type": "",
    "maintenance": False,
    "logger_enabled": True,
    "default_autoplay": True,
    "default_autodl": True,
}

_owner_cache: dict = {}
_chat_cfg_cache: dict[int, dict] = {}


def _sync_runtime_config():
    config.BOT_NAME = _owner_cache.get("bot_name") or _OWNER_DEFAULTS["bot_name"]
    config.OWNER_BTN_TEXT = _owner_cache.get("owner_btn_text") or _OWNER_DEFAULTS["owner_btn_text"]
    config.OWNER_BTN_URL = _owner_cache.get("owner_btn_url") or _OWNER_DEFAULTS["owner_btn_url"]
    config.OWNER_BTN_STYLE = (_owner_cache.get("owner_btn_style") or _OWNER_DEFAULTS["owner_btn_style"]).lower()
    config.SUPPORT_CHANNEL = _owner_cache.get("support_channel") or _OWNER_DEFAULTS["support_channel"]
    config.SUPPORT_CHAT = _owner_cache.get("support_chat") or _OWNER_DEFAULTS["support_chat"]
    config.FSUB_CHANNEL = _owner_cache.get("fsub_channel") or ""


async def init_db():
    await _mongo_client.admin.command("ping")
    doc = await owner_col.find_one({"_id": "global"}) or {}
    _owner_cache.clear()
    for k, default_v in _OWNER_DEFAULTS.items():
        _owner_cache[k] = doc.get(k, default_v) if doc.get(k) is not None else default_v
    _sync_runtime_config()

    config.SUDOERS.clear()
    if config.OWNER_ID:
        config.SUDOERS.add(config.OWNER_ID)
    sudo_doc = await sudo_col.find_one({"_id": "sudoers"}) or {}
    for uid in sudo_doc.get("ids", []):
        config.SUDOERS.add(int(uid))

    config.BANNED_USERS.clear()
    async for item in gban_col.find({}):
        if item.get("user_id"):
            config.BANNED_USERS.add(int(item["user_id"]))

    log.info("Connected to MongoDB (DUKEY_MUSIC_V4) and hydrated RAM caches.")


def get_owner_cfg(key: str = None):
    if key is None:
        return dict(_owner_cache)
    return _owner_cache.get(key, _OWNER_DEFAULTS.get(key))


async def set_owner_cfg(key: str, value):
    _owner_cache[key] = value
    await owner_col.update_one({"_id": "global"}, {"$set": {key: value}}, upsert=True)
    _sync_runtime_config()
    return value


async def reset_owner_cfg(key: str = None):
    if key is None:
        await owner_col.delete_one({"_id": "global"})
        _owner_cache.clear()
        _owner_cache.update(_OWNER_DEFAULTS)
    else:
        default_v = _OWNER_DEFAULTS.get(key, "")
        _owner_cache[key] = default_v
        await owner_col.update_one({"_id": "global"}, {"$unset": {key: ""}}, upsert=True)
    _sync_runtime_config()


async def add_user(user_id: int):
    await users_col.update_one({"user_id": int(user_id)}, {"$set": {"user_id": int(user_id)}}, upsert=True)


async def get_all_users() -> list[int]:
    return [int(d["user_id"]) async for d in users_col.find({}, {"user_id": 1}) if d.get("user_id")]


async def add_chat(chat_id: int):
    await chats_col.update_one({"chat_id": int(chat_id)}, {"$set": {"chat_id": int(chat_id)}}, upsert=True)


async def remove_chat(chat_id: int):
    await chats_col.delete_one({"chat_id": int(chat_id)})


async def get_all_chats() -> list[int]:
    return [int(d["chat_id"]) async for d in chats_col.find({}, {"chat_id": 1}) if d.get("chat_id")]


async def get_chat_settings(chat_id: int) -> dict:
    cid = int(chat_id)
    if cid in _chat_cfg_cache:
        return _chat_cfg_cache[cid]
    doc = await settings_col.find_one({"chat_id": cid}) or {}
    cfg = {
        "autoplay": doc.get("autoplay", bool(get_owner_cfg("default_autoplay"))),
        "autodl": doc.get("autodl", bool(get_owner_cfg("default_autodl"))),
    }
    _chat_cfg_cache[cid] = cfg
    return cfg


async def set_chat_setting(chat_id: int, key: str, value):
    cid = int(chat_id)
    cfg = await get_chat_settings(cid)
    cfg[key] = value
    _chat_cfg_cache[cid] = cfg
    await settings_col.update_one({"chat_id": cid}, {"$set": {key: value}}, upsert=True)
    return value


async def add_sudo(user_id: int):
    uid = int(user_id)
    config.SUDOERS.add(uid)
    await sudo_col.update_one({"_id": "sudoers"}, {"$addToSet": {"ids": uid}}, upsert=True)


async def remove_sudo(user_id: int):
    uid = int(user_id)
    if uid == config.OWNER_ID:
        return
    config.SUDOERS.discard(uid)
    await sudo_col.update_one({"_id": "sudoers"}, {"$pull": {"ids": uid}}, upsert=True)


async def add_gban(user_id: int):
    uid = int(user_id)
    config.BANNED_USERS.add(uid)
    await gban_col.update_one({"user_id": uid}, {"$set": {"user_id": uid}}, upsert=True)


async def remove_gban(user_id: int):
    uid = int(user_id)
    config.BANNED_USERS.discard(uid)
    await gban_col.delete_one({"user_id": uid})


async def record_play(chat_id: int, vid: str, title: str, user_id: int):
    await stats_col.update_one(
        {"_id": "global"},
        {"$inc": {"total_plays": 1}},
        upsert=True,
    )
    await stats_col.update_one(
        {"_id": f"track:{vid}"},
        {"$inc": {"plays": 1}, "$set": {"title": title[:80], "last_chat": int(chat_id), "last_user": int(user_id)}},
        upsert=True,
    )


async def get_total_plays() -> int:
    doc = await stats_col.find_one({"_id": "global"}) or {}
    return int(doc.get("total_plays", 0))
