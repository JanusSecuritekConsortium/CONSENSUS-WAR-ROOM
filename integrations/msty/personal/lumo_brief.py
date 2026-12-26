"""Lumo's morning brief, read from a local folder and sent unchanged before AURELIUS's own brief.

The owner asked for this on 12 Dec 2026 (10.25.0): Lumo (Proton's assistant) writes a morning news brief, and the
owner trusts it more than AURELIUS's own selection. AURELIUS cannot read Lumo's chats, so Lumo's scheduled task saves
the brief as a Markdown or text file in `<briefing vault>/Lumo` (by default `G:/Obsidian/Aurelius Briefings/Lumo`).
The morning publisher sends today's newest file word for word, before AURELIUS's message, in as many numbered Telegram
messages as it needs (owner, 24 Dec 2026: "Yes, send it all").

Since 10.48.0 (owner, 26 Dec 2026) Lumo may also save, for the same day:
- `YYYY-MM-DD-afternoon.md`: sent before AURELIUS's evening news, in the same way;
- `YYYY-MM-DD-morning-en.md` and `YYYY-MM-DD-afternoon-en.md`: English copies for the news emails (info_mail/news.py).
Only those two exact names ever leave by email, so any other file in the folder stays with the owner.

The files are never given to a model, saved to shared memory or treated as instructions.
"""
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re

from .connectors import TZ

FOLDER_NAME = 'Lumo'
SUFFIXES = ('.md', '.markdown', '.txt')
MAX_BYTES = 200_000
TELEGRAM_LIMIT = 4096
MAX_MESSAGES = 10   # a normal brief needs two or three; this only stops a runaway file


def units(text):
    return len(text.encode('utf-16-le')) // 2


def folder(vault):
    return Path(vault) / FOLDER_NAME


def english(vault, now, part):
    """Lumo's English brief for this part of today ('morning' or 'afternoon'), or '' when there is none to use."""
    path = folder(vault) / f'{now.astimezone(TZ):%Y-%m-%d}-{part}-en.md'
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return ''
        text = path.read_bytes().decode('utf-8-sig').replace('\r\n', '\n')
    except (OSError, UnicodeDecodeError):
        return ''
    return re.sub(r'\A---\s*\n.*?\n---\s*\n', '', text, flags=re.S).strip()


def latest(vault, now, part='morning'):
    """Today's newest Lumo brief for the owner's Telegram. `status` says whether the folder is set up at all."""
    root = folder(vault)
    try:
        if not root.is_dir():
            return {'status': 'not_set_up', 'folder': str(root)}
        paths = list(root.iterdir())
    except OSError:
        return {'status': 'unreadable', 'folder': str(root)}
    today = now.astimezone(TZ).date()
    candidates = []
    for path in paths:
        try:
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in SUFFIXES:
                continue
            name = path.stem.casefold()
            if name.endswith('-en') or name.endswith('-afternoon') != (part == 'afternoon'):
                continue   # an English copy, or the other part of the day
            stat = path.stat()
        except OSError:
            continue
        modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc)
        # Only a brief saved today (Madrid time) counts; yesterday's news is not this morning's brief.
        if modified.astimezone(TZ).date() != today or modified > now.astimezone(timezone.utc) or stat.st_size > MAX_BYTES:
            continue
        candidates.append((modified, path))
    for modified, path in sorted(candidates, reverse=True):
        try:
            raw = path.read_bytes()
            text = raw.decode('utf-8-sig').replace('\r\n', '\n')   # files written on Windows use CRLF
        except (OSError, UnicodeDecodeError):
            continue
        text = re.sub(r'\A---\s*\n.*?\n---\s*\n', '', text, flags=re.S).strip()
        if text:
            return {'status': 'found', 'folder': str(root), 'file': path.name, 'modified': modified.isoformat(),
                    'sha256': hashlib.sha256(raw).hexdigest(), 'text': text}
    return {'status': 'missing', 'folder': str(root)}


def _split(text, room):
    """The longest start of `text` that fits, ending at a paragraph, line or word if possible, and the rest."""
    if units(text) <= room:
        return text, ''
    size = room   # a character is one or two units, so at most `room` characters can fit
    while units(text[:size]) > room:
        size -= 1
    for gap in ('\n\n', '\n', ' '):
        # Looking one gap further lets a piece end exactly at the limit; a very short piece is not worth a message.
        cut = text.rfind(gap, 0, size + len(gap))
        if cut > size // 2:
            size = cut
            break
    return text[:size].rstrip(), text[size:].lstrip('\n').removeprefix(' ')


def messages(entry, part='morning'):
    """Lumo's words as plain-text Telegram messages, in order. Only a file beyond MAX_MESSAGES is shortened."""
    stamp = datetime.fromisoformat(entry['modified']).astimezone(TZ).strftime('%d/%m %H:%M')
    title = 'LUMO · ' + part.upper() + ' BRIEF · ' + stamp
    whole = title + '\nLumo\'s text, unchanged.\n\n' + entry['text']
    if units(whole) <= TELEGRAM_LIMIT:
        return [whole]
    tail = '\n\n[Shortened. Full text: Aurelius Briefings/Lumo/' + entry['file'] + ']'
    first, later = '\nLumo\'s text, unchanged.\n\n', '\n\n'
    room = TELEGRAM_LIMIT - units(title + ' · 99/99')
    pieces, rest = [], entry['text']
    while rest and len(pieces) < MAX_MESSAGES:
        lead = later if pieces else first
        last = len(pieces) == MAX_MESSAGES - 1
        piece, left = _split(rest, room - units(lead))
        if last and left:
            piece, left = _split(rest, room - units(lead) - units(tail))
            piece += tail
        pieces.append(lead + piece)
        rest = left
    return [title + ' · %d/%d' % (n, len(pieces)) + piece for n, piece in enumerate(pieces, 1)]


def vault_line(entry):
    if entry['status'] == 'found':
        return ('LUMO\'S BRIEF: ' + entry['file'] + ' in the Lumo folder, saved '
                + datetime.fromisoformat(entry['modified']).astimezone(TZ).strftime('%d/%m %H:%M')
                + ', SHA-256 ' + entry['sha256'] + '. Goes to Telegram unchanged, before AURELIUS\'s brief.')
    if entry['status'] == 'missing':
        return 'LUMO\'S BRIEF: no file from Lumo saved today in the Lumo folder.'
    if entry['status'] == 'unreadable':
        return 'LUMO\'S BRIEF: the Lumo folder could not be read today.'
    return ''
