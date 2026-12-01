"""10.7.2: AURELIUS's mail organiser works for every account again (owner, 1 Dec 2026: "Fix it now").

A message with a malformed Message-ID made Python's header parser raise IndexError, and its whole account
stopped there on every run. A server without IMAP MOVE (iCloud offers none) failed at the first move with
RuntimeError. A fake IMAP client stands in for the servers; example data only.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json

import pytest

from integrations.attention import organise

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=timezone.utc)


class FakeClient:
    """Records IMAP commands; `fail` names commands that answer NO."""

    def __init__(self, caps=b'IMAP4rev1 UIDPLUS', fail=(), header=b''):
        self.caps, self.fail, self.header, self.sent = caps, set(fail), header, []

    def capability(self):
        return 'OK', [self.caps]

    def login(self, user, password):
        return 'OK', []

    def select(self, mailbox, readonly=False):
        self.sent.append(('SELECT', mailbox, readonly))
        return 'OK', [b'1']

    def response(self, name):
        return name, [b'7']

    def uid(self, command, *args):
        self.sent.append((command, *args))
        if command in self.fail:
            return 'NO', [b'refused']
        if command == 'fetch':
            return 'OK', [(b'1 (FLAGS () BODY[HEADER.FIELDS (FROM MESSAGE-ID)] {64}', self.header), b')']
        return 'OK', [b'']


def box_with(client):
    box = organise.Mailbox.__new__(organise.Mailbox)
    box.account, box.client, box.selected = {'id': 'example', 'kind': 'icloud'}, client, None
    offered = client.caps.upper().split()
    box.can_move, box.can_copy_move = b'MOVE' in offered, b'UIDPLUS' in offered
    return box


# ---- a server without MOVE copies, then removes that one message ---------------------------------------------

def test_the_capabilities_are_read_at_login(monkeypatch):
    from integrations.msty.personal import connectors
    client = FakeClient(caps=b'IMAP4rev1 IDLE UIDPLUS CONDSTORE')  # what iCloud offers: no MOVE
    monkeypatch.setattr(connectors, 'imap_client', lambda account: (client, 'not-a-real-password'))
    box = organise.Mailbox({'id': 'example', 'kind': 'icloud', 'username': 'someone@example.test'})
    assert box.can_move is False and box.can_copy_move is True


def test_without_move_a_message_is_copied_then_only_it_is_removed():
    client = FakeClient()
    assert box_with(client).move('INBOX', b'42', 'Shops') is True
    assert client.sent == [('SELECT', '"INBOX"', False), ('COPY', b'42', '"Shops"'),
                           ('STORE', b'42', '+FLAGS.SILENT', '(\\Deleted)'), ('EXPUNGE', b'42')]


def test_move_is_used_when_the_server_has_it():
    client = FakeClient(caps=b'IMAP4rev1 MOVE UIDPLUS')
    assert box_with(client).move('INBOX', b'42', 'Shops') is True
    assert [sent[0] for sent in client.sent] == ['SELECT', 'MOVE']


def test_a_refused_copy_removes_nothing():
    client = FakeClient(fail={'COPY'})
    assert box_with(client).move('INBOX', b'42', 'Shops') is False
    assert [sent[0] for sent in client.sent] == ['SELECT', 'COPY']


def test_a_copy_that_cannot_be_removed_says_so():
    client = FakeClient(fail={'EXPUNGE'})
    with pytest.raises(RuntimeError, match='not removed'):
        box_with(client).move('INBOX', b'42', 'Shops')


def test_a_server_with_neither_cannot_be_sorted():
    client = FakeClient(caps=b'IMAP4rev1')  # without UIDPLUS, EXPUNGE would remove other deleted mail too
    with pytest.raises(RuntimeError, match='cannot move'):
        box_with(client).move('INBOX', b'42', 'Shops')
    assert client.sent == []


# ---- a malformed header no longer stops the account ------------------------------------------------------------

def test_a_malformed_message_id_is_read_as_it_is():
    raw = b'From: Someone <someone@example.test>\r\nMessage-ID: <@example.test>\r\n\r\n'  # Python 3.10 raises here
    head = box_with(FakeClient(header=raw)).headers('INBOX', b'1', 'FROM MESSAGE-ID')
    assert head['message-id'] == '<@example.test>' and 'someone@example.test' in head['from']


def test_any_header_the_parser_cannot_read_falls_back_to_its_raw_text():
    class Unparsable:
        def get(self, name, default=''):
            raise IndexError('list index out of range')

        def raw_items(self):
            return [('Message-ID', '<odd\r\n id@example.test>')]
    assert organise.header(Unparsable(), 'message-id') == '<odd id@example.test>'
    assert organise.header(Unparsable(), 'subject') == ''


# ---- a failing account says where, and nothing of the mail -------------------------------------------------------

def test_a_failing_account_logs_where_it_failed_without_its_text(monkeypatch, tmp_path):
    from tests.test_attention_organise import FakeBox, mail

    class Broken(FakeBox):
        def headers(self, raw, uid, fields='FROM LIST-ID'):
            raise IndexError('Subject: a private example subject')

    account = {'id': 'example', 'kind': 'imap', 'enabled': True}
    monkeypatch.setenv('PERSONAL_ATTENTION_HOME', str(tmp_path))
    monkeypatch.setattr(organise, 'accounts', lambda settings: [account])
    monkeypatch.setattr(organise, 'open_threads', lambda account_id: set())
    settings = dict(organise.config.load(), organise_mail=True)
    box = Broken({'INBOX': [mail(1, 'someone@example.test')], 'Shops': []})
    result = organise.run(settings=settings, now=NOW, opener=lambda account: box, notify=lambda *a: 0, home=tmp_path)
    failed = result['accounts']['example']
    assert failed['status'] == 'unavailable' and failed['error_type'] == 'IndexError'
    assert failed['at'].startswith('organise.py:') and 'sort_account' in failed['at'] and 'headers' in failed['at']
    assert 'private' not in json.dumps(result)
