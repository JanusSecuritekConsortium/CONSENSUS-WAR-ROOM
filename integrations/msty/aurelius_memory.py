"""Bounded shared-memory operations on one native Msty Go Memory Bank pack.

No transcript scraping, network calls, credentials, arbitrary paths or SQL tools.
Each write creates a revision under a SQLite transaction; all other packs remain
untouched. Chat working briefs are intentionally not linked as writable copies.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from uuid import uuid4

PACK_ID = 'aurelius-shared-persistent-memory'
PACK_TITLE = 'Aurelius — Shared Memory (Telegram + Mobile)'
# (?<![^\W_]) starts a label after an underscore too: "SMTP_PASSWORD=x", "client_secret=x" (27 Dec 2026 review).
SECRET = re.compile(r'-----BEGIN .*PRIVATE KEY|(?<![^\W_])(?:password|passwd|api[_ -]?key|bot[_ -]?token|access[_ -]?token|secret)\s*[:=]\s*\S+|\b\d{8,12}:[A-Za-z0-9_-]{30,}\b', re.I)


# Private categories (10.4.0, owner 30 Nov 2026): health and financial facts are read only by Aurelius, which runs on
# this PC. Claude and Codex run on their makers' servers, so they see such facts only through
# recall(..., include_private=True), which the owner must authorise first. A private fact's key starts with its
# category ("health.medication"), which Msty's own format keeps. Anything that looks like health or money is
# marked private even when nobody says so.
# 10.5.0 (owner, 30 Nov 2026: "Yes, make them private"): political views and activity, religion and memberships
# such as freemasonry are private too, under "beliefs". Their words are kept narrow: the owner analyses
# geopolitics for work, and work facts must stay ordinary.
PRIVATE_CATEGORIES = ('health', 'financial', 'beliefs')
CATEGORY_TITLES = {'health': 'Health', 'financial': 'Money', 'beliefs': 'Politics and beliefs'}
HEALTH_WORDS = re.compile(
    r'\b(?:health|medic\w*|medicin\w*|pills?|tablets?|dos(?:e|es|age)|\d+\s?mg|prescri\w*|doctors?|physicians?|'
    r'gp|hospital\w*|clinic\w*|diagnos\w*|symptoms?|allerg\w*|illness\w*|disease\w*|therap\w*|surger\w*|'
    r'blood|vaccin\w*|injur\w*|mental|anxiety|depress\w*|insomnia|salud|sanidad|médic\w*|enfermedad\w*|'
    r'alergi\w*|dolor\w*|tratamiento\w*|pastillas?|recetas?|salut|metges?|malalti\w*|'
    # 10.6.0 (Codex review 30 Nov, approved 1 Dec 2026): common conditions the list missed.
    r'asthma\w*|asma|diabet\w*|cancer|c[aà]ncer|tumou?rs?|migrain\w*|migra[ñn]as?|cholesterol|colesterol|'
    r'pregnan\w*|embaraz\w*|psychiatr\w*|psiquiatr\w*|psychologists?|psic[oò]log[oa]s?|dentists?|dentistas?)\b', re.I)
FINANCIAL_WORDS = re.compile(
    r'(?:€|\$|£)|\b(?:banks?|banco|banc|bank account|accounts?|cuentas?|comptes?|iban|salar\w*|sueldo|income|'
    r'ingresos?|debts?|deudas?|loans?|pr[eé]stamos?|mortgage|hipotecas?|invest\w*|inversi\w*|stocks?|shares|'
    r'crypto\w*|bitcoin|tax(?:es)?|impuestos?|hacienda|refunds?|reembolsos?|prices?|precios?|costs?|'
    r'presupuestos?|budget\w*|euros?|payments?|pagos?|invoices?|facturas?|insurance|seguros?|pension\w*|'
    r'pensi[oó]n|money|dinero|diners|financ\w*|savings|ahorros?|eddies)\b', re.I)
BELIEF_WORDS = re.compile(
    r'\b(?:freemason\w*|masonic|francmas[oó]n\w*|franc-?ma[cç]on\w*|mas[oó]n(?:es|er[ií]a)?|ma[cç]oneria|'
    r'political (?:views?|outlook|beliefs?|opinions?|affiliation|activity|activism|party)|party members?(?:hip)?|'
    r'partidos? pol[ií]ticos?|partits? pol[ií]tics?|militan(?:t|te|cia) (?:de|del|en|a)|'
    r'afiliad[oa]s? (?:a|al)|grupo municipal|grup municipal|municipal group|ideolog[ií]a pol[ií]tica|'
    r'religious (?:beliefs?|views?|practice|affiliation)|creencias religiosas|creences religioses|'
    r'confesi[oó]n religiosa|'
    # 10.6.0 (Codex review 30 Nov, approved 1 Dec 2026): someone's own religion, said of a person, not the topic,
    # so work on religion and geopolitics stays ordinary. Words that are also first names (Christian) are left out.
    r'(?:i am|i\'m|am|is|is an?|soy|es|s[oó]c|[eé]s|devout|practi[cs]ing|non-practi[cs]ing|lapsed|religion|'
    r'religi[oó]n|religi[oó]|faith)\s*:?\s+(?:an?\s+)?(?:catholic|protestant|evangelical|muslim|jewish|buddhist|hindu|'
    r'atheist|agnostic|cat[oó]lic[oa]?|protestante|evang[eé]lic[oa]|musulm[aá]n[a]?|jud[ií][oa]|jueu|jueva|budista|'
    r'hind[uú]|ate[oau]|agn[oò]stic[oa]?|agn[oó]stic[oa]|creyente))\b', re.I)
OBSIDIAN_PAGE = ('10 Personal', 'Shared Memory.md')
# Health and money facts get their own page in a Private folder (owner, 30 Nov 2026): kept up to date like the
# other page, but Claude is blocked from opening that folder and Codex is told not to, unless the owner says yes.
PRIVATE_OBSIDIAN_PAGE = ('10 Personal', 'Private', 'Health and Money.md')


# What Msty Go shows AURELIUS of this pack (its worker code, build of Oct 2026, read on 30 Nov 2026): the pack's
# durable_summary, cut at 1,200 characters, and only the FIRST 6 current facts go into every prompt; Msty loads at
# most 32 facts of a pack (the rest stay in the database and in these tools). Before 10.5.1 durable_summary was
# never written and the first 6 facts were simply the oldest. Now every save puts the facts AURELIUS needs in every
# chat first, never a private one, and writes an index of everything else into durable_summary, so AURELIUS knows
# what it can look up with aurelius_memory_recall (owner, 30 Nov 2026: "Fix AURELIUS's memory").
MSTY_PROMPT_FACTS = 6
MSTY_SUMMARY_CHARS = 1200
ALWAYS_SHOWN = ('full_name', 'reply_language', 'response_style', 'chat_shortcuts', 'briefing_preferences', 'occupation')


def _current(facts: list) -> list:
    return [fact for fact in facts if fact.get('status', 'current') == 'current']


# The guard (10.5.2; owner, 30 Nov 2026: "Yes, add the guard"). Whenever Msty Go saves this pack itself (its
# save_conversation_memory tool or "Save to memory" in a chat, both after the owner's approval, or a tag edit), it
# rebuilds the pack through normalizeMemoryPackState: only the first 32 facts are kept and every value is cut at 400
# characters, so the rest would be lost from the current revision. These tools' own revisions carry the reasons
# below; when the current revision has any other reason, Msty wrote it, and the guard puts back every fact and full
# value that our last own revision had and Msty dropped or cut. Facts Msty added, changed to new text or marked as
# no longer current stay as Msty left them. A revision without a reason is not Msty's (Msty always gives one).
OWN_REASON_PREFIXES = ('remember:', 'forget:')
OWN_REASONS = ('arrange', 'repair', 'Shared memory setup')


def _written_by_msty(reason) -> bool:
    reason = str(reason or '')
    return bool(reason) and not reason.startswith(OWN_REASON_PREFIXES) and reason not in OWN_REASONS


def _current_reason(db: sqlite3.Connection):
    row = db.execute('SELECT r.revision_reason FROM memory_packs p JOIN memory_pack_revisions r ON '
                     'r.id=p.current_revision_id AND r.pack_id=p.id WHERE p.id=?', (PACK_ID,)).fetchone()
    return row[0] if row else None


MSTY_VALUE_LIMIT = 400  # Msty Go stores ' '.join(value.split())[:400].strip()


def _cut_by_msty(full, kept) -> bool:
    """True when `kept` is `full` as Msty Go stores it: spaces collapsed and cut at 400 characters."""
    full, kept = ' '.join(str(full).split()), ' '.join(str(kept).split())
    # Msty Go cuts only values longer than 400 characters; a shorter value that starts the old one is a deliberate
    # edit (for example "Walk on Saturdays and Sundays" changed to "Walk on Saturdays") and must stay.
    return bool(kept) and len(full) > MSTY_VALUE_LIMIT and kept == full[:MSTY_VALUE_LIMIT].strip()


def _repair(db: sqlite3.Connection, state: dict, stamp: str) -> int | None:
    """If Msty Go itself wrote the current revision, put back what it dropped or cut and save that as a 'repair'
    revision (inside the caller's transaction). None when it did not; otherwise how many facts or values came back."""
    if not _written_by_msty(_current_reason(db)):
        return None
    last_own = None
    for reason, state_json in db.execute('SELECT revision_reason,state_json FROM memory_pack_revisions WHERE pack_id=? '
                                         'ORDER BY revision_number DESC', (PACK_ID,)):
        if not _written_by_msty(reason):
            last_own = json.loads(state_json)
            break
    restored = 0
    facts = state['facts']
    for old in _current(last_own.get('facts', [])) if isinstance(last_own, dict) else []:
        same = [fact for fact in facts if fact.get('key') == old.get('key')]
        if not same:
            facts.append(old)
            restored += 1
        for fact in same:
            if (fact.get('status', 'current') == 'current' and fact.get('value') != old.get('value')
                    and _cut_by_msty(old.get('value', ''), fact.get('value', ''))):
                fact['value'] = old['value']
                restored += 1
    # 10.6.0 (Codex review 30 Nov, approved 1 Dec 2026): a fact Msty Go saved itself under a plain key ("medication")
    # was never checked; anything that looks like health, money or beliefs is marked private here, as remember() does.
    marked = _mark_private(facts)
    state['changes_since_last_revision'] = [
        (f'Put back {restored} fact(s) that a save by Msty Go dropped or cut' if restored
         else 'Arranged again after a save by Msty Go') + (f'; marked {marked} private' if marked else '')]
    _save_revision(db, state, 'repair', stamp)
    return restored


def _mark_private(facts: list) -> int:
    """Give every current fact that looks like health, money or beliefs its private key, in this list only (nothing is
    saved here). Returns how many were marked."""
    marked = 0
    for fact in facts:
        key = str(fact.get('key', ''))
        if fact.get('status', 'current') != 'current' or category_of(key):
            continue
        category = detect_category(key, fact.get('value'))
        if category:
            try:
                plain = normalize_key(key)
            except ValueError:
                plain = key
            target = f'{category}.{plain}'
            if any(other is not fact and other.get('key') == target for other in facts):
                target = f'{category}.{plain}_from_msty'
            fact['key'] = target
            marked += 1
    return marked


def arrange(state: dict) -> None:
    """Order the facts for Msty Go (ALWAYS_SHOWN first, private ones last; otherwise the order is kept) and write the
    index of the rest into durable_summary."""
    def rank(fact: dict) -> tuple[int, int]:
        key = str(fact.get('key', ''))
        if category_of(key):
            return (2, 0)
        return (0, ALWAYS_SHOWN.index(key)) if key in ALWAYS_SHOWN else (1, 0)
    state['facts'].sort(key=rank)
    state['durable_summary'] = memory_index(state['facts'])


def memory_index(facts: list) -> str:
    """What AURELIUS sees beside the first facts: how many facts there are and the topics it can look up."""
    current = _current(facts)
    ordinary = [fact for fact in current if not category_of(fact.get('key', ''))]
    private = len(current) - len(ordinary)
    if not current:
        return 'AURELIUS shared memory is empty.'
    text = (f'AURELIUS shared memory: {len(ordinary)} facts about the owner'
            + (f' and {private} private ones (health, money, politics and beliefs; look them up only when the owner '
               'asks about those)' if private else '')
            + '. Only the first few facts are shown here. Before answering about anything else the owner has told '
              'you, call aurelius_memory_recall with a topic word.')
    topics = [str(fact.get('key', '')).replace('_', ' ') for fact in ordinary[MSTY_PROMPT_FACTS:]]
    if not topics:
        return text
    text += ' Other topics:'
    for number, topic in enumerate(topics):
        rest = len(topics) - number
        addition = f' {topic}' + (',' if rest > 1 else '.')
        if len(text) + len(addition) + len(f' and {rest} more.') > MSTY_SUMMARY_CHARS:
            return text.rstrip(',') + f' and {rest} more.'
        text += addition
    return text


def category_of(key: str) -> str | None:
    """'health', 'financial' or 'beliefs' for a private fact's key, else None."""
    head, dot, _ = str(key).partition('.')
    return head if dot and head in PRIVATE_CATEGORIES else None


def detect_category(key: str, value: str | None) -> str | None:
    text = f"{key} {value or ''}".replace('_', ' ')
    if HEALTH_WORDS.search(text):
        return 'health'
    if FINANCIAL_WORDS.search(text):
        return 'financial'
    if BELIEF_WORDS.search(text):
        return 'beliefs'
    return None


def _plain_key(key: str) -> str:
    return key.partition('.')[2] if category_of(key) else key


def database_path() -> Path:
    return Path(os.path.expandvars(r'%APPDATA%\Msty Go\msty-go.db'))


def normalize_key(key: str) -> str:
    if not isinstance(key, str):
        raise ValueError('Memory key must be text')
    result = re.sub(r'\s+', '_', key.strip().casefold())
    if not re.fullmatch(r'[\w.-]{1,80}', result):
        raise ValueError('Use a short descriptive memory key without punctuation')
    return result


def validate_value(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2000:
        raise ValueError('Memory value must be nonempty text of at most 2000 characters')
    if SECRET.search(value) or any(ord(c) < 32 and c not in '\n\t' for c in value):
        raise ValueError('Do not store credentials or control characters in shared memory')
    return value.strip()


def _load(db: sqlite3.Connection) -> tuple[dict, int]:
    row = db.execute('SELECT p.archived,r.state_json,r.revision_number FROM memory_packs p LEFT JOIN memory_pack_revisions r ON r.id=p.current_revision_id AND r.pack_id=p.id WHERE p.id=?', (PACK_ID,)).fetchone()
    if not row or row[0] or row[1] is None:
        raise ValueError('Shared Memory Bank pack is missing or archived; no save was made')
    state = json.loads(row[1])
    if not isinstance(state, dict) or not isinstance(state.get('facts'), list):
        raise ValueError('Shared memory has an unexpected format; no save was made')
    return state, row[2]


def recall(query: str = '', *, include_private: bool = True, only_private: bool = False,
           db_path: Path | None = None) -> dict:
    """Current facts matching the query. include_private=False hides private facts (health, money, beliefs) and only says how
    many matched (Claude and Codex, 10.4.0); only_private=True returns just those (after the owner's authorisation)."""
    if not isinstance(query, str) or len(query) > 200:
        raise ValueError('Recall query must be short text')
    with closing(sqlite3.connect((db_path or database_path()).resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
        state, revision = _load(db)
        msty_saved = _written_by_msty(_current_reason(db))
    if msty_saved:
        # The guard (10.5.2): Msty Go saved the pack itself, so put back what it dropped before looking anything up.
        try:
            arrange_for_msty(db_path=db_path)
            with closing(sqlite3.connect((db_path or database_path()).resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
                state, revision = _load(db)
        except (ValueError, sqlite3.Error, OSError):
            pass  # a busy database: answer from what is there, and the next save or night run repairs it
    # 10.49.1 (Codex's deep review, 27 Dec 2026): what is private never depends on that repair having worked. With the
    # database busy, a fact Msty Go had saved under a plain key was given to Claude and Codex as an ordinary one.
    _mark_private(state['facts'])
    words = re.findall(r'[^\W_]+', query.casefold())
    facts = [fact for fact in state['facts'] if fact.get('status', 'current') == 'current']
    visible = [fact for fact in facts if (bool(category_of(fact.get('key', ''))) == only_private if only_private
                                         else include_private or not category_of(fact.get('key', '')))]
    if words:
        facts = [fact for fact in facts if all(word in (str(fact.get('key','')).replace('_',' ').replace('.',' ')+' '+str(fact.get('value',''))).casefold() for word in words)]
    private = [fact for fact in facts if category_of(fact.get('key', ''))]
    if only_private:
        facts = private
    elif not include_private:
        facts = [fact for fact in facts if not category_of(fact.get('key', ''))]
    result = {'pack_id': PACK_ID, 'revision': revision, 'found': bool(facts), 'facts': facts[:30], 'truncated': len(facts)>30}
    if not facts or len(facts) > 30:
        # 10.5.1: on a miss or a cut list, the topics there are, so the next look-up can use the right word.
        result['topics'] = sorted(_plain_key(str(fact.get('key', ''))).replace('_', ' ') for fact in visible)
    if not include_private and not only_private and private:
        result['private_hidden'] = len(private)
        result['private_note'] = (f'{len(private)} private (health, money or beliefs) fact(s) match but are hidden: only Aurelius '
                                  'reads them. Use aurelius_memory_recall_private only after the owner has said yes in '
                                  'this conversation.')
    # 10.6.0 (Codex review 30 Nov, approved 1 Dec 2026): the saved briefing can hold mail senders, subjects and
    # calendar entries, so only AURELIUS's own look-up on this PC gets it, never Claude's or Codex's.
    if include_private and not only_private and re.search(r'\b(?:briefing|briefings|agenda)\b', query, re.I):
        from .personal.publication import recall as briefing_recall
        result['briefing_snapshot'] = briefing_recall()
    return result


def _index(db: sqlite3.Connection, revision_id: str, state: dict, stamp: str) -> None:
    text = '\n'.join(str(f.get('key',''))+': '+str(f.get('value','')) for f in state['facts'] if f.get('status','current')=='current')
    tags = json.dumps(['aurelius', 'shared', 'telegram', 'mobile'])
    db.execute('INSERT INTO memory_pack_search_docs(pack_id,revision_id,title,summary,tags_json,content_text,updated_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(pack_id) DO UPDATE SET revision_id=excluded.revision_id,title=excluded.title,summary=excluded.summary,tags_json=excluded.tags_json,content_text=excluded.content_text,updated_at=excluded.updated_at', (PACK_ID,revision_id,PACK_TITLE,state['summary'],tags,text,stamp))
    doc_id = db.execute('SELECT id FROM memory_pack_search_docs WHERE pack_id=?', (PACK_ID,)).fetchone()[0]
    db.execute('DELETE FROM memory_pack_fts WHERE rowid=?', (doc_id,))
    db.execute('INSERT INTO memory_pack_fts(rowid,title,summary,tags,content_text) VALUES(?,?,?,?,?)', (doc_id,PACK_TITLE,state['summary'],'aurelius shared telegram mobile',text))


# Where a save came from. Claude and Codex share this memory with Aurelius since 10.3.0 (owner, 30 Nov 2026:
# "Share everything"), and their saves say so in the fact's note.
ORIGINS = ('telegram', 'mobile', 'desktop', 'claude', 'codex', 'hermes', 'lumo')


def remember(key: str, value: str, origin: str = 'desktop', *, learned: bool = False, private: str | None = None,
             db_path: Path | None = None, known: dict | None = None) -> dict:
    """learned=True marks a fact Aurelius picked up from a chat by itself (memory_learning), not one the user asked to save.
    private ('health', 'financial' or 'beliefs') marks a private fact; one that looks like one is marked anyway.
    known (10.6.0): the memory as current_values() read it earlier; when this fact has changed since (a correction
    through Telegram, Claude or Codex meanwhile), nothing is saved and the result says 'skipped'."""
    if private is not None and private not in PRIVATE_CATEGORIES:
        raise ValueError('Private must be health, financial or beliefs')
    value = validate_value(value)
    plain = normalize_key(key)
    category = category_of(plain) or private or detect_category(plain, value)
    if category and not category_of(plain):
        plain = f'{category}.{plain}'
    return _write(plain, value, origin, False, db_path, learned, known)


def current_values(*, db_path: Path | None = None) -> dict:
    """Every current fact as {key: value}, private ones included (local use only: night learning)."""
    with closing(sqlite3.connect((db_path or database_path()).resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
        state, _ = _load(db)
    return {str(fact.get('key', '')): fact.get('value') for fact in _current(state['facts'])}


def forget(key: str, origin: str = 'desktop', *, db_path: Path | None = None) -> dict:
    """Explicit-user-request operation; old revisions remain recoverable."""
    return _write(key, None, origin, True, db_path, False)


def _write(key: str, value: str | None, origin: str, deleting: bool, db_path: Path | None, learned: bool,
           known: dict | None = None) -> dict:
    key = normalize_key(key)
    if re.search(r'(?:^|[_.-])(?:password|passwd|token|secret|credential|api_key)(?:$|[_.-])', key):
        raise ValueError('Credentials must not be saved as shared memories')
    if origin not in ORIGINS:
        raise ValueError('Origin must be one of ' + ', '.join(ORIGINS))
    path = db_path or database_path()
    if not path.is_file():
        raise ValueError('Msty memory database is unavailable; no save was made')
    stamp = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        with db:
            db.execute('BEGIN IMMEDIATE')
            state, revision = _load(db)
            # The guard (10.5.2): never build on a pack that a save by Msty Go cut to 32 facts.
            restored = _repair(db, state, stamp)
            if restored is not None:
                state, revision = _load(db)
            facts = state['facts']
            # The same fact under its private or its plain key: a fact stays private once marked, and a plain fact
            # that is now recognised as private moves under its private key.
            plain = _plain_key(key)
            aliases = {plain} | {f'{category}.{plain}' for category in PRIVATE_CATEGORIES}
            matching = next((f for f in facts if f.get('key')==key), None) or next((f for f in facts if f.get('key') in aliases), None)
            if matching and not deleting and category_of(matching.get('key','')) and not category_of(key):
                key = matching['key']
            if deleting and matching:
                key = matching['key']
            if known is not None and not deleting:
                # 10.6.0 (Codex review 30 Nov, approved 1 Dec 2026): night learning waits minutes for the local model;
                # a fact the owner corrected meanwhile must not be overwritten by the older learned value.
                then = next((known[k] for k in [*([matching['key']] if matching else []), key, *sorted(aliases)]
                             if k in known), None)
                now = matching.get('value') if matching and matching.get('status', 'current') == 'current' else None
                if then != now:
                    if restored is not None and db_path is None:
                        write_obsidian_page(state, revision)
                    return {'pack_id': PACK_ID, 'revision': revision, 'saved': False,
                            'key': matching['key'] if matching else key, 'value': value,
                            'skipped': 'changed since the night run read the memory'}
            if restored is not None and db_path is None and ((deleting and not matching) or (
                    not deleting and matching and matching.get('key')==key and matching.get('value')==value)):
                write_obsidian_page(state, revision)  # nothing else is saved below, but the guard changed the pack
            if deleting and not matching:
                return {'pack_id':PACK_ID,'revision':revision,'forgotten':False,'key':key,'reason':'not found'}
            if not deleting and matching and matching.get('key')==key and matching.get('value')==value and matching.get('status','current')=='current':
                return {'pack_id':PACK_ID,'revision':revision,'saved':True,'key':key,'value':value,'unchanged':True}
            if not deleting and not matching and len(facts)>=200:
                raise ValueError('Shared memory is full; review it before adding more facts')
            if deleting:
                state['facts'] = [f for f in facts if f.get('key')!=key]
            else:
                # Only moving a fact to its private key (same value) keeps its original note: who said it, and when.
                moved_only = bool(matching) and matching.get('key') != key and matching.get('value') == value and matching.get('note')
                if matching and matching.get('key') != key:
                    facts.remove(matching)
                    matching = {**matching, 'key': key}
                    facts.append(matching)
                note = matching['note'] if moved_only else ('Learned from a '+origin+' chat at ' if learned else 'User-confirmed via '+origin+' at ')+stamp
                fact = {'id':matching.get('id') if matching else str(uuid4()),'key':key,'value':value,'status':'current','note':note}
                if matching:
                    facts[facts.index(matching)] = fact
                else:
                    facts.append(fact)
            state['changes_since_last_revision'] = [('Forgot ' if deleting else 'Saved ')+key+' via '+origin]
            _save_revision(db, state, ('forget:' if deleting else 'remember:')+key, stamp)
        # Read-back occurs after commit before reporting success.
        committed, committed_revision = _load(db)
        saved = any(f.get('key')==key and f.get('value')==value for f in committed['facts'])
        if (not deleting and not saved) or (deleting and any(f.get('key')==key for f in committed['facts'])):
            raise ValueError('Memory verification failed; do not claim a successful save')
    if db_path is None:
        write_obsidian_page(committed, committed_revision)
    return {'pack_id':PACK_ID,'revision':committed_revision,'key':key,('forgotten' if deleting else 'saved'):True,
            **({} if deleting else {'value':value}), **({'private': category_of(key)} if category_of(key) else {}),
            **({'restored_after_msty': restored} if restored else {})}


def _save_revision(db: sqlite3.Connection, state: dict, reason: str, stamp: str) -> int:
    """Arrange the state for Msty Go and store it as the pack's new current revision (inside the caller's transaction)."""
    arrange(state)
    state['summary'] = 'Shared Aurelius memory for Telegram and mobile: facts the user asked to keep and facts learned from chats. '+ '; '.join(str(f.get('key',''))+': '+str(f.get('value','')) for f in state['facts'])[:3000]
    revision_id = str(uuid4())
    # MAX protects against another native writer's revision numbering.
    next_revision = db.execute('SELECT COALESCE(MAX(revision_number),0)+1 FROM memory_pack_revisions WHERE pack_id=?', (PACK_ID,)).fetchone()[0]
    db.execute('INSERT INTO memory_pack_revisions(id,pack_id,revision_number,state_json,revision_reason,created_at) VALUES(?,?,?,?,?,?)', (revision_id,PACK_ID,next_revision,json.dumps(state,ensure_ascii=False),reason,stamp))
    db.execute('UPDATE memory_packs SET current_revision_id=?,updated_at=? WHERE id=?', (revision_id,stamp,PACK_ID))
    _index(db,revision_id,state,stamp)
    return next_revision


def arrange_for_msty(*, db_path: Path | None = None) -> dict:
    """Arrange the existing memory for Msty Go without changing any fact (10.5.1), after putting back what a save by
    Msty Go dropped or cut, if Msty saved it last (the guard, 10.5.2). Reports keys of the facts shown first (never
    private ones) and counts only."""
    path = db_path or database_path()
    if not path.is_file():
        raise ValueError('Msty memory database is unavailable; nothing was changed')
    stamp = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        with db:
            db.execute('BEGIN IMMEDIATE')
            state, revision = _load(db)
            restored = _repair(db, state, stamp)
            before = json.dumps([state['facts'], state.get('durable_summary')], ensure_ascii=False)
            arrange(state)
            changed = json.dumps([state['facts'], state.get('durable_summary')], ensure_ascii=False) != before
            if changed:
                state['changes_since_last_revision'] = ['Arranged for Msty Go (no fact changed)']
                revision = _save_revision(db, state, 'arrange', stamp)
            changed = changed or restored is not None
        committed, revision = _load(db)
    if changed and db_path is None:
        write_obsidian_page(committed, revision)
    current = _current(committed['facts'])
    return {'revision': revision, 'changed': changed, 'facts': len(current),
            'shown_first': [f['key'] for f in current[:MSTY_PROMPT_FACTS] if not category_of(f.get('key', ''))],
            'index_chars': len(committed.get('durable_summary', '')),
            'msty_saved': restored is not None, 'restored': restored or 0}


def repair_after_msty(*, db_path: Path | None = None) -> dict:
    """The guard on its own (10.5.2): does nothing unless Msty Go saved the pack last. Counts only."""
    path = db_path or database_path()
    if not path.is_file():
        raise ValueError('Msty memory database is unavailable; nothing was changed')
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
        _, revision = _load(db)
        msty_saved = _written_by_msty(_current_reason(db))
    if not msty_saved:
        return {'revision': revision, 'msty_saved': False, 'restored': 0}
    report = arrange_for_msty(db_path=db_path)
    return {'revision': report['revision'], 'msty_saved': report['msty_saved'], 'restored': report['restored']}


def vault_root() -> Path:
    configured = os.environ.get('CONSENSUS_SECOND_BRAIN')
    if configured:
        return Path(configured)
    from core.paths import on_portable_drive
    return on_portable_drive('Obsidian', 'CONSENSUS_SYSTEM')


def _cell(text: str) -> str:
    return ' '.join(str(text).split()).replace('|', '\\|')


def _fact_rows(facts: list) -> list[str]:
    rows = []
    for fact in sorted(facts, key=lambda f: str(f.get('key', ''))):
        note = str(fact.get('note', ''))
        how = re.sub(r'\s+at\s+(\d{4}-\d{2}-\d{2}).*$', r', \1',
                     note.replace('User-confirmed via ', 'told via ').replace('Learned from a ', 'learned from a '))
        rows.append(f"| {_cell(_plain_key(str(fact.get('key', ''))).replace('_', ' '))} | {_cell(fact.get('value', ''))} | {_cell(how)} |")
    return rows or ['| (nothing yet) | | |']


def _page_facts(state: dict) -> list:
    """Copies of the current facts, each that looks private under its private key (10.49.1), whoever saved it."""
    facts = [dict(fact) for fact in _current(state.get('facts', []))]
    _mark_private(facts)
    return facts


def obsidian_page(state: dict, revision: int) -> str:
    """The Obsidian view of the shared memory (10.4.0): every current fact except private ones."""
    facts = _page_facts(state)
    shown = [f for f in facts if not category_of(f.get('key', ''))]
    hidden = len(facts) - len(shown)
    lines = ['# Shared memory', '',
             "Written automatically from AURELIUS's shared memory, which AURELIUS (Telegram and phone), Claude and Codex all "
             'use. Do not edit it here: tell any of them instead ("remember that...", "forget..."). Changes made on this '
             'page are overwritten.', '',
             f"Updated {datetime.now().strftime('%Y-%m-%d %H:%M')} (memory revision {revision}).", '',
             '| What | Detail | How it was saved |', '| --- | --- | --- |', *_fact_rows(shown), '',
             f'**Health, money, politics and beliefs: {hidden} private fact(s)** are on the private page '
             '(Private/Health and Money). '
             'AURELIUS reads them; Claude and Codex open it only when you say yes.', '']
    return '\n'.join(lines)


def private_obsidian_page(state: dict, revision: int) -> str:
    """The private page: private facts only. Claude and Codex must not open it without the owner's yes. Its file
    keeps its 10.4.0 name, which the agents' rules point to, though it also holds politics and beliefs since 10.5.0."""
    facts = _page_facts(state)
    lines = ['# Health, money, politics and beliefs (private)', '',
             "**Private.** Claude and Codex must not open this page unless the owner says yes in that conversation. "
             'AURELIUS reads these facts on this PC. Any of the three may update them when the owner mentions a health, '
             'money, political or religious matter, without reading this page.', '',
             "Written automatically from AURELIUS's shared memory. Do not edit it here: tell AURELIUS, Claude or Codex "
             'instead. Changes made on this page are overwritten.', '',
             f"Updated {datetime.now().strftime('%Y-%m-%d %H:%M')} (memory revision {revision}).", '']
    for category, title in CATEGORY_TITLES.items():
        lines += [f'## {title}', '', '| What | Detail | How it was saved |', '| --- | --- | --- |',
                  *_fact_rows([f for f in facts if category_of(f.get('key', '')) == category]), '']
    return '\n'.join(lines)


def _replace_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # A unique temporary name, so two saves at the same moment (Telegram and Claude, say) never share one file.
    # The clock alone is not enough: on Windows two saves a moment apart can read the same time_ns (10.19.0).
    temporary = path.with_name(f'{path.name}.{os.getpid()}.{time.time_ns()}.{uuid4().hex[:8]}.tmp')
    try:
        temporary.write_text(text, encoding='utf-8')
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


def write_obsidian_page(state: dict, revision: int, vault: Path | None = None) -> Path | None:
    """Refresh both Obsidian pages after a save. Best effort: a missing vault never fails a save."""
    try:
        root = vault or vault_root()
        if not root.is_dir():
            return None
        page = root.joinpath(*OBSIDIAN_PAGE)
        _replace_file(page, obsidian_page(state, revision))
        _replace_file(root.joinpath(*PRIVATE_OBSIDIAN_PAGE), private_obsidian_page(state, revision))
        return page
    except OSError:
        return None


def mark_private_facts(*, db_path: Path | None = None) -> dict:
    """Move existing facts that look private (health, money, beliefs) under their private key. Reports counts only."""
    path = db_path or database_path()
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
        state, _ = _load(db)
    moved = dict.fromkeys(PRIVATE_CATEGORIES, 0)
    for fact in list(state['facts']):
        key = str(fact.get('key', ''))
        if fact.get('status', 'current') != 'current' or category_of(key):
            continue
        category = detect_category(key, fact.get('value'))
        if category:
            remember(key, str(fact.get('value', '')), 'desktop', private=category, db_path=db_path,
                     learned=str(fact.get('note', '')).startswith('Learned'))
            moved[category] += 1
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
        state, revision = _load(db)
    total = sum(1 for f in state['facts'] if f.get('status', 'current') == 'current')
    private = sum(1 for f in state['facts'] if f.get('status', 'current') == 'current' and category_of(f.get('key', '')))
    if db_path is None:
        write_obsidian_page(state, revision)
    return {'marked_now': moved, 'private_total': private, 'facts_total': total, 'revision': revision}


def main() -> int:
    parser = argparse.ArgumentParser(description='Aurelius shared native Memory Bank helper')
    parser.add_argument('action',choices=('recall','remember','forget','mark-private','obsidian','arrange','repair'))
    parser.add_argument('--query',default='')
    parser.add_argument('--key')
    parser.add_argument('--value')
    parser.add_argument('--origin',choices=ORIGINS,default='desktop')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        if args.action=='arrange':
            result = arrange_for_msty()
        elif args.action=='repair':
            result = repair_after_msty()
        elif args.action=='mark-private':
            result = mark_private_facts()
        elif args.action=='obsidian':
            with closing(sqlite3.connect(database_path().resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
                state, revision = _load(db)
            result = {'page': str(write_obsidian_page(state, revision)), 'revision': revision}
        elif args.action=='recall':
            result = recall(args.query)
        elif args.action=='remember':
            result = remember(args.key,args.value,args.origin)
        else:
            result = forget(args.key,args.origin)
        print(json.dumps(result,ensure_ascii=False))
        return 0
    except (ValueError,sqlite3.Error,OSError) as error:
        print(json.dumps({'saved':False,'error':str(error)},ensure_ascii=False))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
