"""10.20.4: two small fixes from the review of 8 Dec 2026.

1. Opposite comparison signs ("< 5%" and "> 5%", "below" and "above") no longer make one settled condition.
2. A refused date search makes the mail sorter's account 'unavailable' instead of dropping its question queue.
"""
from __future__ import annotations

from datetime import datetime
import imaplib

import pytest

from core.voting.decision_points import _comparisons, decision_points
from integrations.attention import organise
from tests.test_attention_organise import FakeBox, mail, model
from tests.test_mail_window_10_20_3 import NEW, Client, mailbox, sorter  # noqa: F401  (sorter is a fixture)
from tests.test_night_10_20_2 import _approve


# ---- 1: comparison terms count -----------------------------------------------------------------------------------

@pytest.mark.parametrize("first, second", [
    ("Keep refund rate < 5%", "Keep refund rate > 5%"),
    ("Keep refund rate below 5%", "Keep refund rate above 5%"),
    ("Keep refund rate por debajo del 5%", "Keep refund rate por encima del 5%"),
])
def test_opposite_comparisons_differ(first, second):
    points = decision_points(_approve([first], [second], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")
    assert first in points["decide"][0] and second in points["decide"][0]


@pytest.mark.parametrize("first, second", [
    ("Keep refund rate < 5%", "Keep refund rate below 5%"),
    ("Keep refund rate < 5%", "Keep refund rate < 5%"),
    ("Keep refund rate above 5%", "Keep refund rate more than 5%"),
])
def test_the_same_comparison_stays_settled(first, second):
    points = decision_points(_approve([first], [second], [first]))
    assert len(points["settled"]) == 1 and not points["decide"]


def test_comparison_terms_in_their_order():
    assert _comparisons("at most 3 retries, at least 2 seconds apart") == ("<=", ">=")  # 10.23.3: the limit counts
    assert _comparisons("≤ 3 and >= 2") == ("<=", ">=")
    assert _comparisons("Keep the shop's audit log") == ()
    assert _comparisons("Overall cost") == ()  # a word that only starts with "over"


# ---- 2: a refused date search keeps the question queue ----------------------------------------------------------

class Refusing(Client):
    """A server that answers NO to every dated search."""

    def uid(self, command, *args):
        self.searches.append(args[1:])
        return ('NO', [None]) if 'SINCE' in args else ('OK', [b'4 5'])


def test_a_refused_date_search_is_an_error_not_an_empty_inbox():
    client = Refusing()
    with pytest.raises(imaplib.IMAP4.error):
        mailbox(client).uids('INBOX', since=datetime(2026, 11, 8))
    assert mailbox(client).uids('INBOX') == [b'4', b'5']  # learning from the folders is unchanged


def test_refusing_only_sentsince_still_sorts():
    client = Client('no')
    assert mailbox(client).uids('INBOX', since=datetime(2026, 11, 8)) == [b'4', b'5']


class RefusingBox(FakeBox):
    def uids(self, raw, since=None):
        if since is not None:
            raise imaplib.IMAP4.error('Date search refused')
        return super().uids(raw, since)


def test_the_account_is_unavailable_and_its_questions_stay(sorter):  # noqa: F811
    run, home = sorter
    with organise.connect(home) as db:
        db.execute('INSERT INTO questions(account,ref,message_id,sender,subject,options,asked_at) '
                   'VALUES(?,?,?,?,?,?,?)', ('work', '7:2', '<m2@example.test>', 's@x.test', 'New', '[]', None))
        db.execute("INSERT INTO decisions(account,ref,status) VALUES('work','7:2','asked')")
        db.commit()
    box = RefusingBox({'INBOX': [mail(2, 'new@shop.test', 'New', date=NEW)], 'Shopping': []})
    result = run(box, model({}))
    assert result['accounts']['work']['status'] == 'unavailable'
    with organise.connect(home) as db:
        assert [row['ref'] for row in db.execute('SELECT ref FROM questions')] == ['7:2']
        assert [row['ref'] for row in db.execute('SELECT ref FROM decisions')] == ['7:2']
