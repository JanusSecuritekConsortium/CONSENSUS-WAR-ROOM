"""Sort emails by fixed rules and write the report. Every email read is in the report: listed, or under Unsorted."""
from __future__ import annotations

from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

UNSORTED = 'Unsorted'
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


def counts(emails: list[dict]) -> str:
    spam = sum(1 for e in emails if e['spam'])
    return f'{len(emails)} email{"" if len(emails) == 1 else "s"}: {len(emails) - spam} in the inbox, {spam} in spam'


def build(emails: list[dict], settings: dict, since: datetime, now: datetime, *, unchecked: datetime | None = None) -> dict:
    """The email. `unchecked` is where the period should have started when it was cut short at the longest one."""
    groups = sort(emails, settings['rules'])
    day = now.astimezone(TZ).toordinal()
    period = f'{since.astimezone(TZ):%d/%m/%Y %H:%M} to {now.astimezone(TZ):%d/%m/%Y %H:%M}'
    mailbox = settings['account']['username']
    opening, closing = OPENINGS[day % len(OPENINGS)], CLOSINGS[day % len(CLOSINGS)]
    note = 'Sorted by sender only. The emails were not opened. Subjects are copied exactly, and dates are when each email arrived.'
    text = [opening, '', f'{mailbox}, {period}', counts(emails), '']
    page = [f'<p><em>{escape(opening)}</em></p>', f'<p><strong>{escape(mailbox)}</strong>, {period}<br>{counts(emails)}</p>']
    if unchecked:
        gap = f'Email from {unchecked.astimezone(TZ):%d/%m/%Y} to {since.astimezone(TZ):%d/%m/%Y} was not checked.'
        text += [gap, '']
        page.append(f'<p><strong>{gap}</strong></p>')
    cell = 'style="border:1px solid #ccc;padding:6px;text-align:left;vertical-align:top"'
    for name, advice, found in groups:
        text.append(f'{name.upper()} ({len(found)}) - {advice}' if advice else f'{name.upper()} ({len(found)})')
        page.append(f'<h3>{escape(name)} ({len(found)})</h3>' + (f'<p>{escape(advice)}</p>' if advice else ''))
        page.append('<table style="border-collapse:collapse"><tr>'
                    + ''.join(f'<th {cell}>{h}</th>' for h in ('Date', 'From', 'Subject')) + '</tr>')
        for email in found:
            when = datetime.fromisoformat(email['date']).astimezone(TZ).strftime('%d/%m/%Y %H:%M')
            sender = f'{email["name"]} <{email["address"]}>' if email['name'] and email['address'] else (
                email['address'] or email['name'] or '(no sender)')
            subject = email['subject'] or '(no subject)'
            text.append(f'- {when} | {sender} | {subject}' + (f' [{SPAM_NOTE}]' if email['spam'] else ''))
            flag = f'<br><strong>{SPAM_NOTE}</strong>' if email['spam'] else ''
            page.append('<tr>' + ''.join(f'<td {cell}>{value}</td>' for value in
                                         (when, escape(sender), escape(subject) + flag)) + '</tr>')
        text.append('')
        page.append('</table>')
    if not groups:
        text += ['No new email in this period.', '']
        page.append('<p>No new email in this period.</p>')
    signature = settings.get('signature', 'Aurelius')
    text += [note, '', closing, '', signature]
    page.append(f'<p>{note}</p><p><em>{escape(closing)}</em></p><p>{escape(signature)}</p>')
    first = groups[0] if groups else None
    title = f'{len(emails)} new' if emails else 'nothing new'
    if first and first[0] != UNSORTED:
        title += f', {len(first[2])} from {first[0]}'
    return {'from': settings['sender'], 'to': list(settings['recipients']), 'subject': f'{mailbox}: {title}',
            'text': '\n'.join(text) + '\n', 'html': '<!doctype html><meta charset="utf-8">\n' + '\n'.join(page) + '\n'}


def warning(settings: dict, reason: str) -> dict:
    mailbox, signature = settings['account']['username'], settings.get('signature', 'Aurelius')
    lines = [f'{mailbox} could not be read in full today, so there is no list: {reason}.',
             'Please look at that mailbox yourself. The next report will also cover this period.']
    return {'from': settings['sender'], 'to': list(settings['recipients']), 'subject': f'{mailbox}: NOT CHECKED',
            'text': '\n'.join(lines) + f'\n\n{signature}\n',
            'html': '<!doctype html><meta charset="utf-8">\n' + ''.join(f'<p>{escape(x)}</p>\n' for x in (*lines, signature))}
