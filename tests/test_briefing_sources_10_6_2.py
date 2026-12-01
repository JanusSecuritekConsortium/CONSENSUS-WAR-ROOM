"""10.6.2: AURELIUS's briefing sources (owner, 1 Dec 2026: "Fix both").

The owner's calendar feed passed 2,000,000 bytes on 27 Nov and was missing from every morning briefing since, shown
only as "Unavailable". Calendars now have their own 20 MB limit and a warning near it; an unavailable source says why
in safe words and is flagged when the previous briefing could not read it either. Mail over 2 MB, skipped whole every
day before, is listed by sender and subject. Example data only.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import json
from unittest.mock import MagicMock, patch

import pytest

from integrations.msty.personal import connectors as c
from integrations.msty.personal import store
from integrations.msty.personal.digest import personal_digest
from integrations.msty.personal.review import previously_unavailable

NOW = datetime(2026, 12, 1, 5, 5, tzinfo=timezone.utc)


def big_calendar(path, size=2_100_000):
    start = (NOW + timedelta(days=1)).strftime('%Y%m%dT100000Z')
    end = (NOW + timedelta(days=1)).strftime('%Y%m%dT110000Z')
    filler = ''.join(f'BEGIN:VEVENT\r\nUID:old-{n}@example.org\r\nDTSTART:20200101T100000Z\r\nDTEND:20200101T110000Z\r\n'
                     f'SUMMARY:Old example event {n} {"x" * 120}\r\nEND:VEVENT\r\n' for n in range(size // 220))
    path.write_bytes(('BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Example//EN\r\n' + filler +
                      f'BEGIN:VEVENT\r\nUID:soon@example.org\r\nDTSTART:{start}\r\nDTEND:{end}\r\nSUMMARY:Example meeting\r\n'
                      'END:VEVENT\r\nEND:VCALENDAR\r\n').encode('utf-8'))
    assert path.stat().st_size > 2_000_000
    return path


def test_a_calendar_over_the_old_2_mb_limit_is_read(tmp_path):
    path = big_calendar(tmp_path / 'calendar.ics')
    result = c.calendar_events({'id': 'cal', 'path': str(path)}, NOW, mode='morning')
    assert [event['title'] for event in result['events']] == ['Example meeting']
    assert not any('near the' in warning for warning in result['warnings'])


def test_a_calendar_near_or_over_its_limit_says_so(tmp_path, monkeypatch):
    path = big_calendar(tmp_path / 'calendar.ics')
    monkeypatch.setattr(c, 'CALENDAR_WARN_BYTES', 1_000_000)
    warnings = c.calendar_events({'id': 'cal', 'path': str(path)}, NOW, mode='morning')['warnings']
    assert any(warning.startswith('Calendar is 2.4 MB, near the 20 MB limit') for warning in warnings)
    monkeypatch.setattr(c, 'CALENDAR_MAX_BYTES', 2_000_000)
    with pytest.raises(c.SourceProblem, match='larger than the 2 MB limit'):
        c.calendar_events({'id': 'cal', 'path': str(path)}, NOW, mode='morning')


def test_an_unavailable_source_records_why_in_safe_words(tmp_path, monkeypatch):
    path = big_calendar(tmp_path / 'calendar.ics')
    monkeypatch.setattr(c, 'CALENDAR_MAX_BYTES', 2_000_000)
    config = store.defaults()
    calendar = next(a for a in config['accounts'] if a['id'] == 'proton-calendar')
    calendar.update(enabled=True, path=str(path))
    result = next(r for r in c.collect(config, NOW, mode='weekly') if r['id'] == 'proton-calendar')
    assert result['status'] == 'unavailable' and result['reason'] == 'calendar export larger than the 2 MB limit'
    assert c.public_reason(RuntimeError('https://calendar.example/secret-token')) == 'read failed (RuntimeError)'
    assert c.public_reason(FileNotFoundError('G:/private/path.ics')) == 'file not found'
    assert c.public_reason(TimeoutError('server said something')) == 'the source did not answer in time'


def test_the_digest_says_why_and_flags_a_source_missing_twice():
    sources = [{'id': 'proton-calendar', 'label': 'Proton Calendar', 'group': 'personal', 'kind': 'calendar',
                'status': 'unavailable', 'reason': 'calendar larger than the 20 MB limit'}]
    text = personal_digest(sources, NOW, tasks=[], repeated={'proton-calendar'})
    assert ('Unavailable: Proton Calendar (calendar larger than the 20 MB limit; also in the previous briefing; '
            'needs checking)') in text
    assert 'Unavailable: Proton Calendar (calendar larger than the 20 MB limit)' in personal_digest(sources, NOW, tasks=[])


def test_the_previous_briefing_of_the_same_kind_is_checked(tmp_path):
    deliveries = tmp_path / 'Deliveries'
    deliveries.mkdir()
    (deliveries / '2026-11-28-morning.json').write_text(json.dumps({'coverage': [{'id': 'gmail', 'status': 'unavailable'}]}))
    (deliveries / '2026-11-30-morning.json').write_text(json.dumps(
        {'coverage': [{'id': 'proton-calendar', 'status': 'unavailable'}, {'id': 'gmail', 'status': 'ok'}]}))
    (deliveries / '2026-11-30-morning.choice.json').write_text(json.dumps({'status': 'delivered'}))
    (deliveries / '2026-12-01-morning.json').write_text(json.dumps({'coverage': [{'id': 'icloud', 'status': 'unavailable'}]}))
    (deliveries / '2026-11-30-evening.json').write_text(json.dumps({'coverage': [{'id': 'work', 'status': 'unavailable'}]}))
    assert previously_unavailable(tmp_path, 'morning', NOW) == {'proton-calendar'}
    assert previously_unavailable(tmp_path / 'nowhere', 'morning', NOW) == set()


def test_a_large_message_is_listed_by_sender_and_subject():
    message = EmailMessage()
    message['From'] = 'sender@example.org'
    message['Subject'] = 'Example invoice with attachments'
    message['Date'] = 'Mon, 30 Nov 2026 12:00:00 +0000'
    message['Message-ID'] = '<large@example.org>'
    message.set_content('Body that must not be fetched.')
    headers = message.as_bytes().split(b'\n\n')[0] + b'\n\n'
    client = MagicMock()
    client.__enter__.return_value = client
    client.list.return_value = ('OK', [b'(\\Sent) "/" "Sent"'])
    client.select.return_value = ('OK', [b'1'])
    client.response.return_value = ('UIDVALIDITY', [b'8'])
    fetched = []

    def uid(action, *args):
        if action == 'search':
            return 'OK', [b'1']
        fetched.append(args[1])
        if args[1] == '(RFC822.SIZE)':
            return 'OK', [b'1 (RFC822.SIZE 9000000)']
        assert args[1] == '(BODY.PEEK[HEADER])'  # never the 9 MB message itself
        return 'OK', [(b'1 BODY[HEADER]', headers)]
    client.uid.side_effect = uid
    account = next(a for a in store.defaults()['accounts'] if a['id'] == 'work')
    with patch.object(c, 'secret_read', return_value={'password': 'test-only'}), patch.object(c.imaplib, 'IMAP4_SSL', return_value=client):
        result = c.imap_mail(account, NOW)
    inbox = [m for m in result['messages'] if m['direction'] == 'inbox']
    assert inbox[0]['subject'] == 'Example invoice with attachments' and inbox[0]['from'] == 'sender@example.org'
    assert inbox[0]['body'] == '' and inbox[0]['large'] is True
    assert 'A message was skipped (size/metadata limit)' not in result['warnings']
    assert any(w.startswith('Messages over 2 MB are listed by sender and subject only') for w in result['warnings'])
