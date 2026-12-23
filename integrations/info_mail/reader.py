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


def numbering(client) -> tuple[int, int] | None:
    """The opened folder's numbering (UIDVALIDITY) and its highest message number so far; None if not announced."""
    try:
        validity, following = (int(client.response(code)[1][0]) for code in ('UIDVALIDITY', 'UIDNEXT'))
    except (TypeError, ValueError, IndexError):
        return None
    return validity, following - 1


def search(client, name: str, *criteria: str) -> set[int]:
    status, data = client.uid('search', None, *criteria)
    if status != 'OK':
        raise Incomplete(f'The folder {name} could not be searched')
    return {int(uid) for uid in (data[0].split() if data and data[0] else [])}


def read_folder(client, name: str, spam: bool, since: datetime, until: datetime | None = None, *,
                mark: dict | None = None, earlier: datetime | None = None) -> tuple[list[dict], dict | None]:
    """The folder's new emails, and the mark (numbering and last number reported) for the next report.

    With a mark from the last report, an email is new when its number is higher, whatever its arrival time: the mail
    server's clock may differ from this computer's. Without one, or when the server renumbered the folder, it is new
    when it arrived from `since` up to but not including `until`. Emails already reported that arrived from `earlier`
    on are added with 'reported': True, for someone who missed a report."""
    status, _ = client.select('"' + name.replace('\\', '\\\\').replace('"', '\\"') + '"', readonly=True)
    if status != 'OK':
        raise Incomplete(f'The folder {name} could not be opened')
    numbers = numbering(client)
    last = mark['last'] if mark and numbers and mark['validity'] == numbers[0] and mark['last'] <= numbers[1] else None
    found = set()
    if last is not None and last < numbers[1]:
        found |= {uid for uid in search(client, name, 'UID', f'{last + 1}:*') if uid > last}  # N:* always gives one
    if last is None or earlier:
        # The server searches by whole day in its own time zone: ask for one day more, then compare exact times.
        day = min(x for x in (since if last is None else None, earlier) if x) - timedelta(days=1)
        found |= search(client, name, 'SINCE', f'{day.day:02d}-{MONTHS[day.month - 1]}-{day.year}')
    emails, held = [], []
    for uid in sorted(found):
        if numbers and uid > numbers[1]:
            continue  # arrived after the folder was opened: its number is above the mark, so the next report has it
        status, data = client.uid('fetch', str(uid).encode(), FIELDS)
        part = next((x for x in data or [] if isinstance(x, tuple)), None)
        # Some servers send the arrival time after the header instead of before it.
        extra = b' '.join([part[0], *(x for x in data if isinstance(x, bytes))]) if part else b''
        arrived = imaplib.Internaldate2tuple(extra) if part else None
        if status != 'OK' or not part or arrived is None:
            raise Incomplete(f'An email in {name} could not be read')
        stamp = datetime(*arrived[:6]).astimezone()  # local time, as Internaldate2tuple returns it
        if last is None and until and stamp >= until:
            held.append(uid)
            continue
        new = stamp >= since if last is None else uid > last
        if not new and not (earlier and stamp >= earlier):
            continue
        head = BytesParser(policy=policy.compat32).parsebytes(part[1])
        sender, address = first_sender(decoded(head.get('From')))
        emails.append({'id': f'{name}:{uid}', 'folder': name, 'spam': spam, 'date': stamp.isoformat(),
                       'name': sender, 'address': address, 'subject': decoded(head.get('Subject')),
                       **({} if new else {'reported': True})})
    # An email held back for the next report must stay above the mark, or no report would list it.
    return emails, {'validity': numbers[0], 'last': min([numbers[1], *(uid - 1 for uid in held)])} if numbers else None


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


def read(account: dict, since: datetime, until: datetime | None = None, *, marks: dict | None = None,
         earlier: datetime | None = None, seen: dict | None = None, client=None) -> list[dict]:
    """Every new email in the inbox and spam (see read_folder). `marks` holds each folder's mark from the last report;
    the marks for the next one are written into `seen`."""
    password = None
    if client is None:
        client, password = imap_client(account)
    emails = []
    with client:
        if password is not None:
            client.login(account['username'], password)
        for name, spam in folders(client):
            found, mark = read_folder(client, name, spam, since, until, mark=(marks or {}).get(name), earlier=earlier)
            emails += found
            if mark and seen is not None:
                seen[name] = mark
    return emails
