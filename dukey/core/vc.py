"""DUKEY MUSIC v4.0 — Clean Original PyTgCalls 2.2.0 Voice & Queue Engine."""
import asyncio
import gc
import os
import random
import time
from dataclasses import dataclass, field
from typing import Optional

from pyrogram.errors import (
    ChatAdminRequired,
    InviteRequestSent,
    UserAlreadyParticipant,
    UserNotParticipant,
)
from pytgcalls import filters as fl
from pytgcalls.exceptions import NoActiveGroupCall
from pytgcalls.types import AudioQuality, ChatUpdate, MediaStream, StreamEnded, VideoQuality

import config
from dukey import get_logger
from dukey.core.buttons import player_markup
from dukey.core.clients import assistant, bot, calls
from dukey.core.db import get_chat_settings, record_play
from dukey.core.fonts import card, df

log = get_logger("dukey.vc")


@dataclass
class Track:
    vid: str
    title: str
    channel: str
    duration_sec: int
    duration_str: str
    thumb: str
    url: str
    file_path: str
    requester: str
    user_id: int
    is_video: bool = False
    started_at: float = field(default_factory=time.time)


class VoiceEngine:
    def __init__(self):
        self.queues: dict[int, list[Track]] = {}
        self.paused: set[int] = set()
        self.loop_mode: dict[int, str] = {}  # "off" | "one" | "all"
        self.active_msg: dict[int, object] = {}
        self.history: dict[int, list[str]] = {}
        self._locks: dict[int, asyncio.Lock] = {}

    def _lock(self, chat_id: int) -> asyncio.Lock:
        if chat_id not in self._locks:
            self._locks[chat_id] = asyncio.Lock()
        return self._locks[chat_id]

    def current(self, chat_id: int) -> Optional[Track]:
        q = self.queues.get(chat_id)
        return q[0] if q else None

    def active_chats(self) -> list[int]:
        return [cid for cid, q in self.queues.items() if q]

    def _build_stream(self, file_path: str, is_video: bool, seek_sec: int = 0) -> MediaStream:
        ff_params = f"-ss {seek_sec}" if seek_sec > 0 else None
        if is_video:
            return MediaStream(
                file_path,
                audio_parameters=AudioQuality.HIGH,
                video_parameters=VideoQuality.SD_480p,
                ffmpeg_parameters=ff_params,
            )
        return MediaStream(
            file_path,
            audio_parameters=AudioQuality.HIGH,
            video_flags=MediaStream.Flags.IGNORE,
            ffmpeg_parameters=ff_params,
        )

    async def ensure_assistant_in_chat(self, chat_id: int):
        try:
            member = await bot.get_chat_member(chat_id, assistant.id)
            status_name = getattr(member.status, "name", str(member.status)).upper()
            if status_name in ("BANNED", "KICKED"):
                try:
                    await bot.unban_chat_member(chat_id, assistant.id)
                except Exception:
                    raise RuntimeError("Assistant is banned in this group. Please unban it first.")
            elif status_name not in ("LEFT",):
                return
        except UserNotParticipant:
            pass
        except RuntimeError:
            raise
        except Exception:
            pass

        chat = await bot.get_chat(chat_id)
        if chat.username:
            try:
                await assistant.join_chat(chat.username)
                return
            except UserAlreadyParticipant:
                return
            except Exception:
                pass

        try:
            invite_link = chat.invite_link or await bot.export_chat_invite_link(chat_id)
        except ChatAdminRequired:
            raise RuntimeError("Promote the bot with 'Invite Users' admin right so Assistant can join.")
        except Exception as exc:
            raise RuntimeError(f"Could not generate invite link: {exc}")

        try:
            await assistant.join_chat(invite_link)
        except UserAlreadyParticipant:
            return
        except InviteRequestSent:
            try:
                await bot.approve_chat_join_request(chat_id, assistant.id)
            except Exception:
                raise RuntimeError("Approve the Assistant's join request in this group.")
        except Exception as exc:
            raise RuntimeError(f"Assistant could not join group: {exc}")

    async def _send_now_playing(self, chat_id: int, track: Track):
        from dukey.media.artwork import render_now_playing

        old = self.active_msg.pop(chat_id, None)
        if old:
            try:
                await old.delete()
            except Exception:
                pass

        q = self.queues.get(chat_id, [])
        next_title = q[1].title if len(q) > 1 else "Auto-Play Ready"
        cfg = await get_chat_settings(chat_id)
        mode_tag = "VIDEO HD" if track.is_video else "AUDIO HQ"
        img_path = await asyncio.to_thread(
            render_now_playing,
            track.vid,
            track.title,
            track.channel,
            track.duration_str,
            track.requester,
            next_title,
            track.thumb,
            mode_tag,
        )

        caption = card(
            "Now Streaming",
            (
                f"<b>{df('Track')}:</b> <a href='{track.url}'>{track.title[:48]}</a>\n"
                f"<b>{df('Duration')}:</b> <code>{track.duration_str}</code>  •  <b>{df('Mode')}:</b> <code>{mode_tag}</code>\n"
                f"<b>{df('Requested By')}:</b> {track.requester}"
            ),
        )
        markup = player_markup(
            chat_id=chat_id,
            bot_username=bot.username,
            elapsed="0:00",
            total=track.duration_str,
            is_paused=chat_id in self.paused,
            loop_mode=self.loop_mode.get(chat_id, "off"),
            autoplay=cfg.get("autoplay", True),
        )
        try:
            if img_path and os.path.isfile(img_path):
                msg = await bot.send_photo(chat_id, photo=img_path, caption=caption, reply_markup=markup)
            else:
                msg = await bot.send_message(chat_id, text=caption, reply_markup=markup, disable_web_page_preview=True)
            self.active_msg[chat_id] = msg
        except Exception as exc:
            log.warning(f"Failed sending Now Playing card in {chat_id}: {exc}")

    async def play_or_queue(self, chat_id: int, track: Track, force: bool = False) -> tuple[str, int]:
        async with self._lock(chat_id):
            q = self.queues.setdefault(chat_id, [])
            if q and not force:
                if len(q) >= config.QUEUE_LIMIT:
                    raise RuntimeError(f"Queue limit reached ({config.QUEUE_LIMIT} tracks).")
                q.append(track)
                return "queued", len(q) - 1

            await self.ensure_assistant_in_chat(chat_id)
            stream = self._build_stream(track.file_path, track.is_video)
            try:
                await calls.play(chat_id, stream)
            except NoActiveGroupCall:
                raise RuntimeError("No active Voice Chat found in this group. Start a Voice Chat first.")
            except Exception as exc:
                raise RuntimeError(f"Voice Chat stream error: {exc}")

            if force and q:
                q.insert(0, track)
            else:
                self.queues[chat_id] = [track]

            self.paused.discard(chat_id)
            track.started_at = time.time()
            hist = self.history.setdefault(chat_id, [])
            if track.vid not in hist:
                hist.append(track.vid)
                if len(hist) > 25:
                    hist.pop(0)

            asyncio.create_task(record_play(chat_id, track.vid, track.title, track.user_id))
            await self._send_now_playing(chat_id, track)
            return "playing", 0

    async def pause(self, chat_id: int) -> bool:
        if not self.current(chat_id) or chat_id in self.paused:
            return False
        await calls.pause(chat_id)
        self.paused.add(chat_id)
        return True

    async def resume(self, chat_id: int) -> bool:
        if not self.current(chat_id) or chat_id not in self.paused:
            return False
        await calls.resume(chat_id)
        self.paused.discard(chat_id)
        return True

    async def seek(self, chat_id: int, seconds: int) -> Track:
        track = self.current(chat_id)
        if not track:
            raise RuntimeError("Nothing is playing right now.")
        if seconds < 0 or (track.duration_sec and seconds >= track.duration_sec - 5):
            raise RuntimeError("Seek position is outside track duration.")
        stream = self._build_stream(track.file_path, track.is_video, seek_sec=seconds)
        await calls.play(chat_id, stream)
        self.paused.discard(chat_id)
        track.started_at = time.time() - seconds
        return track

    async def shuffle_queue(self, chat_id: int) -> int:
        q = self.queues.get(chat_id, [])
        if len(q) <= 2:
            return 0
        head, tail = q[0], q[1:]
        random.shuffle(tail)
        self.queues[chat_id] = [head] + tail
        return len(tail)

    async def stop(self, chat_id: int):
        async with self._lock(chat_id):
            self.queues.pop(chat_id, None)
            self.paused.discard(chat_id)
            self.loop_mode.pop(chat_id, None)
            old = self.active_msg.pop(chat_id, None)
            if old:
                try:
                    await old.delete()
                except Exception:
                    pass
            try:
                await calls.leave_call(chat_id)
            except Exception:
                pass

    async def skip(self, chat_id: int) -> Optional[Track]:
        return await self._advance(chat_id, manual_skip=True)

    async def _advance(self, chat_id: int, manual_skip: bool = False) -> Optional[Track]:
        from dukey.media.youtube import yt_engine

        async with self._lock(chat_id):
            q = self.queues.get(chat_id)
            if not q:
                return None

            finished = q[0]
            mode = self.loop_mode.get(chat_id, "off")

            if not manual_skip and mode == "one":
                next_track = finished
            else:
                q.pop(0)
                if mode == "all":
                    q.append(finished)
                next_track = q[0] if q else None

            if not next_track:
                cfg = await get_chat_settings(chat_id)
                if cfg.get("autoplay", True) and finished.vid and finished.vid != "local":
                    try:
                        picked = await yt_engine.pick_related(
                            finished.title,
                            exclude_ids=set(self.history.get(chat_id, [])),
                        )
                        if picked:
                            dl_path = await yt_engine.download(picked["vid"], is_video=finished.is_video)
                            if dl_path:
                                next_track = Track(
                                    vid=picked["vid"],
                                    title=picked["title"],
                                    channel=picked["channel"],
                                    duration_sec=picked["duration_sec"],
                                    duration_str=picked["duration_str"],
                                    thumb=picked["thumb"],
                                    url=picked["url"],
                                    file_path=dl_path,
                                    requester="♾ Auto-Play",
                                    user_id=bot.id,
                                    is_video=finished.is_video,
                                )
                                self.queues[chat_id] = [next_track]
                    except Exception as exc:
                        log.warning(f"Auto-Play failed in {chat_id}: {exc}")

            if not next_track:
                self.queues.pop(chat_id, None)
                self.paused.discard(chat_id)
                old = self.active_msg.pop(chat_id, None)
                if old:
                    try:
                        await old.delete()
                    except Exception:
                        pass
                try:
                    await calls.leave_call(chat_id)
                except Exception:
                    pass
                return None

            # Ensure file exists (re-download if sweeper removed an old queued file)
            if not os.path.isfile(next_track.file_path) and next_track.vid != "local":
                dl_path = await yt_engine.download(next_track.vid, is_video=next_track.is_video)
                if not dl_path:
                    self.queues.pop(chat_id, None)
                    try:
                        await calls.leave_call(chat_id)
                    except Exception:
                        pass
                    return None
                next_track.file_path = dl_path

            stream = self._build_stream(next_track.file_path, next_track.is_video)
            await calls.play(chat_id, stream)
            self.paused.discard(chat_id)
            next_track.started_at = time.time()
            hist = self.history.setdefault(chat_id, [])
            if next_track.vid not in hist:
                hist.append(next_track.vid)
                if len(hist) > 25:
                    hist.pop(0)
            await self._send_now_playing(chat_id, next_track)
            return next_track

    def register_handlers(self):
        @calls.on_update(fl.stream_end())
        async def _on_stream_end(_, update: StreamEnded):
            await self._advance(update.chat_id, manual_skip=False)

        @calls.on_update(fl.chat_update(ChatUpdate.Status.KICKED | ChatUpdate.Status.LEFT_GROUP | ChatUpdate.Status.CLOSED_VOICE_CHAT))
        async def _on_chat_closed(_, update: ChatUpdate):
            self.queues.pop(update.chat_id, None)
            self.paused.discard(update.chat_id)
            self.loop_mode.pop(update.chat_id, None)


vc = VoiceEngine()


async def heroku_memory_sweeper():
    """Keep 512MB Heroku dynos clean by sweeping old downloads/cache every 15 min."""
    while True:
        await asyncio.sleep(900)
        try:
            now = time.time()
            active_files = {
                t.file_path
                for q in vc.queues.values()
                for t in q
                if t.file_path
            }
            for folder, max_age in (("cache", 600), ("downloads", 900)):
                if not os.path.isdir(folder):
                    continue
                for fn in os.listdir(folder):
                    path = os.path.join(folder, fn)
                    if path in active_files or os.path.abspath(path) in active_files:
                        continue
                    try:
                        if os.path.isfile(path) and (now - os.path.getmtime(path)) > max_age:
                            os.remove(path)
                    except OSError:
                        pass
            gc.collect()
        except Exception as exc:
            log.warning(f"Sweeper warning: {exc}")
