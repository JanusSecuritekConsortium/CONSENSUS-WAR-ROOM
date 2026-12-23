"""Offline tests for the shared-mailbox check: a fake mailbox, a temporary private folder, no network."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrations.info_mail import reader, report, sender, settings
from integrations.msty.personal import store

NOW = datetime(2026, 12, 23, 20, 0, tzinfo=timezone.utc)


def email(address, subject='Hello', spam=False, date='2026-12-23T10:00:00+00:00', name='Someone'):
    return {'id': subject, 'folder': 'Junk' if spam else 'INBOX', 'spam': spam, 'date': date,
            'name': name, 'address': address, 'subject': subject}


class FakeMailbox:
    """Answers like an IMAP server and records every command, so a test can prove nothing was changed."""

    def __init__(self, mail, listing=None, broken=None, date_last=False):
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

    def uid(self, command, *args):
        self.calls.append((command, args[-1]))
        if command == 'search':
            return 'OK', [b' '.join(self.mail.get(self.folder, {}))]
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
        self.sent = []

    def __call__(self, account):
        self.account = account
        return self

    def send_message(self, message, from_addr, to_addrs):
        self.sent.append((message, from_addr, list(to_addrs)))
        return {}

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


if __name__ == '__main__':
    unittest.main()
