"""Sort emails by fixed rules and write the report. Every email read is in the report: listed, or under Unsorted."""
from __future__ import annotations

from datetime import datetime, timedelta
import re
from zoneinfo import ZoneInfo

from . import layout

UNSORTED = 'Unsorted'
PARTIAL = 'This copy does not cover every section of the mailbox.'
UNSORTED_ADVICE = 'No rule covers this sender: check it'
SPAM_NOTE = 'Was in spam: check the sender is genuine'
TZ = ZoneInfo('Europe/Madrid')
OPENINGS = (
    'Here, in the quiet undergrowth of the shared inbox, life has been stirring.',
    'As dawn breaks over the shared inbox, a few new arrivals step into the light.',
    'Few venture this deep into the shared inbox. Those who do are rewarded.',
)
CLOSINGS = (
    'And so the inbox settles once more. For now.',
    'The herd moves on, and the inbox returns to its delicate balance.',
    'Tomorrow, the great migration of email begins again.',
)


def matches(address: str, sender: str) -> bool:
    address, sender = address.casefold(), sender.casefold().strip()
    if '@' in sender.lstrip('@'):
        return address == sender
    domain, sender = address.rpartition('@')[2], sender.lstrip('@.')
    return domain == sender or domain.endswith('.' + sender)


def sort(emails: list[dict], rules: list[dict]) -> list[tuple[str, str, list[dict]]]:
    groups = {rule['name']: (rule.get('advice', ''), []) for rule in rules}
    groups.setdefault(UNSORTED, (UNSORTED_ADVICE, []))
    for email in sorted(emails, key=lambda e: datetime.fromisoformat(e['date']), reverse=True):
        rule = next((r for r in rules if any(matches(email['address'], s) for s in r['senders'])), None)
        groups[rule['name'] if rule else UNSORTED][1].append(email)
    result = [(name, advice, found) for name, (advice, found) in groups.items() if found]
    if sum(len(found) for _, _, found in result) != len(emails):
        raise RuntimeError('The report does not account for every email')
    return result


def visible(groups: list[tuple[str, str, list[dict]]], hide: dict | None) -> list[tuple[str, str, list[dict]]]:
    """The groups without the hidden sections, and without any email whose sender or subject has a hidden word."""
    sections, words = (hide or {}).get('sections', []), [w.casefold() for w in (hide or {}).get('words', [])]
    shown = [(name, advice, [e for e in found if not any(
        word in ' '.join((e['name'], e['address'], e['subject'])).casefold() for word in words)])
        for name, advice, found in groups if name not in sections]
    return [group for group in shown if group[2]]


def counts(emails: list[dict]) -> str:
    spam = sum(1 for e in emails if e['spam'])
    return f'{len(emails)} email{"" if len(emails) == 1 else "s"}: {len(emails) - spam} in the inbox, {spam} in spam'


def covered(since: datetime, now: datetime) -> str:
    """The day the report is about: a morning report is about the day before."""
    first = since.astimezone(TZ).date()
    last = max(first, now.astimezone(TZ).date() - timedelta(days=1))
    return f'{first.day} {first:%B}' + (f' to {last.day} {last:%B}' if last > first else '')


def headline(groups: list[tuple[str, str, list[dict]]]) -> str:
    """What matters most, in the order of the rules. A subject found in spam, or from an unknown sender, is never quoted."""
    known = [(name, found) for name, _, found in groups if name != UNSORTED]
    others = sum(len(found) for name, _, found in groups if name == UNSORTED)
    lead = next(((name, found, e) for name, found in known for e in found if not e['spam'] and e['subject'].strip()), None)
    parts = []
    if lead:
        name, found, email = lead
        subject = ' '.join(email['subject'].split())
        subject = re.sub(r'^\[[A-Z]{2}\] (?=.)', '', subject)  # a country tag some mail servers add
        subject = subject if len(subject) <= 60 else subject[:59].rstrip() + '…'
        parts.append(f'{name} - {subject}' + (f' (+{len(found) - 1} more)' if len(found) > 1 else ''))
    parts += [f'{name} ({len(found)})' for name, found in known if not lead or name != lead[0]]
    if parts:
        return ', '.join(parts)
    return f'{others} from other senders' if others else 'no new email'


def build(emails: list[dict], settings: dict, since: datetime, now: datetime, *, unchecked: datetime | None = None,
          hide: dict | None = None) -> dict:
    """The email. `unchecked` is where the period should have started when it was cut short at the longest one.
    `hide` is what this copy leaves out; the copy always says that it is partial, whether or not anything was left out."""
    hide = hide or {'sections': [], 'words': []}
    partial = bool(hide['sections'] or hide['words'])
    groups = visible(sort(emails, settings['rules']), hide)
    emails = [email for _, _, found in groups for email in found]
    day = now.astimezone(TZ).toordinal()
    period = f'{since.astimezone(TZ):%d/%m/%Y %H:%M} to {now.astimezone(TZ):%d/%m/%Y %H:%M}'
    mailbox = settings['account']['username']
    opening, closing = OPENINGS[day % len(OPENINGS)], CLOSINGS[day % len(CLOSINGS)]
    note = 'Sorted by sender only. The emails were not opened. Subjects are copied exactly, and dates are when each email arrived.'
    note += ' ' + PARTIAL if partial else ''
    text = [opening, '', f'{mailbox}, {period}', counts(emails), '']
    page = [layout.paragraph(opening, color=layout.GREY, italic=True), layout.paragraph(counts(emails), bold=True)]
    if unchecked:
        gap = f'Email from {unchecked.astimezone(TZ):%d/%m/%Y} to {since.astimezone(TZ):%d/%m/%Y} was not checked.'
        text += [gap, '']
        page.append(layout.paragraph(gap, color=layout.ALERT, bold=True))
    for name, advice, found in groups:
        text.append(f'{name.upper()} ({len(found)}) - {advice}' if advice else f'{name.upper()} ({len(found)})')
        page.append(layout.heading(f'{name} ({len(found)})', advice))
        for email in found:
            when = datetime.fromisoformat(email['date']).astimezone(TZ).strftime('%d/%m/%Y %H:%M')
            sender = f'{email["name"]} <{email["address"]}>' if email['name'] and email['address'] else (
                email['address'] or email['name'] or '(no sender)')
            subject = email['subject'] or '(no subject)'
            text.append(f'- {when} | {sender} | {subject}' + (f' [{SPAM_NOTE}]' if email['spam'] else ''))
            page.append(layout.entry(subject, f'{sender} · {when}', alert=SPAM_NOTE if email['spam'] else ''))
        text.append('')
    if not groups:
        text += ['No new email in this period.', '']
        page.append(layout.paragraph('No new email in this period.'))
    signature = settings.get('signature', 'Aurelius')
    text += [note, '', closing, '', signature]
    page.append('<div style="height:22px"></div>' + layout.paragraph(closing, color=layout.GREY, italic=True))
    title = f'Summary of {covered(since, now)}'
    return {'from': settings['sender'], 'to': list(settings['recipients']), 'hide': hide, 'subject': f'{title}: {headline(groups)}',
            'text': '\n'.join(text) + '\n',
            'html': layout.page(title, f'{mailbox} · {period}', page, note=note, signature=signature,
                                organisation=settings.get('organisation', ''))}


def warning(settings: dict, reason: str) -> dict:
    mailbox, signature = settings['account']['username'], settings.get('signature', 'Aurelius')
    lines = [f'{mailbox} could not be read in full today, so there is no list: {reason}.',
             'Please look at that mailbox yourself. The next report will also cover this period.']
    return {'from': settings['sender'], 'to': list(settings['recipients']), 'subject': f'{mailbox}: NOT CHECKED',
            'text': '\n'.join(lines) + f'\n\n{signature}\n',
            'html': layout.page('Shared Mailbox Report', f'{mailbox} · not checked',
                                [layout.paragraph(lines[0], color=layout.ALERT, bold=True), layout.paragraph(lines[1])],
                                note='No list was made today.', signature=signature,
                                organisation=settings.get('organisation', ''))}
