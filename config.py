"""DUKEY MUSIC v4.0 — Environment & Runtime Configuration."""
import base64
import os
from dotenv import load_dotenv

load_dotenv()


def _int_env(name: str, default: int = 0) -> int:
    val = os.getenv(name, "").strip()
    if not val:
        return default
    try:
        return int(val)
    except ValueError:
        return default


API_ID: int = _int_env("API_ID", 0)
API_HASH: str = os.getenv("API_HASH", "").strip()
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()
MONGO_DB_URI: str = os.getenv("MONGO_DB_URI", "").strip()
STRING_SESSION: str = os.getenv("STRING_SESSION", "").strip()
OWNER_ID: int = _int_env("OWNER_ID", 0)
LOGGER_ID: int = _int_env("LOGGER_ID", 0)

# Branding & Links (live-editable from /owner)
BOT_NAME: str = os.getenv("BOT_NAME", "DUKEY MUSIC").strip() or "DUKEY MUSIC"
BRAND_TAG: str = "EGO NETWORKS"
SUPPORT_CHANNEL: str = os.getenv("SUPPORT_CHANNEL", "https://t.me/EGO_NETWORKS").strip()
SUPPORT_CHAT: str = os.getenv("SUPPORT_CHAT", "https://t.me/EGO_SUPPORT").strip()
FSUB_CHANNEL: str = os.getenv("FSUB_CHANNEL", "").strip()
OWNER_BTN_TEXT: str = os.getenv("OWNER_BTN_TEXT", "👑 𝐎ᴡɴᴇʀ").strip()
OWNER_BTN_URL: str = os.getenv("OWNER_BTN_URL", f"tg://user?id={OWNER_ID}" if OWNER_ID else "https://t.me/EGO_NETWORKS").strip()
OWNER_BTN_STYLE: str = os.getenv("OWNER_BTN_STYLE", "danger").strip().lower()

# Media & Limits
DURATION_LIMIT_MIN: int = _int_env("DURATION_LIMIT", 180)
DURATION_LIMIT_SEC: int = DURATION_LIMIT_MIN * 60
QUEUE_LIMIT: int = _int_env("QUEUE_LIMIT", 50)
YOUTUBE_DATA_API_KEY: str = os.getenv("YOUTUBE_DATA_API_KEY", "").strip()
YTPROXY_URL: str = os.getenv("YTPROXY_URL", "").strip()
YT_API_KEY: str = os.getenv("YT_API_KEY", "").strip()
ZEFRON_API_KEY: str = os.getenv("ZEFRON_API_KEY", "").strip()
ZEFRON_API_URL: str = os.getenv("ZEFRON_API_URL", "https://yt.zefronapi.me").strip().rstrip("/")

# Optional env-injected cookies (raw Netscape or base64)
COOKIES_CONTENT: str = os.getenv("COOKIES_CONTENT", "").strip()
if COOKIES_CONTENT:
    os.makedirs("cookies", exist_ok=True)
    _target = os.path.join("cookies", "env_cookies.txt")
    try:
        if "Netscape HTTP Cookie File" in COOKIES_CONTENT or "\t" in COOKIES_CONTENT:
            _raw = COOKIES_CONTENT.replace("\\n", "\n")
        else:
            _raw = base64.b64decode(COOKIES_CONTENT).decode("utf-8", errors="ignore")
        if "\t" in _raw:
            with open(_target, "w", encoding="utf-8") as _fp:
                _fp.write(_raw)
    except Exception:
        pass

# Runtime sets
SUDOERS: set[int] = set()
if OWNER_ID:
    SUDOERS.add(OWNER_ID)
BANNED_USERS: set[int] = set()
