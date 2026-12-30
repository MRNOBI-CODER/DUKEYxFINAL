"""DUKEY MUSIC v4.0 — Zero-Copy YouTube Search & Zefron / Proxy / yt-dlp Download Engine."""
import asyncio
import glob
import os
import random
import re
import time
from typing import Optional
from urllib.parse import parse_qs, urlparse

import aiohttp
import requests
import yt_dlp

try:
    from py_yt import VideosSearch
except ImportError:
    from youtubesearchpython.future import VideosSearch

import config
from dukey import get_logger
from dukey.core.fonts import fmt_duration, parse_duration

log = get_logger("dukey.youtube")

_VID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_ISO_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


def get_valid_cookie_file() -> Optional[str]:
    """Return a valid Netscape cookies.txt path from cookies/ if present."""
    folder = os.path.join(os.getcwd(), "cookies")
    if not os.path.isdir(folder):
        return None
    valid = []
    for path in glob.glob(os.path.join(folder, "*.txt")):
        try:
            if os.path.getsize(path) < 32:
                continue
            with open(path, "r", encoding="utf-8", errors="ignore") as fp:
                head = fp.read(512)
            if "Netscape HTTP Cookie File" in head or "\t" in head:
                valid.append(path)
        except OSError:
            continue
    return random.choice(valid) if valid else None


def extract_video_id(text: str) -> Optional[str]:
    if not text:
        return None
    s = text.strip()
    if _VID_RE.match(s):
        return s
    parsed = urlparse(s)
    if parsed.netloc.endswith("youtu.be"):
        cand = parsed.path.strip("/").split("/")[0]
        return cand if _VID_RE.match(cand) else None
    if "youtube.com" in parsed.netloc:
        v = parse_qs(parsed.query).get("v", [None])[0]
        if v and _VID_RE.match(v):
            return v
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in ("shorts", "embed", "live") and _VID_RE.match(parts[1]):
            return parts[1]
    return None


def _iso_to_sec(iso: str) -> int:
    m = _ISO_RE.match(iso or "")
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


class YouTubeEngine:
    def __init__(self):
        self._meta_cache: dict[str, tuple[float, dict]] = {}
        self._ttl = 600
        self._dl_locks: dict[str, asyncio.Lock] = {}

    def _cache_get(self, key: str) -> Optional[dict]:
        item = self._meta_cache.get(key)
        if not item:
            return None
        if (time.time() - item[0]) > self._ttl:
            self._meta_cache.pop(key, None)
            return None
        return dict(item[1])

    def _cache_put(self, key: str, value: dict):
        if len(self._meta_cache) > 300:
            self._meta_cache.clear()
        self._meta_cache[key] = (time.time(), dict(value))

    def _v3_lookup_sync(self, vid: str) -> Optional[dict]:
        if not config.YOUTUBE_DATA_API_KEY or not vid:
            return None
        try:
            r = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "snippet,contentDetails", "id": vid, "key": config.YOUTUBE_DATA_API_KEY},
                timeout=6,
            )
            if r.status_code != 200:
                return None
            items = r.json().get("items") or []
            if not items:
                return None
            sn = items[0].get("snippet") or {}
            cd = items[0].get("contentDetails") or {}
            dur_sec = _iso_to_sec(cd.get("duration", ""))
            thumbs = sn.get("thumbnails") or {}
            thumb = (
                (thumbs.get("maxres") or {}).get("url")
                or (thumbs.get("high") or {}).get("url")
                or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            )
            return {
                "vid": vid,
                "title": sn.get("title") or "Untitled Track",
                "channel": sn.get("channelTitle") or "YouTube",
                "duration_sec": dur_sec,
                "duration_str": fmt_duration(dur_sec) if dur_sec else "Live",
                "thumb": thumb,
                "url": f"https://www.youtube.com/watch?v={vid}",
            }
        except Exception:
            return None

    async def search(self, query: str, limit: int = 5) -> list[dict]:
        q = (query or "").strip()
        if not q:
            return []

        vid = extract_video_id(q)
        if vid:
            cached = self._cache_get(f"vid:{vid}")
            if cached:
                return [cached]
            v3 = await asyncio.to_thread(self._v3_lookup_sync, vid)
            if v3:
                self._cache_put(f"vid:{vid}", v3)
                return [v3]

        results = []
        try:
            sr = VideosSearch(q, limit=limit)
            data = await sr.next()
            for item in (data or {}).get("result", []):
                v_id = item.get("id") or extract_video_id(item.get("link", ""))
                title = item.get("title")
                if not v_id or not title:
                    continue
                dur_str = item.get("duration") or "0:00"
                dur_sec = parse_duration(dur_str) if isinstance(dur_str, str) else 0
                thumbs = item.get("thumbnails") or []
                thumb = (
                    thumbs[0].get("url", "").split("?")[0]
                    if thumbs and isinstance(thumbs[0], dict)
                    else f"https://i.ytimg.com/vi/{v_id}/hqdefault.jpg"
                )
                ch = item.get("channel")
                channel_name = ch.get("name") if isinstance(ch, dict) else "YouTube"
                entry = {
                    "vid": v_id,
                    "title": title,
                    "channel": channel_name or "YouTube",
                    "duration_sec": dur_sec,
                    "duration_str": fmt_duration(dur_sec) if dur_sec else "Live",
                    "thumb": thumb,
                    "url": f"https://www.youtube.com/watch?v={v_id}",
                }
                self._cache_put(f"vid:{v_id}", entry)
                results.append(entry)
        except Exception as exc:
            log.warning(f"VideosSearch failed for '{q}': {exc}")

        if results:
            return results

        def _ytdlp_search():
            opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"ytsearch{limit}:{q}", download=False)
                out = []
                for e in (info or {}).get("entries") or []:
                    v_id = e.get("id")
                    if not v_id:
                        continue
                    dur_sec = int(e.get("duration") or 0)
                    out.append({
                        "vid": v_id,
                        "title": e.get("title") or "Untitled Track",
                        "channel": e.get("uploader") or e.get("channel") or "YouTube",
                        "duration_sec": dur_sec,
                        "duration_str": fmt_duration(dur_sec) if dur_sec else "Live",
                        "thumb": f"https://i.ytimg.com/vi/{v_id}/hqdefault.jpg",
                        "url": f"https://www.youtube.com/watch?v={v_id}",
                    })
                return out

        try:
            return await asyncio.to_thread(_ytdlp_search)
        except Exception as exc:
            log.error(f"yt-dlp fallback search failed: {exc}")
            return []

    async def pick_related(self, seed_title: str, exclude_ids: set[str]) -> Optional[dict]:
        clean = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", seed_title).strip()
        candidates = await self.search(f"{clean} song", limit=8)
        for item in candidates:
            if item["vid"] not in exclude_ids and 60 <= item["duration_sec"] <= 600:
                return item
        return None

    async def _download_via_zefron(self, vid: str, is_video: bool, base: str) -> Optional[str]:
        api_key = (getattr(config, "ZEFRON_API_KEY", "") or os.getenv("ZEFRON_API_KEY", "")).strip()
        if not api_key:
            return None
        api_url = (getattr(config, "ZEFRON_API_URL", "") or os.getenv("ZEFRON_API_URL", "https://yt.zefronapi.me")).strip().rstrip("/")
        media_type = "video" if is_video else "audio"
        part = f"{base}.{media_type}.part"
        params = {"url": vid, "type": media_type, "api_key": api_key}
        timeout = aiohttp.ClientTimeout(total=None, connect=10, sock_read=60)

        for attempt in range(3):
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.get(f"{api_url}/download", params=params) as r:
                        ctype = r.headers.get("Content-Type", "")
                        if r.status in (401, 403, 404):
                            log.error(f"Zefron API refused request for {vid} (HTTP {r.status})")
                            return None
                        if r.status == 200 and ctype.startswith(("audio/", "video/", "application/octet-stream")):
                            size = 0
                            with open(part, "wb") as fp:
                                async for chunk in r.content.iter_chunked(65536):
                                    fp.write(chunk)
                                    size += len(chunk)
                            if size > 10_000 and size >= (r.content_length or 0):
                                if is_video:
                                    ext = "mp4"
                                else:
                                    ext = "webm" if "webm" in ctype else "mp3" if "mpeg" in ctype else "m4a"
                                out_path = f"{base}.{ext}"
                                os.replace(part, out_path)
                                return out_path
                        else:
                            log.warning(f"Zefron API unexpected response for {vid}: HTTP {r.status}")
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                log.warning(f"Zefron API attempt {attempt + 1} failed for {vid}: {type(exc).__name__}")
            finally:
                if os.path.exists(part):
                    try:
                        os.remove(part)
                    except OSError:
                        pass
            await asyncio.sleep(2 * (attempt + 1))
        return None

    def _download_via_proxy_sync(self, vid: str, is_video: bool, target_path: str) -> Optional[str]:
        if not config.YTPROXY_URL or not config.YT_API_KEY:
            return None
        try:
            headers = {"x-api-key": config.YT_API_KEY, "Content-Type": "application/json"}
            r = requests.get(f"{config.YTPROXY_URL.rstrip('/')}/info/{vid}", headers=headers, timeout=45)
            if not r.ok:
                return None
            data = r.json()
            media_url = data.get("video_url" if is_video else "audio_url") or data.get("url")
            if not media_url:
                return None
            with requests.get(media_url, stream=True, timeout=60) as stream:
                stream.raise_for_status()
                with open(target_path, "wb") as fp:
                    for chunk in stream.iter_content(chunk_size=512 * 1024):
                        if chunk:
                            fp.write(chunk)
            return target_path if os.path.isfile(target_path) and os.path.getsize(target_path) > 0 else None
        except Exception as exc:
            log.warning(f"Proxy API download failed for {vid}: {exc}")
            return None

    async def download(self, vid: str, is_video: bool = False) -> Optional[str]:
        os.makedirs("downloads", exist_ok=True)
        ext_pref = "mp4" if is_video else "m4a"
        mode_key = "v" if is_video else "a"
        base = os.path.join("downloads", f"{vid}_{mode_key}")

        async with self._dl_locks.setdefault(f"{mode_key}:{vid}", asyncio.Lock()):
            # 1. Reuse existing downloaded file
            for ext in (("mp4", "mkv", "webm") if is_video else ("m4a", "mp3", "webm", "opus")):
                cand = f"{base}.{ext}"
                if os.path.isfile(cand) and os.path.getsize(cand) > 10_000:
                    return cand

            # 2. Zefron API (primary cookie-free high-speed path)
            if getattr(config, "ZEFRON_API_KEY", "") or os.getenv("ZEFRON_API_KEY", ""):
                zefron_out = await self._download_via_zefron(vid, is_video, base)
                if zefron_out:
                    return zefron_out

            # 3. Optional generic Proxy API
            if config.YTPROXY_URL and config.YT_API_KEY:
                proxy_out = await asyncio.to_thread(self._download_via_proxy_sync, vid, is_video, f"{base}.{ext_pref}")
                if proxy_out:
                    return proxy_out

            # 4. Direct yt-dlp multi-client with optional cookies.txt
            url = f"https://www.youtube.com/watch?v={vid}"
            cookie_file = get_valid_cookie_file()
            client_sets = [
                {"youtube": {"player_client": ["android_vr", "tv_embedded"]}},
                {"youtube": {"player_client": ["ios", "android"]}},
                {"youtube": {"player_client": ["web"]}},
            ]

            def _run_ytdlp(ex_args: dict) -> Optional[str]:
                opts = {
                    "format": (
                        "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best"
                        if is_video
                        else "bestaudio[ext=m4a]/bestaudio/best"
                    ),
                    "outtmpl": base + ".%(ext)s",
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "geo_bypass": True,
                    "nocheckcertificate": True,
                    "extractor_args": ex_args,
                }
                if is_video:
                    opts["merge_output_format"] = "mp4"
                if cookie_file:
                    opts["cookiefile"] = cookie_file
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    out = ydl.prepare_filename(info)
                    if os.path.isfile(out) and os.path.getsize(out) > 0:
                        return out
                    for ext in ("m4a", "webm", "mp3", "opus", "mp4", "mkv"):
                        cand = f"{base}.{ext}"
                        if os.path.isfile(cand) and os.path.getsize(cand) > 0:
                            return cand
                return None

            for ex in client_sets:
                try:
                    path = await asyncio.to_thread(_run_ytdlp, ex)
                    if path:
                        return path
                except Exception as exc:
                    log.warning(f"yt-dlp ({ex}) failed for {vid}: {exc}")
            return None


yt_engine = YouTubeEngine()
