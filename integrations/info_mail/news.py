"""The evening news as an email to the report's recipients, once a day.

Only public headlines go in: they are fetched again from the news feeds. The Telegram briefings, the shared-folder
excerpts, the calendar, personal mail and tasks are never read here, so none of that can reach a colleague.
"""
from __future__ import annotations

from datetime import datetime, time, timezone
import json
import re

from integrations.msty.personal import store
from integrations.msty.personal.actions import smtp_connection

from . import layout, sender, settings
from .report import TZ

WINDOW = (time(17, 30), time(20, 30))  # a PC that wakes late never sends old news


def headlines(now: datetime) -> str:
    from integrations.msty.personal.digest import news_digest
    from integrations.msty.personal.publication import news_section
    return news_digest(news_section(now))


def build(text: str, chosen: dict, now: datetime) -> dict:
    signature = chosen.get('signature', 'Aurelius')
    page, note = [], ''
    for block in text.split('\n\n')[1:]:  # the first block is the title
        first, _, link = block.partition('\n')
        story = re.fullmatch(r'- (.+? · \d\d/\d\d \d\d:\d\d): (.+)', first)
        if story:
            page.append(layout.entry(story[2], story[1], link=link.strip()))
        elif first.startswith('Sources linked'):
            note = first
        else:
            page.append(layout.paragraph(block))
    day = f'{now.astimezone(TZ):%d/%m/%Y}'
    return {'from': chosen['sender'], 'to': list(chosen['recipients']),
            'subject': f'Evening news, {day}', 'text': f'{text}\n\n{signature}\n',
            'html': layout.page('Evening News', day, page, note=note, signature=signature,
                                organisation=chosen.get('organisation', ''))}


def state_path():
    return store.ROOT / 'info-mail-news-state.json'


def sent_on() -> str:
    try:
        return json.loads(state_path().read_text(encoding='utf-8')).get('sent_on', '')
    except FileNotFoundError:
        return ''


def daily(now: datetime | None = None, *, connect=smtp_connection, fetch=headlines) -> str:
    chosen = settings.load()
    if chosen.get('news') is not True:
        return 'off'
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(TZ)
    if not WINDOW[0] <= local.time() < WINDOW[1]:
        return 'outside window'
    if sent_on() == local.date().isoformat():
        return 'already sent today'
    refused = sender.deliver(build(fetch(now), chosen, now), chosen, chosen['recipients'], connect=connect)
    temp = state_path().with_suffix('.tmp')
    temp.write_text(json.dumps({'sent_on': local.date().isoformat()}) + '\n', encoding='utf-8')
    temp.replace(state_path())
    return f'sent, but {len(refused)} recipient(s) were refused' if refused else 'sent'
