"""The news as an email to the report's recipients, once in the morning and once in the afternoon.

It carries Lumo's own English brief for that part of the day (owner, 26 Dec 2026), from the one exact file name
`lumo_brief.english` accepts. Without that file it carries public headlines, fetched again from the news feeds. The
Telegram briefings, the shared-folder excerpts, the calendar, personal mail and tasks are never read here, so none of
that can reach a colleague.
"""
from __future__ import annotations

from datetime import datetime, time, timezone
import json
import re

from integrations.msty.personal import store
from integrations.msty.personal.actions import smtp_connection

from . import layout, sender, settings
from .report import TZ

# A PC that wakes late never sends old news.
WINDOWS = {'morning': (time(8, 0), time(12, 0)), 'afternoon': (time(17, 30), time(20, 30))}
LUMO_NOTE = ('Written by Lumo, an AI assistant, from public web sources. Not checked by a person: '
             'confirm anything important at the source.')


def headlines(now: datetime) -> str:
    from integrations.msty.personal.digest import news_digest
    from integrations.msty.personal.publication import news_section
    return news_digest(news_section(now))


def lumo(now: datetime, part: str) -> str:
    from integrations.msty.personal import lumo_brief, publication
    return lumo_brief.english(publication.VAULT, now, part)


def part_of(now: datetime) -> str:
    """The part of the day whose sending hours include this moment, or ''."""
    local = now.astimezone(TZ).time()
    return next((part for part, (start, end) in WINDOWS.items() if start <= local < end), '')


def finished(chosen: dict, now: datetime, part: str, text: str, blocks: list[str], note: str) -> dict:
    signature, day = chosen.get('signature', 'Aurelius'), f'{now.astimezone(TZ):%d/%m/%Y}'
    return {'from': chosen['sender'], 'to': list(chosen['recipients']),
            'subject': f'{part.capitalize()} news, {day}', 'text': f'{text}\n\n{signature}\n',
            'html': layout.page(f'{part.capitalize()} News', day, blocks, note=note, signature=signature,
                                organisation=chosen.get('organisation', ''))}


def build_lumo(text: str, chosen: dict, now: datetime, part: str) -> dict:
    return finished(chosen, now, part, f'{text}\n\n{LUMO_NOTE}', layout.markdown(text), LUMO_NOTE)


def build(text: str, chosen: dict, now: datetime, part: str = 'afternoon') -> dict:
    """The headlines, for a day without Lumo's brief."""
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
    return finished(chosen, now, part, text, page, note)


def compose(chosen: dict, now: datetime, part: str, fetch=headlines) -> dict:
    text = lumo(now, part)
    return build_lumo(text, chosen, now, part) if text else build(fetch(now), chosen, now, part)


def state_path():
    return store.ROOT / 'info-mail-news-state.json'


def load_state() -> dict:
    """The last day each part was sent."""
    try:
        state = json.loads(state_path().read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    if 'sent_on' in state:  # before 10.48.0 there was only the evening email
        state = {'afternoon': state['sent_on']}
    return state


def daily(now: datetime | None = None, *, connect=smtp_connection, fetch=headlines) -> str:
    chosen = settings.load()
    if chosen.get('news') is not True:
        return 'off'
    now = now or datetime.now(timezone.utc)
    part, today, state = part_of(now), now.astimezone(TZ).date().isoformat(), load_state()
    if not part:
        return 'outside window'
    if state.get(part) == today:
        return 'already sent today'
    refused = sender.deliver(compose(chosen, now, part, fetch), chosen, chosen['recipients'], connect=connect)
    temp = state_path().with_suffix('.tmp')
    temp.write_text(json.dumps({**state, part: today}) + '\n', encoding='utf-8')
    temp.replace(state_path())
    return f'sent, but {len(refused)} recipient(s) were refused' if refused else 'sent'
