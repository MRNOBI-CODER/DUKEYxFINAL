"""Exact DUKEY Mixed Unicode Font (Bold Serif Capitals + Small-Caps lowercase)."""
import re

_CAP_MAP = {
    "A": "𝐀", "B": "𝐁", "C": "𝐂", "D": "𝐃", "E": "𝐄", "F": "𝐅", "G": "𝐆",
    "H": "𝐇", "I": "𝐈", "J": "𝐉", "K": "𝐊", "L": "𝐋", "M": "𝐌", "N": "𝐍",
    "O": "𝐎", "P": "𝐏", "Q": "𝐐", "R": "𝐑", "S": "𝐒", "T": "𝐓", "U": "𝐔",
    "V": "𝐕", "W": "𝐖", "X": "𝐗", "Y": "𝐘", "Z": "𝐙",
}

_LOW_MAP = {
    "a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ", "f": "ꜰ", "g": "ɢ",
    "h": "ʜ", "i": "ɪ", "j": "ᴊ", "k": "ᴋ", "l": "ʟ", "m": "ᴍ", "n": "ɴ",
    "o": "ᴏ", "p": "ᴘ", "q": "ǫ", "r": "ʀ", "s": "s", "t": "ᴛ", "u": "ᴜ",
    "v": "ᴠ", "w": "ᴡ", "x": "x", "y": "ʏ", "z": "ᴢ",
}

_HTML_TAG_RE = re.compile(r"(<[^>]+>)")


def df(text: str) -> str:
    """Convert plain text to DUKEY Mixed Font while preserving HTML tags & commands."""
    if not text:
        return ""
    parts = _HTML_TAG_RE.split(str(text))
    out = []
    for part in parts:
        if part.startswith("<") and part.endswith(">"):
            out.append(part)
            continue
        buf = []
        for ch in part:
            if ch in _CAP_MAP:
                buf.append(_CAP_MAP[ch])
            elif ch in _LOW_MAP:
                buf.append(_LOW_MAP[ch])
            else:
                buf.append(ch)
        out.append("".join(buf))
    return "".join(out)


def fmt_duration(seconds: int) -> str:
    seconds = max(0, int(seconds or 0))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def parse_duration(text: str) -> int:
    if not text or not isinstance(text, str):
        return 0
    parts = [p for p in text.strip().split(":") if p.isdigit()]
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    if len(parts) == 1:
        return int(parts[0])
    return 0


def card(title: str, body: str, footer: str = "⚡ 𝐄ɢᴏ 𝐍ᴇᴛᴡᴏʀᴋs • 𝐃ᴜᴋᴇʏ 𝐌ᴜsɪᴄ") -> str:
    """Build an executive luxury Telegram HTML blockquote card."""
    lines = [f"<b>{df(title)}</b>", "", f"<blockquote>{body}</blockquote>"]
    if footer:
        lines.extend(["", f"<i>{footer}</i>"])
    return "\n".join(lines)
