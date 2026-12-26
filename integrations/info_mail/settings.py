"""Private settings of the shared-mailbox check.

They live beside the other local accounts, but in their own file: every mailbox in accounts.json also joins the
attention scan and the mail sorter, which moves email between folders. This mailbox must never be sorted.
Addresses, recipients and rules stay in that private file; the repository only holds generic examples.
"""
from __future__ import annotations

import json

from integrations.msty.personal import store

ACCOUNT_ID = 'info-mail'
SENDER_ID = 'info-mail-sender'
EXAMPLE = {
    'account': {'id': ACCOUNT_ID, 'kind': 'imap', 'username': 'info@example.com', 'host': 'mail.example.com',
                'port': 993, 'tls': 'ssl'},
    'sender': 'assistant@example.com',
    'smtp': {'host': 'mail.example.com', 'port': 465, 'tls': 'ssl'},
    'daily': False,  # the daily report is sent only when this is true
    'news': False,  # so are the morning and afternoon news
    'recipients': ['owner@example.com'],
    # What one recipient's own copy leaves out: whole sections, and any email whose sender or subject has one of the words.
    # For example {'colleague@example.com': {'sections': ['HMRC and tax'], 'words': ['tax']}}
    'hidden': {},
    'days': 1,
    'signature': 'Aurelius',
    'organisation': '',  # shown above the title of each email
    # First match wins, and the order here is the order in the report.
    # A sender is a whole address, or a domain that also covers its subdomains.
    'rules': [
        {'name': 'Companies House', 'senders': ['companieshouse.gov.uk'], 'advice': 'Open it and check for a deadline'},
        {'name': 'HMRC and tax', 'senders': ['hmrc.gov.uk'], 'advice': 'Open it and check for a deadline'},
    ],
}


def path():
    return store.ROOT / 'info-mail.json'


def load() -> dict:
    try:
        settings = json.loads(path().read_text(encoding='utf-8'))
    except FileNotFoundError:
        raise ValueError(f'The mailbox is not set up yet: {path()} is missing') from None
    return check(settings)


def hidden_for(settings: dict, address: str) -> dict:
    """What this recipient must not see; empty lists for someone who sees everything."""
    mine = next((h for a, h in settings.get('hidden', {}).items() if a.casefold() == address.casefold()), {})
    return {key: sorted(mine.get(key, [])) for key in ('sections', 'words')}


def check(settings: dict) -> dict:
    """Refuse settings that would make the report incomplete or send it from the watched mailbox."""
    if settings['account'].get('id') != ACCOUNT_ID:
        raise ValueError('The account id must be ' + ACCOUNT_ID)
    if settings['account'].get('tls', 'ssl') not in ('ssl', 'starttls'):
        raise ValueError('The mailbox connection must be encrypted')
    if settings['sender'].casefold() == settings['account']['username'].casefold():
        raise ValueError('The report must not be sent from the watched mailbox')
    if settings['smtp'].get('tls') not in ('ssl', 'starttls'):
        raise ValueError('The sending connection must be encrypted')
    if not settings['recipients'] or not settings['rules']:
        raise ValueError('At least one recipient and one rule are needed')
    for rule in settings['rules']:
        if not rule.get('name') or not rule.get('senders') or not all(s.strip(' @.') for s in rule['senders']):
            raise ValueError('Every rule needs a name and at least one sender')
    # A misspelt address or section would silently show someone what they must not see.
    people = {address.casefold() for address in settings['recipients']}
    sections = {rule['name'] for rule in settings['rules']} | {'Unsorted'}
    concealed = [address.casefold() for address in settings.get('hidden', {})]
    if len(concealed) != len(set(concealed)):
        raise ValueError('An address is listed twice under hidden')
    for address, hidden in settings.get('hidden', {}).items():
        if address.casefold() not in people:
            raise ValueError('Something is hidden from an address that is not a recipient')
        if set(hidden) - {'sections', 'words'} or not (hidden.get('sections') or hidden.get('words')):
            raise ValueError('Each hidden entry needs sections, words or both, and nothing else')
        if any(not isinstance(hidden.get(key, []), list) for key in ('sections', 'words')):
            raise ValueError('Hidden sections and words must be lists')
        if set(hidden.get('sections', [])) - sections or not all(w.strip() for w in hidden.get('words', [])):
            raise ValueError('A hidden section does not exist, or a hidden word is empty')
    return settings


def save(settings: dict) -> None:
    check(settings)
    store.ROOT.mkdir(parents=True, exist_ok=True)
    temp = path().with_suffix('.tmp')
    temp.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    temp.replace(path())
