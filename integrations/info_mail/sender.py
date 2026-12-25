"""Send the report from the assistant's own mailbox, and remember up to when email was reported.

A test goes to one listed recipient and changes nothing. The daily report runs only when the private setting
"daily" is true, and starts where the last sent report ended, so a day with the computer off is not lost.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import make_msgid
import json

from integrations.msty.personal import store
from integrations.msty.personal.actions import smtp_connection
from integrations.msty.personal.connectors import public_reason

from . import reader, report, settings

LONGEST = timedelta(days=60)


def account(chosen: dict) -> dict:
    smtp = chosen['smtp']
    return {'id': settings.SENDER_ID, 'kind': 'imap', 'username': chosen['sender'], 'host': smtp['host'],
            'smtp_host': smtp['host'], 'smtp_port': smtp['port'], 'smtp_tls': smtp['tls']}


def state_path():
    return store.ROOT / 'info-mail-state.json'


def load_state() -> dict:
    try:
        return json.loads(state_path().read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}


def save_state(state: dict) -> None:
    temp = state_path().with_suffix('.tmp')
    temp.write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
    temp.replace(state_path())


def warning(chosen: dict, error: Exception) -> dict:
    return report.warning(chosen, str(error) if isinstance(error, reader.Incomplete) else public_reason(error))


def collect(chosen: dict, since: datetime, now: datetime, *, person: str = '') -> tuple[dict, bool]:
    """The finished report (`person`'s own copy, if given), or a plain warning when the mailbox could not be read in full."""
    try:
        return report.build(reader.read(chosen['account'], since, now), chosen, since, now,
                            hide=settings.hidden_for(chosen, person)), True
    except Exception as error:
        return warning(chosen, error), False


def deliver(built: dict, chosen: dict, recipients: list[str], *, test=False, connect=smtp_connection) -> list[str]:
    """Send to these recipients only, and return those the server refused."""
    allowed = {address.casefold() for address in chosen['recipients']}
    if not recipients or any(address.casefold() not in allowed for address in recipients):
        raise ValueError('The report may only go to the recipients in the private settings')
    settings.check(chosen)
    if 'hide' in built and any(settings.hidden_for(chosen, address) != built['hide'] for address in recipients):
        raise ValueError('This copy was not made for every one of these recipients')
    message = EmailMessage()
    message['From'] = f'{chosen.get("signature", "Aurelius")} - Automated Assistant <{chosen["sender"]}>'
    message['To'] = ', '.join(recipients)
    message['Subject'] = ('[TEST] ' if test else '') + built['subject']
    message['Message-ID'] = make_msgid(domain=chosen['sender'].rpartition('@')[2])
    message['Auto-Submitted'] = 'auto-generated'  # asks other mailboxes not to answer automatically
    message.set_content(built['text'])
    message.add_alternative(built['html'], subtype='html')
    client = connect(account(chosen))
    try:
        refused = client.send_message(message, from_addr=chosen['sender'], to_addrs=recipients)
    finally:
        try:
            client.quit()  # the email is already accepted here: a failed goodbye must not look like a failed send
        except Exception:
            client.close()
    return sorted(refused or {})


def daily(now: datetime | None = None, *, connect=smtp_connection) -> str:
    """Send today's report, once a day.

    Someone the mail server refused gets their own report next time, from the start of the first period they missed;
    the others get the normal one. People who may see different sections get separate emails. The state is saved after
    every accepted email, so a failure later on neither loses nor repeats anyone's report."""
    chosen = settings.load()
    if chosen.get('daily') is not True:
        return 'off'
    now = (now or datetime.now(timezone.utc)).replace(microsecond=0)  # arrival times have whole seconds
    state = load_state()
    last = datetime.fromisoformat(state['reported_until']) if state.get('reported_until') else None
    if last and last.astimezone(report.TZ).date() == now.astimezone(report.TZ).date():
        return 'already sent today'
    usual, limit = last or now - timedelta(days=chosen.get('days', 1)), now - LONGEST
    missed = {address: datetime.fromisoformat(start) for address, start in state.get('missed', {}).items()}
    # Everyone's own start, by address; whoever is no longer a recipient is forgotten.
    waiting = {address.casefold(): missed.get(address.casefold(), usual) for address in chosen['recipients']}
    late = {address: start for address, start in waiting.items() if address in missed}
    seen: dict = {}
    try:
        # Past the longest period the numbers would bring back email older than the limit: go by time then.
        emails = reader.read(chosen['account'], max(usual, limit), now, seen=seen,
                             marks=state.get('folders') if usual >= limit else None,
                             earlier=max(min(late.values()), limit) if late else None)
        reports = []
        for start in [None, *sorted(set(late.values()))]:  # the usual report first
            people = [a for a in chosen['recipients'] if late.get(a.casefold()) == start]
            begins = max(start or usual, limit)
            mine = [e for e in emails
                    if not e.get('reported') or (start and datetime.fromisoformat(e['date']) >= begins)]
            copies: list[tuple[dict, list[str]]] = []  # what a copy leaves out, and who gets it
            for address in people:
                hide = settings.hidden_for(chosen, address)
                same = next((group for hidden, group in copies if hidden == hide), None)
                if same is None:
                    copies.append((hide, [address]))
                else:
                    same.append(address)
            for hide, group in copies:
                reports.append((group, report.build(mine, chosen, begins, now, hide=hide,
                                                    unchecked=(start or usual) if (start or usual) < limit else None)))
    except Exception as error:  # after a warning, the next report starts at the same point again
        deliver(warning(chosen, error), chosen, chosen['recipients'], connect=connect)
        return 'warning sent: the mailbox could not be read'
    failure, sent = None, False
    for people, built in reports:
        try:
            refused = {address.casefold() for address in deliver(built, chosen, people, connect=connect)}
        except Exception as error:  # smtplib also raises when every recipient is refused
            failure = error
            continue
        accepted = {address.casefold() for address in people} - refused
        if not accepted:
            continue
        sent = True
        waiting = {address: start for address, start in waiting.items() if address not in accepted}
        save_state({'reported_until': now.isoformat(), 'folders': seen,
                    'missed': {address: start.isoformat() for address, start in waiting.items()}})
    if not sent:  # nobody has it: nothing is saved, and the next run covers the same period
        raise failure or RuntimeError('Every recipient was refused')
    if waiting:
        return f'sent, but {len(waiting)} recipient(s) were not reached; their next report covers this period too'
    return 'sent'
