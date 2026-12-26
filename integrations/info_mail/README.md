# Shared mailbox report

A daily email that lists every new message in a shared company mailbox, inbox and spam, sorted by fixed sender rules.
It uses no language model: in a test on one month of real mail, four local models each left out or invented emails.

- **Reads only.** Folders are opened read-only and only the sender, subject and arrival time are fetched, so nothing is
  marked read, moved or deleted.
- **Complete or not at all.** If a folder or a message cannot be read, a short "NOT CHECKED" warning is sent instead of
  a partial list. A sender no rule covers is listed under "Unsorted".
- **A title that sums up the day.** It names the day covered and the newest email from the most important section, in the
  order of the rules. Subjects found in spam or from unknown senders are listed in the report but never quoted in the title.
- **Fixed recipients.** It is sent from the assistant's mailbox, never from the watched one, and only to the recipients
  in the private settings.
- **Private sections.** `hidden` in the private settings leaves whole sections, or emails with certain words in the sender
  or subject, out of one recipient's copy: list, counts and title. That person gets a separate email, which always says it
  is partial. A misspelt address or section stops the sending instead of showing too much.
- **No gaps.** Each report starts where the last sent one ended, at most 60 days back, and at most one is sent a day.
  Each folder's last message number is remembered, so an email is listed once even when the mail server's clock differs
  from this computer's. The first report, and one after the server renumbers a folder, goes by arrival time. When more
  than 60 days were missed, the report names the dates that were not checked.
- **Nobody is skipped.** A recipient the mail server refused gets their own report next time, covering the missed period.

The same recipients can also get the **news** by email (`news.py`), once between 08:00 and 12:00 and once between 17:30
and 20:30. It carries Lumo's own English brief when Lumo saved one for that part of the day, under exactly this name in
the briefing vault's `Lumo` folder: `YYYY-MM-DD-morning-en.md` or `YYYY-MM-DD-afternoon-en.md`. Otherwise it holds public
headlines and their links, fetched for that email. No other file in that folder is ever emailed, and briefings, calendar,
tasks, personal mail and shared-folder excerpts are never read for it.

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
python -m integrations.info_mail news --preview    # show the news email without sending it (--part morning)
python -m integrations.info_mail news              # what both news jobs run; off until `news` is true
```

The Windows jobs are `\CONSENSUS\Shared mailbox report`, `\CONSENSUS\Morning news email` and `\CONSENSUS\Evening news email`. Results are logged as
`info_mail` and `info_mail_news` in the attention event log,
without senders or subjects. Tests: `tests/test_info_mail.py`.
