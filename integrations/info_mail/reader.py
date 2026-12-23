"""Read who wrote, when and the subject of every recent email, inbox and spam. Nothing in the mailbox changes."""
from __future__ import annotations

from datetime import datetime, timedelta
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
import imaplib
import re

from integrations.msty.personal.connectors import imap_client

FIELDS = '(UID INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])'  # PEEK: an unread email stays unread
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
SPAM_NAMES = ('junk', 'spam')


class Incomplete(RuntimeError):
    """The mailbox could not be read in full. A short list would look like good news, so there is no report."""


def folders(client) -> list[tuple[str, bool]]:
    status, listing = client.list()
    if status != 'OK':
        raise Incomplete('The folder list could not be read')
    spam = None
    for row in listing or []:
        match = re.match(rb'\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.+)$', row) if isinstance(row, bytes) else None
        if not match:
            continue
        name = match[2].decode('ascii', 'replace').strip().strip('"')
        if b'\\junk' in match[1].lower():
            spam = name
            break
        if name.casefold().rsplit('.', 1)[-1] in SPAM_NAMES:
            spam = spam or name
    if spam is None:
        raise Incomplete('The spam folder was not found')
    return [('INBOX', False), (spam, True)]


def read_folder(client, name: str, spam: bool, since: datetime) -> list[dict]:
    status, _ = client.select('"' + name.replace('\\', '\\\\').replace('"', '\\"') + '"', readonly=True)
    if status != 'OK':
        raise Incomplete(f'The folder {name} could not be opened')
    # The server searches by whole day in its own time zone: ask for one day more, then compare exact times.
    day = since - timedelta(days=1)
    status, data = client.uid('search', None, 'SINCE', f'{day.day:02d}-{MONTHS[day.month - 1]}-{day.year}')
    if status != 'OK':
        raise Incomplete(f'The folder {name} could not be searched')
    emails = []
    for uid in (data[0].split() if data and data[0] else []):
        status, data = client.uid('fetch', uid, FIELDS)
        part = next((x for x in data or [] if isinstance(x, tuple)), None)
        # Some servers send the arrival time after the header instead of before it.
        extra = b' '.join([part[0], *(x for x in data if isinstance(x, bytes))]) if part else b''
        arrived = imaplib.Internaldate2tuple(extra) if part else None
        if status != 'OK' or not part or arrived is None:
            raise Incomplete(f'An email in {name} could not be read')
        stamp = datetime(*arrived[:6]).astimezone()  # local time, as Internaldate2tuple returns it
        if stamp < since:
            continue
        head = BytesParser(policy=policy.compat32).parsebytes(part[1])
        sender, address = first_sender(decoded(head.get('From')))
        emails.append({'id': f'{name}:{uid.decode()}', 'folder': name, 'spam': spam, 'date': stamp.isoformat(),
                       'name': sender, 'address': address, 'subject': decoded(head.get('Subject'))})
    return emails


def decoded(value) -> str:
    from email.header import decode_header, make_header
    try:
        text = str(make_header(decode_header(str(value or ''))))
    except (ValueError, LookupError, UnicodeError):
        text = str(value or '')
    return ' '.join(text.split())


def first_sender(value: str) -> tuple[str, str]:
    for name, address in getaddresses([value]):
        if '@' in address:
            return name.strip(), address.strip().casefold()
    return value, ''


def read(account: dict, since: datetime, *, client=None) -> list[dict]:
    password = None
    if client is None:
        client, password = imap_client(account)
    with client:
        if password is not None:
            client.login(account['username'], password)
        return [email for name, spam in folders(client) for email in read_folder(client, name, spam, since)]
