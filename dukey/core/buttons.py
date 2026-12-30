"""Telegram Bot API 9.4 Colored Inline Keyboard Builders (Kurigram-safe)."""
import inspect
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config
from dukey.core.fonts import df

_BTN_PARAMS = set(inspect.signature(InlineKeyboardButton.__init__).parameters.keys())
_STYLE_SUPPORTED = "style" in _BTN_PARAMS

_STYLE_ENUM = None
if _STYLE_SUPPORTED:
    try:
        from pyrogram.enums import ButtonStyle
        _STYLE_ENUM = {
            "primary": getattr(ButtonStyle, "PRIMARY", "primary"),
            "success": getattr(ButtonStyle, "SUCCESS", "success"),
            "danger": getattr(ButtonStyle, "DANGER", "danger"),
            "default": getattr(ButtonStyle, "DEFAULT", None),
        }
    except Exception:
        _STYLE_ENUM = {
            "primary": "primary",
            "success": "success",
            "danger": "danger",
            "default": None,
        }


def btn(
    text: str,
    callback_data: str = None,
    url: str = None,
    switch_inline_query_current_chat: str = None,
    style: str = None,
) -> InlineKeyboardButton:
    kwargs = {"text": text}
    if callback_data is not None:
        kwargs["callback_data"] = callback_data
    if url is not None:
        kwargs["url"] = url
    if switch_inline_query_current_chat is not None:
        kwargs["switch_inline_query_current_chat"] = switch_inline_query_current_chat
    if style and _STYLE_SUPPORTED and _STYLE_ENUM:
        resolved = _STYLE_ENUM.get(style.lower())
        if resolved is not None:
            kwargs["style"] = resolved
    try:
        return InlineKeyboardButton(**kwargs)
    except TypeError:
        kwargs.pop("style", None)
        return InlineKeyboardButton(**kwargs)


def start_markup(bot_username: str, is_owner: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [
            btn(
                df("• Add Me In Your Group •"),
                url=f"https://t.me/{bot_username}?startgroup=true",
                style="success",
            )
        ],
        [
            btn(df("Help & Commands"), callback_data="help:home", style="primary"),
            btn(df("Search Inline"), switch_inline_query_current_chat="", style="primary"),
        ],
        [
            btn(df("Updates"), url=config.SUPPORT_CHANNEL, style="primary"),
            btn(df("Support"), url=config.SUPPORT_CHAT, style="primary"),
        ],
        [
            btn(
                config.OWNER_BTN_TEXT,
                url=config.OWNER_BTN_URL,
                style=config.OWNER_BTN_STYLE or "danger",
            )
        ],
    ]
    if is_owner:
        rows.append([btn(df("⚙ Owner Control Center"), callback_data="owner:home", style="danger")])
    return InlineKeyboardMarkup(rows)


def player_markup(
    chat_id: int,
    bot_username: str,
    elapsed: str = "0:00",
    total: str = "0:00",
    is_paused: bool = False,
    loop_mode: str = "off",
    autoplay: bool = True,
) -> InlineKeyboardMarkup:
    bar_label = f"● {elapsed} ━━━━●━━━━ {total}"
    pause_icon = "▶" if is_paused else "⏸"
    loop_icon = "🔂" if loop_mode == "one" else ("🔁" if loop_mode == "all" else "↻")
    ap_label = df("AutoPlay: ON") if autoplay else df("AutoPlay: OFF")
    return InlineKeyboardMarkup(
        [
            [btn(bar_label, callback_data=f"vc:timer:{chat_id}", style="primary")],
            [
                btn(pause_icon, callback_data=f"vc:toggle:{chat_id}"),
                btn("⏭", callback_data=f"vc:skip:{chat_id}"),
                btn(loop_icon, callback_data=f"vc:loop:{chat_id}"),
                btn("⏹", callback_data=f"vc:stop:{chat_id}", style="danger"),
                btn("📜", callback_data=f"vc:queue:{chat_id}"),
            ],
            [
                btn(ap_label, callback_data=f"vc:autoplay:{chat_id}", style="primary" if autoplay else "default"),
                btn(df("+ Add Group"), url=f"https://t.me/{bot_username}?startgroup=true", style="success"),
            ],
        ]
    )


def close_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[btn(df("✕ Close"), callback_data="ui:close", style="danger")]])
