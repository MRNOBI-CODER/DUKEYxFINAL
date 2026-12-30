"""DUKEY MUSIC v4.0 — Instant Inline YouTube Search."""
from pyrogram.types import (
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
)

from dukey.core.buttons import btn
from dukey.core.clients import bot
from dukey.core.fonts import card, df
from dukey.media.youtube import yt_engine


@bot.on_inline_query()
async def inline_search(_, query: InlineQuery):
    q = (query.query or "").strip()
    if not q:
        await query.answer(
            [
                InlineQueryResultArticle(
                    title="DUKEY MUSIC • Instant Search",
                    description="Type any song name or YouTube URL...",
                    input_message_content=InputTextMessageContent(
                        card("DUKEY Inline", df(f"Type @{bot.username} followed by any song name."))
                    ),
                )
            ],
            cache_time=10,
        )
        return

    items = await yt_engine.search(q, limit=8)
    results = []
    for item in items:
        results.append(
            InlineQueryResultArticle(
                title=item["title"][:64],
                description=f"{item['channel']}  •  {item['duration_str']}",
                thumb_url=item["thumb"],
                input_message_content=InputTextMessageContent(
                    card(
                        "DUKEY Track",
                        (
                            f"<b>{df('Title')}:</b> <a href='{item['url']}'>{item['title'][:52]}</a>\n"
                            f"<b>{df('Channel')}:</b> {item['channel']}\n"
                            f"<b>{df('Duration')}:</b> <code>{item['duration_str']}</code>\n\n"
                            f"<code>/play {item['url']}</code>"
                        ),
                    ),
                    disable_web_page_preview=False,
                ),
                reply_markup=InlineKeyboardMarkup(
                    [[btn(df("Open on YouTube"), url=item["url"], style="primary")]]
                ),
            )
        )
    await query.answer(results, cache_time=60)
