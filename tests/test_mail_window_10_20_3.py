"""10.20.3: the mail sorter looks only at the last 30 days (owner, 8 Dec 2026: "make that the organization of emails
or whatnot doesn't go more than, I don't know, 30 days back").

The sorter went through the whole inbox, newest first, a few dozen emails per run. Once the new mail was sorted it
went on into email years old, and the owner was asked on Telegram where each one should go, about 90 times a day.
"""
from __future__ import annotations

from datetime import datetime, timedelta
import imaplib

import pytest

from integrations.attention import config, organise
from tests.test_attention_organise import ACCOUNT, NOW, FakeBox, answer, mail, model

OLD = NOW - timedelta(days=40)
NEW = NOW - timedelta(days=2)


def test_thirty_days_by_default_and_zero_means_no_limit():
    assert config.DEFAULTS['organise_max_age_days'] == 30
    assert organise.oldest(config.DEFAULTS, NOW) == NOW - timedelta(days=30)
    assert organise.oldest(dict(config.DEFAULTS, organise_max_age_days=0), NOW) is None


@pytest.mark.parametrize("moment, expected", [(datetime(2026, 11, 8), "8-Nov-2026"), (datetime(2026, 5, 31), "31-May-2026")])
def test_search_dates_are_written_the_imap_way_in_english(moment, expected):
    assert organise.imap_date(moment) == expected  # never the PC's language ("nov.", "mayo")


class Client:
    """An IMAP connection that answers searches; `refuse` makes it reject SENTSINCE."""
    error = imaplib.IMAP4.error

    def __init__(self, refuse=None):
        self.searches, self.refuse = [], refuse

    def uid(self, command, *args):
        self.searches.append(args[1:])
        if 'SENTSINCE' in args and self.refuse == 'bad':
            raise self.error('SEARCH unknown key')
        if 'SENTSINCE' in args and self.refuse == 'no':
            return 'NO', [None]
        return 'OK', [b'4 5']


def mailbox(client):
    box = object.__new__(organise.Mailbox)
    box.client, box.selected = client, ('INBOX', False)  # already selected
    return box


def test_the_window_asks_for_arrival_and_sent_date():
    client = Client()
    assert mailbox(client).uids('INBOX', since=datetime(2026, 11, 8)) == [b'4', b'5']
    assert client.searches == [('SINCE', '8-Nov-2026', 'SENTSINCE', '8-Nov-2026')]
    mailbox(client).uids('INBOX')
    assert client.searches[-1] == ('ALL',)  # learning from the folders still reads them all


@pytest.mark.parametrize("refuse", ["bad", "no"])
def test_a_server_without_sentsince_uses_the_arrival_date(refuse):
    client = Client(refuse)
    assert mailbox(client).uids('INBOX', since=datetime(2026, 11, 8)) == [b'4', b'5']
    assert client.searches[-1] == ('SINCE', '8-Nov-2026')


@pytest.fixture
def sorter(tmp_path, monkeypatch):
    monkeypatch.setenv('PERSONAL_ATTENTION_HOME', str(tmp_path))
    monkeypatch.setattr(organise, 'accounts', lambda settings: [ACCOUNT])

    def run(box, post, **settings):
        return organise.run(settings=dict(config.load(), organise_mail=True, **settings), now=NOW,
                            opener=lambda account: box, notify=lambda db, limit, now: 0, post=post)
    return run, tmp_path


def test_old_email_is_never_looked_at_or_asked_about(sorter):
    run, home = sorter
    box = FakeBox({'INBOX': [mail(1, 'old@shop.test', 'Order of 2019', date=OLD),
                             mail(2, 'new@shop.test', 'Order shipped', date=NEW)], 'Shopping': [], 'Travel': []})
    post = model({'Order shipped': answer('Travel', confidence=0.6), 'Order of 2019': answer('Travel', confidence=0.6)})
    result = run(box, post)
    assert post.calls == ['Order shipped'] and result['accounts']['work']['asked'] == 1
    assert [m['uid'] for m in box.data['INBOX']] == [1, 2]  # the old one stays where it is
    with organise.connect(home) as db:
        assert [row['subject'] for row in db.execute('SELECT subject FROM questions')] == ['Order shipped']
        assert [row['ref'] for row in db.execute('SELECT ref FROM decisions')] == ['7:2']


def test_an_unsent_question_about_old_email_is_dropped(sorter):
    run, home = sorter
    with organise.connect(home) as db:
        for ref, sent in (('7:1', None), ('7:2', None), ('7:3', NOW.isoformat())):
            db.execute('INSERT INTO questions(account,ref,message_id,sender,subject,options,asked_at) '
                       'VALUES(?,?,?,?,?,?,?)', ('work', ref, f'<m{ref[2:]}@example.test>', 's@x.test', ref, '[]', sent))
            db.execute("INSERT INTO decisions(account,ref,status) VALUES('work',?,'asked')", (ref,))
        db.commit()
    box = FakeBox({'INBOX': [mail(1, 'old@shop.test', 'Old', date=OLD), mail(2, 'new@shop.test', 'New', date=NEW),
                             mail(3, 'sent@shop.test', 'Sent', date=OLD)], 'Shopping': []})
    post = model({})
    run(box, post)
    assert post.calls == []  # the new one was already asked about; nothing is looked at again
    with organise.connect(home) as db:
        assert sorted(row['ref'] for row in db.execute('SELECT ref FROM questions')) == ['7:2', '7:3']
        assert sorted(row['ref'] for row in db.execute('SELECT ref FROM decisions')) == ['7:2', '7:3']


def test_no_limit_looks_at_the_whole_inbox(sorter):
    run, _ = sorter
    box = FakeBox({'INBOX': [mail(1, 'old@shop.test', 'Order of 2019', date=OLD)], 'Shopping': []})
    post = model({'Order of 2019': answer('Shopping')})
    assert run(box, post, organise_max_age_days=0)['accounts']['work']['moved'] == 1
