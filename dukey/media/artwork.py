"""DUKEY MUSIC v4.0 — Dark Obsidian Glass 1280x720 Now-Playing Card Generator."""
import io
import os
import re
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 1280, 720
_FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
_FONT_CANDIDATES_REG = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]


def _load_font(size: int, bold: bool = False):
    cands = _FONT_CANDIDATES_BOLD if bold else _FONT_CANDIDATES_REG
    for path in cands:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _clean_text(text: str, max_len: int = 36) -> str:
    s = re.sub(r"[^\x20-\x7E]", "", str(text or "")).strip()
    if not s:
        s = "DUKEY MUSIC"
    return (s[: max_len - 1] + "...") if len(s) > max_len else s


def _dominant_accent(img: Image.Image) -> tuple[int, int, int]:
    small = img.convert("RGB").resize((24, 24))
    pixels = list(small.getdata())
    best = (99, 102, 241)
    best_score = -1
    for r, g, b in pixels:
        sat = max(r, g, b) - min(r, g, b)
        bright = (r + g + b) / 3
        if 55 < bright < 220 and sat > best_score:
            best_score = sat
            best = (r, g, b)
    return best


def render_now_playing(
    vid: str,
    title: str,
    channel: str,
    duration: str,
    requester: str,
    next_up: str,
    thumb_url: str,
    mode_tag: str = "AUDIO HQ",
) -> str:
    os.makedirs("cache", exist_ok=True)
    out_path = os.path.join("cache", f"np_{vid}.jpg")

    cover = None
    if thumb_url:
        try:
            resp = requests.get(thumb_url, timeout=8)
            if resp.ok:
                cover = Image.open(io.BytesIO(resp.content)).convert("RGB")
        except Exception:
            cover = None
    if cover is None:
        cover = Image.new("RGB", (640, 640), (18, 20, 28))

    accent = _dominant_accent(cover)

    # 1. Dark blurred obsidian backdrop
    bg = cover.resize((W, H), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(34))
    bg = ImageEnhance.Brightness(bg).enhance(0.24)
    canvas = bg.convert("RGBA")

    # Subtle colored ambient glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse((-120, -120, 640, 640), fill=(*accent, 52))
    gdraw.ellipse((780, 240, 1420, 880), fill=(*accent, 38))
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    canvas = Image.alpha_composite(canvas, glow)

    # 2. Main obsidian glass panel
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(
        (56, 56, W - 56, H - 56),
        radius=34,
        fill=(12, 14, 20, 205),
        outline=(255, 255, 255, 28),
        width=2,
    )

    # 3. Dark glass pills (NO harsh white pills)
    def dark_pill(x: int, y: int, label: str, accent_dot: bool = False):
        f = _load_font(20, bold=True)
        bbox = draw.textbbox((0, 0), label, font=f)
        tw = bbox[2] - bbox[0]
        pw = tw + (44 if accent_dot else 30)
        draw.rounded_rectangle(
            (x, y, x + pw, y + 40),
            radius=20,
            fill=(22, 26, 36, 230),
            outline=(*accent, 140),
            width=1,
        )
        tx = x + 15
        if accent_dot:
            draw.ellipse((x + 14, y + 14, x + 26, y + 26), fill=(*accent, 255))
            tx = x + 34
        draw.text((tx, y + 9), label, font=f, fill=(235, 238, 245, 255))
        return x + pw + 14

    nx = dark_pill(96, 92, "NOW PLAYING", accent_dot=True)
    dark_pill(nx, 92, _clean_text(mode_tag, 16))
    brand_f = _load_font(20, bold=True)
    draw.text((W - 355, 100), "DUKEY MUSIC  •  EGO", font=brand_f, fill=(175, 185, 205, 210))

    # 4. Left Square Album Art with rounded corners
    art_size = 410
    art_x, art_y = 96, 175
    cw, ch = cover.size
    side = min(cw, ch)
    crop = cover.crop(((cw - side) // 2, (ch - side) // 2, (cw + side) // 2, (ch + side) // 2))
    art = crop.resize((art_size, art_size), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (art_size, art_size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, art_size, art_size), radius=28, fill=255)
    canvas = Image.alpha_composite(canvas, overlay)
    canvas.paste(art, (art_x, art_y), mask)

    # 5. Right Typography & Progress Bar
    draw2 = ImageDraw.Draw(canvas)
    rx = 555
    title_f = _load_font(46, bold=True)
    sub_f = _load_font(26, bold=False)
    meta_f = _load_font(22, bold=True)
    small_f = _load_font(20, bold=False)

    draw2.text((rx, 190), _clean_text(title, 26), font=title_f, fill=(250, 251, 255, 255))
    draw2.text((rx, 258), _clean_text(channel, 36), font=sub_f, fill=(170, 180, 200, 240))

    # Metadata dark glass chips
    def info_chip(x: int, y: int, k: str, v: str):
        draw2.rounded_rectangle(
            (x, y, x + 620, y + 54),
            radius=16,
            fill=(20, 24, 34, 215),
            outline=(255, 255, 255, 22),
            width=1,
        )
        draw2.text((x + 20, y + 14), k, font=meta_f, fill=(*accent, 255))
        draw2.text((x + 175, y + 15), _clean_text(v, 34), font=small_f, fill=(232, 236, 244, 255))

    info_chip(rx, 326, "PLAYED BY", requester)
    info_chip(rx, 394, "NEXT UP", next_up)

    # Progress bar
    bar_y = 505
    draw2.rounded_rectangle((rx, bar_y, rx + 620, bar_y + 10), radius=5, fill=(48, 54, 70, 220))
    draw2.rounded_rectangle((rx, bar_y, rx + 210, bar_y + 10), radius=5, fill=(*accent, 255))
    draw2.ellipse((rx + 200, bar_y - 6, rx + 222, bar_y + 16), fill=(255, 255, 255, 255))
    draw2.text((rx, bar_y + 24), "0:00", font=small_f, fill=(175, 185, 205, 230))
    dur_clean = _clean_text(duration, 12)
    draw2.text((rx + 560, bar_y + 24), dur_clean, font=small_f, fill=(175, 185, 205, 230))

    canvas.convert("RGB").save(out_path, "JPEG", quality=92)
    return out_path
