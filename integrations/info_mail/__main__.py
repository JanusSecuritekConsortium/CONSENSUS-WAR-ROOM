"""Check a shared company mailbox by fixed rules.

    python -m integrations.info_mail setup [--sender]        type a mailbox password in a small window
    python -m integrations.info_mail preview [--days N] [--html FILE] [--for ADDRESS]  one recipient's own copy
    python -m integrations.info_mail test ADDRESS [--days N]  send one marked test to one listed recipient
    python -m integrations.info_mail daily                    the scheduled report; does nothing until it is turned on
    python -m integrations.info_mail news [--preview | --test ADDRESS] [--part PART] [--html FILE]  the morning or afternoon news; also off until turned on
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from integrations.attention import log
from integrations.msty.personal import store
from integrations.msty.personal.actions import smtp_connection
from integrations.msty.personal.connectors import public_reason

from . import news, reader, sender, settings


def setup(for_sender: bool) -> None:
    import tkinter as tk
    from tkinter import ttk
    chosen = settings.load()
    account = sender.account(chosen) if for_sender else chosen['account']

    def try_login():
        if for_sender:
            smtp_connection(account).quit()  # signs in and leaves; no email is written
        else:
            reader.read(account, datetime.now(timezone.utc) - timedelta(days=1))

    window = tk.Tk()
    window.title('Mailbox password')
    frame = ttk.Frame(window, padding=16)
    frame.pack()
    ttk.Label(frame, text=f'Password for {account["username"]}').pack(anchor='w')
    entry = ttk.Entry(frame, show='*', width=45)
    entry.pack(pady=6)
    entry.focus()
    message = tk.StringVar(value='It is encrypted for your Windows user on this computer.')
    ttk.Label(frame, textvariable=message, wraplength=330).pack(anchor='w')

    def save(_event=None):
        password = entry.get()
        entry.delete(0, 'end')
        if not password:
            message.set('Type the password first.')
            return
        previous = store.secret_read(account['id'])
        store.secret_write(account['id'], {'password': password})
        try:
            try_login()
        except Exception as error:
            store.secret_write(account['id'], previous)
            message.set(f'Not saved: {public_reason(error)}. Repeated wrong passwords can lock the mailbox.')
            return
        message.set('Saved, and the sign-in worked. You can close this window.')

    entry.bind('<Return>', save)
    ttk.Button(frame, text='Test and save', command=save).pack(anchor='e', pady=(8, 0))
    window.lift()
    window.attributes('-topmost', True)
    window.mainloop()


def saved(account_id: str) -> bool:
    return bool(store.secret_read(account_id).get('password'))


def main(argv=None) -> int:
    if sys.stdout:  # the scheduled job runs without a console
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(prog='python -m integrations.info_mail', description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('setup').add_argument('--sender', action='store_true')
    show = commands.add_parser('preview')
    show.add_argument('--html')
    show.add_argument('--for', dest='person', default='', metavar='ADDRESS')
    trial = commands.add_parser('test')
    trial.add_argument('address')
    for command in (show, trial):
        command.add_argument('--days', type=int, choices=range(1, 61), metavar='N')
    commands.add_parser('daily')
    bulletin = commands.add_parser('news')
    bulletin.add_argument('--part', choices=tuple(news.WINDOWS), help='for a preview or test; the job goes by the clock')
    bulletin.add_argument('--html')
    evening = bulletin.add_mutually_exclusive_group()
    evening.add_argument('--preview', action='store_true')
    evening.add_argument('--test', metavar='ADDRESS')
    args = parser.parse_args(argv)
    if args.command == 'setup':
        setup(args.sender)
        return 0
    if args.command == 'news' and (args.preview or args.test):
        now, chosen = datetime.now(timezone.utc), settings.load()
        part = args.part or news.part_of(now) or 'afternoon'
        built = news.compose(chosen, now, part)
        if args.html:
            Path(args.html).write_text(built['html'], encoding='utf-8')
        if args.test:
            refused = sender.deliver(built, chosen, [args.test], test=True)
            print('Refused by the server.' if refused else f'Test accepted by the server: [TEST] {built["subject"]}')
            return 1 if refused else 0
        print(f'NOT SENT\nTo: {", ".join(built["to"])}\nSubject: {built["subject"]}\n\n{built["text"]}')
        return 0
    if args.command in ('daily', 'news'):
        event = 'info_mail' if args.command == 'daily' else 'info_mail_news'
        try:
            result = sender.daily() if args.command == 'daily' else news.daily()
        except Exception as error:
            log.event(event, result='failed', error=type(error).__name__)
            return 1
        log.event(event, result=result)
        return 0 if result in ('sent', 'off', 'already sent today', 'outside window') else 1

    chosen = settings.load()
    if not saved(settings.ACCOUNT_ID) or (args.command == 'test' and not saved(settings.SENDER_ID)):
        print('A mailbox password is not saved yet. Run "setup" (or "setup --sender") first.', file=sys.stderr)
        return 1
    now = datetime.now(timezone.utc)
    person = args.address if args.command == 'test' else args.person
    if person and person.casefold() not in {address.casefold() for address in chosen['recipients']}:
        print('That address is not a recipient.', file=sys.stderr)
        return 1
    built, complete = sender.collect(chosen, now - timedelta(days=args.days or chosen.get('days', 1)), now, person=person)
    if person:
        built['to'] = [person]
    if args.command == 'test':
        if not complete:
            print('Not sent: ' + built['text'], file=sys.stderr)
            return 1
        refused = sender.deliver(built, chosen, [args.address], test=True)
        print('Refused by the server.' if refused else
              f'Test accepted by the server: {chosen["sender"]} to {args.address} | [TEST] {built["subject"]}')
        return 1 if refused else 0
    if args.html:
        Path(args.html).write_text(built['html'], encoding='utf-8')
    print(f'NOT SENT\nFrom: {built["from"]}\nTo: {", ".join(built["to"])}\nSubject: {built["subject"]}\n\n{built["text"]}')
    return 0 if complete else 1


if __name__ == '__main__':
    sys.exit(main())
