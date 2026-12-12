"""Lumo's morning brief, read from a local folder and sent unchanged before AURELIUS's own brief.

The owner asked for this on 12 Dec 2026 (10.25.0): Lumo (Proton's assistant) writes a morning news brief, and the
owner trusts it more than AURELIUS's own selection. AURELIUS cannot read Lumo's chats, so Lumo's scheduled task saves
the brief as a Markdown or text file in `<briefing vault>/Lumo` (by default `G:/Obsidian/Aurelius Briefings/Lumo`).
The morning publisher sends today's newest file as its own Telegram message, word for word, before AURELIUS's message.

The file is only shown to the owner: it is never given to a model, saved to shared memory or treated as instructions.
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


def units(text):
    return len(text.encode('utf-16-le')) // 2


def folder(vault):
    return Path(vault) / FOLDER_NAME


def latest(vault, now):
    """Today's newest Lumo brief, or None. `status` says whether the folder is set up at all."""
    root = folder(vault)
    if not root.is_dir():
        return {'status': 'not_set_up', 'folder': str(root)}
    today = now.astimezone(TZ).date()
    candidates = []
    for path in root.iterdir():
        try:
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in SUFFIXES:
                continue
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


def message(entry):
    """One plain-text Telegram message: a short header and Lumo's words, cut at a paragraph only if too long."""
    stamp = datetime.fromisoformat(entry['modified']).astimezone(TZ).strftime('%d/%m %H:%M')
    header = 'LUMO · MORNING BRIEF · ' + stamp + '\nLumo\'s text, unchanged.\n\n'
    text = entry['text']
    if units(header + text) <= TELEGRAM_LIMIT:
        return header + text
    tail = '\n\n[Shortened to fit one Telegram message. Full text: Aurelius Briefings/Lumo/' + entry['file'] + ']'
    room = TELEGRAM_LIMIT - units(header) - units(tail)
    cut = text
    while units(cut) > room:
        cut = cut[:-1]
    paragraph = cut.rfind('\n\n')
    if paragraph > len(cut) // 2:
        cut = cut[:paragraph]
    return header + cut.rstrip() + tail


def vault_line(entry):
    if entry['status'] == 'found':
        return ('LUMO\'S BRIEF: ' + entry['file'] + ' in the Lumo folder, saved '
                + datetime.fromisoformat(entry['modified']).astimezone(TZ).strftime('%d/%m %H:%M')
                + ', SHA-256 ' + entry['sha256'] + '. Sent unchanged as its own Telegram message.')
    if entry['status'] == 'missing':
        return 'LUMO\'S BRIEF: no file from Lumo saved today in the Lumo folder.'
    return ''
