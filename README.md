# DUKEY MUSIC v4.0 — EGO NETWORKS

100% original, from-scratch Telegram Voice & Video Music Engine built on **Kurigram 2.2.19** + **PyTgCalls 2.2.0** + **Motor (MongoDB)** + **Pillow**.

## Required Heroku Config Vars
- `API_ID`
- `API_HASH`
- `BOT_TOKEN`
- `MONGO_DB_URI`
- `STRING_SESSION` (Pyrogram v2 / Kurigram)
- `OWNER_ID`
- `LOGGER_ID`

## Optional Config Vars
- `BOT_NAME` (default: `DUKEY MUSIC`)
- `YOUTUBE_DATA_API_KEY` (Free Google YouTube Data API v3 key)
- `YTPROXY_URL` & `YT_API_KEY` (Optional YouTube audio proxy)
- `COOKIES_CONTENT` (Optional raw/base64 Netscape `cookies.txt` — or upload live via `/setcookies` in DM)
- `SUPPORT_CHANNEL`, `SUPPORT_CHAT`, `FSUB_CHANNEL`

## Highlights
- Executive minimal DUKEY Mixed Font (`𝐀..𝐙` + `ᴀ..ᴢ`) & Bot API 9.4 colored buttons
- Dark obsidian glass `1280x720` Now-Playing card generator
- Owner-only `/owner` live Control Center + `/setcookies` live YouTube cookie uploader
- Universal HD Auto-Link Downloader (`/dl`, `/song`, `/autodl`) + Inline Search + Auto-Play
- Built-in 15-min RAM/disk sweeper for 512MB Heroku dynos
