# Shared mailbox report

A daily email that lists every new message in a shared company mailbox, inbox and spam, sorted by fixed sender rules.
It uses no language model: in a test on one month of real mail, four local models each left out or invented emails.

- **Reads only.** Folders are opened read-only and only the sender, subject and arrival time are fetched, so nothing is
  marked read, moved or deleted.
- **Complete or not at all.** If a folder or a message cannot be read, a short "NOT CHECKED" warning is sent instead of
  a partial list. A sender no rule covers is listed under "Unsorted".
- **Fixed recipients.** It is sent from the assistant's mailbox, never from the watched one, and only to the recipients
  in the private settings.
- **No gaps.** Each report starts where the last sent one ended, at most 60 days back, and at most one is sent a day.

The settings (addresses, servers, recipients, rules, and `daily`, which turns the daily email on) are in
`info-mail.json` in the private store, with the same shape as `EXAMPLE` in `settings.py`. Passwords are stored there
separately, encrypted for the Windows user. The mailbox is deliberately not in `accounts.json`: every IMAP account there
also joins the mail sorter, which moves email.

```powershell
python -m integrations.info_mail setup             # type the watched mailbox's password
python -m integrations.info_mail setup --sender    # type the sending mailbox's password
python -m integrations.info_mail preview --days 7  # show the email without sending it
python -m integrations.info_mail test ADDRESS      # send one marked test to one listed recipient
python -m integrations.info_mail daily             # what the scheduled job runs
```

The Windows job is `\CONSENSUS\Shared mailbox report`. Results are logged as `info_mail` in the attention event log,
without senders or subjects. Tests: `tests/test_info_mail.py`.
