"""Offline tests for the shared-mailbox check: a fake mailbox, a temporary private folder, no network."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import smtplib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrations.info_mail import news, reader, report, sender, settings
from integrations.msty.personal import store

NOW = datetime(2026, 12, 23, 20, 0, tzinfo=timezone.utc)


def email(address, subject='Hello', spam=False, date='2026-12-23T10:00:00+00:00', name='Someone'):
    return {'id': subject, 'folder': 'Junk' if spam else 'INBOX', 'spam': spam, 'date': date,
            'name': name, 'address': address, 'subject': subject}


class FakeMailbox:
    """Answers like an IMAP server and records every command, so a test can prove nothing was changed."""

    def __init__(self, mail, listing=None, broken=None, date_last=False, numbers=None):
        self.numbers = numbers  # folder -> (UIDVALIDITY, UIDNEXT); a server may announce none
        self.mail, self.broken, self.date_last, self.calls, self.folder = mail, broken, date_last, [], None
        self.listing = listing or [b'(\\HasNoChildren) "." INBOX', b'(\\HasNoChildren \\Junk) "." "Junk"']

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def list(self):
        return 'OK', self.listing

    def select(self, name, readonly=False):
        self.calls.append(('select', readonly))
        self.folder = name.strip('"')
        return 'OK', [b'1']

    def response(self, code):
        numbers = (self.numbers or {}).get(self.folder)
        return code, [str(numbers[code == 'UIDNEXT']).encode() if numbers else None]

    def uid(self, command, *args):
        self.calls.append((command, args[-1]))
        if command == 'search':
            uids = sorted(self.mail.get(self.folder, {}), key=int)
            if args[1] == 'UID':  # like a real server, N:* always gives the last message
                uids = [u for u in uids if int(u) >= int(args[2].split(':')[0])] or uids[-1:]
            return 'OK', [b' '.join(uids)]
        if args[0] == self.broken:
            return 'NO', [None]
        when, head = self.mail[self.folder][args[0]]
        stamp = b'INTERNALDATE "' + when + b'"'
        if self.date_last:
            return 'OK', [(b'1 (UID 1 BODY[HEADER.FIELDS (FROM SUBJECT)] {9}', head), b' ' + stamp + b')']
        return 'OK', [(b'1 (UID 1 ' + stamp + b' BODY[HEADER.FIELDS (FROM SUBJECT)] {9}', head), b')']


MAIL = {
    'INBOX': {b'1': (b'23-Dec-2026 09:00:00 +0000', b'From: Office <noreply@companieshouse.gov.uk>\r\nSubject: File now\r\n\r\n'),
              b'2': (b'20-Dec-2026 09:00:00 +0000', b'From: old@example.com\r\nSubject: Old\r\n\r\n')},
    'Junk': {b'7': (b'23-Dec-2026 10:00:00 +0100',
                    b'From: =?utf-8?q?Jos=C3=A9?= <jose@example.com>\r\nSubject: =?utf-8?q?Petici=C3=B3n?=\r\n =?utf-8?q?_nueva?=\r\n\r\n')},
}


class ReaderTests(unittest.TestCase):
    def read(self, box):
        return reader.read({'username': 'info@example.com'}, NOW - timedelta(days=1), client=box)

    def test_reads_inbox_and_spam_without_changing_anything(self):
        box = FakeMailbox(MAIL)
        found = self.read(box)
        self.assertEqual([(e['subject'], e['spam']) for e in found], [('File now', False), ('Petición nueva', True)])
        self.assertEqual((found[1]['name'], found[1]['address']), ('José', 'jose@example.com'))
        self.assertTrue(all(readonly for command, readonly in box.calls if command == 'select'))
        self.assertEqual({command for command, _ in box.calls}, {'select', 'search', 'fetch'})
        self.assertTrue(all('PEEK' in fields for command, fields in box.calls if command == 'fetch'))

    def test_arrival_time_may_come_after_the_header(self):
        self.assertEqual(self.read(FakeMailbox(MAIL, date_last=True)), self.read(FakeMailbox(MAIL)))

    def test_an_unreadable_email_stops_the_report(self):
        with self.assertRaises(reader.Incomplete):
            self.read(FakeMailbox(MAIL, broken=b'7'))

    def test_a_missing_spam_folder_stops_the_report(self):
        with self.assertRaises(reader.Incomplete):
            self.read(FakeMailbox(MAIL, listing=[b'(\\HasNoChildren) "." INBOX']))


def arrived(when, subject):
    return f'{when:%d-%b-%Y %H:%M:%S} +0000'.encode(), f'From: a@example.org\r\nSubject: {subject}\r\n\r\n'.encode()


class PeriodTests(unittest.TestCase):
    """Each email is in exactly one report (10.42.0)."""

    def read(self, inbox, since, until=None, numbers=(5, 100), **options):
        box = FakeMailbox({'INBOX': inbox}, numbers={'INBOX': numbers, 'Junk': (1, 1)} if numbers else None)
        seen = {}
        found = reader.read({'username': 'info@example.com'}, since, until, client=box, seen=seen, **options)
        return [e['subject'] for e in found], seen, found

    def test_by_time_an_email_belongs_to_one_period(self):
        second = timedelta(seconds=1)
        inbox = {b'1': arrived(NOW - second, 'before'), b'2': arrived(NOW, 'at'), b'3': arrived(NOW + second, 'after')}
        self.assertEqual(self.read(inbox, NOW - timedelta(days=1), NOW, None)[:2], (['before'], {}))
        self.assertEqual(self.read(inbox, NOW, NOW + timedelta(days=1), None)[0], ['at', 'after'])

    def test_a_held_back_email_stays_above_the_mark(self):
        inbox = {b'1': arrived(NOW - timedelta(hours=1), 'before'), b'2': arrived(NOW, 'at')}
        first, marks, _ = self.read(inbox, NOW - timedelta(days=1), NOW, (5, 3))
        self.assertEqual((first, marks), (['before'], {'INBOX': {'validity': 5, 'last': 1}, 'Junk': {'validity': 1, 'last': 0}}))
        self.assertEqual(self.read(inbox, NOW, NOW + timedelta(days=1), (5, 3), marks=marks)[0], ['at'])

    def test_an_email_stamped_before_the_last_report_is_not_missed(self):
        marks = {'INBOX': {'validity': 5, 'last': 1}}
        inbox = {b'1': arrived(NOW - timedelta(hours=1), 'known'), b'2': arrived(NOW - timedelta(minutes=2), 'slow clock')}
        until = NOW + timedelta(days=1)
        self.assertEqual(self.read(inbox, NOW, until, (5, 3), marks=marks)[0], ['slow clock'])
        self.assertEqual(self.read(inbox, NOW, until, (6, 3), marks=marks)[0], [])  # renumbered: by time again

    def test_nothing_new_lists_nothing(self):
        marks = {'INBOX': {'validity': 5, 'last': 1}}
        inbox = {b'1': arrived(NOW + timedelta(hours=1), 'known')}
        for following in (2, 9):  # the second: later numbers were used and deleted, so N:* gives an old email
            self.assertEqual(self.read(inbox, NOW, numbers=(5, following), marks=marks)[0], [])

    def test_an_email_arriving_during_the_read_waits_for_the_next_report(self):
        inbox = {b'1': arrived(NOW - timedelta(hours=1), 'before'), b'2': arrived(NOW - timedelta(hours=1), 'during')}
        first, marks, _ = self.read(inbox, NOW - timedelta(days=1), NOW, (5, 2))
        self.assertEqual((first, marks['INBOX']['last']), (['before'], 1))
        self.assertEqual(self.read(inbox, NOW, numbers=(5, 3), marks=marks)[0], ['during'])

    def test_earlier_email_is_added_and_marked(self):
        inbox = {b'1': arrived(NOW - timedelta(days=9), 'old'), b'2': arrived(NOW - timedelta(days=1), 'missed'),
                 b'3': arrived(NOW, 'new')}
        for options in ({'marks': {'INBOX': {'validity': 5, 'last': 2}}}, {}):
            _, _, found = self.read(inbox, NOW, numbers=(5, 4), earlier=NOW - timedelta(days=2), **options)
            self.assertEqual([(e['subject'], e.get('reported', False)) for e in found], [('missed', True), ('new', False)])


class ReportTests(unittest.TestCase):
    def build(self, emails):
        return report.build(emails, settings.EXAMPLE, NOW - timedelta(days=1), NOW)

    def test_domain_rules_cover_subdomains_but_not_lookalikes(self):
        self.assertTrue(report.matches('no.reply@advice.hmrc.gov.uk', 'hmrc.gov.uk'))
        self.assertFalse(report.matches('x@fakehmrc.gov.uk', 'hmrc.gov.uk'))
        self.assertFalse(report.matches('x@hmrc.gov.uk.example.com', 'hmrc.gov.uk'))
        self.assertTrue(report.matches('Site@example.com', 'site@example.com'))
        self.assertFalse(report.matches('other@example.com', 'site@example.com'))

    def test_every_email_is_listed_and_unknown_senders_are_unsorted(self):
        emails = [email('noreply@companieshouse.gov.uk', 'File now'), email('who@example.org', 'Offer', spam=True),
                  email('', 'Nameless')]
        groups = report.sort(emails, settings.EXAMPLE['rules'])
        self.assertEqual([(name, len(found)) for name, _, found in groups], [('Companies House', 1), ('Unsorted', 2)])
        built = self.build(emails)
        for body in (built['text'], built['html']):
            self.assertTrue(all(e['subject'] in body for e in emails))
            self.assertIn('3 emails: 2 in the inbox, 1 in spam', body)
            self.assertEqual(body.count(report.SPAM_NOTE), 1)

    def test_a_subject_cannot_add_markup(self):
        self.assertNotIn('<img', self.build([email('a@example.org', '<img src=x>')])['html'])

    def test_the_title_sums_up_what_matters(self):
        house, other = 'noreply@companieshouse.gov.uk', 'a@example.org'
        since = datetime(2026, 12, 23, 7, tzinfo=timezone.utc)
        def title(emails, days=1):
            return report.build(emails, settings.EXAMPLE, since, since + timedelta(days=days))['subject']
        self.assertEqual(title([email(house, '[GB] File\r\n now'), email(house, 'Older', date='2026-12-23T08:00:00+00:00'),
                                email(other, 'Offer')]),
                         'Summary of 23 December: Companies House - File now (+1 more)')
        self.assertEqual(title([email(house, 'Pay here', spam=True)]), 'Summary of 23 December: Companies House (1)')
        self.assertEqual(title([email(other, 'Offer')]), 'Summary of 23 December: 1 from other senders')
        self.assertEqual(title([], days=3), 'Summary of 23 December to 25 December: no new email')
        self.assertLess(len(title([email(house, 'x' * 500)])), 120)

    def test_a_quiet_day_says_so(self):
        self.assertIn('No new email', self.build([])['text'])


class SettingsTests(unittest.TestCase):
    def test_never_sends_from_the_watched_mailbox(self):
        bad = copy.deepcopy(settings.EXAMPLE)
        bad['sender'] = 'INFO@example.com'
        with self.assertRaises(ValueError):
            settings.check(bad)

    def test_the_mailbox_stays_out_of_the_shared_account_list(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(store, 'ROOT', Path(folder)), \
                patch.object(store, 'CONFIG', Path(folder) / 'accounts.json'):
            settings.save(settings.EXAMPLE)
            self.assertEqual(settings.load(), settings.EXAMPLE)
            self.assertNotIn(settings.ACCOUNT_ID, [a['id'] for a in store.load()['accounts']])


class FakeServer:
    def __init__(self):
        self.sent, self.refuses = [], set()

    def __call__(self, account):
        self.account = account
        return self

    def send_message(self, message, from_addr, to_addrs):
        refused = {a: (550, b'mailbox full') for a in to_addrs if a in self.refuses}
        if len(refused) == len(to_addrs):
            raise smtplib.SMTPRecipientsRefused(refused)  # as smtplib does
        self.sent.append((message, from_addr, [a for a in to_addrs if a not in refused]))
        return refused

    def quit(self):
        raise OSError('the server hung up after accepting the email')

    def close(self):
        pass


class SendingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = patch.object(store, 'ROOT', Path(folder.name))
        root.start()
        self.addCleanup(root.stop)
        self.settings = copy.deepcopy(settings.EXAMPLE)
        self.settings.update(daily=True, recipients=['owner@example.com', 'partner@example.com'])
        settings.save(self.settings)
        self.server = FakeServer()

    def daily(self, now, emails=()):
        reads = patch.object(reader, 'read', side_effect=emails) if isinstance(emails, Exception) else \
            patch.object(reader, 'read', return_value=list(emails))
        with reads as read:
            result = sender.daily(now, connect=self.server)
        return result, read

    def test_a_test_goes_to_one_listed_person_and_changes_nothing(self):
        built = report.build([], self.settings, NOW - timedelta(days=1), NOW)
        self.assertEqual(sender.deliver(built, self.settings, ['owner@example.com'], test=True, connect=self.server), [])
        message, from_addr, to = self.server.sent[0]
        self.assertEqual((from_addr, to, message['To']), ('assistant@example.com', ['owner@example.com'], 'owner@example.com'))
        self.assertTrue(message['Subject'].startswith('[TEST] '))
        self.assertEqual(sender.load_state(), {})

    def test_nobody_else_can_receive_it(self):
        built = report.build([], self.settings, NOW - timedelta(days=1), NOW)
        for wrong in (['stranger@example.org'], ['owner@example.com', 'stranger@example.org'], []):
            with self.assertRaises(ValueError):
                sender.deliver(built, self.settings, wrong, connect=self.server)
        self.assertEqual(self.server.sent, [])

    def test_off_means_off(self):
        settings.save({**self.settings, 'daily': False})
        self.assertEqual(self.daily(NOW)[0], 'off')
        self.assertEqual(self.server.sent, [])

    def test_once_a_day_and_a_missed_day_is_covered(self):
        self.assertEqual(self.daily(NOW)[0], 'sent')
        self.assertEqual(self.daily(NOW + timedelta(hours=1))[0], 'already sent today')
        result, read = self.daily(NOW + timedelta(days=3))
        self.assertEqual((result, read.call_args.args[1]), ('sent', NOW))
        self.assertEqual(len(self.server.sent), 2)

    def test_an_unreadable_mailbox_sends_a_warning_and_keeps_the_period(self):
        self.daily(NOW)
        result, _ = self.daily(NOW + timedelta(days=1), reader.Incomplete('An email could not be read'))
        self.assertIn('warning', result)
        self.assertIn('NOT CHECKED', self.server.sent[-1][0]['Subject'])
        self.assertEqual(self.daily(NOW + timedelta(days=2))[1].call_args.args[1], NOW)

    def subjects(self, address):
        """What each email to this address listed, oldest first."""
        return [[word for word in ('one', 'two', 'three') if f'| {word}' in message.get_body(('plain',)).get_content()]
                for message, _, to in self.server.sent if address in to]

    def test_the_period_ends_in_whole_seconds(self):
        now = NOW + timedelta(microseconds=250)
        _, read = self.daily(now)
        self.assertEqual(read.call_args.args[2], NOW)
        self.assertEqual(sender.load_state()['reported_until'], NOW.isoformat())

    def test_a_refused_recipient_gets_the_missed_period_and_nobody_gets_it_twice(self):
        owner, partner, day = 'owner@example.com', 'partner@example.com', timedelta(days=1)
        inbox, box = {}, {}

        def run(now):
            following = max((int(u) for u in inbox), default=0) + 1
            box['now'] = FakeMailbox({'INBOX': inbox}, numbers={'INBOX': (5, following), 'Junk': (1, 1)})
            with patch.object(reader, 'imap_client', lambda account: (box['now'], None)):
                return sender.daily(now, connect=self.server)
        inbox[b'1'] = arrived(NOW - timedelta(hours=1), 'one')
        self.server.refuses = {partner}
        self.assertIn('1 recipient(s) were not reached', run(NOW))
        self.assertEqual(sender.load_state()['missed'], {partner: (NOW - timedelta(days=self.settings.get('days', 1))).isoformat()})
        inbox[b'2'] = arrived(NOW + timedelta(hours=1), 'two')
        self.assertIn('not reached', run(NOW + day))  # refused again: the older start is kept
        inbox[b'3'] = arrived(NOW + day + timedelta(hours=1), 'three')
        self.server.refuses = set()
        self.assertEqual(run(NOW + 2 * day), 'sent')
        self.assertEqual(self.subjects(owner), [['one'], ['two'], ['three']])
        self.assertEqual(self.subjects(partner), [['one', 'two', 'three']])
        self.assertEqual(sender.load_state()['missed'], {})
        self.assertEqual([to for _, _, to in self.server.sent[-2:]], [[owner], [partner]])

    TAX = {'sections': ['HMRC and tax'], 'words': ['refund']}
    MIXED = (email('noreply@hmrc.gov.uk', 'Secret amount'), email('x@example.org', 'Your REFUND'),
             email('noreply@companieshouse.gov.uk', 'File now'))

    def hide(self, address='Partner@example.com', hidden=None):
        self.settings['hidden'] = {address: hidden or self.TAX}
        settings.save(self.settings)

    def test_a_private_section_stays_out_of_one_persons_copy(self):
        self.hide()
        self.assertEqual(self.daily(NOW, self.MIXED)[0], 'sent')
        (full, _, first), (partial, _, second) = self.server.sent
        self.assertEqual((first, second), (['owner@example.com'], ['partner@example.com']))
        self.assertEqual((full['To'], partial['To']), ('owner@example.com', 'partner@example.com'))
        for kind in ('plain', 'html'):
            everything, less = (m.get_body((kind,)).get_content() for m in (full, partial))
            self.assertIn('Secret amount', everything)
            self.assertIn('Your REFUND', everything)
            self.assertNotIn('does not cover every section', everything)
            for private in ('Secret', 'REFUND', 'HMRC', 'hmrc', '3 emails'):
                self.assertNotIn(private, less)
            for shown in ('File now', '1 email:', 'does not cover every section'):
                self.assertIn(shown, less)
        self.assertIn('HMRC', full['Subject'])
        self.assertNotIn('HMRC', partial['Subject'])

    def test_a_copy_cannot_go_to_someone_it_was_not_made_for(self):
        self.hide()
        since = NOW - timedelta(days=1)
        full = report.build(self.MIXED, self.settings, since, NOW)
        partial = report.build(self.MIXED, self.settings, since, NOW, hide=settings.hidden_for(self.settings, 'partner@example.com'))
        for built, people in ((full, ['partner@example.com']), (full, self.settings['recipients']), (partial, ['owner@example.com'])):
            with self.assertRaises(ValueError):
                sender.deliver(built, self.settings, people, connect=self.server)
        self.assertEqual(self.server.sent, [])
        self.assertEqual(sender.deliver(partial, self.settings, ['partner@example.com'], connect=self.server), [])

    def test_a_refused_partial_copy_is_still_partial_the_next_day(self):
        self.hide()
        self.server.refuses = {'partner@example.com'}
        self.assertIn('not reached', self.daily(NOW, self.MIXED)[0])
        self.server.refuses = set()
        self.assertEqual(self.daily(NOW + timedelta(days=1), self.MIXED)[0], 'sent')
        message, _, to = self.server.sent[-1]
        self.assertEqual(to, ['partner@example.com'])
        self.assertNotIn('Secret', message.as_string())

    def test_a_mistake_in_what_is_hidden_is_refused(self):
        for address, hidden in (('typo@example.com', self.TAX), ('partner@example.com', {'sections': ['Tax']}),
                                ('partner@example.com', {'section': ['HMRC and tax']}), ('partner@example.com', {'words': ['']}),
                                ('partner@example.com', {'words': 'refund'}), ('partner@example.com', {'sections': []})):
            with self.assertRaises(ValueError):
                self.hide(address, hidden)
        self.settings['hidden'] = {'partner@example.com': self.TAX, 'Partner@example.com': {'words': ['refund']}}
        with self.assertRaisesRegex(ValueError, 'listed twice'):
            settings.save(self.settings)

    def test_when_everyone_is_refused_nothing_is_saved(self):
        self.server.refuses = {'owner@example.com', 'partner@example.com'}
        with self.assertRaises(smtplib.SMTPRecipientsRefused):
            self.daily(NOW)
        self.assertEqual(sender.load_state(), {})

    def test_a_failed_usual_send_does_not_cost_the_other_group_its_report(self):
        self.server.refuses = {'partner@example.com'}
        self.daily(NOW)
        self.server.refuses = {'owner@example.com'}
        self.assertIn('not reached', self.daily(NOW + timedelta(days=1))[0])
        self.assertEqual(self.server.sent[-1][2], ['partner@example.com'])
        self.assertEqual(sender.load_state()['missed'], {'owner@example.com': NOW.isoformat()})

    def test_a_removed_recipient_is_forgotten(self):
        self.server.refuses = {'partner@example.com'}
        self.daily(NOW)
        settings.save({**self.settings, 'recipients': ['owner@example.com']})
        result, read = self.daily(NOW + timedelta(days=1))
        self.assertEqual((result, read.call_args.kwargs['earlier'], sender.load_state()['missed']), ('sent', None, {}))

    def test_a_stretch_past_the_limit_is_named(self):
        self.daily(NOW)
        self.assertNotIn('was not checked', self.server.sent[-1][0].get_body(('plain',)).get_content())
        _, read = self.daily(NOW + timedelta(days=70))
        self.assertIsNone(read.call_args.kwargs['marks'])  # the numbers would bring back email past the limit
        for kind in ('plain', 'html'):
            self.assertIn('Email from 23/12/2026 to 02/01/2027 was not checked.',
                          self.server.sent[-1][0].get_body((kind,)).get_content())



class NewsTests(unittest.TestCase):
    TEXT = ('AURELIUS · NEWS\n\n- Paper · 23/12 17:00: One <b>: two\nhttps://example.com/?a=1&b=2\n\n'
            'Sources linked; headlines from the last 36 hours.')
    EVENING = datetime(2026, 12, 23, 16, 40, tzinfo=timezone.utc)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = patch.object(store, 'ROOT', Path(folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sent = []
        lumo = patch.object(news, 'lumo', return_value='')
        self.lumo = lumo.start()
        self.addCleanup(lumo.stop)

    def run_at(self, now, on=True, refused=None):
        settings.save({**copy.deepcopy(settings.EXAMPLE), 'news': on})
        with patch.object(sender, 'deliver', side_effect=lambda built, *a, **k: self.sent.append(built) or refused or []):
            return news.daily(now, fetch=lambda _: self.TEXT)

    def test_off_until_turned_on_and_only_in_the_evening(self):
        self.assertEqual(self.run_at(self.EVENING, on=False), 'off')
        self.assertEqual(self.run_at(self.EVENING - timedelta(hours=1)), 'outside window')
        self.assertEqual(self.run_at(self.EVENING + timedelta(hours=3)), 'outside window')
        self.assertEqual(self.sent, [])

    def test_sent_once_a_day(self):
        self.assertEqual([self.run_at(self.EVENING), self.run_at(self.EVENING)], ['sent', 'already sent today'])
        self.assertEqual(self.run_at(self.EVENING + timedelta(days=1)), 'sent')
        self.assertEqual(len(self.sent), 2)

    def test_morning_and_afternoon_are_sent_once_each(self):
        morning = self.EVENING.replace(hour=7, minute=10)
        results = [self.run_at(when) for when in (morning, morning, self.EVENING, self.EVENING)]
        self.assertEqual(results, ['sent', 'already sent today'] * 2)
        self.assertEqual([built['subject'] for built in self.sent], ['Morning news, 23/12/2026', 'Afternoon news, 23/12/2026'])
        self.assertEqual([call.args[1] for call in self.lumo.call_args_list], ['morning', 'afternoon'])

    def test_the_state_from_before_the_morning_email_still_counts(self):
        news.state_path().write_text('{"sent_on": "2026-12-23"}', encoding='utf-8')
        self.assertEqual(self.run_at(self.EVENING), 'already sent today')
        self.assertEqual(self.run_at(self.EVENING.replace(hour=7, minute=10)), 'sent')
        self.assertEqual(self.run_at(self.EVENING), 'already sent today')

    def test_lumo_replaces_the_headlines(self):
        self.lumo.return_value = ('# Title\n\n> Sources: <A>\n\n## 1. Key\n\n1. **Bold <x>**\n   Text 2 * 3.\n'
                                  '   *Source: B*\n- [link](https://example.com/?a=1&b=2) [bad](javascript:alert(1))\n---')
        self.assertEqual(self.run_at(self.EVENING), 'sent')
        page, text = self.sent[0]['html'], self.sent[0]['text']
        for part in ('<strong>Bold &lt;x&gt;</strong>', 'Text 2 * 3.', 'Source: B</em>', '1. Key</h2>', 'Sources: &lt;A&gt;',
                     'href="https://example.com/?a=1&amp;b=2"', 'Written by Lumo, an AI assistant'):
            self.assertIn(part, page)
        self.assertNotIn('href="javascript', page)
        self.assertNotIn('Paper', page + text)
        self.assertIn('Not checked by a person', text)

    def test_a_failed_send_is_not_recorded(self):
        settings.save({**copy.deepcopy(settings.EXAMPLE), 'news': True})
        with patch.object(sender, 'deliver', side_effect=OSError), self.assertRaises(OSError):
            news.daily(self.EVENING, fetch=lambda _: self.TEXT)
        self.assertEqual(self.run_at(self.EVENING), 'sent')

    def test_headlines_are_linked_and_escaped(self):
        page = news.build(self.TEXT, settings.EXAMPLE, self.EVENING)['html']
        self.assertIn('href="https://example.com/?a=1&amp;b=2"', page)
        self.assertIn('One &lt;b&gt;: two</a>', page)
        self.assertIn('Paper · 23/12 17:00', page)


if __name__ == '__main__':
    unittest.main()
