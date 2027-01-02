# Changelog

## 10.50.6 - a long question keeps its news (2027-01-02)

- **News that shares two neighbouring words with the question now counts as about it**, such as "European Council" (proposal
  134). The longer a question, the more of its words an article had to share, up to four. In the vote of 2 Jan words such as
  "club", "newsletter" and "checked" raised that number, and all 120 articles were left out.
- Only news changes. Archive briefs and earlier votes keep their stricter rule, and BELLATOR still gets at most 12 articles.

## 10.50.5 - the mail sorter reads Ajax's loose answers (2027-01-02)

- **A conversation no longer fails at every scan because of missing quotation marks.** Ajax sometimes leaves them off the
  field names of its answer, and gives the same answer each time. The sorter puts them back, also when filing emails into folders.
- **An answer that still cannot be used is asked for once more**, with the fault named, before the conversation is left for
  the next scan.

## 10.50.4 - dated and readable news, and no invented agreement (2027-01-02)

Five small fixes from the evening review of 1 Jan and two faults from that night's vote.

News the voters read:

- **News from The Record is no longer garbled.** Its feed does not name its character set in the header, so "customers’" was
  stored as "customersâ€™" and an exact quote could be refused. The file's own declaration now counts.
- **European Council press releases have their date.** The feed gives it in a field that was not read, so none of them could
  support an approval.
- **Undated news comes after dated news.** It was sorted by its download time, so it could push yesterday's news out.
- **One broken article address no longer stops the refresh of the later feeds.** The article is kept without an address. A
  broken link on a page that lists feeds no longer stops it either.

Lists and reports:

- **More numbers written as words are read as numbers**, in English and Spanish. "Eighteen days" and "nineteen days" were
  "Settled", and "fourteen days" and "14 days" were "Voters differ".
- **One broad condition no longer makes two unrelated ones "Settled".** With "encrypted storage", "encrypted storage, daily
  backups" and "daily backups", both were shown as required by every voter. They now go to "For you to decide". Verdicts are
  not affected.
- **The readable verdict report shows the exact quote under each source.** Until now only the JSON file had it.

## 10.50.3 - WhatsApp connects again (2027-01-01)

- **The WhatsApp listener uses neonize 0.15.0.** With 0.5.2 it kept running but no longer connected, so the local copy stopped
  on 21 December. After the update and a restart it connected with the existing link; no new QR code was needed.

## 10.50.2 - clearer rules for the mail sorter (2027-01-01)

- **The mail sorter tells the model plainly who has the next move.** Ajax, AURELIUS's new model, understood that an email
  needed a reply but noted it as waiting on the sender, so it was never listed. The instructions now decide by the last
  message, with examples. On 20 invented emails Ajax went from 0 to 8 of 8 replies owed, with no false alarms.

## 10.50.1 - AURELIUS's model stays out of the vote (2027-01-01)

- **The assistant's models never stand in for a voter.** When RATIONALIS's own model failed, AURELIUS's model could take its
  place, because both descend from Qwen. Models named after AURELIUS or Ajax are now left out of every voter's backups. A
  voter with no other installed backup reports the failure openly, as before.

## 10.50.0 - the report says when news did not fit (2027-01-01)

Proposal 128 (owner, 1 Jan: "Yes, build 128").

- **You are told when a voter could not read all the news found for it**, for example "BELLATOR read 8 of 12 news items;
  the rest did not fit." Until now this was only in the system log.
- The line is in the saved report, the cable and the results on the phone, in Claude and Codex and on the web. It gives
  the most items the voter read in one round. When everything fitted, there is no line.
- Nothing changes in what the voters read or how votes are decided.

## 10.49.8 - room for the news (2027-01-01)

- **Your startup brief makes room before any news is dropped.** When a prompt is too long, the brief is now shortened once,
  to about half, before BELLATOR loses a news item. Until now all the news went first, so BELLATOR read 1 of 12 news items in
  the night vote of 31 Dec and none in that of 1 Jan. Archive references still go before the brief. Voters without news keep
  the old order, and a prompt that fits keeps the whole brief (proposal 130).
  Measured on two questions with the current news: 2 of 12 items kept instead of none, and 6 instead of 4.

## 10.49.7 - news for desktop votes, and current news first (2027-01-01)

Two small fixes and four faults, from the night vote and the evening review of 31 Dec.

What the voters read:

- **A vote in the desktop program gets news again.** It looked for the news beside its own program file, where the feed
  refresh never puts any. It now reads the same news as phone, web and command-line votes.
- **Current news is read before old news.** The 120 best matches of any age were kept first, so articles too old to
  support an approval could crowd out this week's.
- **A voter can no longer cite a source that only another voter had, in the same round.** From the next round on it can,
  as before.
- **Switching off the RSS news source works for BELLATOR too.** Nothing is downloaded or given to a voter; the stored
  articles stay.

Lists and records:

- **Two different requests are no longer shown as "Voters differ".** A window for undoing updates and a maintenance window
  for a router were paired because they shared two words. They must now share at least half of the shorter one's subject
  words. Verdicts are not affected.
- **The exported verdict says what was asked and why ARBITER decided so.**

## 10.49.6 - news that fits, conditions grouped right, and names that need a quote (2026-12-31)

One small fix and six faults, from the night vote and the evening review of 30 Dec.

What the voters read:

- **BELLATOR's prompt no longer repeats itself, so more news fits in it.** Each news and archive text is printed once, the
  question twice instead of up to six times, and the instructions once. When a prompt is still too long, the feeds'
  health reports go first, before any reference, news item or earlier vote. The number of news items follows what is left.
- **A collection's name needs a quote also when its passages were cut from the prompt.** "S2 Underground GhostNotes" with
  an empty list was accepted without one in later rounds.
- **The saved items of a data source that is switched off are no longer given to a voter.**

Lists and news:

- **Conditions are grouped by what they share most, whatever the voters' order.** Two conditions about security updates
  were listed apart because one about staff time also said "confirm" and "updates". Words such as "confirm" and "ensure"
  no longer count as a subject. Verdicts are not affected.
- **An article that a switched-off feed brought first comes back** when another feed still publishes it.
- **A corrected article keeps its new address**, so a citation leads to the corrected page.

Web API:

- **A stuck live listener no longer holds up the answer.** It is disconnected after 5 seconds.

## 10.49.5 - news from the right publisher, and longer questions searched whole (2026-12-30)

Two small fixes and three faults from the evening review of 29 Dec, and an approved proposal.

News the voters read:

- **One publisher's article can no longer overwrite another's.** Two feeds that number their articles the same way
  ("123") were merged into one item, with the first publisher's name and the second one's text. A correction in the same
  feed still replaces the old text, and the same address in two feeds is still one item.
- **News from a feed that is switched off or quarantined is no longer given to a voter.** It stays stored, so a feed that
  is switched on again has its news back.
- **The whole question is searched, not only its first 12 words**, without common words and with accents kept. "sanción"
  was looked for as "sanci" and found nothing.
- **Cached RSS news needs an exact quote and passes the 14-day age check**, as GDELT news already did (proposal 125;
  owner, 29 Dec: "Only close the gap").

Verdicts and lists:

- **A decision record that could not be written is reported.** The verdict is kept and says "Not saved to decision log".
  Until now it was shown as saved.
- **A minus sign before a currency sign counts.** "Above -$5" and "above $5" are no longer "Settled"; they go to "For you
  to decide". The verdict itself is not affected.

## 10.49.4 - limits in maths code, minus signs and passages voters can read (2026-12-29)

The fault found in the night vote of 28 Dec, and four small fixes and one fault from that evening's review.

Voters:

- **A passage another voter cited can now be read, not only cited.** Until now it counted as supplied, but its text was
  not in the prompt, so a voter that repeated the citation had nothing to quote and was sent back. From the second round
  on, the prompt holds these passages, each once. When the prompt is too long they are left out before any earlier round
  is. Nobody sees what another voter cited in a round that is still going on.
- **A minus sign at the start of a condition is kept.** "-5 C maximum" was saved as "5 C maximum". A dash used as a
  bullet still goes.
- **"RISKS: none" is no longer saved as a risk called "none"**, as for conditions and suggestions.
- **Each cut-off answer of an online voter counts in full against the vote's token budget**, the second one too.

Window and lists:

- **A limit written as a maths code is understood.** "$\le$ 5" is shown as "≤ 5" in the "Settled / For you to decide"
  lists, agrees with "at most 5", and no longer counts as settled against "$\ge$ 5". Amounts of money stay as written.
- **The owner's answer typed in the window keeps its line breaks**, as answers from the phone and the web already did.

## 10.49.3 - one answer limit for command-line votes too (2026-12-28)

- **A command-line vote now limits a voter's whole answer time** (proposal 124; owner, 28 Dec: "Yes, add it"), as phone,
  MCP and web votes have since 10.39.0. Until now its limit counted only silence. The answer is also streamed, so the
  night test votes run the way a phone vote does.

## 10.49.2 - empty reasons, settings-file passwords and five approved faults (2026-12-28)

The fault found in the night vote of 27 Dec, five small fixes from that evening's review, and five approved faults
(owner, 26 Dec: "Yes, include them").

Voters:

- **Two quote marks alone no longer count as a reason.** A voter that writes `""` as its reason for changing its vote is
  asked for one, and no empty "Review requested" is shown.
- **Questions sent from the phone, Claude, Codex or the web keep their line breaks** (78), so a list, a table or code
  reaches the voters as written. The owner's answers from there do too. Questions from other systems stay on one line.
- **An online voter's call that might go over the vote's token budget is not made** (79); its local model answers. Until
  now only the subscription routes checked this first.
- **With personal sharing off, the voters' track record is withheld too** when there are no earlier votes beside it.
- **Swapped actions are no longer "Settled"**: "allow retrieval but block deletion" against "block retrieval but allow
  deletion" goes to "For you to decide". Verdicts are not affected.

Window and records:

- **An error while the question window opens no longer loses a finished vote.** It ends with its current result, as with
  SKIP.
- **A vote without a decision trace can be inspected** (87): the trace viewer lists it from the saved history.
- **The live Decision Explorer no longer counts the earlier answer of a voter that was not asked** (85).
- **An outcome can be recorded for a vote that only session memory holds** (83), and it counts in the track record.

AURELIUS and the vault search:

- **Passwords in the style of a settings file** (`SMTP_PASSWORD=x`, `client_secret=x`) are left out of the vault search
  and refused by the shared memory.
- **A promise that arrives before the first scan is tracked** under "Waiting on others", dated from the request.

## 10.49.1 - five faults from Codex's deep review (2026-12-27)

Codex reviewed the whole program and Claude checked each finding against the code before fixing it.

- **Private facts stay hidden when the memory is busy.** If Msty Go had just saved a private fact under an ordinary name
  and the database was locked, Claude or Codex could be given it as an ordinary fact. What looks private is now
  recognised at every look-up, and on the Obsidian pages, whether or not the repair could be saved.
- **The ChatGPT voter really has no tools.** Its read-only sandbox still let the model open files on this PC through its
  image viewer, without a trace in its output. Its tools are now switched off one by one, and an answer that used one
  is discarded. It also no longer sends the project's or the owner's `AGENTS.md`, the list of installed skills or
  folder names with each vote. It uses its own empty profile, so it needs one sign-in of its own
  (`docs/ONLINE_MODELS.md`).
- **Opposite conditions are no longer "Settled".** "Turn on audit logging" against "Turn off audit logging", "allow"
  against "block", and a "not" that applies to different things are shown under "For you to decide". Verdicts are not
  affected.
- **Importing the old history never replaces a damaged one.** It stops and leaves the file as it is, waits for a vote
  that is being saved, and no longer pushes out real votes when the history is full.
- **"I'll send it tomorrow" no longer ends a reminder.** While the other person still owes the next step, the item stays
  under "Waiting on others".

## 10.49.0 - fewer good answers lost, and clearer "Settled" lists (2026-12-27)

Four small fixes from the review of 26 Dec, and fifteen approved faults (owner, 26 Dec: "Yes, take it over" and "Yes,
include them").

Voters lose fewer answers to a slip:

- **A refused answer is no longer mistaken for a time-out** when the passage it cites says "timed out" or "context
  window". The voter gets its correction and its backup, as promised.
- **Replies to other voters in round 1 are left out** instead of costing the vote (119). The log says so
  (`first_round_replies_ignored`).
- **A stray semicolon in a JSON answer** no longer makes the whole answer unreadable (120).
- **The correction for a wrong source** also says that an earlier vote needs its exact number and an exact quote (121).
- **A quote from a news headline is accepted**, not only one from the text below it (94).

The "Settled / For you to decide" lists no longer call different conditions agreed:

- several amounts tied to different subjects (118, begun by Codex), "$5 million" and "$5 billion" (81), "MB" and "Mb" (82),
  "before" and "after" (89), "and" and "or" (95), ".5%" and "5%" (113), "if" and "unless" (114). "Disability" and "stopwatch"
  no longer count as a "not" (92). The verdict itself is not affected.

Elsewhere:

- **An error while the question window closes no longer loses the owner's answer.**
- **The DIRECTORATE's stored report holds the "Not saved to ..." warning** when a save fails.
- **A long question from a voter is shown whole up to 600 characters**, and a longer one ends with "...".
- **RETRY repeats the first try exactly**, with the "Proposal only" choice it was sent with (98).
- **The vault search leaves out a password in a table or with a Spanish, Catalan or Dutch label** (112), and finds a note
  when only its file name holds the word (116).

## 10.48.0 - Lumo's briefs in the news emails (2026-12-26)

- **The news email goes out twice a day, in the morning and in the afternoon, with Lumo's own English brief.** It
  shows Lumo's sources and warnings, and says that an AI wrote it and no person checked it. On a day without that
  file, the email carries the public headlines as before.
- **Only two exact file names can be emailed**, so nothing else in the Lumo folder reaches a colleague.
- **An afternoon brief from Lumo goes to Telegram before the evening news**, as the morning one already does.

## 10.47.2 - credit Codex alongside Claude (2026-12-26)

- **Codex (OpenAI) and Claude (Anthropic) are named in the development credits.**
  The collaboration protocol records Codex's co-author attribution for future
  assisted commits, so GitHub can recognize the contribution without changing
  existing history.

## 10.47.1 - a drawing error no longer loses a vote (2026-12-26)

Three small fixes from the review of 25 Dec.

- **An error while the window redraws no longer ends a running vote.** It is written once in the system log
  (`gui_live_refresh_failed`); the vote goes on and its verdict is saved.
- **A Lumo folder that cannot be read no longer stops AURELIUS's own morning brief.** The brief goes out and says in one
  line that Lumo's could not be read.
- **An address written twice under `hidden`** (for example once with a capital letter) is refused in the shared-mailbox
  settings. Before, only the first entry counted, so what the second one hid was shown.

## 10.47.0 - private sections in the shared-mailbox email (2026-12-25)

Owner, 25 Dec: a new recipient must not see every section.

- **One recipient's copy can leave out whole sections, or emails with certain words** in the sender or subject. They are
  missing from the list, the counts and the title, and that person gets a separate email that says it is partial.
- **Mistakes stop the sending instead of showing too much:** a misspelt address or section in the settings is refused, and
  a copy can only be sent to the people it was made for.

## 10.46.2 - private names and formatted passwords stay out of the vault search (2026-12-25)

Three small fixes from the review of 24 Dec.

- **A password with a formatted label is left out of the vault search** (`**Password**: x`, `"password": "x"`), like a
  plain one.
- **A note whose file or folder name holds an email address or looks private is neither found nor read**, because the
  name is part of every answer.
- **An incomplete Lumo brief is no longer forgotten.** Its status is saved with the day's receipt, so later runs, the
  run record and the scheduled job's log still say it. Nothing is sent again.

## 10.46.1 - the shared-mailbox email gets a proper title (2026-12-24)

Owner, 24 Dec: the title should sum up what was important the day before, not only count emails.

- **The title is now "Summary of 23 December:"** followed by the newest email from the most important section, then the
  other sections with their counts. The heading inside the email matches.
- **Spam and unknown senders are never quoted in the title**, so a stranger cannot write it. They stay in the report.

## 10.46.0 - Lumo's whole morning brief on Telegram (2026-12-24)

Owner, 24 Dec, after the first automatic brief arrived cut in half: "Yes, send it all".

- **A brief too long for one Telegram message goes out whole**, in numbered messages (1/2, 2/2) split between paragraphs
  where possible. Lumo's words stay unchanged. Only a file that needs more than ten messages is shortened, and the last
  one names the full file.
- **Each message has its own receipt**, so a retry never sends one twice. A message that fails stops neither the later
  ones nor AURELIUS's own brief.

## 10.45.0 - evening news by email, and a formal look for both emails (2026-12-24)

Owner, 24 Dec: colleagues should get the evening news too, and the emails should look more formal.

- **The recipients of the shared-mailbox report can also get the evening news** (`integrations/info_mail/news.py`), once
  a day between 17:30 and 20:30. It is off until `news` is true in the private settings.
- **Only public headlines are in it**, fetched for that email. Briefings, calendar, tasks, personal mail and shared-folder
  excerpts are never read for it.
- **Both emails share one formal design** (`layout.py`): a title band, headed sections and a plain list instead of a grid.
  Styles are inline and nothing is downloaded. The plain-text version is unchanged.

## 10.44.0 - search the vault's working notes, and a connection for Lumo (2026-12-24)

Owner, 24 Dec: Lumo should be able to search the Obsidian vault.

- **Two new read-only tools, `vault_search` and `vault_read`** (`core/knowledge/vault_search.py`), on the shared MCP
  server. They search the text of the working notes (projects, areas, agent notes, the decision log) and open one note.
- **Private pages are blocked in the code.** The pages an assistant may read only after the owner's yes are refused
  whatever the settings say, and so is a note marked sensitive. A paragraph that looks like health, money, politics or
  religion, or that holds a password or key, is left out and counted; email addresses are masked. The filter is cautious,
  so a harmless paragraph can be left out too.
- Other folders stay closed unless they are named in `CONSENSUS_VAULT_FOLDERS`.
- **Lumo has its own entry point**, `integrations/mcp/lumo_mcp_server.py`. It offers five reading tools (the two above,
  GhostNotes, the ordinary shared memory without private facts, and the status) and nothing that saves, sends or starts
  anything.

## 10.43.0 - Hermes shared MCP and request handling (2026-12-24)

- A dedicated Hermes stdio entry point uses the existing CONSENSUS MCP backend,
  offers the same tool catalog and labels memory saves as Hermes. Ordinary recall
  hides private facts, with separate consent required for private recall.

- Invalid requests receive the appropriate JSON-RPC error and the connection keeps
  accepting requests. Unavailable tools and non-object tool arguments are refused
  before a handler runs. An omitted arguments object remains supported.
- Notifications receive no reply and cannot execute a tool without a request id.
- Tool failures return an MCP result with `isError: true`, allowing clients to
  report or correct them. Unexpected server errors return a generic internal error.
  Exception contents are no longer copied into MCP diagnostics.
- The MCP guide now describes the full server's write and delivery tools and its
  four-tool memory-only connection.

## 10.42.0 - six approved proposals and two fixes of the 23 Dec review (2026-12-24)

Owner, 23 Dec: "Backup gets a retry" (100), "Yes, both parts" (105), "All four" (106 to 109).

- **A backup model gets its own correction (100).** A voter had one correction in all, shared by its models, so a backup
  that forgot one quote ended the vote. Now each model may correct its answer once.
- **Voters get only earlier votes about the proposal (105).** Votes that shared only words such as "should" or "team"
  took the places of related ones, and unrelated latest votes filled the rest. The rule for references now chooses them,
  before the best three are taken; there may be fewer, or none. The owner's own search and the look-up before an extra
  round are unchanged.
- **An earlier vote cited without a quote no longer costs the answer (105).** The citation is dropped, marked in the
  record and the cable, and not shown to the other voters. This needs another sound source in the answer (the proposal
  counts). A made-up quote, or a missing quote from any other source, is still refused.
- **An answer belongs to its questions (106).** A vote can ask the owner more than once. Each set of questions has an id
  (`question_set`); an answer sent with an old id is refused, and the phone puts typed text back only under the same
  questions. Callers that send no id work as before.
- **CAUTION counts for nobody in the track record.** It decides neither way, but was read as an approval.
- **Shared mailbox report:** an email arriving while the report is made is listed once; each folder's last message number
  is remembered, so a mail server with a slow clock hides nothing (108); a recipient the server refused gets the missed
  period in their next report (107); a stretch beyond 60 days is named as not checked (109).

## 10.41.0 - daily report of a shared company mailbox (2026-12-23)

Owner, 23 Dec: "Build and test it", "Build and send test", "Turn it on".

- **A daily email lists every new message in a shared mailbox**, inbox and spam, sorted by fixed sender rules
  (`integrations/info_mail/`). No language model is used: in a test on one month of real mail, four local models each
  left out or invented emails. A sender no rule covers is listed under "Unsorted".
- **It only reads.** Folders are opened read-only and only sender, subject and arrival time are fetched. The mailbox is
  kept out of the shared account list, so the mail sorter never moves its email.
- **A failure is never a short list.** If anything cannot be read, a "NOT CHECKED" warning is sent instead, and the next
  report covers the same period again. A day with the computer off is covered by the next report.
- **It goes only to the recipients in the private settings**, from the assistant's own mailbox, and only while the
  private setting "daily" is on. Addresses, servers and rules stay in the private store.

## 10.40.0 - three approved proposals: earlier votes and the track record (2026-12-23)

Owner, 23 Dec: "proceed with proposals 90, 97 and 84 too".

- **Earlier votes stay away from online models (90).** With personal sharing off, only the vault brief was kept from
  online voters; the questions and summaries of earlier votes were still sent. Now a vote in which any voter can go
  online gives no voter the earlier votes, their track record, or an earlier vote found before an extra round. This is
  how the brief already worked, because local voters repeat things in later rounds. Public references still go. A vote
  that uses earlier votes locally stays local if an online model is switched on halfway. The online voters screen says
  so, and "Context used" and the saved record show that no earlier votes were given.
- **An earlier approval keeps its conditions (97).** The voters read an earlier vote's question, verdict and vote
  counts, so "approved, if there is a pilot first" came back as a plain APPROVE. Its passage now also holds the
  conditions all approving voters agreed on and those left for the owner to decide. When they do not all fit, the
  passage says how many are not shown. The same goes for an earlier vote found before an extra round.
- **The track record no longer counts a right DENY as wrong (84).** "Turned out good" was read as "approving was
  right". A voter is now right when it voted with a followed verdict that turned out good, or against one that turned
  out bad. Verdicts that decided neither way are not counted. No outcome had been recorded yet, so no past score changes.

## 10.39.0 - four approved proposals of the 22 Dec review (2026-12-23)

Owner, 23 Dec: "Yes, do 104", "and all of the above" (proposals 101 to 104).

- **A condition with a comma stays whole in ordinary answers too (104).** The voters are now asked to end each risk,
  condition and suggestion with a semicolon, and a line with a semicolon is split only there: "If the backup fails,
  stop deployment;" is one condition, not two. A line without a semicolon is still split at its commas. A line that
  mixes both signs now gives fewer, longer items.
- **A confidence written "2e-1" is read as 0.2 (101).** It was read as its last digit, 1.0, so an unsure voter counted
  as fully sure. The same holds for the evidence quality.
- **A quote from the owner's brief is checked like any other (102).** An exact quote was refused, while citing the
  brief without a quote passed. Now a right quote passes, a wrong one is refused, and a citation without one is sent
  back once. The brief is still printed only once in a prompt, is shortened as before when a prompt is too long, and
  is still left out for online voters.
- **Phone, MCP and web votes have one time limit for a local model's whole answer (103).** They now ask the model as
  the desktop window does. Before, the limit counted from the last bytes received, so a server that kept sending a
  little could hold the voters past it. A cancel now also stops a voter in the middle of an answer, within seconds,
  instead of before the next voter's turn.

## 10.38.4 - three fixes from the 22 Dec review (2026-12-23)

- **"Answered by" no longer calls a voter's own model a backup.** The line in Proposal History said "(backup)",
  "(online failed)" or "(fallback)" when a backup had answered in any earlier round, even when the voter's final answer
  came from its own model. It now looks at the voter's last round only, as the phone page already did. Display only.
- **The phone page keeps an answer being typed.** The Refresh button, a refused new proposal and cancelling another
  vote redrew the list and deleted a typed, unsent answer to the voters' questions. The text is now put back in the
  same vote's answer box; if the list cannot be loaded, it stays as it is. An answer already sent does not come back,
  and Sign out empties the list.
- **A damaged session memory that cannot be moved no longer stops a vote from starting.** When the damaged file was
  held by another program, the backup failed and so did every vote. The vote now goes on without earlier sessions, a
  warning is logged, and the file is left in place: a save refuses to replace it.

## 10.38.3 - two fixes from the 21 Dec review (2026-12-22)

- **A condition with a comma stays whole when a voter answers in JSON.** The conditions, risks and suggestions of a
  JSON answer were joined and then split again at commas and semicolons, so "If the backup fails, stop deployment"
  became two items, the second an unconditional "stop deployment". Each item of a JSON list is now kept as written.
  Lists separated by commas in a text answer are read as before; votes and confidence do not change.
- **A damaged session-memory list is backed up before it is replaced.** When the file was valid JSON but its
  `sessions` was not a list, the next vote's save overwrote it. The file is now first moved to a
  `.corrupt.<time>.json.bak` file, like the other two kinds of damage.

## 10.38.2 - three fixes from the 20 Dec review (2026-12-21)

- **A lost desktop runtime-log line no longer stops a vote.** The desktop window writes a second log when a voter's
  state changes, also after every voter has answered and before ARBITER decides. If that log could not be written
  (held by another program, or the disk full), the error threw the vote away. It is now best-effort, like the system
  log in 10.38.1: the line is dropped and the vote goes on.
- **ARBITER RULE FLOW no longer shows "✓ MAJORITY" when no majority was found.** When the vote went to the tie-break
  (the priority voter decided, or every voter abstained), MAJORITY now shows "✗ MAJORITY (none)", muted, with the
  tooltip "No majority: the vote went to the tie-break". Display only; nothing changes how votes are decided.
- **News items keep the old relevance rule.** The stricter rule of 10.38.0 (a long passage needs three shared key
  words, or two side by side) was meant for long archive briefs only, but it also filtered current news, so a long
  news item sharing two separated words with the question was withheld from the voters. News now keeps the old rule,
  as the 10.38.0 entry said; archive briefs keep the new one.

## 10.38.1 - two fixes from the 19 Dec review (2026-12-20)

- **A lost system-log line no longer stops a vote.** If the system log could not be written (held by another program,
  or the disk full), the error left the vote and threw it away before ARBITER decided. The system log is now
  best-effort: the line is dropped and the vote goes on. The verdict save keeps its own error reporting.
- **ARBITER RULE FLOW no longer marks skipped checks as passed.** A denial by majority never runs REVIEW AND RISK or
  EVIDENCE; they now show "– (skipped)" instead of "✓". A low-stakes approval whose evidence gate was waived shows
  "~ EVIDENCE (waived)". When a majority was not confident enough (its side is not recorded), a muted line says that
  a denial skips those two checks. Display only; nothing changes how votes are decided.

## 10.38.0 - ARBITER rule flow, a taller TRIBUNAL VECTOR and stricter long briefs (2026-12-19)

Three choices of the owner on 19 Dec 2026:

- **ARBITER RULE FLOW** (MAGI idea 8). The Decision Explorer's DECISION tab shows ARBITER's seven fixed checks in
  order (answers, classification, quorum, review and risk, evidence, majority, tie-break): the ones the vote passed,
  the one that decided, in plain words, and the ones never reached. It reads the branch the vote recorded
  (`terminal_branch`); nothing is recomputed. Older records without a branch say so. New `core/voting/rule_flow.py`.
- **TRIBUNAL VECTOR, one row per voter** (proposal 67, "Taller box"). The box on the verdict panel was 20 px high, so
  only the first voter's vote showed; it now has a row for each of the three voters and still fits the panel at
  864 px high.
- **Long archive briefs need three shared words** (4 Dec proposal, "Three, but phrases count"). A brief with 60 or
  more key words needs three key words in common with the proposal, unless two of them stand side by side in both
  texts, as a name does ("North Korea"). Short briefs and news items keep the old rule. On five sample questions
  this drops the brief that matched only "note" and "reminder" and keeps all eight North Korea briefs; long briefs
  sharing only two loose words with a Spain defence or a Red Sea shipping question are left out too.

## 10.37.3 - three fixes from the 18 Dec review (2026-12-19)

Night run, the three minor fixes of the 2026-12-18 Codex review:

- The Decision Explorer's "before reassessment" list is no longer empty right after a NO_CONSENSUS, ESCALATE or
  CAUTION verdict. It took the steps only from the saved trace, which the status refresh had not yet picked up;
  now it works them out from the verdict itself until the saved trace matches. Display only.
- INSPECT RECORD finds an older vote by its exact 12-character session id, though only the 25 newest traces are
  listed. A partial id still searches only the recent list, so typing never scans the whole log.
- A system log or history file held by another program no longer breaks the status refresh: the previous lists
  are kept, the boot PROVIDER check no longer fails for it, and the 30-second refresh no longer skips a tick.

Nothing changes how votes are decided.

## 10.37.2 - the pictures retaken, with the Decision Explorer (2026-12-18)

Owner: retake the pictures of the new things for GitHub. Every picture in `docs/screenshots/` is retaken at
10.37.2 from the example data, so they show the MAGI board's moving synchronization lines and PHASE HARMONICS
waves (10.36.3, 10.37.0) and the other changes since 10.30.1. A new picture shows the Decision Explorer
(10.36.0) with one voter's assessment open; `tools/capture_doc_screenshots.py` has its scene, and the README and
the picture page show it. No change to the program.

## 10.37.1 - five fixes from the 17 Dec review (2026-12-18)

Night run, the five minor fixes of the 2026-12-17 Codex review:

- A failure while ARBITER's voice is sent off (for example a log file held by another program) no longer turns a
  saved verdict into SUBMISSION FAILED; it is logged as `arbiter_voice_dispatch_failed` and the verdict stays shown.
- Inspecting a saved decision shows its proposal and summary reason again: when the trace lacks them, they come from
  the decision history entry with the same session id. The trace format is unchanged.
- Saved mock votes keep the SIMULATION banner (a turn marked `status: "simulation"`, or a trace marked as a
  simulation, counts).
- Recording an outcome while the decision history is locked or damaged now says "Decision history is unreadable"
  instead of the false "No real decision with session id ...". A missing history still gives the old message.
- The window reads only the last 256 KB of the system log for its 12 recent events, instead of the whole file
  (up to 25 MB) every 30 seconds.

## 10.37.0 - the synchronization lines move all the time (2026-12-18)

Owner, 18 Dec: "Move all the time". On the MAGI themes, a pulse now runs along each SYNCHRONIZATION line, from
the voter's name to its point on the PHASE CONVERGENCE scale, in the line's own colour (faint grey for a voter
that has not answered). The lines stay where the voters' answers put them; only the pulses move. Like the PHASE
HARMONICS waves, they run with reduced motion or animation off and pause while the window is minimised.

## 10.36.3 - the PHASE HARMONICS waves always move (2026-12-17)

Owner, 17 Dec: "the harmonic phase should always be moving". The MAGI SYNCHRONIZATION panel's waves stood still
when reduced motion or animation was off. They now move with those settings too, still following the GPU load;
with motion off the board's fast tick redraws only the waves, so the cores, lock-on, 審議中 blink and alert flash
stay still. They still pause while the window is minimised.

## 10.36.2 - Decision Explorer native layout and navigation fixes (2026-12-17)

- SYSTEM keeps each recorded route, voter/model and Arbiter connection together. Route cells now have bounded,
  responsive columns, and long model names wrap inside their voter button rather than detaching the arrows.
- Selecting a source or voter brings its public details into view. Changing Explorer tabs returns to the top;
  routine background refresh still preserves the reading surface. The reading pane has a visible scrollbar.
- Unavailable navigation is dimmed, FIRST is disabled at the first assessment, and an empty live session says
  no completed assessments exist instead of implying that an archived record lost its history or proposal.
- Native visual review covered all six selectable themes, long sources/models, manual replay and long decision
  lists in the full Flet interface with isolated, labelled sample records. No inference or voice playback ran.

## 10.36.0 - evidence inspection and recorded assessment replay (2026-12-17)

- Decision Explorer opens from the command palette, the live deliberation header or a saved decision trace. It
  connects each voter's recorded citations to their latest assessment and shows reported peer responses. Selecting
  a source shows its recorded detail/quote; selecting a voter shows public assessment parts, conditions, model and
  stated confidence, with existing Talk and live Speak controls.
- Manual replay steps or scrubs through completed assessments. Each snapshot uses only the answers available at
  that point; later citations and the final verdict stay out of earlier snapshots. Vote changes retain their
  recorded explanation, including across an intervening invalid answer. Follow Latest resumes the current view.
- A dependency view shows recorded provider/voter/Arbiter routes and already-cached memory/speech observations,
  with navigation to system checks. Archived decisions explicitly leave runtime health unavailable.
- The decision view exposes all retained agreed conditions, owner decisions, optional suggestions and recorded
  reassessment steps. Legacy records without assessment history still expose their available decision summary.
- Every theme uses its own palette, labels and type. Status is carried in text as well as color, and the new
  views are static with no added blinking or sound. Background refresh preserves the reading surface. New votes
  reset live replay while an archived inspection stays fixed.
- Inspection is read-only: it does not rerun models, retrieve source files/URLs, expose prompts/raw responses or
  alter voting rules. Citation text is labeled as voter-reported; unavailable source freshness stays unavailable.

## 10.35.6 - outcomes, latest votes and dossiers (2026-12-17)

The three minor fixes of the 16 Dec Codex review, made by the 17 Dec night run and parked while GitHub's checks
were failing. Released after 10.35.4 and 10.35.5 at the owner's request ("Release them").

- Saving an outcome no longer erases the earlier ones. If the outcome file is damaged or briefly cannot be read,
  recording a new outcome now stops with "Outcome store is unreadable" and leaves the file exactly as it was. A
  missing file still starts a new one. Reading outcomes for a vote stays lenient.
- The "latest votes" the voters see as background now take the newest votes from both stores, merged and sorted by
  time. Before, a newer vote held only in session memory (its history write had failed) could be left out.
- Proposal dossiers now keep the "Settled / For you to decide" lists and the next steps before reassessment, as the
  verdict export already did, in the JSON and in the Markdown.
- Tests: 12 new.

## 10.35.5 - "5 amps" and "five amps" agree again (2026-12-17)

- Since 10.35.1, a condition whose unit the program doesn't know ("amps", "analysts", "spare drives") needs the
  same wording from every voter. A number written as a word broke that, so "5 amps" and "five amps" went to the
  owner although they say the same. Found after 10.35.4 was published; Codex's unpublished 10.35.4 already
  handled it, and the night run pointed it out.
- That wording is now compared with numbers written as digits, as Codex's version did. "3 analysts" and
  "3 engineers", or "5 amps" and "5 milliamps", still go to the owner.
- Tests: 8 new.

## 10.35.4 - "5%" and "five percent" agree again (2026-12-16)

The owner asked to fix the two tests that 10.35.1 broke ("Fix it here"). GitHub's checks had failed since 10.35.2.

- 10.35.1 made every unknown word after a number an unsupported unit, which then needs the same wording from every
  voter. Small joining words counted too, so in "5% of late bookings" the word "of" became a unit, and "5%",
  "five percent" and "5 per cent" of the same condition stopped being settled. That agreement was approved in
  10.16.0. Joining words such as of, for, at, to, and, or, each and than are now never a unit.
- Real unknown units stay as 10.35.1 made them: "3 analysts" and "3 engineers", or "5 fluid ounces" and
  "5 fluid gallons", still go to the owner. The same list now also decides when a word after "degrees" is a scale.
- An older test expected no unit for "3 times" and "3 retries". 10.35.1 reads both as a count on purpose; they
  still agree, so only the expected label changed.
- Tests: 16 new.

## 10.35.3 - background jobs no longer bring the minimised window back (2026-12-16)

The owner asked: "stop the background jobs from bringing the minimised window back".

- Every whole-page redraw set the window mode (maximised, full screen or windowed) again, and setting it restores a
  minimised window. A Talk answer, a world map refresh, an online voter test or a command run from the palette
  redraws the page in the background, so each could pop the window back up. Found during the 10.35.0 real-window
  check.
- While the window is minimised a redraw now leaves the window mode alone. Restoring the window brings back its own
  size, and the next redraw sets the mode as before. On screen nothing changes. The voters' questions still bring
  the window forward on purpose.
- Tests: 6 new.

## 10.35.2 - finish isolation of test report stores (2026-12-16)

- The final audit of the four-issue follow-up found two more report stores outside the test override: simulation
  history and visual-review records. Both now follow RECORDS_REPORTS_DIR, as do simulation dossier status lookups.
  Production paths are unchanged. This prevents default-path test calls from creating records beside real reports.
- Added three regression cases exercising the default paths, a stored simulation, dossier lookup and creation
  of a visual-review registry. Together with 10.35.1, the follow-up adds 34 regression cases for the four issues.

## 10.35.1 - complete the four-issue review follow-up (2026-12-16)

- Approval summaries retain compound-unit denominators and powers. Unknown units are compared literally, and
  uncertain wording goes to the owner's decision instead of being called settled. Exact supported simple-unit
  conversions and explicit count synonyms still agree. Prefix currencies and ambiguous grouped numbers from
  10.35.0 are preserved; currency rates retain their denominator too.
- The save marker stays until the finished ticket is published, including the final-write retries. Failed marker
  cleanup cannot suppress the result, and a failed final publication retains its marker. A pending cancellation
  reports a request rather than promising no verdict before the worker confirms its final state.
- Both synchronous and cancellable online requests use a deadline covering client preparation, connection,
  response headers and the full body. Slow preparation runs off the event loop; preparation abandoned at timeout
  closes its unused client and cannot send a request. Synchronous calls from an async host remain supported.
- Test record isolation from 10.34.2 is retained and independently rechecked. Added 31 regression cases for the
  review counterexamples, final publication/cleanup failures, conservative unit comparisons and request deadlines.

## 10.35.0 - proposals 74 to 77 of the 15 Dec review (2026-12-16)

The owner said: "proceed with proposals 74 to 77".

- **74, a currency written before the amount counts.** "Cap the budget at $100" and "Cap the budget at €100" both read
  as a bare 100 and could be listed as settled agreement. When no unit follows a number, a €, $, £ or ¥ written
  directly before it (one space allowed) is now its unit. Money is still never converted.
- **77, "1,500" is never guessed to be 1.5.** A comma was always read as a decimal point, so "1,500 seconds" and
  "1.5 seconds" agreed. A number whose comma or point is followed by exactly three digits ("1,500", "1.500") may be a
  thousands separator or a decimal one, depending on the language, so it is now compared as written: it agrees only
  with the same number written the same way, and anything else goes to "for you to decide". Ordinary decimals
  ("1,5" and "1.5") still agree.
- **75, a background vote's result is not lost to one failed write.** The ticket's last write is tried again for
  about 15 seconds more (a full disk, a program holding the file), and the vote's heartbeat keeps running meanwhile.
  Before, one failed write after the heartbeat had stopped left "The deliberation stopped without reporting a result"
  on the phone and in MCP although the verdict was saved. If the write still fails, the log names the vote's session,
  so its verdict can be found. Cancelled votes get the same retries.
- **76, the EVA and NERV alert card is not missed while the window is minimised.** The card's 4 seconds now start
  when the board is first on screen after the vote, not when the vote ends; a vote that ends while the window is
  minimised shows its card when the window comes back. A new vote ends any earlier card. On screen nothing changes.
- Tests: 22 new.

## 10.34.3 - the EMERGENCY English word is readable (2026-12-16)

The owner asked: "make the EMERGENCY English word readable". On the EMERGENCY card (EVA and NERV themes), the small
English word under each 非常事態 plate was 7.5 px and ran into the bottom of the kanji.

- The English now has its own line under the kanji, at 10 px with a little letter spacing, clear of them by about
  2 px; the plate is about 5 px taller and stays centred on the chevron tape.
- Only the EMERGENCY plates changed. The DANGER and ALERT cards, colours, blinking and timings are as before.
- Tests: 6 new, including a check that the font measurements behind the layout match the bundled fonts.

## 10.34.2 - four issues of the 16 Dec report (2026-12-16)

The owner passed on a report of four issues; all four were real.

### Fixed
- **Tests no longer write to the real proposal history.** The proposal history, the verdict files a vote writes and
  the dossiers had no test switch, unlike the decision records, so tests that ran a vote added example proposals to
  `reports/proposal_history.jsonl` and verdict files to `reports/verdicts`. During tests they now go to the tests' own
  folder; the program itself still uses `reports`. Nothing already there was changed.
- **Different units are never listed as settled agreement.** Only time, data size and money were known units, so
  "Keep the room at 20°C" and "Keep the room at 20°F", or "5 kg" and "5 lb", were read as the same condition and
  could be listed as agreed by every voter. Temperature (°C, °F, kelvin, and "degrees" with or without a scale),
  weight, length, volume and speed now count, with pounds sterling, yen and yuan. Metric amounts are compared in one
  base unit ("1 kg" and "1000 g" agree); other systems are never converted, so "1 lb" and "0.45 kg" show as
  differing, the cautious side.
- **A cancel no longer promises "nothing is saved" while the verdict is being saved.** When the "saving the verdict"
  mark could not be written to the ticket (a stuck lock and a failed write), a cancel arriving just then was
  accepted with "Nothing is saved as a verdict" and the vote went on to save it. The vote now also leaves a small
  marker file beside the ticket, which a cancel reads too; and if a cancel still gets through, the finished ticket
  says the verdict was saved.
- **Online answers keep to the time limit the countdown shows.** The limit counted each wait for data, so an answer
  that kept trickling in (a provider sending keep-alive spaces while its model writes) could run past it; the retry
  without a temperature also got a whole new limit. The limit now covers the whole answer, and the retry gets only
  the time left.

## 10.34.1 - three small fixes of the 15 Dec review (2026-12-16)

Night run, from the daily review of 15 Dec (Codex, Gemini and Claude agreed on all three).

### Fixed
- **A minus sign before a number now counts** in an approval's "Settled" and "For you to decide" lists. "Keep the
  chamber at -5 degrees" and "Keep the chamber at 5 degrees" were read as the same number and could be listed as
  agreed by every voter; they now show as "Voters differ". The typographic minus (−) reads the same as "-". A
  hyphen after a word or a number is not a minus, so a range such as "5-10 days" is still read as 5 and 10.
- **A finished desktop vote stays finished when the log or history cannot be read afterwards.** If another program
  held the system log or the decision history, or a file could not be decoded, the refresh after the verdict turned
  a saved vote into SUBMISSION FAILED, with the voters shown as ERROR. The window now keeps the previous lists and
  shows the verdict.
- **With motion off, the PHASE HARMONICS waves stand at the current GPU load** (side effect of 10.34.0). After the
  waves had run once, turning motion off left them at the last eased height; they now take the current reading, as
  10.34.0 intended.

## 10.34.0 - the PHASE HARMONICS waves follow the GPU load (2026-12-15)

Owner, 15 Dec: the waves "should mark something like GPU load"; "Yes, follow GPU".

### Changed
- **The PHASE HARMONICS waves follow the graphics card's load** (EVA and NERV themes, the SYNCHRONIZATION panel left
  of the MAGI board). Until now they ran at one fixed speed whether the card was idle or busy. They now take the same
  reading as the telemetry's GPU gauge (CASPER): slow and low when the card is quiet, faster and taller as it works
  harder, so a local model answering shows in them. The reading comes with the window's usual telemetry refresh,
  every few seconds, and the waves ease towards each new value instead of jumping. Without a GPU reading they keep
  the old fixed pace and height. The offset line that shows a voter standing apart works as before, and with motion
  off the waves stand still at the current load's height.
- Checked before the change, with a mock vote and no window: the waves moved about 12 times a second before, during
  and after a 22-second vote, never pausing more than a fifth of a second.

## 10.33.1 - 10.33.0 seen in a real window (2026-12-15)

Owner, 15 Dec: "check it in a real window now".

### Documentation
- **10.33.0 checked in a real program window** (from source, example data, a mock vote in which one voter fails).
  The EMERGENCY card shows in the countdown's place on the EVA theme, with its blinking red tapes, the scrolling
  VOTE FAILED band and the 非常事態 / EMERGENCY plates. Minimising the window stopped the board's redraws (about 12 a
  second on screen, none in six seconds minimised) and restoring it brought them back at once, drawn where they
  should be.
- **The 10.33.0 entry is corrected:** the EMERGENCY card, as in EVA-UI, draws no small tag, so "VOTER FAILED" does
  not appear on it; a failed voter and a failed submission look the same.

## 10.33.0 - three proposals of the 14 Dec review (2026-12-15)

Owner, 15 Dec: "proceed with the changes found out during night session": proposals 71, 72 and 73 of the Codex review
of 14 Dec.

### Fixed
- **A cancel can no longer slip past the "saving the verdict" mark when the ticket is stuck (71).** When the ticket's
  lock stayed busy, a background vote checked for a cancel and saved its verdict without marking the ticket, so a
  cancel arriving just then was accepted with "Nothing is saved as a verdict" although the verdict was saved. The
  vote now marks the ticket anyway (without the lock, best effort, as a busy lock's ordinary save already does) and
  looks once more for a cancel; a later cancel is refused as too late. A stuck lock or a failed write still never
  costs the verdict.

### Changed
- **A vote a failed voter cut short raises the EMERGENCY card (72).** On the EVA and NERV themes, a vote that ended
  NO CONSENSUS because a voter's model failed now shows the EMERGENCY alert card for four seconds, the same card as a
  failed submission (VOTE FAILED, 非常事態 / EMERGENCY). Finished votes are unchanged.
- **The board's motion rests while the window is minimised (73).** The PHASE HARMONICS waves, the countdown's
  hundredths and the cores' flicker were redrawn about 15 times a second even with the window minimised. Nothing of
  that runs now while it is minimised; on screen everything moves exactly as before, and the first moment after the
  window comes back draws it where it would be.

## 10.32.2 - four small fixes of the 14 Dec review (2026-12-15)

Night run, from the Codex review of 14 Dec (Gemini agreed with every finding).

### Fixed
- **Limits that differ only after six digits are no longer listed as settled.** The "Settled" list of an approval
  compares each amount in one base unit (10.32.0, proposal 70); it now counts exactly instead of rounding to six
  digits, so "cap 1 GB" and "cap 1.000001 GB", or "keep 1000001 seconds" and "keep 1000002 seconds", show the voters
  as differing. Exact equivalents such as "1 month" and "30 days", or "0.1 hours" and "6 minutes", still agree.
- **A finished verdict is kept when the "saving the verdict" mark cannot be written.** A background vote whose
  ticket could not be written at that moment (a file still held open, a full disk) ended "failed" with no result;
  it now checks for a cancel without the lock, as it already did for a busy lock, and saves the verdict.
- **SYNCHRONIZATION counts only voters asked this round.** On the EVA and NERV themes a voter skipped this round
  no longer shows its earlier round's answer as IN PHASE; the board still shows it.
- **The system checks bar counts only the checks that have reported.** Checks still waiting to start no longer
  count as done (it said 5/6 with three checks waiting).

## 10.32.1 - The EVA countdown draws with an online voter, and the waves always move (2026-12-14)

Owner, 14 Dec, looking at 10.31.0 in the program: "the clock is a black screen now", while the other themes kept their
clock, and of synchronization: "it's not moving. Either when you submit a query or on idle, make it move."

### Fixed
- **The EVA and NERV countdown is no longer a black box while an online voter answers.** The EXTERNAL power's top bar
  and lamp row are a three-colour gradient; the program's drawing engine (Flutter) refuses a gradient of more than
  two colours unless each colour's position is given, and then stops drawing the whole countdown after its black
  background. The positions are now always given. Seen in a real program window: the old countdown black, the fixed
  one drawn, the idle one unchanged. A test checks every gradient of the new parts.

### Changed
- **The PHASE HARMONICS waves run all the time** on the EVA and NERV themes, idle and during a vote, not only while a
  vote runs. They stand still only with reduced motion or the animation switched off.
## 10.32.0 - three proposals of the 13 Dec review (2026-12-14)

Owner, 14 Dec: "proceed with the proposals" (68, 69 and 70 of the Codex review of 13 Dec). For 68 the stricter of the
two offered options was built: a cancel either stops the save or is refused.

### Fixed in votes
- **A cancel never says "nothing is saved" while the verdict is being saved (68).** Just before a background vote
  saves its verdict, the ticket is checked once more under its lock: a cancel already asked for stops the vote and
  nothing is saved; otherwise the ticket is marked as saving its verdict ("saving the verdict" on the phone), and a
  cancel from then on is refused with "Too late to cancel: the voters have finished and the verdict is being saved."
  Before, a cancel between the last round and the save was answered "Nothing is saved as a verdict" and the verdict
  was saved anyway.
- **A cancelled online voter's request is stopped (69).** Requests to online models now run so that a cancel closes
  the connection, and the cancel waits up to 5 seconds for that before the next request may start. Before, the
  request went on in the background, so CANCEL then RETRY paid for two. After a cancel the request is not sent
  again without a temperature either. Subscription (command-line) voters already stopped on cancel.

### Changed
- **"Settled" conditions compare amounts, not only units (70, from Gemini's outside-the-box look).** Time and data
  size are compared in one base unit, so "1 month" and "30 days", "1 day" and "24 hours", "1 year" and "12 months"
  or "365 days", and "1 GB" and "1024 MB" agree; each voter's wording is shown. Only exact equivalents count:
  "360 days" and "1 year", "4 weeks" and "1 month" still show under "Voters differ". Money is never converted.

### Not changed
- How votes are decided, which answers are accepted and which backups are tried.

## 10.31.0 - EVA-UI's countdown, synchronization and more on the MAGI themes (2026-12-14)

Owner, 14 Dec, about EVA-UI's page: the countdown "exactly like the one I'm referring to", "think a bit and proceed"
on synapse connectors, synchronization and phase harmonics, and for the alert flash, switch, progress bar and line
chart: "use it literally or if it can't be used literally as inspiration". Only the EVA and NERV themes change.

### Added
- **ACTIVE TIME REMAINING, exactly as EVA-UI draws it.** The countdown now stands in its own column right of the board
  as EVA-UI's whole chassis: 活動限界まで with ACTIVE TIME REMAINING, the seven-segment digits, the five tempo lamps
  (STOP, SLOW while the model has not started answering, NORMAL, RACING in the last quarter of the time, DANGER in the
  last minute), and the power boxes: 内部 INTERNAL lights for a local model, 外部 EXTERNAL (yellow and green) for an
  online route, so the owner sees which one is answering. The last minute still blinks. With no voter answering it
  stands at rest (dashes, STOP). The right-hand hexagons stay on the board.
- **SYNCHRONIZATION with PHASE HARMONICS**, in a column left of the board: how in tune the three voters are. Each vote
  becomes an angle (approve one way, deny the other, by its confidence); the panel shows the sync ratio, the worst
  offset, the drift since the last answer and how many voters are out of phase (past 30°), a phase plot per voter
  and EVA-UI's waveform tubes, which run while a vote runs. Plates: STANDBY 待機, IN PHASE 同期, PHASE DRIFT 位相偏差,
  OUT OF PHASE 位相逸脱. It only shows the votes; it decides nothing.
- **SYNAPSE CONNECTORS 神経接続** on the system checks screen: EVA-UI's wall of connectors beside the list, one group
  per check, seated (mint) when it passed, severed (red) when it failed, every other one when degraded, with
  SEATED n/N. A check still running shows faint mint (waiting), not red.
- **ALERT FLASH**: for four seconds after a vote that needs the owner, EVA-UI's alarm card stands where the countdown
  stands (never over the board): ALERT (ESCALATE or REVIEW) for an escalation or a human review, DANGER when a voter
  flagged a critical risk, EMERGENCY when the vote failed. At most three blinks a second; not with reduced motion.
- **Switches and progress bar** on the system checks screen: EVA-UI's switch rows instead of the three checkboxes, and
  its progress bar counting the checks that have reported.
- **Line chart** in the telemetry snapshot: CPU and GPU load as EVA-UI's monitor chart, with a 90% limit line and the
  NEAR LIMIT / DANGER boxes when a value reaches it.
- Model requests now say whether they are local or online (`GenerationControl.progress(route=...)`), for the power
  boxes. The squeezed Mincho font gained the new characters (208 characters).

### Not changed
- The other themes, the votes, the decision rules and the board itself. EVA-UI is credited in
  `THIRD_PARTY_NOTICES.md`.

## 10.30.1 - the pictures with the MAGI board on the window's colour (2026-12-14)

All 20 documentation pictures in `docs/screenshots/` were retaken from source with the mock backend and example data,
after 10.28.4 took out the darkened edges round the MAGI board and 10.28.6 took out its grain. The MAGI board picture
(`vote-3-deliberating-magi.png`) now shows the board without darkened edges or grain: empty spots just inside its
corners, edges and middle measure (34, 11, 6), exactly the window's colour just outside it, and a copy brightened four
times shows no rectangle. Pictures only; the program does not change.

## 10.30.0 - the repair state on the deliberation board (2026-12-13)

Owner, 13 Dec: "now do the repair state" (idea 1 of the MAGI screen ideas, proposal 63). The board now shows when a
voter's answer is being repaired, which until now happened out of sight.

### Added
- **Repair state on a voter's panel.** When a voter's answer is refused and it is asked once more, or its model fails
  and a backup model takes over, red blocks cover its panel and a plate names the repair. On the EVA and NERV themes
  the plate reads 修復作業中 with REPAIR under it, after the "virus" of the original MAGI screen (magi by gonzalo,
  credited in `THIRD_PARTY_NOTICES.md`); the blocks spread over the panel in three steps and the headline blinks on
  the beat. The other themes use their own words: COMSEC BREACH (military), SCRAPCODE PURGE (wh40k), SIGNAL JAMMED
  (helldivers), ICE BREACH (arasaka), INTEGRITY FAULT (janus). The small line under it says why, in English: ANSWER
  RE-ASKED or BACKUP MODEL. The voter's name stays clear of the blocks, and the state clears as soon as its answer
  lands. A line in the reasoning stream records it, and the MAGI themes play the short alert tone (if tones are on).
- The squeezed Mincho font gained the four new characters (165 characters, 55 KB).

### Not changed
- Which answers are accepted, how many second chances a voter gets and which backup models are tried: the runtime only
  reports what it already does (`GenerationControl.repair`). One-to-one talks show no repair state.

### Fixed (the three minor fixes of the 13 Dec Codex review)
- A streamed answer cut off at the output limit (`done_reason` "length" or "content_filter") is now refused, like the
  non-streamed one, with the same words, so the cut-off retry and backups take over. Before, the desktop window and
  background votes accepted it.
- When every route fails, the saved turn keeps the online routes that were tried, before the local ones, so the
  owner can see which were tried before the vote failed.
- A backup that answers after a route skipped as unreachable earlier in the vote now shows the BACKUP MODEL plate.

### Moved
- The old 3-line `main.py` launcher and six old stand-alone scripts in `tools/` (export_dossier,
  export_latest_verdict, export_simulation_dossier, test_arbiter_voice, theme_boot_dummy, voice_preflight) moved
  to `archive/legacy/`. Use `consensus_war_room_genesis.py`, which runs the same command-line entry; the docs say
  so. Nothing in the active tree used them.

## 10.29.1 - the status check names the real entry file (2026-12-13)

The MCP `consensus_status` tool still reported whether `main.py` exists. That old entry point is being moved to
`archive/legacy/`, so the check now looks for `consensus_war_room_genesis.py`, which runs the same command-line
entry. A new test checks the key files list.

## 10.29.0 - eleven waiting proposals built (2026-12-13)

Owner, 13 Dec: review the scheduled tasks and build what they still need, without asking "unless it's a very, very
major change". Eleven proposals from the daily reviews of 7 to 12 Dec are built here. Several change which answers
are accepted or what the voters read, so they go on the list for the next night test vote.

### Fixed in votes
- **A voter no longer sees earlier votes that were trimmed out of its prompt (65).** The memory summary kept naming
  them, so a voter cited one and was refused "source not supplied". The summary now lists only the votes still in
  the prompt. This was the likely cause behind the night votes that stopped after round 1.
- **A voter may cite an earlier vote it saw in another voter's answer (62).** A source a peer cited counts as
  supplied to the voter who had to answer that peer, and its quote is checked against the peer's passage. In
  vote 745bca848105 BELLATOR was refused for exactly this, and the vote stopped although all three approved.
- **A publisher's name kept from an earlier round still needs a quote and an age check (59).** It keeps its
  articles' passages, so "Reuters" without a quote, or with months-old news, is caught as in 10.13.0.
- **Cached GDELT news needs a quote and has the 14-day age limit (51).** Its title is its passage; before, it could
  be cited unquoted and was never checked for age.
- **A corrected news article replaces the old one (57).** When a feed republishes an item under the same id or
  address, the new title, text and date are kept, so BELLATOR cannot cite the wrong first version.
- **A long earlier proposal no longer hides its verdict and summary (60).** Inside an earlier vote's passage the
  proposal is shortened to about 300 characters.
- **One rule for a voter's model (55).** The node setting's model, else the model setting, else the default, for the
  vote and for the model, memory and phone voter checks. The settings commands keep both equal, so nothing changes
  unless one was edited by hand.

### Fixed elsewhere
- **"Settled" conditions compare units (64).** "Keep logs 30 days" and "keep logs 30 years" now show under "Voters
  differ". Units of time, data size and money are compared; other words after a number are not.
- **Two outcomes saved at the same moment no longer overwrite each other (61).** The desktop and the phone share the
  file; saving now holds a lock shared between programs.
- **The scheduled-jobs check no longer calls a failed listing "no jobs" (50).** Only "not found" counts as none.
- **The LIVE DELIBERATION countdown uses the limit of the request now waiting (66).** After an online route fails,
  the local backup's 25 minutes are shown, not the route's 3, so "limit reached" no longer appears too early.

Not built, for the owner: the MAGI repair state and the TRIBUNAL VECTOR box (63, 67) are visual changes that need a
real-window check, and the 4 Dec choice of how many shared words make a reference "about" a short question.

## 10.28.6 - nothing laid over the MAGI board (2026-12-13)

When the pictures were retaken on the night of 12 to 13 Dec, the MAGI board was still 4 to 5 points per colour lighter
than the window: the faint film grain kept in 10.28.4 is a mid-grey noise, so over the dark background it averaged
lighter, and the board showed as a faintly lighter box. Owner: "Remove the grain".

### Fixed
- **The MAGI board's grain is removed.** Nothing is laid over the EVA and NERV boards any more, so they have exactly
  the window's colour right to their edges. The glow and the lettering stay. The 10.28.4 test now also fails if a
  picture or texture is laid over the board again.

## 10.28.5 - five small safety fixes from the 12 Dec review (2026-12-13)

The 00:15 night run: the five minor fixes of the daily review of 12 Dec. None changes how votes are decided.

### Fixed
- **A decision history of the wrong shape is no longer overwritten.** If the history file held valid JSON that is
  not a list, the next vote rewrote it with only itself, losing up to 1,000 earlier votes without a word. It is now
  refused like a corrupt file: the verdict is kept and marked "not saved to history", and the file is left alone.
- **A failed log write no longer turns a finished desktop vote into "SUBMISSION FAILED".** The two log lines written
  after the verdict is final and saved are now best effort, so a full disk or a locked log file cannot hide it.
- **The desktop exe carries the native GLaDOS voice manifest.** It was missing from the package, so reaching that
  voice path in the exe raised an error instead of giving a normal failed voice result. The exe is rebuilt.
- **"Twenty-five" is read as 25.** The Settled / For you to decide lists read "twenty-five days" as 20, the same as
  "twenty days", so the two could be listed as settled. Compound number words (twenty to fifty, with a hyphen or a
  space) are now read as one number.
- **Recording an outcome retries when the file is briefly in use.** On Windows, saving an outcome failed when the
  phone or the desktop had the file open at that moment; it now tries six times, as the decision history does.

## 10.28.4 - the MAGI board on the window's own colour (2026-12-12)

The owner, looking at the EVA board in the program: "why the color is different between magi and the background?"
Then: "Remove the darkening".

### Fixed
- **No darker box around the MAGI board.** 10.28.0 copied EVA-UI's vignette, which darkens the edges of the whole
  screen, but laid it over the board's rectangle only: the board's corners came out about a quarter darker than the
  window around them, so the board showed as a darker box with a visible edge. The vignette is gone; the board now
  has exactly the window's colour right to its edges. The glow, the lettering and the faint still grain stay. A new
  test fails if a darkening layer or backdrop is ever laid over the board again.

## 10.28.3 - the pictures with the whole MAGI board (2026-12-12)

The MAGI session, after 10.28.2: retake the MAGI board picture and check in a real window that the whole board shows.

### Changed
- **The MAGI board picture is retaken**, now complete: the CASPER, BALTHASAR and MELCHIOR cores, ARBITER, the MAGI
  word, both boxes and the countdown digits, with the 10.28.2 glow. It had kept its 10.27.2 version since 10.28.1.
- **All the other pictures are retaken at 10.28.3**, so every picture shows the same build.

## 10.28.2 - the MAGI board draws in full again (2026-12-12)

A real-window check by the screenshots session after 10.28.0 found the eva and nerv boards mostly empty: a Flet
window stops drawing a canvas at its first blurred shape, and 10.28.0's glow was a blurred copy of each edge. The
CASPER and MELCHIOR cores, ARBITER, the MAGI word, both boxes and the countdown digits were missing in the program
(10.28.0 and 10.28.1 exes). Other themes were not affected.

### Fixed
- **The glow is drawn without blur.** Each glowing edge and the lit countdown digits get three wider, fainter plain
  outlines underneath instead of one blurred copy (`magi_look.glow_paints`). A new test fails if any theme ever puts
  a blurred shape on the board or the clock again.

## 10.28.1 - Arasaka's verdict panel readable throughout; the pictures at 10.28.1 (2026-12-12)

The owner: "Make the necessary amendments": make the two other invisible Arasaka texts readable "with the smallest
colour change that follows the Arasaka theme's own colours", and retake the pictures with the 10.28.0 fonts.

### Fixed
- **"CONSENSUS LINK ACTIVE" and "No tribunal vote vector." show on Arasaka.** Like the voter names before 10.27.1,
  both were drawn in Arasaka's secondary colour #1a1a1a on a #151515 panel. They now follow the same rule as the
  names: the theme's secondary colour unless it nearly vanishes on the panel, then the theme's own secondary text
  colour (Arasaka's #ff6b70). The other six themes keep their colour.

### Changed
- **The pictures are retaken at 10.28.1**, all but the MAGI board. The picture window now reads the fonts from
  `static/fonts`, as the program does since 10.28.0.
- **The MAGI board picture keeps its 10.27.2 version for now.** Retaken with 10.28.0, it showed the board mostly
  empty: in a real window a drawing stops at its first shape painted with a blur (the new soft glow of the board's
  edges and the clock digits), so the cores, the MAGI word, the boxes and the digits after it are missing. A small
  test window confirmed it (a blurred shape and everything after it vanish; the glow on lettering is fine). Passed to
  the MAGI work for a fix; the picture is retaken after it.

## 10.28.0 - MAGI lettering, glow and short tones (2026-12-12)

The owner, after the 10.27.0 colours and movement: "Download then the fonts necessary and implement the possible
changes ... The short tones are acceptable." They approved the preview ("Make the necessary amendments"). Only the
eva and nerv themes change; nothing changes in how votes run.

### Added
- **MAGI lettering.** Japanese words on the LIVE DELIBERATION board and the activity-limit clock are set in a heavy
  Mincho squeezed to 76% of its width, as on the original screen's titles; English words in Barlow Condensed; the big
  MAGI word in League Gothic. The fonts are in `static/fonts/` with their SIL Open Font License files; the Mincho is cut
  down from 14 MB to 52 KB (the characters the interface uses) by `tools/build_magi_fonts.py` and renamed, as the
  license asks of a changed font. The window now reads its assets from `static/` (`ui/components/magi_look.py`).
- **Glow, vignette and grain.** Lit words, the cores' and ARBITER's edges and the lit countdown digits glow amber (red
  on an alarm), the board darkens towards its edges and a faint still grain lies over it, after EVA-UI. None of it
  moves, so it stays with reduced motion.
- **Short tones.** A double beep when a vote lands (at the pitch of magi's selector), a rising two-step on a verdict
  and a short falling buzz on ESCALATE or a failed answer; each under a fifth of a second and quiet. They never play
  while a voice speaks: the verdict tone ends before ARBITER's voice is sent off. A "Short MAGI tones" box on the
  diagnostics screen turns them off (on by default) (`ui/components/magi_tones.py`).
- **Credits.** `THIRD_PARTY_NOTICES.md` names the three fonts and their authors with the Open Font License, and the
  new uses of EVA-UI (Soham Waychal) and magi (gonzalo).

### Fixed
- After a verdict on a MAGI theme, the RESOLUTION box showed the Japanese word alone; it now has its English beside it
  (承認  APPROVE), as the owner's rule asks.

## 10.27.3 - every War Room picture in the README (2026-12-12)

The owner, after seeing the retaken pictures: "And post them to the readme". Nothing changes in the program.

### Changed
- **The README shows all 20 pictures**, near the top under "The War Room in pictures": every theme, a decision step
  by step, and the other screens, each with a short caption. They replace the six shown since 10.27.1; the picture
  page in `docs/screenshots/` keeps the longer descriptions.

## 10.27.2 - all the War Room pictures, retaken (2026-12-12)

The owner: "Try again with the screenshots". 10.27.1 was published in a hurry after 16 of the 20 pictures. Nothing
changes in the program.

### Changed
- **All 20 pictures retaken at 10.27.2**, from a clean copy of the commit with example data only.
- **The MAGI board picture shows the core lit.** A computing core on the eva and nerv boards flickers amber (10.27.0),
  but the picture window has no animation timer and redraws the board at a random moment when it reaches full
  size, so the picture caught it dark. `tools/capture_doc_screenshots.py` now holds the board's moving parts at a
  moment when the core is lit and 審議中 fully on, as the app's timer would show them, until the picture is taken.

## 10.27.1 - the Arasaka verdict names its voters (2026-12-12)

The owner, after the 10.26.2 pictures: "fix the invisible Arasaka voter name too", and "on the readme theres only text
so far".

### Fixed
- **Arasaka's TRIBUNAL VECTOR shows who voted.** The verdict panel drew each voter's name in the theme's secondary
  colour, which on Arasaka is #1a1a1a on a #151515 panel, so only "APPROVE 84%" showed. A name colour that nearly
  vanishes on the panel (contrast below 2) now gives way to the theme's own secondary text colour, Arasaka's red
  #ff6b70. The other six themes keep their colour.

### Changed
- **The README shows the War Room.** Six pictures near the top: the main screen in two themes, LIVE DELIBERATION
  during a vote and on the MAGI board, DIRECTORATE and the world map, with the link to all 20.
- **The pictures show 10.27.1**, with the MAGI colours of 10.27.0 on the board and the Arasaka fix.

## 10.27.0 - EVA-UI colours and moving MAGI cores, credited (2026-12-12)

The owner saw the 10.26.0 timer and asked: "add the new animations and colours crediting the original author". They
approved the preview the same day ("Yes, release it"). Nothing changes in how votes run.

### Added
- **MAGI colours and movement.** On the eva and nerv themes the LIVE DELIBERATION board takes EVA-UI's Original
  colours: mint for approve, alert red for deny, blue for the board's accent words. A core still computing flickers
  amber at random with the timing measured from the original video, a vote that lands locks on with two hard blinks in
  its first second, and 審議中 blinks on the one-second beat. No flash runs faster than three a second, and with
  reduced motion nothing moves. Only the moving parts are redrawn, about 15 times a second (`deliberation_board.py`,
  `ui/flet_app.py`).
- **EVA-UI countdown digits.** The activity-limit countdown uses EVA-UI's bevelled seven-segment digits (slanted, round
  colon dots, hundredths smaller on the same baseline), red on the MAGI themes and mint once the answer arrives; in
  every theme it blinks in its last minute (`activity_clock.py`).
- **Credits.** `THIRD_PARTY_NOTICES.md` carries the MIT notices of EVA-UI (Evangelion UI) by Soham Waychal
  (https://www.ff.bio/ui/evangelion) and magi by gonzalo (https://github.com/gonzalo-/magi); the README has a Credits
  section, and the notices are packed into the exe.

## 10.26.2 - the War Room in pictures (2026-12-12)

The owner asked for "some screenshots for the description of the process, each theme, the decision process, voting,
directorate, world map and so on", each screen on its own. Nothing changes in the program.

### Added
- **Pictures for the project's description.** `docs/screenshots/` holds 20 pictures with a page that explains each in
  plain words: the main screen in all seven themes, a decision from proposal to verdict (LIVE DELIBERATION with the
  activity-limit countdown, the board after the verdict, the verdict and its report), and DIRECTORATE, system checks,
  world map, TALK TO A MONOLITH, online voters, diagnostics and the command palette. Screens that open over the main
  screen are cut out on their own. The README links the page.
- **`tools/capture_doc_screenshots.py`** takes them again. Every screen is staged in memory from example data (a
  made-up library pilot, example models, map events and chat) on the mock backend: no real vote, history, archive or
  settings. Before saving, it checks that no screen shows this PC's user name, computer name, home folder or an email
  address; `--check` does the same without opening a window. The board pictures are retaken when the MAGI colours
  land (`tests/test_doc_screenshots_10_26_2.py`).

## 10.26.1 - ARBITER's verdict speaks in its own voice again from the desktop program (2026-12-12)

The owner heard a test vote's verdict read by "just a generic voice". Since at least 4 December every verdict the
desktop program spoke had fallen back to Windows' default voice.

### Fixed
- **Voice models found from the desktop program.** `dist\CONSENSUS.exe` looked for the voice models and voice tools
  (GLaDOS's model and project, the voice-conversion tool and its Python) inside `dist`, but they stay in the
  repository around it. A relative voice path now uses the program's own folder when it has it, and the repository's
  otherwise; running from source is unchanged (`voice/voice_profiles.py`, `voice/glados_native.py`).

## 10.26.0 - the activity-limit countdown on the LIVE DELIBERATION board (2026-12-12)

The owner saw the MAGI screen ideas (proposal 63) and asked for the timer first: "That's exactly how in Evangelion.
Same ticking with milliseconds and everything else." Nothing changes in how votes run. The exe is rebuilt at the next
night run.

### Added
- **Activity-limit countdown.** While a voter answers, the board's right-hand hexagons give way to a countdown of the
  time its model request may still take: minutes, seconds and running hundredths on segment digits. It starts with each
  request (a correction or a backup model gets its own limit), stops when the answer begins to arrive and turns red in
  the last minute. The limit is the real one: 25 minutes for a local model, 15 through a command-line online voter,
  3 over an online API. On the MAGI themes the Japanese headline always has its English underneath (活動限界まで /
  UNTIL ACTIVITY LIMIT, 内部電源 / INTERNAL POWER); the other themes use their own words (REPLY WINDOW, COGITATION
  LIMIT, MISSION TIMER, ICE TIMEOUT, TIME LIMIT). Only the clock is redrawn, about 15 times a second; with reduced
  motion it follows the board's usual refresh (`ui/components/activity_clock.py`, `deliberation_board.py`,
  `ui/flet_app.py`).

## 10.25.0 - AURELIUS's morning brief starts with Lumo's brief (2026-12-12)

The owner asked for AURELIUS's morning brief to read what Lumo (Proton's assistant) writes, because they trust Lumo's
morning news brief more. Nothing changes in how votes run. The exe is rebuilt at the next night run (the brief itself
runs from source).

### Added
- **Lumo's brief goes first, unchanged.** Lumo's scheduled task saves its brief as a file in the briefing vault's
  `Lumo` folder. At the morning brief, AURELIUS sends today's newest file word for word as its own Telegram message,
  then its own brief. A brief longer than one message is cut at a paragraph and names the file with the full text.
  The send has its own receipt (no double send on a retry), and a failed send does not stop AURELIUS's brief. When the
  folder exists but has nothing from today, AURELIUS's brief says so in one line. The text is only shown to the owner,
  never given to a model or saved to memory (`integrations/msty/personal/lumo_brief.py`, `publication.py`).

## 10.24.1 - three small fixes from the 11 Dec review (2026-12-12)

The three minor fixes of the 11 December review, released by the night run. None changes how votes are decided.
The exe is rebuilt.

### Fixed
- **Saving a vote no longer wipes a session-memory file it could not read** (side effect of 10.23.6). Reading
  stays tolerant, but the save now stops with `SessionMemoryError` (naming the error type only) instead of
  replacing the file with only the new vote; the vote logs `session_memory_write_failed` and keeps its verdict
  (`core/memory/session.py`).
- **The start-up memory warning asks the server that answered** (side effect of 10.24.0). It now measures the
  models on the address the health check reached, which may be a fallback, instead of the requested address
  (`tools/boot.py`, `integrations/mcp/tribunal_job.py`).
- **Recording an outcome uses a unique temporary file** and leaves none behind, so the desktop and the phone,
  which share the file since 10.24.0, cannot collide on it (`core/memory/outcomes.py`).

## 10.24.0 - six approved improvements (2026-12-11)

The owner approved the first six proposals of the 11 December list ("The first six"). Four change what the voters may
cite or how their answers are read, so each needs a night test vote before it counts as proven. The exe is rebuilt.

### Changed
- **A voter may cite an earlier source its trimmed prompt left out** (proposal 56). When a long vote shortens a
  voter's prompt, the sources and passages that voter was shown in earlier rounds stay citable, with the fuller text
  it saw. Before, a correct citation of an earlier round's source was refused as unknown. Only the voter's own earlier
  sources count, and a wrong quote is still refused. The event `earlier_sources_kept` names the sources
  (`core/voting/orchestrator.py`).
- **A decimal comma is read** (proposal 53). `CONFIDENCE: 0,85` now counts as 0.85 instead of a missing value; a line
  with two numbers and a comma, or a thousands comma, is still refused (`core/voting/parser.py`).
- **Long owner answers fit** (proposal 52). When a prompt is too long, earlier answers from the owner first lose the
  questions they answered, then are shortened to 800 characters; the latest answer stays whole, and the saved record
  keeps every answer in full (`core/prompting/fit.py`).
- **An earlier vote is shown once, as its citable passage** (proposal 49). The passage now holds up to 1000
  characters (was 500), enough for a whole summary, and its proposal and summary are no longer printed a second time
  beside it. Before, a voter quoting the end of a long summary was refused (`core/memory/retrieval.py`,
  `core/prompting/assembler.py`).
- **The start-up memory warning measures the voters as the phone does** (proposal 54): the three voters only (not
  ARBITER, which a vote does not load), no voter on an online model, and each by its smallest allowed model. The phone
  check no longer counts ARBITER's model setting either (`tools/boot.py`, `integrations/mcp/tribunal_job.py`).
- **One vote history for the desktop and the phone** (proposal 58). The desktop program now keeps its decision
  history, session memory and outcomes in the repository's `_ARBITER`, found by the vote lock's rule, so earlier votes,
  outcomes and counts are the same everywhere. Its settings stay in `dist\_ARBITER`. The desktop's earlier records were
  merged once by vote id after a backup (`core/paths.py`, `core/vote_lock.py`, `core/memory/outcomes.py`).

### Tests
- 23 new tests in `tests/test_approved_10_24_0.py`; two 10.22.0 start-up memory tests now describe the voters'
  measure. The 100 related test files pass: 1004 tests on Windows, 1001 on Linux (3 window tests skipped there).

## 10.23.6 - four small fixes from the 10 Dec review (2026-12-11)

The 23:00 review of 10 December found four small faults; Codex, Gemini and Claude agreed on all four. Nothing changes
how votes are decided. The exe is rebuilt, since the vote code it contains changed.

### Fixed
- A session-memory file that cannot be read (held by another program, or with broken text) no longer stops a vote
  before any voter is asked. It is read as empty and left in place, and the event `session_memory_unreadable` names
  only the error type (`core/memory/session.py`).
- A damaged data-source cache file (broken text, or not a JSON object) is now a cache miss instead of an error that
  could stop AETERNUM's enrichment (`core/data_sources/cache.py`).
- "Search decisions" returns nothing when nothing matches, instead of filling the list with unrelated earlier votes;
  votes still get the latest ones (`core/memory/retrieval.py`).
- A log write that fails after the verdict (disk full, file in use) no longer marks a finished phone or MCP vote as
  failed; the verdict is returned and saved (`core/tribunal.py`).

### Tests
- 5 new tests in `tests/test_night_10_23_6.py`; 210 related tests pass on Windows and 209 on Linux.

## 10.23.5 - AURELIUS waits for the unlock to fetch Msty Go's key (2026-12-10)

The owner asked whether the locked screen kept the key from being copied. Windows' log says yes: the session was
locked from 23:09 to 07:54, every key fetch after Msty Go's restart at 01:51 failed, and the key was saved 21 seconds
after the unlock. Nothing changes how votes are decided, and the exe is not affected.

### Changed
- While the Windows session is locked, the key fetch does not try (result `screen_locked`) and the token form does not
  open on a screen nobody sees (`integrations/msty/personal/msty_key.screen_locked`, read from Windows' session
  information).
- When the screen is unlocked and Msty Go still refuses the saved key, the relay checks and fetches the key at once
  instead of waiting up to 5 minutes (`voice_relay.run`).

### Tests
- 2 new tests in `tests/test_msty_key.py` and 2 in `tests/test_voice_relay.py`; the lock is faked in the relay tests,
  since night runs happen behind a locked screen. 55 tests pass on Windows.

## 10.23.4 - AURELIUS's key fetch says why it failed (2026-12-10)

After the night run restarted Msty Go on 10 December, AURELIUS could not fetch the new Built-in Server key: every try
for 15 minutes ended as "clipboard busy", and the owner fixed the key by hand. That one word covered several different
failures, and the relay kept no record of them. Nothing changes how votes are decided, and the exe is not affected.

### Changed
- A failed fetch names the step and the error type, such as `clipboard_busy:before:OSError` or
  `clipboard_busy:after:RuntimeError`, instead of only `clipboard_busy`.
- Every attempt's result word and time are kept in `msty-key-refresh.json` in AURELIUS's private folder. The key is
  never written there.
- A clipboard held open by another program is waited for up to 10 seconds instead of 2 (`CLIPBOARD_WAIT`).

### Fixed
- Clipboard text that is listed but cannot be read (for example, the program that copied it was closed before
  handing it over) no longer stops the fetch. It counts as empty, since nobody could paste it
  (`integrations/msty/personal/msty_key.clipboard_snapshot`).

### Tests
- 5 new tests in `tests/test_msty_key.py`; the key, relay and Msty window tests pass on Windows (51) and Linux (50,
  one Windows-only test skipped).

## 10.23.3 - Three small fixes from the 9 Dec review (2026-12-10)

Night run. Nothing changes how votes are decided.

### Fixed
- "At least" and "al menos" now mean `>=`, and "at most" means `<=`, in the "Settled / For you to decide" lists. So
  "at least 5%" and "above 5%", or "at most 5%" and "below 5%", are listed under "Voters differ"; they differ at
  exactly 5%. "At least 5%" and ">= 5%" stay one settled condition (`core/voting/decision_points.COMPARISON_WORDS`).
- A history file that cannot be read (held by another program, or with broken text) no longer stops a vote before any
  voter is asked. It counts as no earlier votes, like a corrupt file, and the event `history_unreadable` logs the
  error type only (`core/memory/retrieval._load_history`).
- The boot screen and the anniversary editions count only real votes: a saved attempt that no real model answered no
  longer adds to "real votes" or becomes the last verdict (`tools/eva_boot_dummy.capture_vote_record`,
  `ui/boot/editions._real_votes` now use `core.history.is_real_decision`).

### Tests
- `tests/test_night_10_23_3.py` (12 tests). One 10.20.4 test now expects `<=` and `>=` for "at most" and "at least".
  261 tests pass on Windows and Linux.

## 10.23.2 - The key line stays on screen on every theme (2026-12-09)

The owner asked why only the EVA (MAGI) start-up screen showed F12 and the other keys, and to make them available on
every theme. Every theme had the key line, but as the first line under the logo it scrolled off the top of a normal
console window within 6 to 9 seconds, before most of the screen was drawn.

### Changed
- The key line ("ESC OR SPACE: SKIP   F2 OR DEL: EXTENDED DIAGNOSTICS   F12: SHOW ALL AT ONCE") now sits on the
  console's last row on every theme while the screen is drawn; the screen scrolls above it. It is typed only there,
  not again at the top. When the screen is done, or Esc, Space or F12 shows it all at once, the console is given back
  and the pinned line is blanked, since the keys then do nothing; the all-at-once screen keeps its key line at the top.
- Without a real console of at least 12 rows, without colour, or when the keys are off, nothing changes: the line
  stays the first line under the logo (`tools/eva_boot_dummy._console_size`, `_pin_hint_line`, `_unpin_hint_line`).

### Tests
- `tests/test_boot_key_line_10_23_2.py` (19 tests): every theme pins the line once after the logo and gives the
  console back at the end; a skip gives it back before the full screen; no pin without keys, a cleared console, colour
  or a known console size; 232 boot tests pass on Windows and Linux.

## 10.23.1 - A quieter birthday edition (2026-12-09)

The owner was "not quite convinced" by the birthday edition of 10.23.0 and chose "Make it quieter".

### Changed
- On the Commander's birthday the start-up screen is the normal Military screen with one line before the loading bar,
  "EXCOMM SALUTES THE COMMANDER.", and the spoken "Happy birthday, Commander." The banner and the monoliths' joke
  lines are gone. An edition without a banner adds nothing under the key line.

### Fixed
- The release commit (tag v10.23.1) missed the Windows file version, this entry and the doc line, because the bump
  script stopped on the version file; the next commit adds them.

### Tests
- `tests/test_boot_editions_10_23_0.py` checks the birthday adds one line and a blank one and nothing else; 213 boot
  tests pass on Windows and Linux.

## 10.23.0 - Anniversary editions of the boot screen (2026-12-09)

The owner chose the dates (New Year, their birthday, and the day CONSENSUS was conceived) and asked for "a specific
anniversary version for those specific dates" rather than only a forced theme.

### Added
- **Anniversary editions** (`ui/boot/editions.py`). On its date the start-up screen shows the edition's banner under
  the key line, its own lines before the loading bar (in place of the rare line) and plays its own greeting in the
  Drake ship computer's voice:
  - **Janus New Year edition**, 1 January: "FACING 2026 || FACING 2027", last year's real votes in review (how many,
    and how they ended), "Happy New Year, Commander."
  - **CONSENSUS anniversary edition**, 28 April, EVA theme: CONSENSUS was conceived on 28 April 2025, when a question
    about a MAGI of three computers that decide by two-thirds became RATIONALIS, AETERNUM, BELLATOR and ARBITER. It
    counts the anniversaries, names the first vote on record (27 May 2025, "Authorize emergency protocol Alpha-7?",
    DEADLOCK) and the votes since the last anniversary. "Happy anniversary. CONSENSUS was conceived on this day."
  - **Commander's Day**, Military theme, on the owner's birthday: a line from each monolith and "Happy birthday,
    Commander." The date is not in the code: personal dates live only in `.local/boot-surprise-dates.json`
    (`{"MM-DD": "edition or theme"}`), which Git ignores.
  A random start-up takes the edition's theme; a theme the operator chose keeps its look and shows the edition. An
  edition's greeting plays on any theme and whatever Msty's status, since it claims nothing about the systems.
- `python -m voice.boot_greeting make` makes every missing greeting in one run of the voice program; `status` lists
  them.

### Changed
- The 1 January Janus date of 10.22.0 is now the New Year edition; the vote figures group ARBITER's real verdict
  words (APPROVE, DENY, ESCALATE or HUMAN_REVIEW_REQUIRED, NO_CONSENSUS).

### Tests
- `tests/test_boot_editions_10_23_0.py` (32 tests); 213 boot tests pass on Windows and 218 on Linux.

## 10.22.0 - The boot screen shows real figures, warns about memory and greets the Commander (2026-12-09)

The owner asked for the improvements suggested after 10.21.0 ("proceed with all the implementations except the theme
odds") and for a spoken greeting on the military theme.

### Added
- **A key line.** Under the logo the start-up screen names its keys: Esc or Space skips, F2 or DEL opens the extended
  diagnostics, F12 shows everything at once. DEL now works, as the military screen's "PRESS DEL TO ENTER EXCOMM
  SETUP" always promised. Shown only in a Windows console, where the keys are read.
- **Graphics memory.** Every theme shows free and total graphics card memory (nvidia-smi), and so do the extended
  diagnostics. Without nvidia-smi the line is left out.
- **A low-memory warning.** The boot check works out what the biggest voter's model needs by the vote's own rule (the
  model file plus 3 GB) and what the vote would get back by unloading the models Msty holds, Msty Local AI's
  (AURELIUS's assistant) included. When even that would not fit beside free RAM and graphics memory, the screen says
  "[WARN] LOW MEMORY: ... CLOSE PROGRAMS BEFORE A VOTE" next to Msty's status.
- **Real figures instead of invented ones.** The summary line no longer claims "COMMAND INTEGRITY: 99.91%". It shows
  a word that follows Msty's status (military THREATCON GREEN, AMBER when a model is missing, RED when Msty is offline;
  each theme has its own words), the real votes of the last 30 days and the last verdict with its date, from the War
  Room's own decision history. Narrow screens get a shorter form.
- **The Helldivers squad.** The Helldivers screen lists the four monoliths under their Super Earth names, marked
  MISSING or OFFLINE like the other themes' monolith lines.
- **Surprises.** On 1 January a random start-up always opens on the Janus theme (the god of beginnings), and about one
  start in 500 shows a rare line of the theme's own.
- **The Commander's greeting.** When the military screen finds Msty ready with every monolith's model, the Drake ship
  computer (AETERNUM's voice) says "All systems nominal. Welcome back, Commander." as the Enter prompt appears. Never
  over an OFFLINE or MISSING line, never on the other themes. The sound is made once (about three minutes) with
  `python -m voice.boot_greeting make` into `.local/boot-voice`, which Git ignores; start-up only plays it, and is
  silent without it.

### Tests
- `tests/test_boot_screen_10_22_0.py` (63 tests); the 10.21.0 Helldivers test now expects the squad lines and the
  boot spacing test the new screen options. 181 boot tests pass on Windows and Linux.

## 10.21.1 - Msty answers about 2 seconds sooner on every request (2026-12-09)

Found while fixing the boot screen (10.21.0); the owner chose to fix it everywhere ("proceed with all the
implementations").

### Fixed
- **Every request to Msty's model server lost about 2 seconds.** CONSENSUS called the llama.cpp server as
  `http://localhost:11454`. Windows tries "localhost" over IPv6 first, and only after that fails, about 2 seconds
  later, over IPv4, where the server listens. Votes, status checks and model lists all paid it on each new
  connection. The default address is now `http://127.0.0.1:11454` (`MSTY_LLAMA_CPP_SERVICE`, `RuntimeConfig`,
  `core/llm/backends.py`); the shipped settings' `msty_base_url`, the Ollama backend's default and the MCP server's
  default use 127.0.0.1 too. Measured: a status request takes 0.01 seconds instead of 2.05.

### Tests
- Nine provider tests expect the numeric address; 66 test files pass on Windows and Linux.

## 10.21.0 - The boot screen tells the truth about the PC and about Msty (2026-12-09)

The owner asked for four boot screen fixes ("fix all four"). The look of each theme is unchanged; only words that
were wrong now say what is true.

### Fixed
- **Windows 11 is called Windows 11.** Windows 11 still reports itself as release 10, so every theme said
  "Windows 10". The build number (22000 or later) now tells them apart (`tools/eva_boot_dummy.os_label`).
- **The whole processor model shows.** The narrower themes (EVA, Arasaka, Janus) cut the name off before the model
  number. Trade marks, the generation words, "CPU", "Processor" and the clock speed are now dropped, so a name like
  "11th Gen Intel(R) Core(TM) i7-11700K" reads "Intel Core i7-11700K" everywhere (`short_cpu_name`).
- **The drive shown is the one CONSENSUS runs from** (G:, where the models live), led by its letter, instead of
  the Windows drive (`core.paths.PORTABLE_DRIVE`, `drive_text`).

### Added
- **The boot screen shows Msty's real status.** It used to say "PROVIDER STATUS UNRESOLVED" at every start and
  "OK" for every monolith even with Msty off. `tools/boot.BootProviderCheck` now looks Msty up in the background
  from the moment the configuration is loaded, while the identity check and the boot screen run. The screen is
  typed up to the first line that depends on the answer, waits there at most 4 seconds
  (`BOOT_PROVIDER_WAIT_SECONDS`), then shows "[OK]", "DEGRADED" or "OFFLINE" on the provider line, and OFFLINE,
  MISSING or STAND-IN (a missing model replaced by another) in place of a monolith's all-clear word in every theme
  that lists the monoliths, in the warning colour where the theme colours words. Words keep their columns and
  frames. With no answer in time the screen goes on as before; the War Room checks again once it is open.
- When nothing listens at any provider address on the PC, the check says offline at once instead of waiting out
  the full check's retries. It asks Msty by number (127.0.0.1): Windows tries "localhost" over IPv6 first and
  loses about 2 seconds a request before the llama.cpp server, which listens on IPv4, answers. This applies to the
  boot check only; the saved settings are not changed.

### Tests
- `tests/test_boot_screen_10_21_0.py` (28 tests); `tests/test_boot_logo_text_spacing.py` expects the new
  `provider_check` argument.

## 10.20.6 - The program is rebuilt only when a change is part of it (2026-12-09)

The owner asked why CONSENSUS.exe was rebuilt for a fix to AURELIUS's Msty Go scripts, which the program does not
contain, and chose to skip those rebuilds ("Yes, skip those").

### Changed
- **Release rule: rebuild `dist/CONSENSUS.exe` only when a changed file is packed into it**: a module the last
  build lists, a new module a packed one imports, a data entry of `CONSENSUS.spec`, the spec, `build_exe.py` or
  `consensus_launcher.py`. The version files and the changelog alone do not count. Every change is still versioned,
  tagged, pushed and recorded (`AGENT_COLLABORATION.md`). This release is the first without a rebuild, so the
  program still shows 10.20.5.

## 10.20.5 - AURELIUS fetches Msty Go's new key by itself again (2026-12-09)

After each Msty Go restart the owner had to open Msty Go > Settings > Tools and copy the Built-in Server key into
AURELIUS's form by hand ("a workaround that you can do that yourself"). AURELIUS has fetched the key itself since
9.24.0, by pressing Msty Go's own copy button, but that had stopped working.

### Fixed
- **The wake and copy scripts find Msty Go's own window.** They drove the window Windows calls Msty Go's main one.
  After Msty Go was started minimized (as the Msty watchdog does), that was a hidden, empty helper window, so every
  button search failed, the server stayed asleep or kept rejecting the old key, and the setup form waited for the
  owner. Both scripts now look for the window named "Msty Go" first (`integrations/msty/personal/msty_window.ps1`)
  and work while it stays minimized. Tried on the PC with the window minimized: the key was fetched and checked,
  and the wake step opened Tools. The scripts are read at each use, so the running relay uses the fix at once.

## 10.20.4 - Two small fixes from the review of 8 Dec (2026-12-09)

### Fixed
- **Opposite comparisons are no longer one settled condition.** "Keep refund rate < 5%" and "Keep refund rate > 5%"
  had the same key words, number and wording, so the report showed only the first, as settled by every approving
  voter. The comparison each condition sets (`<`, `>`, `<=`, `>=`, `=` and words such as "below", "more than",
  "por debajo", "al menos") is now compared too, in order; differing ones go under "Voters differ". "< 5%" and
  "below 5%" still count as the same (`core/voting/decision_points.py`). The verdict is unchanged.
- **A refused date search no longer empties the mail sorter's question queue (AURELIUS).** When the mail server
  answered NO to the 30-day search, the sorter took it for an empty inbox and dropped every question not yet sent.
  It now reports the account as unavailable for that run and keeps the queue (`integrations/attention/organise.py`).

## 10.20.3 - The mail sorter looks only at the last 30 days (2026-12-08)

AURELIUS's mail sorter went through the whole inbox, newest first, a few dozen emails per run. Once the new mail was
sorted it went on into email years old, and the owner was asked on Telegram where each one should go, about 90
times a day. The owner asked for a 30-day limit.

### Fixed
- **Only inbox email from the last 30 days is sorted or asked about.** The sorter asks the mail server only for
  email that arrived, and was sent, in the window (IMAP `SINCE` and `SENTSINCE`; the arrival date alone on a server
  that refuses `SENTSINCE`). Older email stays in the inbox, untouched. The setting is `organise_max_age_days`
  (default 30; 0 means no limit) in the attention settings (`integrations/attention/organise.py`, `config.py`).
- **A question not yet sent about an email outside the window is dropped**, so none of the old ones still queued
  reaches Telegram. Questions already sent can still be answered. Learning from the filed folders is unchanged.

## 10.20.2 - Five small fixes from the review of 7 Dec (2026-12-08)

The night run's minor fixes from the daily review of 7 December (Codex, Gemini and Claude agreed). None changes how
votes are decided.

### Fixed
- **A double negation no longer makes opposite conditions "settled".** "Do not disable audit logging" and "Disable
  audit logging" both contained a turning word, so they counted as the same terms. The lists now count the turning
  words, and "non" ("non-binding") and "neither" are turning words too (`core/voting/decision_points.py`).
- **A repeated number no longer hides swapped thresholds.** Every number of a condition is compared in its order,
  repeats too: "pause 5 seconds, cool down 2 seconds" and "pause 2 seconds, cool down 5 seconds" differ.
- **A time-out on the retry without temperature counts as unreachable.** The second request of an online voter (sent
  when a model refuses the temperature setting) turned a time-out or lost connection into a raw error, so the hung
  route was waited for again in every round. Both requests now go through one helper (`core/llm/online.py`).
- **The phone page treats a broken answer body as a lost connection.** A body cut off after good headers had counted
  as an empty success, which emptied the list without a message (`integrations/phone/page.py`).
- **The phone and MCP show "not asked" voters as not asked.** A voter skipped after another failed has a placeholder
  ABSTAIN with its configured model; the results showed it as a real vote by that model. MCP now gives
  `not_asked: true` without a model, and the phone line reads "BELLATOR: not asked".

## 10.20.1 - The phone page opens on the phone (2026-12-07)

The owner could not open the phone page from the phone. Two things were wrong. The page had stopped running; its
window had been closed after the restart of 3 December, and it was started again. And the Windows firewall blocked
the phone: Windows puts the Tailscale network on its Private profile, and the page's Python was allowed in only on
Public networks. A firewall rule needs an administrator at the PC, so the owner chose Tailscale Serve instead
("Yes, use Tailscale Serve").

### Fixed
- **The phone reaches the page through Tailscale Serve.** The launcher now starts the page with
  `--host tailscale-serve`: the page listens on the PC only (127.0.0.1), and Tailscale passes connections to the
  PC's Tailscale address and name, port 8891, on to it (`tailscale serve --bg --tcp=8891 tcp://127.0.0.1:8891`,
  `integrations.phone.server.tailscale_serve`). Only devices on the owner's own Tailscale network can use it (not
  Funnel); no firewall setting changes. Plain TCP, because Tailscale's web mode answered only to the PC's name and
  the phone uses the address. It is set up only once the page can start, and the page does not open when Tailscale
  refuses. The `tailscale` mode is unchanged. Guide: docs/PHONE_ACCESS.md. Tried from the phone on 7 December.

## 10.20.0 - The ten review proposals of 4 to 6 December (2026-12-07)

The owner approved proposals 39 to 48 of the daily reviews on 7 December ("All list"). Codex, Gemini and Claude agreed
on each one. Four of them change how votes run and wait for a night test vote.

### Changed
- **The "Settled" list no longer hides a disagreement** (39, 47). Two wordings where only one says "not", "never",
  "without", "disable" or "stop" ("Store customer emails" against "Do not store customer emails") go under "Voters
  differ". Numbers are compared in their order, so "5% and 10%" against "10% and 5%" are different terms. A settled
  condition that the voters worded differently shows each wording, so a detail only one voter wrote ("annually") is
  not lost.
- **A cut list says so** (44). The phone and MCP show 8 items of each kind, then "...and N more (see the saved
  report)". The saved report and the cable keep up to 40.
- **Earlier votes can be cited from the first round** (40). Each earlier vote the voters get is named
  `decision:<id>` with a short passage to quote, as in an extra round. A voter that cites it by its bare number is
  understood. In the night vote of 5 December, citing an earlier vote cost 25 of 113 minutes in refused answers.
- **Undated news has the 14-day limit too** (42). An undated item counts as "freshness unknown" and cannot support an
  approval on its own.
- **A hung online voter is not waited for again** (41). An online model that timed out or could not be reached is
  skipped for the rest of that vote. A refused or badly formatted answer is not skipped.
- **A proposal-only vote with nobody to ask has no extra rounds** (43). With only the proposal, an extra round had
  nothing new to read. Guest votes, and proposal-only votes in the desktop window where the owner can answer, keep
  their reruns.
- **The background-jobs check reads each job on its own** (45). One job that cannot be read is named, and the
  others are still checked.
- **The phone gives up after 30 seconds** on a half-dead connection and says "No connection to the PC" (46).
- **The phone and MCP say which model answered for each voter**, and whether it was a backup model (48).

### Fixed
- **"Conditions: none" is no longer a condition.** On 5 December it was listed as one for the owner to decide.

## 10.19.4 - Five small fixes from the review of 6 Dec (2026-12-07)

Night run. Nothing changes how votes are decided.

### Fixed
- **The desktop links each vote to its own decision trace.** When saving the trace failed, the previous vote's
  trace could be linked to and exported with the new proposal. It now looks the trace up by this vote's id and
  falls back to one built from the result.
- **Long conditions are compared in full.** The "Settled / For you to decide" lists compared only the first 220
  characters, so two long conditions differing at the end ("stop at 5%" / "stop at 10%") were called settled.
  The shown text is still cut; suggestions are de-duplicated on the full text too.
- **A failing error log no longer loses a verdict.** The safe-save helper marks the verdict as not saved first,
  then writes the log line, and ignores a failure of that write.
- **Indented answers with multi-line ARGUMENT are read.** A model that indents every line no longer gets
  "invalid JSON" for a valid answer.
- **A number followed by a full stop is read.** "CONFIDENCE: 0.9." and "85%." count; "0.9.5" is still refused.

## 10.19.3 - Three small fixes from the review of 5 Dec (2026-12-06)

Night run. Nothing changes how votes are decided.

### Fixed
- **A comma inside a number no longer splits a condition in two.** "Budget under 1,000 EUR" and "exceed 2,5%" stay
  whole in a voter's RISKS, CONDITIONS and SUGGESTIONS, and so in the "Settled / For you to decide" lists.
- **A save error in the desktop window no longer hides a finished verdict.** The verdict stays on screen, marked
  "Not saved to history" (or "decision log"), as background votes do since 9.23.0, instead of "SUBMISSION FAILED".
  Both now use one shared save helper.
- **The phone's automatic refresh no longer wipes an answer being typed** while the list was loading. The Refresh
  button and the redraw after sending work as before.

## 10.19.2 - TALK TO A MONOLITH shows only the monoliths' names (2026-12-05)

Owner's request. Nothing changes how votes are decided or how the monoliths sound.

### Changed
- **TALK TO A MONOLITH** buttons show only BELLATOR, AETERNUM and RATIONALIS, without the names of their voices.
  The "making the voice" message names the monolith too.

## 10.19.1 - Five small fixes from the review of 4 Dec (2026-12-05)

Night run. Nothing changes how votes are decided.

### Fixed
- **Msty's live-context answer** now carries the next steps, the "Settled / For you to decide" lists and the
  "left out" line, as the phone and MCP do since 10.16.0 and 10.19.0.
- **Cancelling a background vote during the last voter's answer** no longer saves a verdict: the cancel request is
  also checked when a round ends.
- **A scheduled job whose details cannot be read** shows as "could not be read" in System Checks instead of "ended
  normally".
- **`tools/vote_timing.py` counts the time lost to a failed online model.** A failed online attempt now records how
  long it took.
- **The phone page no longer sticks on "Sending..."** when the connection drops: it says there is no connection to
  the PC and to press Refresh to see whether the vote started.

## 10.19.0 - The phone and MCP say what was kept from the voters; failed jobs in the status (2026-12-04)

Made while the owner is away, under their go-ahead to improve CONSENSUS.

### Added
- **A background vote's result** (the phone page, MCP `tribunal_verdict`) has the same line as the saved report:
  "Left out as not about the proposal: ...".
- **MCP `consensus_status`** says whether a CONSENSUS job in the Windows Task Scheduler failed its last run, so the
  nightly review and other agents see it too.

### Fixed
- **Tests no longer touch the live model-list cache.** Fourteen test files probed the model server through the
  cache in `_ARBITER`, so their results depended on what CONSENSUS had cached in the last two minutes, and their
  example model lists were written into it. All tests now use a throwaway cache.
- **Two saves a moment apart could pick the same temporary file** (AURELIUS's shared-memory page and the model
  cache): on Windows the clock can give the same reading twice, and the names were built from it. A random
  part now keeps them apart. Found by a test that failed now and then.

## 10.18.0 - System Checks name a failed background job (2026-12-04)

Made while the owner is away, under their go-ahead to improve CONSENSUS.

### Added
- **Diagnostics -> System Checks has a SCHEDULED JOBS line.** It reads the last run of each Windows scheduled job
  under \\CONSENSUS\\ (news refresh, backups, AURELIUS's helpers) and names any that failed, with the time, for
  example "News feeds refresh failed at 4 Dec 16:29". On 4 Dec the news refresh failed for two hours and nothing on
  screen said so. A watcher that is still running, a job not run yet and a disabled job are not failures. The check
  only reads the Task Scheduler; it never starts, stops or changes a job. Agents can run the same check with
  `python -m core.scheduled_jobs`.
- **`tools/vote_timing.py`** shows where a real vote's time went, answer by answer, and how much was lost to answers
  that were refused and redone (read from the system log; read-only). In the last local vote (3 Dec) that was 44 of
  118 minutes, a cause fixed in 10.10.2. The night run can use it to time its test vote.

## 10.17.0 - The report says what was kept from the voters (2026-12-04)

Made while the owner is away, under their go-ahead to improve CONSENSUS.

### Added
- **The saved report and the cable say how many background references and news items were left out** as not about
  the proposal, for example "Left out as not about the proposal: 6 background references and 120 news items." Since
  10.15.0 only references and news about the question reach the voters; now the owner can see the filter at work,
  including when nothing at all was kept. The count is also in the vote record (`context_left_out`).

### Changed
- **The voters no longer read those counts.** Since 10.15.0 a `left_out` number was printed into every prompt; it
  told a voter nothing and took room in the model's window.

## 10.16.0 - Proposal only and the decision lists on the phone; numbers read right (2026-12-04)

Made while the owner is away, under their go-ahead to improve CONSENSUS.

### Added
- **The phone page** has a "Proposal only" box under the proposal, and a finished vote shows what is settled, what
  is for you to decide, the optional suggestions and the next steps, not only the verdict.
- **The web API** accepts `proposal_only` for a real vote.

### Fixed
- **Different numbers written as words could be listed as settled.** "Stop after three missed payments" and "Stop
  after five missed payments" were read as the same condition, because only digits counted as numbers: an invented
  agreement. Number words (English and Spanish) now count, and "5%", "five percent" and "5 per cent" are the same.
- **Words that say nothing about a subject** ("three", "hundred", "likely", "given", "recent", "whether" and their
  Spanish counterparts) no longer make a reference or a news item look related. In a check on the real news store, a
  question about Red Sea shipping in "the next three months" had received a story about three software flaws.
- **A model-server test used the live model-list cache**, so it passed or failed depending on what CONSENSUS had
  cached in the last two minutes, and wrote its example model list into that cache. It has its own cache now.

## 10.15.1 - The news refresh runs again (2026-12-04)

### Fixed
- **BELLATOR's news stopped updating after 10.15.0.** The 2-hourly "News feeds refresh" job loads the news module
  first, and 10.15.0 made that module load the voting code at the top, which loads the news module again before it
  is ready, so the job failed at start (16:29 run). The relevance check is now loaded only when a news packet is
  built. A new test loads each module a scheduled job or tool starts with in its own Python, so this cannot pass
  unnoticed again; the tests had missed it because inside one test run the voting code was always loaded first.

## 10.15.0 - What an approval settles, and references about the question (2026-12-04)

The owner's two suggestions after a demo vote on a fictional booking app: the verdict was APPROVE, but the voters
disagreed on whether late reminders should stop at 5% or at 10%, and the voters were given an intelligence manual and
archived news that had nothing to do with the question. Released apart from 10.14.0 (Gemini) at the owner's request.

### Added
- **Settled and for you to decide.** After an approval, ARBITER lists a condition every approving voter set, in the
  same terms and numbers, as settled; a condition only some voters set, or the same subject with different numbers,
  is listed for the owner to decide, side by side and never merged into an invented consensus. Shown on the verdict
  panel (SETTLED, YOUR DECISION), in the saved report, the cable and background-vote results.
- **Suggestions apart from conditions.** Voters now answer with a SUGGESTIONS line for optional ideas their vote does
  not depend on; CONDITIONS are binding. Suggestions are never asked of the owner as questions, and an answer
  without the line is still accepted.
- **Proposal only.** A checkbox next to "Watch deliberation", `--proposal-only` on the command line and
  `proposal_only` in MCP give the voters the proposal and nothing else: no earlier votes, references, news, personal
  brief or look-ups. The record marks such a vote `proposal_only`.

### Changed
- **References must be about the question.** A GhostNotes reference or a news item reaches the voters only when it
  shares a quarter of the question's key words (at least two, at most four; one when the question has only one).
  More candidates are searched and only the material ones kept, up to 3 references and 12 news items; the record
  counts those left out. Earlier votes and the other data packets are unchanged.
- The README's list of online services now includes Google (Gemini, since 10.14.0).

## 10.14.0 - Gemini as an online voter (2026-12-04)

Built by Noos (Codex) with the owner's authorisation; reviewed and released by Claude. Shipped on its own, apart from
any change to how the tribunal weighs evidence or decides, so a later problem can be traced to one or the other.

### Added
- **Gemini can be chosen for an online voter** (`antigravity-cli:gemini-4-hydrogen-medium`, "Gemini 4 Hydrogen -
  Google sign-in" on the Online voters screen). It uses the Google account signed in to the Antigravity CLI (`agy`),
  not a Gemini API key; any Google API key in the environment is removed so the signed-in account is used.
- Each turn runs once, from a new empty folder, with files, commands, web addresses and MCP tools denied and slash
  commands switched off. An answer that reports using a tool, more than one result, or more than one turn is
  discarded. Only Gemini models can be chosen on this route.
- Nothing changes until Gemini is chosen: local voting and the other online routes are unchanged.

## 10.13.0 - The eleven approved review proposals (2026-12-04)

The owner approved every review proposal still waiting ("Yes, all of them"). They change what the voters read in an
extra round, when reruns stop, which evidence is accepted, when a review request reaches the owner, and the size of
the tribunal board. Each still needs a real test vote at night.

### Changed
- **An earlier vote's recorded outcome comes first.** When an extra round looks up earlier votes, the outcome the
  owner recorded later ("followed, turned out bad") now opens the passage, so it is inside the part the voters read
  and a decision that went badly is not repeated. Proposal 22.
- **Earlier votes the voters already have are left out before the best three are taken.** The look-up took the three
  best and only then removed the ones already shown, so a relevant fourth was never seen and the reruns ended early.
  Votes shown by an earlier extra round count as known too. Proposal 23.
- **An archived article the voters already have is not new again.** The 700-character copy never equalled the
  1,200-character one they had, so an extra round of 30 minutes or more ran on it and the article was printed twice.
  The same source with one text inside the other now counts as known. Proposal 24.
- **No open questions, no rerun.** When no voter says what would change its mind there is nothing to ask the owner or
  look up, and the rerun repeated the round blind. The reruns now end there, and the log says so
  (`rerun_without_questions`). A guest vote keeps its plain reruns. Proposal 26.
- **A looked-up passage is judged on the part the voters read.** The check whether it is about the proposal read up
  to 1,200 characters, but the voters get the first 700, so a passage could pass on words they never see. It is now
  cut first and then checked. Proposal 28.
- **Short acronyms count as key words.** A proposal written only in short words ("Fit GPS to the ATV") had no key
  word, so every looked-up passage counted as related. Acronyms in capitals (two or three letters) now count;
  ordinary words written in capitals do not. Proposal 29.
- **The personal brief is shortened before looked-up evidence goes.** When a long vote's prompt had to be trimmed,
  the passages looked up for earlier extra rounds went before the brief was shortened. The brief is now shortened to
  its floor (600 characters) first. Proposal 32.
- **A publisher's name stands for its articles.** News cited as "the wire service" instead of by its web address
  needed no quote and its age was never checked, so stale news could support an approval. A publisher's name now
  stands for the articles it supplied: a quote is needed and their age is checked. Proposal 34.
- **A quote must start and end on whole words.** "The operator can" matched "The operator cannot", reversing the
  meaning. A quote cut inside a word is now refused (one correction, as for any wrong quote). Proposal 35.
- **A confident review request over a critical risk reaches the owner.** When one confident voter asked for human
  review over a critical risk and the other two were not confident enough, the vote stopped at "quorum not met",
  reran, and could end NO_CONSENSUS. It now ends ESCALATE at once, with that voter's reason. Proposal 36.
- **The tribunal board fits the window.** It had a fixed size (760 x 310): cut off in a narrow window, and it left
  little room for the answers in a short one. It now shrinks to fit the width and at most 40% of the height, and
  refits when the window is resized. It never grows, so a full-size window looks as before. Proposal 31.

## 10.12.4 - Five fixes from the open review proposals (2026-12-04)

The owner asked what else could be improved ("keep working"). These five waiting proposals change no vote's
outcome; the ones that change how votes are decided still wait for the owner.

### Fixed
- **A crash while saving a verdict no longer blocks every later save.** If CONSENSUS stopped in the instant of
  writing the decision history, its lock file stayed, and every later verdict was "not saved to history" until
  someone deleted the file by hand. A lock older than 2 minutes (a save takes milliseconds) is now removed, once,
  and the removal is logged. Proposal 30 of the 2 Dec review.
- **The phone page and the profile menu can no longer undo each other.** They are separate programs that both
  change the profile file. A wrong PIN on the phone at the same moment as an owner's change in the menu could
  undo that change, even bring back a removed profile, and on Windows a save could fail outright while the other
  program was reading the file. Each change now takes a lock file beside the profiles, and a save or read that
  Windows refuses for a moment is tried again. If the file stays busy, the phone page says so instead of failing.
  Proposal 37 of the 3 Dec review.
- **A refused answer's correction can no longer push the retry over the model's window.** When a voter's answer
  is refused, the list of problems is added to its prompt for the second try. That list had no limit. It is now
  capped at 600 characters, and every prompt keeps room for the whole correction (900 characters). Proposal 25 of
  the 1 Dec review.
- **LIVE DELIBERATION keeps the whole vote.** It kept only the last 12 answers, so in a long vote with extra rounds
  the opening rounds disappeared. It now keeps every answer of the current vote (up to 60; a vote with every rerun
  has 36). Proposal 38 of the 3 Dec review.
- **AURELIUS's mail organiser no longer makes a new copy every run when iCloud keeps the original.** iCloud has no
  move command, so an email is copied to its folder and then removed from the inbox. When the removal failed, nothing
  was recorded, so every later run copied the email again (duplicates in the folder). The copy is now recorded and
  the next run only removes the original. A move the mail server refuses is recorded as held instead of being
  decided again, with a model call, on every run. Proposal 27 of the 1 Dec review.

## 10.12.3 - Failed answers show INVALID in LIVE DELIBERATION (2026-12-04)

### Fixed
- **A failed answer no longer looks like an abstention.** When a voter's answer fails its checks, the engine counts
  it as ABSTAIN, and its LIVE DELIBERATION card showed the theme's ABSTAIN badge, as if the voter had chosen not to
  decide. The tribunal board already shows ERROR for it. The card now shows one INVALID badge in the theme's error
  colour, the same word in every theme. Nothing else changes; votes are decided as before. Found in the 3 Dec review.

## 10.12.2 - WH40K and Helldivers answer cards draw properly (2026-12-03)

### Fixed
- **WH40K answer cards were grey boxes.** In the Cogitator theme every answer in LIVE DELIBERATION showed as a
  plain grey box instead of its text: the spacer that pushed the purity seal to the right sat in a line that
  wraps, which the window cannot draw. The seal now sits beside the title, and the text shows again. Found in the
  on-screen check of 10.12.1.
- **The Helldivers answer cards now show their hazard band.** The striped band at the top of each card had no
  width, so it was never drawn.
- A new test renders LIVE DELIBERATION in every theme and refuses a wrapping line that holds a stretching part,
  and a drawing with no width.

## 10.12.1 - Conditional approvals stay distinct in LIVE DELIBERATION (2026-12-03)

### Fixed
- **A conditional approval no longer looks like a plain approval.** In 10.12.0 the themes with their own vote words
  (EVA, NERV, WH40K, Helldivers, Arasaka, Janus) showed the same word for both on ARBITER's box, in the RESOLUTION
  box and on the verdict banner, and the banner dropped "conditional" in every theme. A conditional approval (and
  a voter's CONDITIONAL vote) is now shown by its exact English name, like a hold verdict. Found in the 3 Dec review.
- **Reduced motion now also stops the pulse redraws.** With reduced motion or animation off, the board and the
  "now answering" line were no longer blinking but were still redrawn every 1.2 seconds while a voter answered;
  now they only change with the usual refresh.

## 10.12.0 - A themed LIVE DELIBERATION (2026-12-03)

### Added
- **LIVE DELIBERATION is easier to read and each theme has its own look.** Built from the mock-up the owner
  approved:
  - Each voter has its own colour. It outlines the voter's panel on the board and runs down the side of its answer
    cards. A voter still answering has a pulsing outline, and a line under the board names it (steady with reduced
    motion).
  - Each answer shows its vote as a coloured badge, and its claim, evidence (with the source and the quote),
    objection, risks and conditions as labelled parts. Answers that reply to another voter carry a small tag such
    as "CHALLENGES BELLATOR".
  - When a voter changes its vote, a highlighted line shows the old and new vote with its reason.
  - Dividers separate the rounds. ARBITER's verdict ends the list as a banner in the verdict's colour, with the
    confidence as a bar.
  - Each theme uses its own words for the rounds, the parts, the votes, the verdict and the board's boxes (for
    example litanies and SANCTIONED in WH40K, agenda items and RATIFIED in Arasaka, Japanese labels in EVA and
    NERV). A themed vote word always has the plain English vote beside it, and a hold verdict keeps its exact
    English name.
  - Each theme marks its cards: cut corners (Military, EVA), a gothic double line and purity seal (WH40K), hazard
    stripes (Helldivers), a confidential line (Arasaka), a two-coloured edge (Janus). Timestamps follow the theme
    too.
  - The window has a title bar in the theme's style, a LATEST button that scrolls to the newest answer, and a
    hazard-stripe frame in the theme's colours.
- Nothing changes how votes are decided; only what LIVE DELIBERATION shows and how.

## 10.11.0 - Operator profiles for the phone page only (2026-12-03)

### Added
- **The identity check at the PC can be switched off while the profiles stay for the phone page.** The phone page
  signs in with the same profiles as the check before boot, so removing them would also have closed the phone
  page. In the profile menu (`tools\launchers\manage_users.cmd`), an owner now chooses **5 PC check on/off**. With
  the check off, CONSENSUS opens straight away on the PC, signed in as nobody (as before any profile existed);
  the phone page still asks for a profile and PIN. The check stays on unless an owner switches it off.

## 10.10.3 - LIVE DELIBERATION uses the theme's names for the voters (2026-12-03)

### Changed
- **The voters' names in LIVE DELIBERATION now follow the theme, as on the main screen.** The tribunal board shows
  each theme's name for a voter in large letters with the voter's own name below (the military theme: LOGICAL
  ANALYSIS MATRIX over RATIONALIS); before, only the two MAGI themes did. A long name is drawn smaller, on up to two
  lines, inside its panel. The assessment lines read "TACTICAL OPERATIONS CENTER (BELLATOR)" instead of "BELLATOR".
  Nothing changes how votes are decided.

## 10.10.2 - A cited reference collection needs its quote too (2026-12-03)

### Fixed
- **Citing a reference collection by its name no longer skips the quote check.** An archived reference packet has
  a name of its own and lists its passages under it, each named by its web address. A voter citing a web address
  without an exact quote was sent back, while one citing the collection's name passed unchecked. In a test vote two
  voters' own models were refused for the precise citation and their smaller backups passed with the vague one. The
  name now stands for its passages: citing it needs a quote from one of them.
- **An exact quote written inside an evidence entry's detail now counts.** Told to add a quote, both voters copied
  the passage's words exactly but into `detail` instead of a `quote` field, and were refused again. Quoted words of
  at least three words that match the passage word for word are now accepted as the quote.
- **The correction says what to do.** It now asks for a separate `"quote"` field and shows how the passage begins.
  Changes which answers are accepted; waiting for a night test vote.

## 10.10.1 - Three small fixes from the 2 December review (2026-12-03)

### Fixed
- **AURELIUS's scheduled mail scan no longer writes reply drafts during a game or a vote.** It checked only while
  reading changed conversations; when nothing had changed it went straight on to drafting, which loads the model.
  It now checks again just before drafting and leaves the drafts for a later scan (`scan_deferred` in the log).
  A scan the owner asks for still drafts during a game.
- **A voter that is not asked no longer shows its earlier vote** on the tribunal board and its panel: it reads
  NOT ASKED and is left out of the tally. A cancelled vote's panels read CANCELLED instead of STANDBY.
- **The old-history migration skips a vote from an unknown voter name** instead of stopping with an error.

## 10.10.0 - The tribunal board in LIVE DELIBERATION (2026-12-02)

Owner's request ("consensus is well inspired on this, why not make under a deliberation you can see something like
the picture", about the three-computer vote screen of Neon Genesis Evangelion).

### Added
- **The tribunal board.** LIVE DELIBERATION now opens with a board drawn after that screen
  (`ui/components/deliberation_board.py`): the three voters' panels around the tribunal's name, each filled
  with the colour of its latest answer (approve, deny, hold), outlined while it is still deliberating, or on
  standby before its turn; ARBITER's box below shows the verdict once there is one; the motion (the proposal)
  is on the left, and the round, the tribunal's state and the tally on the right. It follows the theme's
  colours. The EVA/MAGI and NERV themes name the voters CASPER-3, BALTHASAR-2 and MELCHIOR-1, put MAGI in the
  middle and use the Japanese vote words (承認 approve, 否定 deny, 保留 hold, 審議中 deliberating), with each
  voter's own name and the English word underneath. The board updates in place with every answer, like the
  rest of the window, and changes nothing about how votes run.

## 10.9.1 - The log names the passages an extra round leaves out (2026-12-02)

Owner-approved ("add Gemini's idea 4, log the left-out passages"), from Gemini's outside-the-box review of 10.8.2.

### Changed
- **Left-out passages are named in the system log.** Since 10.8.2 a looked-up passage is used in an extra round
  only when it shares at least two key words with the proposal, and the log counted the others. The
  `rerun_lookup` and `rerun_without_new_information` events now also list them under `left_out` (up to 8): the
  source, the title (an earlier vote's first words, as it has no title; at most 120 characters) and the key words
  it did share with the proposal. A passage left out with one shared word shows whether the rule is too strict.
  Nothing changes which passages the voters get.

## 10.9.0 - AURELIUS steps out of the graphics card during a game (2026-12-02)

Owner-approved ("Yes, draft it").

### Added
- **Game mode for AURELIUS.** On 2 Dec 2026 AURELIUS's model stayed loaded in the graphics card beside a game
  for over an hour, because each mail scan keeps it for 30 minutes; the card overflowed into ordinary memory
  and the PC ran short of it. While a game runs now:
  - the scheduled mail scan still reads and records new mail but does not load the model (`deferred: game`),
    makes no drafts, and the organiser after it waits; the first scan after the game sorts the rest. A scan
    the owner asks for (through AURELIUS or the command line) still runs;
  - the new Windows task `\CONSENSUS\AURELIUS game mode` (`python -m integrations.msty.game_mode watch`, at
    sign-in) unloads any model Msty Local AI holds once it has sat idle for about a minute, so a chat with
    AURELIUS mid-game frees the card again afterwards. A model in use is never cut off: each request moves its
    unload time, and only an unchanged time counts as idle.
- A game counts when Steam reports one (only while Steam runs, so a value left after a crash is ignored), when
  Windows reports a full-screen game, or when a process named in `CONSENSUS_GAME_PROCESSES` (comma-separated
  .exe names) runs. Windows' looser "full-screen app" state does not count, since a video or a window left
  full-screen on another screen would keep the mail waiting, and neither does a launcher on its own.
  `CONSENSUS_GAME_MODE=0` turns game mode off; the tests set it, so a game being played cannot change their
  results. `python -m integrations.msty.game_mode status` shows what it sees.
- `tests/test_game_mode_10_9_0.py` (14 tests). Nothing changes how votes are decided.

## 10.8.2 - An extra round uses only looked-up passages about the proposal (2026-12-02)

Owner-approved ("Yes, draft it").

### Changed
- **Unrelated looked-up passages are left out.** With nobody to ask, CONSENSUS looks the voters' open questions
  up in its earlier votes and the GhostNotes archive before each extra round. The questions are worded
  generically ("annual frequency", "baseline data", "a pilot test result"), so in the test votes of 1 and 2 Dec
  all nine passages found were unrelated to the proposals: news of a hijacked airliner's pilot for "a pilot
  test", an undersea cable cut for "cables", radio equipment for "frequency". Each cost prompt room and an extra
  round of about 50 minutes, and changed no vote. A passage is now used only when it shares at least two key
  words with the proposal itself (one when the proposal has only one); the questions' own words do not count.
  Key words leave out common English and Spanish words, ignore accents and match word forms (cable/cables,
  label/labelling, move/moved). When nothing related is found the reruns end, as when nothing new is found; the
  `rerun_lookup` and `rerun_without_new_information` events now say how many passages were unrelated. Checked
  on every recorded lookup: all nine passages are left out, so both test votes would have ended their extra
  rounds at once.

## 10.8.1 - A second extra round's prompt fits the voter's model (2026-12-02)

### Fixed
- **Looked-up passages from earlier extra rounds no longer fill the prompt.** When nobody can be asked,
  CONSENSUS looks up the voters' questions before each extra round, and every round's passages were kept for
  all later rounds with nothing able to trim them. In the test vote of 2 Dec the first extra round worked (the
  10.7.1 fix), but in the second BELLATOR's prompt was still about 1,900 characters over its budget after every
  other trim. Its passages' sources are long web addresses, which take more of the model's window than prose,
  so no room was left for the answer: the voter's model, its corrected answer and its backup model all stopped
  at "length" and the vote ended without a verdict. Trimming now drops an earlier extra round's passages
  (already weighed in the round they were added for) before shortening the personal brief, and as the very last
  step shortens the latest round's passages to 300 characters each. A dropped passage can no longer be cited,
  and a quote is checked against the shortened text the voter saw. Rebuilt from the saved record, that round's
  prompts now fit: BELLATOR 22,364 of 24,960 characters, AETERNUM 20,287 of 24,191, RATIONALIS 24,866 of 24,954.

## 10.8.0 - A cheap step that is easy to undo is decided, not stalled for figures (2026-12-02)

Owner-approved ("Yes, draft it"). In the test votes of 1 and 2 Dec two voters abstained in every round, up to the
extra rounds, on small harmless steps because the proposals came without figures (how often something happens,
what it costs). Abstaining is right for a decision that is costly or hard to undo; for a step that costs little
and can be reversed, trying it is the cheapest test.

### Changed
- **Each voter says whether the proposal is low-stakes.** Answers gain an optional `LOW_STAKES: true | false`
  line, true only for a cheap, low-risk step that is easy to undo. It is ignored (false) when the same answer
  reports a critical risk or asks for human review, and a missing or unreadable value is simply false.
- **Missing figures alone are no reason to abstain on a low-stakes step.** The voters are told to decide APPROVE
  or DENY on the supplied facts and common sense, keep their confidence and evidence scores honest, and list the
  figures they would still like as follow-up conditions. AETERNUM's and RATIONALIS's doctrines say the same.
- **The evidence bar is waived for an agreed low-stakes approval.** An approval normally needs a mean evidence
  quality of 0.4. When every valid voter marked the step low-stakes and none reported a critical risk or asked
  for review, the approval stands without it, and the verdict lists `low_stakes_evidence_gate_waived`.
  Contradicted or stale evidence still blocks it, the confidence threshold is unchanged, and a denial is
  unaffected. Each turn's record and the vote record now include `low_stakes`.

## 10.7.3 - The mail scan steps aside for a vote that starts midway (2026-12-02)

Four minor fixes from the daily review of 1 Dec, released by the night run. They do not change how votes run or
are decided.

### Fixed
- **`--ping` agrees with the settings test.** A model that thinks before answering (DeepSeek V4 Pro) was cut off
  at the test's small limit. The settings test already counted that as working; `--ping` now does too, and says
  "answered (it thinks before answering)". Any other error still fails.
- **AURELIUS's mail scan checks for a vote before each model call.** It checked only when it started, so a vote
  begun during a long scan shared the graphics card with it. The scan now stops, leaves the rest for the next run
  (`deferred: vote`), makes no drafts, and the mail organiser after it waits too ("organise deferred").
- **Undo never guesses between two emails with the same id.** When more than one email in the folder has the same
  Message-ID, undo (and filing an answered question) moves none and says why.
- **A failed removal after a copy takes the deleted mark off again.** On a server without MOVE, when the copy worked
  but removing the inbox email failed, the email stayed marked deleted, and another mail client could remove it.

## 10.7.2 - AURELIUS's mail organiser works on every account again (2026-12-01)

Told that AURELIUS's mail organiser kept failing for some accounts, the owner said "Fix it now". Run by hand
with moves blocked, it showed two causes. These changes do not touch how votes run.

### Fixed
- **A malformed header no longer stops an account.** Python's mail parser raises an IndexError on some malformed
  Message-ID headers. The organiser stopped the whole account at that message, which it met again on every run.
  Such a header is now read as its raw text.
- **Mail servers without the IMAP MOVE command can be sorted.** iCloud's server has no MOVE, so every move there
  failed. When the server offers UIDPLUS, a move is now a copy to the folder, then removing only that message from
  the inbox. Nothing else marked deleted in the inbox is touched. A server with neither still says it cannot move.
- **A failing account says where it failed.** Its log line now names the file, line and function, in the
  organiser and where the error came from. It still contains no server responses, credentials or mail.

## 10.7.1 - An extra round's prompt fits the voter's model (2026-12-01)

The real test vote of 1 Dec ran with Msty stopped, as at night. Every answer came in without a time-out (the 10.7.0
fix held), and after three rounds without consensus CONSENSUS looked the voters' open questions up in its own
records, as 10.6.0 does when nobody can be asked. That first extra round then failed: the passages it found were
added to prompts that were already full after every optional part had been cut, and each passage was printed
twice. BELLATOR's prompt reached 8,782 tokens, more than its model's 8,192-token window, the model server refused
it, and the vote ended without a verdict. Rebuilt from the saved record, all three voters' prompts were over the
limit in that round. These changes change how votes run and wait for a night test vote.

### Fixed
- **An owner's answer or a looked-up passage is printed once.** Its text now sits only in `evidence_passages`,
  where the quote checks read it; `owner_answers` and `lookup_answers` keep the questions and the source id, and
  the rerun instruction says where the text is.
- **More can be cut when a prompt is still too long.** After the optional parts the data feeds' health reports
  go (which feed is off and why: the feed packet's own note still names each feed's status), then the personal
  brief is shortened as before, and last the latest round is shortened to each voter's vote, flags, claim,
  objection and conditions. Each peer's claim, which the next answer must quote, is never cut. Rebuilt with these
  changes, the failed round's prompts fit: BELLATOR 22,167 characters of 24,960, AETERNUM 19,899 of 24,191 and
  RATIONALIS 24,479 of 24,954.

## 10.7.0 - Votes keep the graphics card, and DeepSeek's settings test works (2026-12-01)

Asked what else could be improved and how DeepSeek was doing, Claude looked into the daytime test vote that failed
that morning. BELLATOR ran out of time (25 minutes) because AURELIUS's mail scan, which runs every 30 minutes,
loaded its model onto the graphics card 13 minutes into the vote and slowed both. The scan waited only for votes
started from the phone, MCP or web API, never for a desktop or command-line vote. DeepSeek itself was found
working: its key and credit are fine, and as the second reviewer it agreed with every finding in the last three
reviews. Its settings test, though, wrongly said DeepSeek V4 Pro failed. These changes change how votes run (only
when memory is short) and wait for a night test vote.

### Fixed
- **AURELIUS's mail scan waits for every vote**, from the desktop window and the command line too, and for a talk,
  a monolith's voice or the voter check. A vote waiting for the owner's answers still lets it run. When AURELIUS is
  asked to scan during a vote, it says a vote is using the graphics card and the scheduled scan catches up.
- **The guest door reports "busy"** during a desktop or command-line vote, not only during a background one.
- **The "test this setting" button and `--ping` work for thinking models.** DeepSeek V4 Pro thinks before it
  answers, and the test's 16-token limit ran out before the answer; the test now allows 300 tokens, and a model
  still thinking at that limit counts as working.

### Changed
- **A voter whose model does not fit frees Msty Local AI's idle models once** (AURELIUS's assistant model and the
  mail scan's) before it waits for memory, as votes from the phone, MCP and web API already did at their start.
  Each model reloads on its next use. Before, this had to be done by hand.
- **A voter that runs out of time says what filled the graphics card**: how much graphics memory was in use and
  which models Msty Local AI held, in the vote's record and in its failure message.
- **An old saved DeepSeek model name is shown for what it is**: `deepseek-chat` is no longer on DeepSeek's model
  list, and DeepSeek answers it with `deepseek-flash`, so the Online voters screen shows "DeepSeek Flash - paid API
  (saved under its old name deepseek-chat)". The setting itself is unchanged and keeps working.

## 10.6.2 - The calendar is back in AURELIUS's briefings, and large emails are listed (2026-12-01)

Asked what else could be improved, Claude found that the Proton Calendar had been missing from every morning
briefing since 27 Nov. Its shared feed had grown to 2,000,937 bytes, 937 over the 2,000,000-byte limit AURELIUS
used for every download, and the briefing said only "Unavailable: Proton Calendar". Every morning, Gmail, work mail
and iCloud also reported "A message was skipped (size/metadata limit)": mail over 2 MB, usually with attachments,
was left out entirely. The owner chose to fix both ("Fix both"). Nothing changes how votes are decided.

### Fixed
- **Calendars have their own limit of 20 MB**, with a warning in the briefing above 16 MB, so a growing calendar
  never disappears silently again. Mail keeps its 2 MB limit for reading a message in full.
- **An unavailable source says why**, in safe words (for example "calendar larger than the 20 MB limit", "calendar
  download failed (HTTP 404)", "could not connect"); server responses, links and credentials are never shown.
- **A source the previous briefing of the same kind could not read either is marked "needs checking"**.
- **Mail over 2 MB is listed by sender, subject and date**, marked as large; its text and attachments are not read.
  Only its headers are fetched.

## 10.6.1 - CONSENSUS MCP speaks the client's protocol version (2026-12-01)

Msty Go's settings showed CONSENSUS MCP as "Connected using an older MCP version. Basic tools may work, but some
features could be limited." The server always answered the 2024-11-05 protocol version, whatever the client asked
for, while Msty Go knows versions up to 2025-11-25. Every tool worked. The owner asked to fix it ("Yes, fix it").
Nothing changes how votes are decided.

### Fixed
- **The server answers with the client's protocol version** when it is one it knows (2025-11-25, 2025-06-18,
  2025-03-26 or 2024-11-05), and with the newest otherwise. It offers only tools with text results, which work the
  same in each version, and announces no other capability.
- **`ping` is answered.** Clients use it to check the server is alive; it used to get an "Unsupported method" error.
- **The server reports CONSENSUS's own version** instead of a stale 7.13.5.
- AURELIUS's own MCP client asks for 2025-06-18 and now gets it; Claude Code and Codex get the version they ask for.

## 10.6.0 - Votes that finish, and a more private shared memory (2026-12-01)

The owner approved everything proposed on 1 Dec ("Do all of them"): two fixes from the night test vote of 1 Dec and
the five proposals of the 30 Nov Codex review. The vote changes change how votes run and wait for a night test vote.

That test vote ran 3 hours 20 minutes and reached no verdict. AETERNUM's first answer left out one of the other
voters in every round after the first, so each of its turns needed the second chance on the same model. Three
reruns with nobody to answer the voters' questions changed nothing. In the last round AETERNUM's corrected answer
quoted a peer's claim inexactly, both backups failed too, and the whole vote ended there.

### Changed (votes)
- **Each voter sees the peers it must answer.** From the second round on, the prompt lists every other voter with
  its exact claim from the latest round, to copy into PEER_RESPONSES.
- **A last-chance answer wrong only in its peer responses keeps its vote.** When the corrected answer (local or
  online) still leaves out a peer or misquotes one, the vote counts without the faulty peer responses and the turn
  records what was dropped (`peer_responses_dropped`). Any other fault (an invented source, a missing field, a
  changed vote without a reason) still fails the answer as before.
- **With nobody to ask, a rerun is no longer blind.** In a command-line or night vote the voters' open questions are
  looked up in CONSENSUS's own records (earlier real votes and the GhostNotes archive; the personal brief is in
  every prompt already, and nothing is fetched online). New passages become citable evidence (`lookup_answers`);
  when nothing new is found the reruns end, as when the owner gives no answer. Voters are never told what to
  assume: an uncertain voter may still abstain (owner rule, 17 Nov 2026). Guest votes keep their plain reruns.
- **A stricter majority is never decided by the priority voter** (Codex review 30 Nov, proposal 20). With the
  majority set above a simple majority (for example 3 of 3), a split such as APPROVE, DENY and ABSTAIN ends in
  NO_CONSENSUS instead of the priority voter's vote. The usual majority of 2 is unchanged.

### Changed (shared memory)
- **The briefing reaches only AURELIUS's own look-up** (proposal 17). A look-up with "briefing" or "agenda" used to
  hand Claude and Codex the saved briefing too, which can hold mail senders, subjects and calendar entries.
- **Facts Msty Go saves itself are checked for privacy** (proposal 18). When the guard repairs a save by Msty Go,
  a fact that looks like health, money or beliefs moves under its private key.
- **Night learning can mark a fact private itself** (proposal 19). The local model may set `private` (health,
  financial, beliefs) on a learned fact; the word lists also know a few more conditions (asthma, diabetes,
  migraine and the like) and someone's own religion ("I am an atheist", "religion: Catholic"), while work on
  religion or geopolitics stays ordinary. Each night run also marks existing facts the lists now recognise.
- **Night learning never overwrites a newer correction** (proposal 21). A learned fact is skipped when the fact
  changed after the run read the memory (the run reports it as `kept_newer`).

## 10.5.3 - Three small fixes to the shared memory (2026-12-01)

The three minor fixes of the 30 Nov Codex review, released by the night run. Nothing changes how votes are decided.

### Fixed
- **The guard keeps a deliberate shorter edit.** Changing a fact in Msty Go to a shorter text that starts the same
  way (for example "Walk on Saturdays and Sundays" to "Walk on Saturdays") was put back at the next look-up as if
  Msty Go had cut it. Now only a value longer than 400 characters, cut exactly where Msty Go cuts, counts as cut.
- **Nightly learning never skips a message.** It read the owner's messages and the newest message number in two
  separate steps, so a message saved in between was never read. It now reads the newest number first and stops there.
- **Two saves at once no longer collide on the Obsidian page.** Each save writes its own temporary file and removes
  it if the swap fails, so a Telegram save and a Claude save at the same moment both update the page.

## 10.5.2 - A guard for the shared memory against Msty Go's own saves (2026-11-30)

The owner asked whether Msty Go's limit of 32 facts could be changed. It cannot: it is fixed in Msty Go's program
(`MAX_ITEMS_PER_SECTION = 32`), and patching that would be undone by every Msty update. The limit matters when Msty
Go saves the shared pack itself (its `save_conversation_memory` tool or "Save to memory" in a chat, both after the
owner's approval, or a tag edit): it rebuilds the pack keeping only the first 32 facts and cutting every value at 400
characters. That has never happened so far; every saved version of the pack was written by these tools. The owner
chose a guard ("Yes, add the guard"). Nothing changes how votes are decided.

### Added
- **The guard puts back what a save by Msty Go dropped or cut.** When the pack's current version was written by
  Msty Go (any reason other than these tools' own), every fact and full value that the last version written by
  these tools had comes back. Facts Msty added, changed to new text or marked as no longer current stay as Msty left
  them. The repair is a new recoverable version with the reason `repair`, and the memory is arranged again.
- It runs at the next look-up, before the next save or forget, and every night at the start of the 23:15 learning
  run. `python -m integrations.msty.aurelius_memory repair` runs it by hand; `arrange` also repairs.

## 10.5.1 - AURELIUS sees what its memory holds (2026-11-30)

The owner asked to "Fix AURELIUS's memory". Msty Go's own code (Oct 2026 build) shows AURELIUS only two things
from the attached shared pack in every chat: its `durable_summary`, cut at 1,200 characters, and its first 6
current facts. CONSENSUS had never written `durable_summary`, and the first 6 facts were simply the oldest ones, a
private fact among them. Everything else was reachable only if AURELIUS guessed the right word to look up. Nothing
changes how votes are decided.

### Fixed
- **The facts AURELIUS needs in every chat come first:** name, reply language, response style, chat shortcuts,
  briefing preferences and occupation (`ALWAYS_SHOWN`). Private facts always come last, so none reaches the prompt
  while there are 6 ordinary facts. Other facts keep their order.
- **`durable_summary` is now an index:** how many facts there are, that private ones are looked up only when the
  owner asks about those topics, and the topics of every ordinary fact not shown in full, within Msty's 1,200
  characters. AURELIUS is told to call `aurelius_memory_recall` with a topic word.
- **A look-up that finds nothing, or a list cut at 30, also returns the topics there are**, so the next look-up
  can use the right word. Claude's and Codex's ordinary look-up still never lists private topics.
- Every save arranges the memory; `python -m integrations.msty.aurelius_memory arrange` does it once for the
  existing memory without changing any fact (a new recoverable revision).

Msty Go also loads at most 32 facts of a pack. The facts stay in the database and these tools read them all, but
Msty's own memory screens show only the first 32.

## 10.5.0 - Politics, religion and memberships are private too (2026-11-30)

The owner's follow-up to 10.4.0 ("Yes, make them private"): political views and activity, religion and
memberships are kept like health and money. Nothing changes how votes are decided.

### Added
- **A third private category, `beliefs`.** Its facts are saved under `beliefs.<key>`, hidden from Claude's and
  Codex's ordinary look-up, returned by `aurelius_memory_recall_private` only after the owner's yes, and shown on
  the private Obsidian page under "Politics and beliefs". `remember(private="beliefs")` and the MCP tool's
  `private` field mark one.
- Facts that clearly state a political view or party role, a religious belief or a lodge membership (English,
  Spanish and Catalan) are marked anyway. The words are kept narrow on purpose: the owner analyses geopolitics for
  work, and facts such as "geopolitical risk consulting" or a game's state-planned economy stay ordinary.

### Changed
- The private page keeps its file name, `10 Personal/Private/Health and Money.md`, which the agents' rules point
  to; its heading now reads "Health, money, politics and beliefs".
- Aurelius's nightly learning keeps political, religious and membership matters too, stored privately.

Two facts already saved moved to the private side, at the owner's request, with their original notes; no other
saved fact matched.

## 10.4.0 - Private health and money facts, and the shared memory in Obsidian (2026-11-30)

The owner's follow-up to 10.3.0: health and financial facts readable only by Aurelius, and by Claude or GPT only
with the owner's yes; and the shared memory readable in Obsidian, so it is not kept in two places. Nothing changes
how votes are decided.

### Added
- **Private facts.** A health or financial fact is saved under a key starting with its category
  (`health.medication`, `financial.rent`), which Msty's own format keeps. `remember(private=...)` marks one, and a
  fact that looks like health or money (English, Spanish and Catalan words, amounts in euros or dollars) is marked
  anyway. A fact keeps its private mark when corrected, a plain fact that turns out to be private moves, and
  forgetting by the plain key works. `mark_private_facts` (`python -m integrations.msty.aurelius_memory
  mark-private`) marks existing facts and reports counts only.
- **Hidden from Claude and Codex.** Their ordinary look-up (memory-only server with `--origin claude|codex`) hides
  private facts and only says how many matched; the new tool `aurelius_memory_recall_private` returns them, to be
  used only after the owner says yes (Claude's settings ask the owner before every call). Aurelius's own look-up
  still returns everything: it runs on this PC.
- **The shared memory in Obsidian.** Every save rewrites `10 Personal/Shared Memory.md` (ordinary facts) and
  `10 Personal/Private/Health and Money.md` (private facts) in the vault, so the memory is readable there and never
  written twice. `python -m integrations.msty.aurelius_memory obsidian` rewrites them by hand.

### Changed
- Aurelius's nightly learning keeps health and money matters the owner mentions (they are stored privately); it
  still never saves passwords, codes, account or card numbers.

On the owner's PC, outside the repository: Claude's settings ask before it opens the vault's Private folder or the
"Health and Support" note, never let it edit the generated private page, and ask before every private look-up;
Claude's and Codex's standing instructions carry the same rules. Codex has no such settings, so for it the rule is
an instruction. The 5 facts already saved contained no health or money matter.

## 10.3.0 - One shared memory for AURELIUS, Claude and Codex (2026-11-30)

The owner asked for one memory that AURELIUS, Claude and Codex all read and write ("Share everything", health
details included). AURELIUS's Memory Bank already held the owner's facts and preferences; Claude and Codex now
use it too. Nothing changes how votes are decided.

### Added
- **A memory-only connection.** `consensus_mcp_server.py --only memory --origin claude|codex` offers just the three
  shared-memory tools (look up, save, forget) and refuses every other tool, so Claude and Codex cannot publish
  briefings, start votes or read files through it. Every save and forget is labelled with the assistant that made
  it ("User-confirmed via claude"), whatever origin the client passes (`configure`, `visible_tools`).
- **Claude and Codex as origins.** `aurelius_memory` accepts the origins `claude` and `codex` (`ORIGINS`).

### Changed
- The save and look-up tools' descriptions say that Aurelius, Claude and Codex share the memory, and that a lasting
  fact the user states (a wish, a preference, a plan, a person, a health detail) may be saved.

Outside the repository, on the owner's PC: Claude Code and Codex are connected to this memory-only server
(`aurelius-memory` and `aurelius_memory`), and both have the same standing instruction to save what the owner
tells them about themselves and to look it up before answering personal questions. Aurelius's nightly learning
still skips medical details; a health fact is saved when the owner states it to one of the three.

## 10.2.1 - The phone page can start at Windows sign-in (2026-11-30)

At the owner's request ("Yes, start it"), once the phone page was set up. Nothing changes how votes are decided.

### Changed
- **The phone page waits for Tailscale.** `tools\launchers\start_phone_page.cmd` now waits up to 5 minutes for
  Tailscale to connect (`--wait-for-tailscale 300`), so a shortcut in the Windows Startup folder can open it at
  sign-in, when Tailscale may not have its address yet. Before, it stopped at once with "Tailscale is not
  installed or not connected".

### Fixed
- **The phone page finds Tailscale in its install folder.** A window opened before Tailscale was installed does
  not have it on its search path, so the page's first start after the install failed. It now also looks in
  `Program Files\Tailscale` (`integrations.phone.server.tailscale_command`).

## 10.2.0 - A stuck voice or a closed talk no longer holds the voters; clearer phone; fairer night check (2026-11-30)

The six improvements the owner approved on 30 Nov ("Yes, all six"): proposals 13-16 of the 2026-11-29 Codex
review and two findings from that morning. Nothing changes how a vote is decided.

### Changed
- **A stuck voice is stopped.** While a monolith's voice is made it holds the voters, so a voice program that
  hung blocked every phone, MCP, web and command-line vote until STOP VOICE or a restart. The voice program
  prints a line when it loads and when each part starts and ends; if it stays silent for 10 minutes (20 on
  the processor, which is much slower), it is stopped and the card says "The voice stopped responding"
  (`voice.monolith_voice.STALL_SECONDS`).
- **CLOSE stops a talk's answer.** Closing TALK TO A MONOLITH used to only hide it: the answer went on holding
  the voters, through a memory wait of up to ten minutes and a model load of up to a quarter of an hour, and
  could be read aloud later. Now CLOSE stops it: a memory wait ends at its next check, the model being loaded
  or answering is unloaded so the call ends, no backup model is tried, and a reply that still arrives is
  dropped, never shown or spoken. The message goes back into the box (`MonolithConversation.ask(stop=...)`,
  `MstyRuntime.stop_event`; votes are unaffected).
- **The phone shows a vote's progress.** Under "Deliberating" it now shows the round, the voter answering and
  when progress last happened, as MCP and the web API already did.
- **The phone says why it cannot start a vote.** Instead of always "busy, try again later", it names the
  reason: a phone vote waiting for your answers (and it scrolls to that vote and puts the cursor in its answer
  box), a phone vote running, a vote sent from MCP or the web, or the voters held by the desktop window, a
  talk, a monolith's voice or the voter check. Those last messages now read plainly everywhere ("BELLATOR's
  voice is being made" instead of "A vote started from BELLATOR's voice is already running").
- **The night run measures memory the way a vote does.** It used to skip the test vote when less than 16 GB of
  RAM alone was free, though a vote also uses the graphics card's free memory; three nights in a row it skipped
  with about 12 GB of RAM free. The new `tools/vote_memory_check.py` reports what a vote counts (free RAM plus
  free graphics memory plus the models the voters' server would unload) against the largest voter's first
  model plus 3 GB, and the night run follows it (`tribunal_job.memory_report`; the background-vote check
  `memory_note` measures the same way as before).
- **Tests write to a throwaway log.** Test runs wrote their made-up events, such as a failed BELLATOR answer,
  into the real system log in the source folder, which the phone, web and MCP votes also write to, so they
  looked like real failures. Tests now log to a temporary folder (`CONSENSUS_TEST_LOG_DIR`, set by
  tests/conftest.py).

## 10.1.3 - A vote can end a voice, and three smaller fixes (2026-11-30)

The four minor fixes from the Codex review of 29 Nov, released by the night run. Nothing changes how votes are
decided.

### Fixed
- **A desktop vote can end a monolith's voice.** While a voice is being made it holds the vote lock, so a vote
  started in the window was refused at once and never reached the line that stops the voice. The window now stops
  the voice first and waits up to ten seconds for the lock to come free; if it stays held, the vote is refused as
  before.
- **Spoken answers no longer stay on disk.** Each spoken answer's text and sound files are removed once it has
  played or been stopped. The render logs stay.
- **A background vote never unloads another vote's model.** If a desktop or command-line vote took the voters
  after a phone, MCP or web vote was admitted, the background worker no longer frees Local AI's models (it would
  throw away that vote's loaded model); it notes why and then fails as busy, as before.
- **A talk message over the limit is refused, not cut.** A message longer than 4000 characters used to be cut
  without a word, maybe losing its key condition. The talk window now says how long it is and what the limit is,
  and keeps the draft so it can be shortened.

## 10.1.2 - The talk window says when memory is short (2026-11-29)

At the owner's request ("Yes, add it"). Nothing changes how votes are decided.

### Changed
- **TALK TO A MONOLITH says up front when its model is waiting for memory.** Before a monolith answers, its
  model must fit in free memory. If it does not, the runtime waits up to ten minutes for room, then tries a
  smaller same-maker backup or fails. All that time the window only said "thinking": on 29 Nov a talk with
  RATIONALIS waited like that (it needed about 18 GB, 12 GB were free) and the owner never learnt why no answer
  came. The window now says within seconds how much memory the model needs and how much is free, suggests
  closing some programs, and goes back to "thinking" once there is room (`MstyRuntime.memory_notice`,
  `core.monolith_chat.memory_message`). Votes wait and log exactly as before.

## 10.1.1 - The key form closes itself, and three smaller fixes (2026-11-29)

Small fixes at the owner's request ("proceed with the small fixes"). Nothing changes how votes are decided.

### Fixed
- **AURELIUS's key form closes by itself.** The "Aurelius — conexión local para audio" form opens when Msty Go
  rejects the saved key. Since 9.24.0 the relay usually fetches the new key on its own, and the form then stayed
  on the screen until closed by hand. It now checks once a minute whether the saved key works and closes itself
  with a short note, and it also closes five seconds after a key is saved in it. It stays open while a key is
  being typed (`voice_setup.close_when_working`).
- **A web vote's memory check measures its own models.** Since 10.1.0 a web API vote runs by the API's own
  settings; the "will the largest voter fit in memory?" check before it now uses those settings too.
- **A cancellation test no longer fails on a busy PC.** `test_cancel_closes_reader_before_worker_returns` gave its
  stand-in model server and the cancel only 2-3 seconds, which a loaded PC (Linux tests, CI) could exceed. It now
  allows 10 seconds; a passing run is no slower. Passed five runs in a row on Linux.

## 10.1.0 - One vote lock for everything, cancellable background votes, safer web votes (2026-11-29)

The seven proposals of the 2026-11-28 Codex review (task note items 6 to 12), approved by the owner on
2026-11-29 ("proceed with all implememtations now"). No real test vote yet: the PC was in use.

### Changed
- **The desktop program and background votes share one vote lock.** `dist\CONSENSUS.exe` used to lock
  `dist\_ARBITER\memory`, while phone, MCP, web API and command-line votes locked the repository's
  `_ARBITER\memory`, so a desktop vote (or, since 10.0.0, a monolith voice or talk) and a phone vote could
  still run together and fight over the graphics card. A program inside a `dist` folder whose parent has
  `_ARBITER` now locks the parent's file (`core.vote_lock.shared_root`).
- **A split vote with a critical risk stops at once.** The rerun test now asks ARBITER even when there is no
  majority. When ARBITER would already answer ESCALATE (a voter asks for human review over a critical risk) or
  CAUTION (an unresolved split with a critical risk), the vote stops instead of rerunning up to three times
  and asking the owner first. Any other split still reruns until consensus.
- **Web API votes run by the API's own settings.** The background worker used to reload the default settings
  file, so an API started with another settings file or `--majority 3`, or a request naming a `backend`,
  voted by the default rules. The API now hands the worker its effective settings
  (`tribunal_job.settings_config`); they hold model names, addresses and voting rules, no keys.
- **A web API vote returns its ticket after at most about 30 seconds** (`API_TICKET_WAIT_SECONDS`) instead of
  keeping the request open for the whole vote, so a caller with a time limit can still follow it with
  `GET /consensus/<ticket>` and answer the voters' questions. A vote that ends sooner still returns its verdict.
- **A background worker that never started stops blocking after 10 minutes** (was 2 hours), and its ticket says
  the worker never started.

### Added
- **Cancel a background vote**: `POST /consensus/<ticket>/cancel`, the MCP tool `tribunal_cancel`, and a
  "Cancel this vote" button on the phone page (for the phone's own votes). A queued vote ends at once; a running
  one stops before the next voter's turn (a voter already answering finishes first; the model calls are
  unchanged), and a vote waiting for answers stops at its next look. The ticket reads `cancelled` and nothing is
  saved as a verdict.

### Fixed
- **A late answer can no longer be lost.** The answer's check and write, and the worker's end of the wait, now
  happen under one lock per ticket, so "received" always means the vote reruns with it; an answer after the
  vote moved on is refused instead. The worker's own writes keep a cancel request written meanwhile, and a ticket
  rename is retried briefly while Windows reports the file in use.

## 10.0.0 - The monoliths speak, and you can talk to one alone (2026-11-29)

Asked by the owner on 2026-11-29 ("Start building now"); the owner counts the new voices as a major change.

### Added
- **Each monolith reads its own answer aloud in its own voice.** Every card in LIVE DELIBERATION, and
  ARBITER's verdict there, has a SPEAK button. AETERNUM speaks as the Drake ship computer, BELLATOR as
  Anathema Prime, RATIONALIS as Capri and ARBITER as GLaDOS. The monolith says its name and its actual
  vote, then reads the full assessment of that exact card, never an older answer. A failed answer is read
  as unavailable. One answer plays at a time, STOP ends it, and a new vote stops any reading from the
  last one. Voices only read: they never change how a monolith reasons or how a vote is decided, and a
  replay never creates or recalculates a verdict. The automatic verdict announcement is unchanged.
- **TALK TO A MONOLITH**: a new button next to LIVE DELIBERATION opens a one-to-one conversation with
  BELLATOR, AETERNUM or RATIONALIS. The monolith keeps its own instructions, way of thinking, model and
  same-maker backups. It is a conversation, not a vote: its answers are never checked as votes and never
  enter the verdict, the decision history, the decision log or AURELIUS's memory. It stays on this PC (the
  local model only, no personal brief) and is kept only while the window is open; the system log notes
  that a turn happened, not its words. Replies can be read aloud in the monolith's voice.

### How it behaves
- Voices are made on this PC by the private Chatterbox voice packs on the portable drive, run as a
  separate process with an argument list and a job file. ARBITER uses the native GLaDOS voice, and no
  other voice is ever used in its place. Audio stays in `.local/monolith-voice`, which Git ignores.
- Voices and talks take the voters' lock while they work, so they never run beside a vote; during a vote
  they say so. The graphics card is used when at least 5 GB is free there, the processor otherwise. The
  first voice after a while takes about two and a half minutes to load from the drive; after that a voice
  starts in about 15 seconds. A long answer is cut into sentences, and the first part plays while the rest
  is made.
- Tested for real on this PC, all four voices, from the click to speech: AETERNUM 160 s (first load;
  6 s of speech made in 11 s on the graphics card), ARBITER as GLaDOS 30 s, BELLATOR 11 s and
  RATIONALIS 14 s.

## 9.24.1 - The key fetch works with an empty clipboard (2026-11-29)

### Fixed
- The first real Msty Go restart after 9.24.0 showed the key does change on restart, but AURELIUS did not
  fetch the new one: the clipboard was empty, and the clipboard library reports an empty clipboard as an
  error, which the fetch took for a busy clipboard. An empty clipboard now counts as empty. Also tested:
  Msty Go's copy button puts "Bearer " before the key, and that prefix is removed before the key is checked.

## 9.24.0 - AURELIUS fetches Msty Go's new key by itself (2026-11-29)

Asked by the owner on 2026-11-29: if the key changes, "save it somewhere else so you can reach permanently".

### Added
- Msty Go sometimes makes a new key for its built-in server, as it did after this morning's restart, and
  keeps it nowhere readable on disk. Until now the owner then had to paste it into AURELIUS's form. Now,
  when the awake server rejects the saved key, AURELIUS's Telegram relay presses Msty Go's own copy button
  next to the masked key. It reads the key from the clipboard in memory and checks that it matches the two
  ends Msty Go shows and that the server accepts it. Then it saves the key encrypted (Windows DPAPI, as the
  form does), puts the clipboard text back and removes the key from Windows clipboard history. It tries at
  most every five minutes and leaves an image or files on the clipboard alone. The key is never printed,
  logged or sent anywhere. If the fetch fails, the form opens as before. `refresh_msty_key: false` in the
  local account store turns it off.

## 9.23.3 - AURELIUS wakes Msty Go again after it was renamed (2026-11-29)

### Fixed
- AURELIUS's Telegram relay could no longer wake Msty Go's built-in server, so it reported Msty as
  unreachable. When Msty Go is signed in, its account button is now labelled "Account menu for" the
  account instead of "Msty Account menu", and the wake step looked only for the old label. It now finds
  either. The wake step still presses buttons by name only and never reads the key.
- Right after Windows starts, the relay waited about a minute before its first Msty check. It now
  checks at once.

## 9.23.2 - A cut-off answer gets one brief retry (2026-11-28)

Approved by the owner on 2026-11-28 ("add the cut-off retry too").

### Changed
- A voter's answer that stops at the output limit is still refused, but the voter now gets one second
  chance on the same model, told to answer again much more briefly, as a badly formatted answer already
  does. A voter has one second chance in total per answer; after that the next backup model is tried, as
  before. Online voters get the same retry, and the cut-off call counts against the online token budget.
  A content-filter stop is not retried.
- The desktop window's model call now says why it stopped ("stopped: length" or "stopped: content_filter"),
  like the background path.

## 9.23.1 - Voters have room to finish their answers (2026-11-28)

### Fixed
- The 9.23.0 test vote stopped in its first round: BELLATOR's answer was cut off at its 900-token limit,
  on Mistral Small and again on its backup, and a cut-off answer is refused. A correct answer runs about
  450-650 tokens, so a wordy one went over. BELLATOR and RATIONALIS now have 1600 tokens and AETERNUM
  1800 (was 1100). Every voter's prompt still fits Msty's 8192-token window with about 24,000 characters
  to spare.

## 9.23.0 - Every question gets a topic, and stricter evidence checks (2026-11-28)

The five proposals of the 2026-11-26 review, approved by the owner on 2026-11-28, and the two minor
fixes of the 2026-11-28 review.

### Changed
- ARBITER checks the question's topic before any voter is asked. A question its word list does not know
  is now deliberated under the general "analysis" topic instead of ending NO_CONSENSUS after the whole
  vote and up to three reruns; the verdict notes the fallback. The word list now also knows conjugated
  Spanish verbs ("compro", "vendo", "cambio", "merece") and words like "worth", "upgrading", "invade",
  "war" and "sanction": 7 of 12 everyday questions failed on 27 November, all 12 classify now. A stem
  ending in "$" matches the whole word only ("compro$" is not "comprobar").
- An online voter whose answer misses a field gets one correction on the same online model, as local
  voters already do, before moving on to the backup or the slower local model. The retry counts against
  the online token budget.
- Current news has a maximum age: 14 days by default, `CONSENSUS_NEWS_MAX_AGE_DAYS` in `.env` changes it.
  Older dated news is "stale" and cannot support an approval. Archive references keep no limit.
- A quote from a source CONSENSUS never supplied a passage for is refused like a wrong quote: one
  correction, then the answer fails. The voters' instructions say so.

### Fixed
- A save error (a locked or damaged history file) no longer throws away a finished verdict. The verdict is
  returned, marked "Not saved to history", and the error is logged.
- The voter check (`python -m integrations.mcp.voter_check`) no longer unloads the models of a vote running
  in the desktop window or on the command line; it waits for the shared vote lock.
- Two background-vote ticket writes at the same moment no longer share one temporary file.
- Two personal-attention tests used today's date for the brief but a fixed date for the mail, so they
  failed once the fixture mail was 30 days old; the brief now uses the tests' date too.

## 9.22.2 - A vote no longer hangs while trimming its prompt (2026-11-27)

Minor fix from the 2026-11-26 review, checked against the code first.

### Fixed
- Fitting a voter's prompt into the model's window could loop forever. A personal brief of 601-1238
  characters was "shortened" to the same 619 characters again and again, so when the prompt still did not
  fit, the vote hung before any model was asked. The brief now counts as shortened only when it really got
  shorter; an oversized prompt then goes to the server, whose "context window" refusal stops the vote as
  designed. What is trimmed, and in which order, is unchanged.

## 9.22.1 - Current DeepSeek models and small online fixes (2026-11-25)

Minor fixes from the 2026-11-24 review, checked against the code first.

### Changed
- The Online voters screen offers DeepSeek's current models, `deepseek-flash` and `deepseek-v4-pro`
  (DeepSeek's free model list, checked 2026-11-25). An older saved name such as `deepseek-chat` is kept
  and shown as it is.

### Fixed
- The "test this setting" button and `--ping` now send a truly small request: they keep their own
  16-token and time limits instead of the vote minimums (4000 tokens, 15 minutes for subscription tools).
- The Grok subscription tool reads its prompt from a file, so it no longer also gets the prompt on its
  input pipe, where a very large prompt could fill the pipe.
- Saving a setting keeps an `export ` prefix on that line of the settings file.

## 9.22.0 - One vote at a time, web votes ask the owner, stricter checks (2026-11-24)

The ten proposals from the 2026-11-24 Codex and DeepSeek reviews, approved by the owner, plus one minor fix.

### Changed
- Reruns go on until ARBITER itself would accept the result. Before, a confident majority stopped the
  reruns even when ARBITER then returned NO_CONSENSUS (weak combined confidence, stale or weak evidence),
  so the owner was never asked. Failed rounds, ESCALATE and CAUTION still stop. A vote may now take up
  to 3 more rounds (about 30-40 minutes each on local models).
- Only one real vote runs at a time on the PC, whether it starts in the desktop window, from the phone or
  MCP, from the web API or on the command line. A second vote is refused at once with a message naming the
  first. The lock is released when the vote's program ends, even after a crash. Simulated votes are not
  affected.
- Real votes sent to the local web API (`/consensus`, `/msty/live-context`) now run as background tickets.
  The voters' questions then reach the owner before a rerun: the API answers 202 with the questions and
  the ticket, `POST /consensus/<ticket>/answer` sends the answer, `GET /consensus/<ticket>` follows the
  vote. A finished vote still returns its verdict. Simulated (mock) API votes are unchanged.
- When a voter's own model is not installed, a backup from another known maker can no longer stand in.
  Models with no known maker (the owner's own local models) still can, so the local stand-in for a failed
  online voter keeps working (the cause of the 9.21.2 undo).
- A voter that cites an outside reference (news, data, a document) must quote it; an answer without the
  quote gets the usual one correction, then counts as failed. Citing the proposal itself needs no quote.
- An answer the model server cut off at the output limit is refused on every path (before, only the
  window's streaming path refused it), so the voter tries again or uses its backup.
- The `majority` setting is honoured (never below a simple majority). With the default (2 of 3) nothing
  changes; a stricter value, such as 3 for unanimity, can no longer be overridden by the priority tie-break.
- The memory check before a background or phone vote counts each voter's smallest allowed model, so a vote
  is no longer refused when the main model is too big but its smaller same-maker backup fits. Voters
  without their own model setting are now measured too.

### Added
- A background vote's ticket shows its progress: round or rerun, the voter answering, the model used, and
  minutes since the last progress, so a slow model load can be told apart from a stuck vote.

### Fixed
- A vote in the desktop window whose prompt is too long for the model's context window now stops at once,
  as background votes already did; before, it loaded every backup model in turn and each failed the same way.
- The fallback tests no longer reach a real model server, so they no longer seemed to hang on Windows while
  Msty runs.

## 9.21.3 - Arasaka logo gets its own box (2026-11-24)

### Changed
- The Arasaka logo now sits in its own red-framed box sized to the logo (600 px wide), like the
  other themes; the system status and telemetry panel takes the rest of the header. Before, the
  box frame was almost black, so the logo looked like it shared one box with the telemetry.
  The logo text itself is unchanged. Other themes keep their frame colours.

## 9.21.2 - Undo the same-maker change from 9.21.1 (2026-11-24)

### Fixed
- 9.21.1 judged backups against a voter's main model even when that model was not installed. That
  also stopped an unnamed local model, or the local model behind a failed online voter, from
  standing in, which broke six tests on GitHub. The change is undone; it waits as a proposal for
  the owner's decision. The other 9.21.1 fixes stay.

## 9.21.1 - Fixes from Codex's review: window time limit, backups, answer box (2026-11-24)

Found by a read-only Codex review and checked against the code.

### Fixed
- A vote started in the desktop window gave each answer only 3 minutes; it now gets the same
  25 minutes as other votes (`generation_timeout_seconds`), so a slow model load no longer fails it.
- (Undone in 9.21.2.) When a voter's main model is not installed, its backups are still judged against that model's
  maker. Before, any installed model (for example ARBITER's Hermes) could stand in for it.
- A voter whose model does not fit in memory now tries its smaller same-maker backup instead of
  failing the turn at once.
- The answer box refuses an empty SEND ANSWER (which used to end the reruns like SKIP) and explains
  what to do; it shows the 4,000-character limit instead of cutting longer answers silently.

## 9.21.0 - Weekly backup of the owner's own data (2026-11-23)

### Added
- `tools/backup_private_data.py` copies what GitHub and model downloads cannot replace: `.env`,
  `_ARBITER` (vote records and assistant data, without the rebuildable spoken-audio files), reports,
  logs, voice models and the Obsidian vault. It only adds and updates files, never deletes on the
  backup drive, and does nothing when that drive is unplugged. `LAST_BACKUP.txt` in the backup
  folder says when it last ran and whether every part worked. Set the folder with `--target` or
  `CONSENSUS_BACKUP_DIR`.
- On the tested PC it runs weekly from Task Scheduler (Sunday 20:00, or at the next start if the PC
  was off). The first copy was 5.5 GB in under 5 minutes; a repeat run took 6 seconds.

## 9.20.2 - Alerts come from CONSENSUS; the window comes forward; two private files stay local (2026-11-20)

### Changed
- Windows notifications now show "CONSENSUS" as the sender instead of "Windows PowerShell". The
  program writes its own name and icon under the current user's registry (no admin rights); if that
  fails, the alert still appears under PowerShell's name.
- When the voters ask the owner questions, the desktop window restores itself and comes to the front.

### Fixed
- `_ARBITER/directorate_preferences.json` and `_ARBITER/verdict_notes_sent.json` (the owner's own
  preferences and sent-notes record) are now ignored by Git, so they cannot be published by mistake.

## 9.20.1 - Every voter has a same-maker backup model (2026-11-20)

### Added
- `docs/REPRODUCE.md` lists optional backup models, one per role, each from the same maker as the
  voter's main model: Ministral 3 8B (Mistral AI) for BELLATOR and Hermes 3 3B (Nous Research) for
  ARBITER join the existing Qwen and Gemma backups. No code change: a voter already switches only to a
  same-maker model on the server. Both were downloaded on the tested PC, checked against Hugging Face's
  checksums, and answered a test prompt (Hermes 3 3B in 52 s, Ministral 3 8B in 144 s, including load).

## 9.20.0 - Window votes rerun and ask the owner; a Windows alert when votes wait (2026-11-20)

### Added
- A vote started in the desktop window now follows the same owner rule as the command line and the
  background votes: without consensus it reruns (up to 3 times), and before each rerun a window shows
  the voters' questions. The answer reaches every voter; SKIP ends the vote with its current result.
  The window waits up to 24 hours and closes when the vote is cancelled. Reruns show as "Rerun N".
  Simulated (mock) votes stay at three rounds and ask nothing.
- A Windows notification ("CONSENSUS needs your answer") whenever a vote, from the window or in the
  background, is waiting for the owner's answers. It stays on this PC. Turn it off with
  `CONSENSUS_DESKTOP_ALERTS=0`.

## 9.19.3 - The news "off" switch works from the .env file (2026-11-20)

### Fixed
- `BELLATOR_FEEDS_ENABLED` and the extra feeds' keys (ACLED, NASA FIRMS, Cloudflare Radar, abuse.ch) were
  read only from Windows environment variables, so putting them in `.env`, as the README says, did
  nothing. They are now read from `.env` too; a Windows environment variable still wins.
- The news refresh tool (`tools/poll_rss_feeds.py`) now downloads nothing when the switch is off.

### Added
- `BELLATOR_FEEDS_ENABLED` in `.env.example`, with what each value does.

## 9.19.2 - The README says what leaves your PC (2026-11-19)

### Added
- README section "What Leaves Your PC", checked against the code: no analytics, usage reporting or
  update check; during a vote the proposal stays on the PC unless an online voter is turned on. Without
  setup, the only outside connections download public data (GDELT map events, and the public news feeds
  when you run their refresh). It lists what each optional feature connects to and what it sends.

## 9.19.1 - CONSENSUS has a license: free for noncommercial use (2026-11-19)

### Added
- `LICENSE.md`: the PolyForm Noncommercial License 1.0.0, unchanged, with the required copyright notice.
  Anyone may use, copy and change CONSENSUS for personal, study, research, hobby, charity, school or
  public-body purposes. Commercial use needs a separate license from the author.
- A License section in the README and a line in `docs/REPRODUCE.md`. Before this, the repository had no
  license, so others had no legal right to reuse the code.

## 9.19.0 - Anyone can set up CONSENSUS from the public repository (2026-11-19)

### Added
- `setup.bat` (double-click) and `setup.ps1`: one step that finds Python 3.10+, creates `.venv`, installs
  the program, runs a simulated test vote and the health check, and lists which voter models Msty's
  model server already has. Safe to run again.
- `docs/REPRODUCE.md`: from a fresh clone to a real vote on local models. Covers tested versions and
  hardware, memory and storage needs, the four exact model files with Hugging Face links and sizes,
  Msty's settings, how to check each step, optional pieces, and common problems. Linked from the README.
  Checked by cloning the public repository into an empty folder and following it.

### Changed
- `python -m integrations.mcp.voter_check` prints each voter's result as soon as it is known; a model
  load can take minutes, and before it showed nothing until all four were done.

## 9.18.3 - The README no longer reads as mock-only (2026-11-18)

### Changed
- "What the repository does and does not include" now says the repository holds the complete program,
  that the default backend is Msty's local model server, and that the model files, voices and accounts
  are kept out of Git on purpose. An outside AI review had read the old wording as "the public code only
  runs simulations".

## 9.18.2 - A voter's model gets the memory it needs (2026-11-18)

### Fixed
- Test vote 8 took about twenty minutes per answer instead of two: another model stayed loaded beside
  the voter's model and only about 1 GB of RAM was free, so the voter's model ran partly from swap.
- Before each voter answers, every other model Msty's model server holds is now unloaded, not only the
  tribunal's own (an assistant or chat model reloads on its next use).
- The voter then waits up to 10 minutes until its model fits in free RAM and graphics memory with 3 GB to
  spare, and fails openly with a "close other programs" message if it never does.
- The check before a vote starts uses the same 3 GB margin and counts every loaded model as memory it can free.

## 9.18.1 - A voter never switches to another server's weaker model (2026-11-18)

### Fixed
- Test vote 7 failed in its first round: Msty's model server was down when the vote started, so
  the provider check moved to the separate Ollama server, where a small `mistral:latest` (same maker,
  so allowed as a backup) stood in for Mistral Small 3.2 and could not follow the answer format.
  A tribunal voter now runs only on the configured model server. If it is down, the voter waits
  up to 10 minutes for it (Msty restarted it within about 6 minutes), checking every 20 seconds,
  and then fails openly instead of using another server's models.

## 9.18.0 - A stuck vote asks the owner the voters' questions (2026-11-17)

### Added
- Owner decision: test vote 6 reran three times without anyone changing their vote, because no new
  information arrived. Now, before each rerun, the tribunal collects the open questions from the
  voters who abstained (their change condition and conditions) and asks the owner. The answer
  reaches every voter in the next round as citable evidence (`owner_answer_1`, ...). If the owner
  stops the questions or gives no answer within 24 hours, the vote ends with its current result
  instead of repeating the same round.
- Voters are told to write what would settle their vote as a short question the owner can answer.
- Tickets (MCP and phone page) show the new state `awaiting_answers` with the questions per voter.
  The new MCP tool `tribunal_answer` takes the owner's answer or `stop`; the phone page has an answer
  box for its own tickets. While a vote waits, no second vote starts, but the graphics card counts as
  free for other local work.
- The decision record keeps the owner's answers (`owner_answers`). Guest votes never ask the owner.

## 9.17.1 - A slow model load no longer marks a running vote as failed (2026-11-17)

### Fixed
- Test vote 6 was reported "stopped without reporting a result" 16 minutes in, while it was still
  running: loading Gemma 4 with little free memory froze the worker, and its heartbeat, for about
  6 minutes, past the 5-minute limit. The job now records its worker process, and a worker that is
  still alive counts as running however late its heartbeat is. A dead or replaced process is
  still reported as failed.

## 9.17.0 - Uncertain voters abstain; the vote reruns until a consensus (2026-11-17)

### Changed
- Owner rule, the project's philosophy: a voter who is uncertain abstains, and the tribunal
  deliberates again until a consensus forms. After the three normal rounds, if there is no
  confident majority of APPROVE or DENY, up to 3 further revision rounds run ("RERUN 1", "RERUN 2"...).
  Each rerun tells the voters the previous round reached no consensus. The cap exists because
  each local round takes about 30-40 minutes; it is `consensus_reruns` in the consensus rules.
- Replaces the 9.16.0 instruction to vote yes or no on the most reasonable reading. Kept from
  9.16.0: human review (ESCALATE) only for critical, vital matters.
- The revision instruction now asks voters to answer the latest completed round, not "round 2".

## 9.16.0 - A question gets an answer; ESCALATE only for vital matters (2026-11-17)

### Changed
- Owner rule: when you ask the tribunal something, it answers. Voters are told to vote yes or no
  on the most reasonable reading when details are missing, lower their confidence and list what
  is missing as conditions, and to abstain only when they truly cannot lean either way.
- A voter's request for human review now stops the vote (ESCALATE) only when the same voter
  reports a critical risk. Critical risk is reserved for serious harm to people, safety, legal
  exposure or a large irreversible loss; ordinary costs and missing specifications are normal risks.
  Other review requests are noted (`review_noted:`) and the vote decides as usual.
- Test vote 5 (a 900-euro rack) escalated under the old rule; it would now be answered.

## 9.15.6 - One correction on the same model; JSON answers read (2026-11-17)

### Fixed
- A voter whose answer breaks the rules (for example, leaving out one of the other voters) is
  asked once more on the same, already loaded model, with the exact problems listed, before
  any backup is tried. In the fourth test vote Gemma 4 answered BELLATOR but skipped RATIONALIS.
- Answers written as a single JSON object (`{"VOTE": ..., "RISKS": [...]}`), as Gemma 3 does,
  are read like the usual field lines; every field check still applies.

## 9.15.5 - Backups only from the voter's own maker (2026-11-17)

### Changed
- Owner decision: when a voter's model fails, only a model from the same maker may stand in
  (Qwen for RATIONALIS, Gemma for AETERNUM, Mistral for BELLATOR, Nous for ARBITER). Makers are
  read from the model name; a model whose maker is unknown is never used as a backup. If no
  same-maker model is installed, the voter fails openly instead of borrowing another lab's
  model. Setting `backups_same_maker_only` (on by default) controls the rule.

## 9.15.4 - Fair peer quotes; no giant backup models (2026-11-17)

### Fixed
- A voter quoting another voter's claim is no longer rejected for a missing full stop, different
  capitals or spacing, or for naming an earlier round when the claim is unchanged in the latest
  round. In the third test vote this threw out Mistral's valid revision answer.
- The last-resort backup sweep skips models of 40B parameters or more (judged from the name).
  Llama 3.3 70B filled the PC's memory for 25 minutes as BELLATOR's final backup and the vote
  ended in a timeout. Backups the owner configures by name are unchanged.

## 9.15.3 - Project maxims; every release tagged (2026-11-17)

### Added
- Project maxims in `AGENT_COLLABORATION.md`: every change is its own tagged version on GitHub,
  everything is written in the vault, plus twelve working rules (privacy, G: drive, real votes
  only, one maker per voter, separate layers, local personal context, prove it live, tests on
  both systems, reversible by default, careful with Msty, fail fast, plain words).
- Git tags `v9.1.1` to `v9.15.2` for all 41 past releases; each release from now on gets one.

### Fixed
- The last-patch date in `config/version.py` had stayed at 2026-11-13 through six releases.

## 9.15.2 - Mistral's answers are read; round 2 keeps round 1 (2026-11-17)

### Fixed
- BELLATOR's model, Mistral Small 3.2, wraps its whole answer in a code block. The closing fence was
  read as part of the last field, so every Mistral answer was rejected ("invalid
  unresolved_disagreements JSON") and BELLATOR fell back to other makers' models. Fence lines are
  now ignored; the same real answer now parses cleanly.
- 9.15.1's trimming could drop the previous round when a later-round prompt was still too long, but
  later rounds must answer it, so the vote failed ("peer round unavailable"). The latest earlier
  round is now always kept; older rounds and then the personal brief give way instead.
- The BELLATOR news store had not been refreshed since June: only a manual tool filled it. A
  Windows task ("News feeds refresh", every 2 hours) now runs `tools/poll_rss_feeds.py`.

## 9.15.1 - Long prompts are trimmed instead of failing the vote (2026-11-17)

### Fixed
- A test vote failed: BELLATOR's prompt reached 9,572 tokens on a busy news day, over the 8,192
  tokens Msty's server gives each model, and the server refused it. Each voter's prompt is now
  measured before sending and trimmed until it fits with room for the answer, least important
  first: archive reference passages, news citations, news items, AETERNUM data items, older
  retrieved decisions, the oldest round, and finally the personal brief is shortened. The
  proposal, instructions and current round are never cut, and trimmed sources cannot be cited.
  The same prompt now goes out at 6,218 tokens with three news items kept.
- A "too long" refusal no longer tries backup models: they share the same limit. On that vote the
  backups ended at Llama 3.3 70B, which filled the PC's memory and ran 25 minutes before timing
  out. The refusal is now named in the record ("Prompt too long for the model's context window").

## 9.15.0 - Aurelius learns on its own (2026-11-17)

### Added
- Every night at 23:15 Aurelius reads the owner's new messages to it (Telegram and mobile) with the
  local model, picks out lasting facts (preferences, people, places, ongoing matters, plans,
  decisions) and saves them to the shared memory both Aurelius agents already use, with no
  approval step. Forwarded content, tool prompts and short replies are skipped; passwords, codes,
  account numbers and medical details are refused. Each message is read once.
- After a run that learned something, Aurelius sends one Telegram message listing the facts, with
  a Forget button per fact. Learned facts are marked "Learned from a telegram chat"; facts the
  owner asked to keep still say "User-confirmed".
- `python -m integrations.msty.memory_learning run --dry` shows what would be learned without
  saving or sending anything.

### Why
- Msty Go's own memory suggestions never produced a single candidate, and the shared memory held
  three facts after two months: saving only on "remember..." was not enough.

## 9.14.3 - Quieter morning briefing (2026-11-17)

### Fixed
- A reminder of five minutes or less (such as a daily pill reminder) no longer counts as a
  schedule clash. It is still listed; it just marks a moment, not busy time. Three false overlap
  warnings came from one such reminder in a single briefing.
- An account whose setup was never finished (for example Outlook without a Microsoft sign-in)
  now shows as "not configured" instead of a daily "Unavailable" warning. Real outages of
  finished accounts are still reported.
- The Yi 34B and DeepSeek Coder 33B model files were removed from the drive (37 GB freed);
  nothing used them.

## 9.14.2 - AETERNUM runs on Gemma 4 (2026-11-16)

### Changed
- AETERNUM now uses Google's Gemma 4 26B-A4B (UD-Q4_K_M, 16.9 GB) instead of Yi 34B Chat from
  2023. On the same question, each loaded from the drive, Gemma answered in 661 s with a reasoned
  vote; Yi took 1,132 s and abstained with placeholder text. One maker per voter still holds:
  Alibaba, Google, Mistral AI, Nous Research. The Yi file stays on the drive.

## 9.14.1 - Closing the window ends CONSENSUS (2026-11-16)

### Fixed
- After its window was closed, CONSENSUS.exe kept running invisibly: background refresh threads
  held the program open, used memory and locked the file so an update could not replace it.
  The packaged app now ends when its window closes. Deliberations started through Msty run in
  their own process and are not affected.

## 9.14.0 - Every window closes; voter cards show real model data (2026-11-16)

### Fixed
- Windows opened from the command palette (Data Sources, Decision Traces, Proposal History,
  Telemetry, Visual Review, Simulation and Branch windows) had no way to close them. Each now
  has a CLOSE button, and Esc closes the window on top before it closes the palette.
- The LATENCY figure on the voter cards was an animated placeholder, not a measurement. It is
  gone.

### Added
- Each voter card shows the model file it really uses on the server, whether that model is in
  memory, loading or on disk right now (checked every 10 seconds in the background),
  its temperature and answer limit, and after a vote the real time its last answer took.
  ARBITER's card shows its Hermes model and that the verdict comes from the voting rules.

## 9.13.9 - Voters answer without thinking; AURELIUS sees every changed Drive file (2026-11-16)

### Fixed
- RATIONALIS's Qwen model was thinking before every answer again, because Msty rewrote its
  model file and dropped the "reasoning = off" line. CONSENSUS now asks for no thinking in
  every voter request, so it no longer depends on that file. On a short test Qwen used 2 tokens
  instead of 37; on a full vote this saves minutes per turn.
- AURELIUS's Proton Drive check stopped after the first 1,000 of about 50,000 files, so it
  reported no changes when five files had changed that week. It now checks the whole folder
  (up to 200,000 files or 90 seconds) and reports the 100 newest changes.

## 9.13.8 - Aurelius wakes Msty Go's server after a restart (2026-11-15)

### Fixed
- After a PC or Msty Go restart, Msty Go's built-in server could stay silent until someone
  opened Settings > Tools, so Aurelius did not answer on Telegram. The voice receiver now opens
  that page itself after two failed checks (at most every five minutes) and returns to the app.
  It presses buttons by name and never reads the access key; the saved key is reused.
  Set `wake_msty_server` to false in the local account store to turn this off.

## 9.13.7 - "Send today's agenda" is answered from the calendar (2026-11-14)

### Fixed
- AURELIUS answers "Send today's agenda", "Send me my agenda", "What's tomorrow's schedule?",
  "Envíame la agenda de hoy" and "Dime la agenda de mañana" directly from the calendar. Before,
  the word "send" passed these to the language model, which could take minutes or time out.
  Requests that send something to someone else, or change the calendar, still go to the assistant.

## 9.13.6 - Spoken agendas name the calendar once (2026-11-14)

### Changed
- Spoken agendas say the calendar once before the first appointment ("On Proton Calendar you have
  the following appointments") instead of after every appointment. The text reply is unchanged.
- A calendar title whose language is unclear (a name, for example) is read in the Spanish voice.
  English is used only for titles that are clearly English; the rest of the speech keeps its language.

## 9.13.5 - Fewer model reloads per deliberation (2026-11-13)

### Changed
- Voters speak in alternating order: forward in rounds 1 and 3, reversed in round 2. Each round
  now starts with the model the previous round ended on, which is still loaded, so a full
  deliberation reloads a model 7 times instead of 9. On this PC each reload of a 24-34B model
  takes several minutes. Voters only see earlier rounds, so the order changes no argument.
- If BELLATOR fails in round 2, the other two voters have already answered (it now speaks last there).

## 9.13.4 - Honest receiver status (2026-11-13)

### Fixed
- `voice_relay status` no longer says "running" when the receiver has stopped. It now reports
  `stopped` when no receiver is running, and `disabled` after `stop`, with a note on what to do.

### Documentation
- VOICE.md notes that Msty Go's Built-in Server can stay silent after Msty Go starts until
  Settings → Tools is opened, and makes a new token each start.

## 9.13.3 - Catalan calendar titles (2026-11-13)

### Added
- Aurelius recognises Catalan calendar titles (as well as Spanish and English) and reads
  them with a Catalan Windows voice once one is installed. Until then they are read in
  Spanish, as before, without being split into a separate piece.

## 9.13.2 - Spoken agendas skip the timezone (2026-11-13)

### Changed
- Aurelius's voice notes no longer read "Europe/Madrid" from the agenda heading, nor the
  "00:00–24:00" window when it covers the whole day. The text reply is unchanged.

## 9.13.1 - Housekeeping from the code review (2026-11-13)

### Changed
- The function that draws the main window was about 800 lines long. It is now three smaller ones:
  the actions behind buttons and keys, the overlays, and a short one that ties them together. The
  code was moved, not rewritten; the window looks and behaves the same.
- Aurelius's voice notes no longer read the standing fine print at the end of an agenda ("no
  overlaps found", the note on events without an end time, "the calendar feed may lag"). The text
  reply keeps it; real overlap warnings are still spoken.
- `_ARBITER\launch_war_room.bat` opens the current CONSENSUS. It used to start the retired 2025
  text console, which no longer runs.

### Fixed
- Three errors that used to be ignored without a trace now leave one: a failure to free memory
  before a deliberation is noted on the ticket, and a damaged model cache or a theme preview folder
  that will not open are written to the system log.

### Removed
- 27 unused imports across 23 files.
- Five dead files in `_ARBITER`: two empty placeholders, a placeholder launcher, and a broken copy
  of the old ANIMA bot with its stub. The working copy of that bot stays in `archive/legacy`.

## 9.13.0 - Calendar titles in their own language (2026-11-13)

### Added
- Aurelius reads each calendar title in its own language's voice. Spanish titles inside an English
  voice note are read by the Spanish voice, and English titles inside a Spanish note by the English
  voice. Titles are marked Spanish or English when the calendar is read; a name alone keeps the
  reply's voice.

## 9.12.2 - RATIONALIS thinks with a reasoning model (2026-11-13)

### Changed
- RATIONALIS, the strategist, now runs on Qwen 3.8 27B (Alibaba) instead of DeepSeek Coder, a model
  built for writing code. Qwen is a general reasoning model and about 2 GB smaller. In a test on a
  real tribunal question it gave a clear, valid vote in about 16 minutes, inside the 25-minute limit.
  Every voter still comes from a different maker: Alibaba, 01.AI, Mistral AI and Nous Research.

## 9.12.1 - Aurelius speaks clearer Spanish (2026-11-13)

### Fixed
- Aurelius's Spanish voice notes were hard to follow: they started from Helena, a woman's voice,
  and were reshaped with settings made for a man's English voice. Spanish now starts from Pablo, a
  Spanish man's voice, and is reshaped more gently so Spanish sounds stay clear. English is unchanged.
  The Spanish settings live under "spanish" in `voice/voice_config.json`.

## 9.12.0 - Each voter thinks in its own way (2026-11-13)

### Added
- Each voter now has its own sampling style, not just its own temperature. RATIONALIS samples
  tightly and exactly, AETERNUM has room for longer answers, and BELLATOR samples widely and boldly.
  The settings reach the model on both of Msty's routes and can be changed per voter in
  `genesis_config.json`.

### Changed
- A voter may take up to 25 minutes for an answer (was 15). A big model starting on a busy PC can
  take more than 15 minutes to load, and it was being cut off.
- ARBITER's built-in default model is now Hermes 3 (Nous Research) instead of the same model as
  AETERNUM, matching the model it actually uses.
- BELLATOR runs on Mistral Small 3.2 24B (from 9.11.0's settings); the old Mixtral files were removed.

## 9.11.0 - Phone page (2026-11-12)

### Added
- A phone page (docs/PHONE_ACCESS.md): from a phone's browser, sign in with your operator profile
  and PIN, submit a proposal to the tribunal and read the verdict, confidence and reason when it
  has finished. Start it with `tools\launchers\start_phone_page.cmd`. It is meant to be reached
  over Tailscale, a private network between your own devices; it listens only on this PC or on
  one address you give it and refuses to listen on every network.
- Proposals sent from the phone carry the operator's name on the ticket and on the decision.

### Changed
- `CONSENSUS.exe` in the project's `dist` folder now uses the project's profile file
  (`_ARBITER\users.json`), so the lock before boot and the phone page know the same people. An exe
  copied elsewhere keeps its own file beside it.

## 9.10.0 - Operator profiles and a PIN before boot (2026-11-12)

### Added
- An identity check before the boot sequence (docs/OPERATOR_LOCK.md). Each person has a named
  profile with their own PIN; the boot window asks for it before anything else is shown. The lock
  is off until the first profile is created, so nothing changes until you add one.
- `tools\launchers\manage_users.cmd` (or `CONSENSUS.exe --users`): a menu to add profiles, change
  PINs, remove profiles and switch Windows Hello on or off. The first profile is the owner; later
  changes need an owner's PIN.
- Windows Hello (fingerprint, face or the Windows PIN) as an optional shortcut for a profile. If it
  is cancelled or fails, the CONSENSUS PIN is asked.
- Proposals and decisions record who was signed in (`submitted_by`). The War Room status line
  shows the signed-in operator.

### Security notes
- PINs are not stored; `_ARBITER/users.json` holds a salted scrypt digest and is not published.
  Three wrong PINs start a wait that doubles up to 5 minutes and survives a restart.
- This locks the application, it does not encrypt the records on the drive. It covers the normal
  start of the app, not the developer command line, the local API or the guest door.

## 9.9.1 - Faster start and status refresh (2026-11-12)

### Changed
- The window's routine status check no longer re-reads every program file each time. It remembers
  each file's fingerprint and only reads a file again when its size or modified time has changed.
  The memory is kept in `.local/integrity_hash_cache.json`, so it also helps the next start. The
  Verify Integrity command, the runtime snapshot tool and the runtime bundle export still read
  every file in full. Limit: the routine check would miss a file altered without changing its size
  or modified time; Verify Integrity would catch it. Results now say which check ran (`check`:
  `quick` or `full`).
- Finding the latest decision no longer decodes the whole system log. The log is read from the
  newest entry backwards, older rotated parts are only opened when needed, and entries that are
  not decisions are skipped without being decoded.

## 9.9.0 - Command palette becomes a square grid (2026-11-12)

### Changed
- Ctrl+K now opens a square panel in the middle of the window, with the commands as a grid of
  tiles instead of one long list. The square is sized from the window, so it also fits small
  windows, and follows the window when it is resized. When there are more commands than fit, the
  grid scrolls inside the square; the square does not grow. New commands appear as new tiles
  with no layout work.
- The rest of the window dims while the palette is open.

### Added
- Keyboard control of the palette: the arrow keys move the highlight across the grid in all four
  directions, Home and End jump to the first and last command, Enter runs the highlighted
  command and Esc closes the palette.
- Clicking outside the square closes the palette. Clicking a tile still runs its command.

## 9.8.1 - BELLATOR's model loads again (2026-11-12)

### Fixed
- BELLATOR now uses a current conversion of its Mixtral model. The old file could no longer be read
  by the llama.cpp engine in Msty, so BELLATOR could not vote. The new file loads and answers; on
  this PC it is slow, because the model does not fit in the graphics card's memory.

## 9.8.0 - BELLATOR the Bold (2026-11-11)

### Changed
- BELLATOR is now one character: the bold risk-taker. It is the Growth Core, its role speaks of
  growth, opportunity, momentum and decisive action, and the Arasaka and Janus themes call it
  HOSTILE TAKEOVER DIVISION and JANUS VANGUARD instead of security posts. It keeps its
  conflicts-and-threats feed, because a bold player still needs to know where danger is.
- A new topic, growth (expansion, opportunities, scaling, launches; English and Spanish), belongs
  to BELLATOR. Security and risk now have two guardians, RATIONALIS and BELLATOR, so a warning that
  something could not be survived counts from either. RATIONALIS's mission now names risks and
  security exposure.
- A confident "no" from BELLATOR still sends the decision to you for review: the voter that argues
  for bold moves refusing one is a strong warning.

### Fixed
- The boot window now disappears as soon as you press Enter, instead of staying until the War Room
  has finished opening.
- The world map's land and frame are readable on the Arasaka theme: when a theme's colour is too dark
  for its background, the map uses grey.

## 9.7.5 - Author Credit and Legacy Folder (2026-11-11)

### Changed
- The boot sequences now credit the author: "Chief Architect: Erhardt Von Grupten Mundt",
  instead of "Project contributors". The name comes from one setting, so every boot screen agrees.
- The first versions of CONSENSUS (the three original monoliths with their first vote logs from
  May 2025, and the first Telegram bot) are kept in `archive/legacy` and published on GitHub.
  About 28 GB of unused 2025 voice-model downloads were sent to the Recycle Bin.

## 9.7.4 - Token Form Opens by Itself (2026-11-11)

### Changed
- When Msty Go restarts and rejects the saved token, the Telegram voice receiver now opens the
  token form on the PC by itself, once per restart, with the address already filled in: copy the
  Auth from Msty Go and paste it. Msty Go keeps that token only in memory, so it cannot be read
  automatically. Set `open_token_form` to false in the local account store to turn it off.

## 9.7.3 - Telegram Outage Notes (2026-11-11)

### Fixed
- When Msty Go restarts and its built-in server comes back with a new token, the Telegram voice
  receiver now sends one follow-up telling you to paste the new token, even if it had already sent
  an "unreachable" alert. Before, that second, more useful message was swallowed.
- The receiver's status now shows why Msty Go was last unreachable (not running or wrong token)
  and when it last checked.

## 9.7.2 - AURELIUS Honesty Fixes (2026-11-10)

### Fixed
- AURELIUS no longer credits a figure, date or name to a report or tool that did not contain it.
  In a check it had answered an exchange-rate question with a number "from the morning report",
  which held no such number.
- When a tool has nothing to return (for example, no weekly briefing exists), AURELIUS now says it
  is unavailable instead of guessing a reason.

### Changed
- docs/AURELIUS_AGENT.md explains how to size the agent's context budget against the model's token
  window.

## 9.7.1 - Review Fixes (2026-11-10)

### Fixed
- When any voter can go online, every voter now leaves out the vault brief, so private facts cannot
  pass to an online voter through another voter's earlier answer. A deliberation that started with
  the brief stays local if an online route appears halfway.
- Guest questions and the owner's own tribunal requests now queue through one shared gate, so two
  requests at the same moment cannot both start, and the guest daily limit cannot be overshot.
  A guest request that fails to start no longer counts against the limit.
- A new guest password works at once on an open door; no restart needed.
- The online token budget now counts ChatGPT (Codex) subscription usage when Codex reports it, and
  reserves an estimate for Codex and Grok calls before they start.
- Mail sorting: two sorting runs can no longer overlap; a run that loses its turn stops cleanly.
- AURELIUS trace recorder: tool call numbers stay correct when old turns are trimmed, and it reads
  the AURELIUS model from .env.

### Changed
- AURELIUS answers general knowledge, translations and sums directly without a tool, says it has no
  current data for live prices or news unless a tool returned them, and sends questions to the
  tribunal only when asked. AURELIUS_AGENT_THINKING=off can switch off model reasoning for speed.

## 9.7.0 - Guest Door (2026-11-10)

### Added
- A guest door (docs/GUEST_DOOR.md): a separate, password-protected API through which another AI
  system can ask the tribunal for advice. It returns a ticket at once, and the guest collects a
  summary verdict later. A daily limit applies, and the door listens only on this PC unless a
  private (for example Tailscale) address is set.
- Guest deliberations use none of the owner's context: no vault brief, prior decisions or data
  packets. They run on local models only and are not saved to history or memory or announced by
  voice. A guest sees only its own tickets.

## 9.6.1 - Alphabetical Themes, Odds and Console Fixes (2026-11-10)

### Changed
- The theme menu lists the themes alphabetically by name, and Ctrl+T cycles through them in the
  same order.

### Fixed
- The theme odds from 9.6.0 now apply to CONSENSUS.exe as well; before, only the command-line start
  used them and the exe still picked every theme equally often.
- Starting CONSENSUS.exe from the taskbar or by double-click no longer leaves a Windows Terminal tab
  behind: a plain start that lands in Windows Terminal restarts itself at once in the classic console,
  which is hidden when the War Room opens and closes with CONSENSUS.

## 9.6.0 - Weighted Themes, Bigger Map, Quiet Console (2026-11-10)

### Changed
- A random start now favours some themes, and with them their boot sequences: War Room (XCOM) 50%,
  MAGI 20%, Arasaka 20%, Warhammer 6%, Helldivers 3.5% and Janus 0.5%.
- The full world map (Ctrl+M) is drawn at 240 x 58 characters instead of 200 x 48 and fills almost
  the whole window, so countries no longer run together across narrow seas.
- The footer buttons are in alphabetical order of their keys: D, E, H, K, M, O, P, T.

### Fixed
- The boot console now closes when the War Room opens: MstyConsensusLauncher 1.1.4 starts CONSENSUS
  in the classic Windows console, which CONSENSUS can hide, instead of Windows Terminal.
- Closing CONSENSUS no longer prints "cannot schedule new futures after shutdown" in the console.

## 9.5.0 - History Shows Who Answered (2026-11-10)

### Added
- Each verdict in Proposal History (Ctrl+H) has an "Answered by" line naming, per voter, the
  company (Claude, ChatGPT, Grok, DeepSeek; subscription or API) or the local model that answered.
  It also marks when the shared backup stepped in, when a local model answered because the online
  one failed, and voters that failed, were not asked or were simulated.

## 9.4.0 - A Failed Voter Stops the Round (2026-11-10)

### Changed
- When a voter's model fails or gives an unusable answer, the voters after it in that round are no
  longer asked. Their answers could not count, and on local models each one cost minutes. They are
  recorded as "not asked" in the transcript and the War Room.
- The incomplete verdict now says why the voter failed and which voters were not asked, instead
  of only naming the failed voter.

## 9.3.0 - Online Voters Screen (2026-11-10)

### Added
- An Online voters screen (Ctrl+O, or the footer button). Each voter and the shared backup get a
  menu: local model, Claude, ChatGPT or Grok subscriptions, DeepSeek or Claude paid APIs. A light
  shows whether the choice is ready (tool installed, key present). A TEST button asks the model a
  one-word question and shows the answer time or the error, for example an empty DeepSeek balance.
- A switch at the bottom left sends every voter back to its local model without losing the choices.
- Choices are saved into the .env file. Only CONSENSUS_ONLINE_* lines are changed; API keys and
  every other line stay as they were.

## 9.2.2 - Memory Check Skips Online Voters (2026-11-09)

### Fixed
- A tribunal started from Msty no longer refuses to run for lack of memory because of a local
  model that an online voter does not load.

## 9.2.1 - Flet Deprecation Cleanup (2026-11-09)

### Fixed
- The proposal template menu no longer uses Dropdown options that Flet 0.30 removes
  (`focused_color`, `focused_bgcolor` and the per-option `text_style`).

## 9.2.0 - Shared Backup Model for Online Voters (2026-11-09)

### Added
- `CONSENSUS_ONLINE_FALLBACK` names a backup model (for example DeepSeek). An online voter
  whose own model fails or reaches a usage limit asks the backup before its local model.

## 9.1.1 - Online Model Names on the Voter Cards (2026-11-09)

### Changed
- A voter's MONOLITH STATUS card names its online model, e.g. "Claude sonnet · subscription".
  Hovering over it shows the local model it falls back to.

## 9.1.0 - Subscription Voters and a Sharper Map (2026-11-09)

### Added
- Voters can run on your Claude, ChatGPT or Grok subscription through Claude Code, Codex CLI
  or Grok CLI, with no API bill (`claude-cli:`, `codex-cli:`, `grok-cli:`). Grok's paid API
  is available as `xai:`.

### Changed
- The world map is bigger and sharper: 200x48 characters full screen (was 150x44) and 76x20 in
  the BELLATOR panel (was 60x16), in the same style.

## 9.0.0 - World Map and Online Voters (2026-11-09)

First numbered release since 8.0.0 (2026-07-19). It also releases the work recorded in the two
"Unreleased" sections below (three-round deliberation, Directorate UI, C2 identity, voter
characters, outcome tracking, portable SSD). The version was briefly labelled 8.1.0 and then
12.0.0 on 2026-11-09; neither was a separate release.

### Added
- BELLATOR world map: an ASCII mini map in the BELLATOR INTELLIGENCE panel and a full-screen map
  (footer button or Ctrl+M) showing BELLATOR feed events and GDELT news events by severity.
- Online models for tribunal voters: Claude (Anthropic), OpenAI and DeepSeek, set per voter in
  `.env`, with local fallback, a per-deliberation token budget and the vault brief withheld
  (see `docs/ONLINE_MODELS.md`).

### Changed
- The boot console hides once the War Room window opens instead of staying behind it.
- The world map is centred in the full-screen view and in its panel.
- The system log rotates at 25 MB into kept, readable parts.

### Fixed
- GitHub CI: window tests get their system libraries; tests no longer touch Aurelius' private store.

## Unreleased - Working-tree consolidation 2026-10-26

Review branch `consolidate/2026-10-26-working-tree`, based on `e851f59`. Commits
17 days of previously uncommitted work; not a validated release and no version bump.

### Added
- Operator cancellation and retry for tribunal submissions; cancelled sessions record `CANCELLED` and issue no verdict.
- Evidence passage audit: quoted evidence is checked against supplied passages, and contradicted or stale evidence withholds approval.
- Unresolved next steps carried into history, decision traces, cables and verdict exports.
- Opt-in SQLite archive and search for Directorate dispatch reports.
- Repeatable decision evaluation (`tools/evaluate_consensus.py`) with a 24-case synthetic benchmark.
- C2 corporate identity and A3 desktop emblem with self-test validation.
- AURELIUS calendar-change, follow-up, interaction-store, language and Telegram-button support; spoken-briefing punctuation and date normalization.
- Root ecosystem map and Codex/Claude collaboration protocol.

### Changed
- Launchers moved to `tools/launchers/`, Windows version metadata to `tools/packaging/`; build work and pytest cache moved to `.local/`.
- Collapsed proposal region reduced from 335 to 235 pixels; fallback input from nine lines to three.
- Status panel no longer shows placeholder development vitals.
- Declared previously undeclared runtime dependencies: `httpx`, `icalendar`, `recurring-ical-events`.
- Live refreshes update cancel/retry controls only when their state changes.

### Validation / Known issues
- Full suite in a Linux Python 3.10 environment: 1,133 passed, 9 skipped, 1 failed (`flet-desktop` runtime absent on Linux).
- Not exercised: Windows desktop GUI, real providers, packaged executable, live AURELIUS delivery.
- Tests write `_ARBITER/provider_model_cache.json`; repeated runs in one checkout can fail `test_fallback_resolution_chain` until it is removed.
- `fastapi` 0.162 is incompatible with Flet 0.28 web serving (`openapi_prefix`); 0.115 and the operator's 0.136 work.

## Unreleased - Synchronization audit 2026-09-16

Review branch only; not a validated release. See `docs/GITHUB_SYNC_AUDIT_2026-09-16.md`.

### Added
- Bounded Aurelius shared-memory MCP operations with transactional revisions, synthetic tests, and usage documentation; personal memory databases are excluded.
- Curated MstyConsensusLauncher source, build/maintenance scripts, and example configuration under `tools/msty_launcher`; installed executables and operational configuration are excluded.
- Audit of local/remotely published commits, branch divergence, missing tags/releases, data exclusions, and validation failures.

### Changed
- Preserve proposal focus through partial GUI refreshes, serialize rendering, expose footer commands, and update diagnostic overlays, logo geometry, and boot batches.
- Improve Aurelius report selection, summaries, duplicate handling, and recorded open-task reporting.
- Include monolith prompt profiles in packaged resources and verify prompt assembly during startup self-test.
- Retain the existing unpublished cleanup/Linux portability commit and analytics changes; merge current remote main into the review branch.
- Scope runtime memory exclusions to the repository root so `core/memory` source remains discoverable; exclude local databases, caches, embeddings, and model artifacts.

### Validation / Known issues
- Active compilation passed for 497 files; 36 targeted tests passed.
- Full suite remains red: 665 passed, 13 failed, 1 skipped on the repeated isolated run (initial run: 666 passed, 12 failed, 1 skipped).
- Outstanding failures cover archive assumptions, logo hashes/geometry, a date assertion affected by the checkout path, and an order/state-sensitive Ollama routing assertion that passes separately.
- No version bump, release tag, production deployment, installed-binary rebuild, or main merge is implied by this synchronization.

## 8.0.0 - Theme-Native Production Boot System

- Replaced the shared legacy dense boot screen with six distinct production layouts for EVA, Arasaka, Military, WH40K, Helldivers, and Janus.
- Added live privacy-safe CPU, GPU, RAM, core/thread, operating-system, and system-drive telemetry.
- Added responsive full/compact layouts, balanced boot durations, theme-native animation choreography, reduced-motion rendering, and console controls.
- Added theme-specific colour hierarchy, loading geometry, provider status, authorship, and final handoff messages across console and Flet startup.

## 7.15.3 - Provider Preference Test Isolation

- Isolated the dual-runtime provider-preference regression from ambient endpoint variables and model-cache state on GitHub's shared Ubuntu test process.

## 7.15.2 - Cross-Platform CI Test Isolation

- Replaced Windows-only path-string assertions with `pathlib` comparisons so feed, RSS, and validation tests behave consistently on Windows and Linux.
- Limited the Consolas/GDI glyph-coverage check to Windows while preserving all platform-independent logo contracts on GitHub's Ubuntu runner.
- Isolated provider-routing tests from ambient endpoint environment variables and model-cache state, keeping their fake runtime selection deterministic.

## 7.15.1 - GitHub CI Dependency Correction

- Changed GitHub Actions to install the canonical project metadata with the development extra so CI receives Pillow and the supported Flet runtime versions.
- Aligned `requirements.txt` with the packaged Pillow, Flet, and Flet Desktop constraints to prevent local and CI dependency drift.
- Added regression coverage ensuring the CI workflow continues to install `.[dev]` and the legacy requirements file retains the GUI dependencies used by screenshot tests.

## 7.15.0 - Live Boot Hardware Detection

- Added a fresh boot-time hardware snapshot showing usable system RAM, physical CPU cores, and logical CPU threads in every active theme BIOS.
- Replaced the simulated `CO-CPU / 256 SEGMENTS` diagnostic with explicit, human-readable physical-core and logical-thread rows.
- Reused the same live hardware rows in the standalone themed BIOS previews, with clearly marked fallback values when direct topology detection is unavailable.

## 7.14.0 - Dense Interchangeable BIOS Promotion

- Promoted the reviewed dense old-BIOS startup layout into the active console and Flet boot paths for EVA, Arasaka, Military, WH40K, Helldivers, and Janus.
- Preserved each theme's centered boot logo, identity header, author, build, date, provider state, subsystem language, and animated handoff while replacing the former active sequential POST presentation.
- Added a dedicated dark-crimson EVA/NERV boot-logo treatment, darker EVA success blue, and readable high-contrast Arasaka terminal data without changing GUI palette contracts.
- Gave every theme a distinct loading-bar geometry in addition to its existing label, stages, and color.
- Retained the former BIOS line generator for compatibility with archived previews and historical regression contracts; normal startup now uses the dense builder.

## 7.13.40 - EVA GUI Header Source Replacement

- Replaced the dense `56x88` EVA GUI header source with a lower-density `18x39` GUI-specific NERV/MAGI text asset in `static/logos/gui/eva_header.txt`.
- Preserved the EVA `ascii_grid_vector` renderer, `210x162` header region, WH40K, Military, Arasaka, Janus, Helldivers, telemetry, proposal panel, ARBITER, body layout, footer, provider routing, and boot assets.
- Added current-source hash/dimension coverage for all six GUI logo files and updated EVA source-integrity tests for the new canonical asset.

## 7.13.39 - EVA Grid Texture Correction

- Refined the EVA/NERV `ascii_grid_vector` renderer to draw individual occupied source cells instead of solid merged run bands.
- Preserved the canonical EVA GUI text asset, `210x162` region, canvas renderer, telemetry signatures, WH40K, Military, Arasaka, Janus, Helldivers, body layout, proposal panel, ARBITER, and footer.
- Added regression coverage for occupied-cell count, cell fill ratios, containment, and unchanged telemetry signatures.

## 7.13.38 - EVA Vector Grid Logo Renderer

- Replaced only the EVA/NERV header artwork renderer with an `ascii_grid_vector` canvas path that draws merged occupied-cell runs from the unchanged canonical GUI text asset.
- Preserved the EVA source hash, `210x162` logo region, body/proposal/footer geometry, telemetry builders, and all non-EVA logo renderers.
- Added focused regression coverage for exact source handoff, grid dimensions, run merging, containment, no EVA artwork `ft.Text`, no PNG logo assets, and unchanged telemetry signatures.

## 7.13.37 - GUI Logo Source Correction

- Added runtime and bundled-archive regression checks proving EVA and WH40K GUI headers resolve to the canonical `static/logos/gui` text assets and not boot/report/archive sources.
- Reversed WH40K optical correction to a positive `+6px` post-centering offset while preserving the asset, scale, and region dimensions.
- Added one-time logo diagnostics including resolved GUI path, SHA256, and renderer mode for supersampled GUI headers.

## 7.13.36 - Three Logo Correction

- Increased the EVA/NERV supersampled logo region to `210px` so the unchanged artwork clears the right edge without reducing scale.
- Applied the WH40K theme-specific `-3px` optical offset after visible-glyph centring while preserving source, scale, and region size.
- Replaced Military/EXCOMM direct small-font rendering with a `supersampled_banner` renderer using the unchanged GUI asset at base font size `14` inside a `400px` region.

## 7.13.35 - Narrow Header Corrections

- Compacted EVA/MAGI header telemetry by keeping the three vertical MAGI channels and replacing lower thermal gauges with a compact horizontal thermal row.
- Preserved WH40K source/scale while adding visible-glyph centring regression coverage for the supersampled renderer.
- Reduced the Military/EXCOMM header logo region to `430px`, scaled the historical text artwork into the requested bounds, and disabled header-logo scrolling.

## 7.13.34 - Distinct Header Telemetry and Logo Geometry

- Rebuilt themed header telemetry into six distinct Flet-native layouts with structural regression coverage and per-theme layout diagnostics.
- Added canonical CPU/GPU temperature fields, guarded Windows sensor collection, bounded thermal histories, and thermal status display without synthetic readings.
- Corrected theme-specific header logo geometry for Janus, Helldivers, Arasaka, EVA/MAGI, WH40K, and Military while preserving raw logo assets and frozen body/proposal/footer geometry.

## 7.13.33 - Themed Header Telemetry Visuals

- Added a dedicated `ui/components/telemetry_widgets.py` module for themed Flet-native header telemetry controls.
- Replaced the header's plain text-only telemetry list with per-theme segmented meters, compact history indicators, and preserved numeric metric labels.
- Bounded telemetry history defaults to 30 samples with a minimum 1-second sampling interval, while preserving provider routing, logos, body layout, proposal, footer, and ARBITER geometry.

## 7.13.32 - GUI Logo Semantic Asset Rollback

- Restored the canonical EVA/MAGI and WH40K GUI header assets from the archived v7.13.30 GUI sources, removing boot-sequence assets from GUI headers.
- Added GUI logo path validation so production header assets must resolve beneath `static/logos/gui`.
- Added boot-hash denylist regression coverage for EVA/MAGI and WH40K while preserving the supersampled square renderer and frozen layout geometry.

## 7.13.31 - Selected GUI Logo Asset Replacement

- Replaced the canonical EVA/MAGI GUI logo with the selected `nerv_logo.txt` candidate and the canonical WH40K GUI logo with the selected `cogitator_logo.txt` candidate.
- Archived the outgoing v7.13.30 dense EVA and WH40K GUI assets under `reports/logo_history_candidates`.
- Preserved the v7.13.30 `supersampled_square` renderer, fixed `162x162` logo cells, and frozen body/proposal/footer/provider behavior.

## 7.13.30 - Supersampled Dense Logo Renderer

- Replaced the EVA/MAGI and WH40K tiny-font square logo path with a supersampled ASCII text renderer that lays out the full source at integer base font size `10` and uniformly fits the natural canvas into the `162x162` viewport.
- Preserved the current EVA, WH40K, and Military source assets byte-for-byte and kept dense logos text-based with no PNG/raster asset generation.
- Added regression coverage for source hashes, integer base font size, fit-scale containment, no wrapping/ellipsis, fixed square cells, and frozen body/proposal/footer geometry.

## 7.13.29 - Square Logo Scale-Up Correction

- Increased EVA/MAGI and WH40K square-cell visual scale while preserving raw assets, font sizes, and `162x162` cells.
- Kept WH40K at the smallest allowed adjusted scale that satisfies the deterministic `5px` clearance invariant.
- Preserved Military, Arasaka, Janus, Helldivers, ARBITER, proposal, body layout, footer, provider routing, and boot behavior.

## 7.13.28 - Explicit Square Logo Scale Transform

- Applied a centered uniform visual scale transform to EVA/MAGI and WH40K square-cell logo text while preserving raw assets, `162x162` cells, and frozen font sizes.
- Added deterministic transform bounds checks for occupancy, clearance, centered uniform scaling, and unchanged square-cell geometry.
- Preserved Military, Arasaka, Janus, Helldivers, ARBITER, proposal, body layout, footer, provider routing, and boot behavior.

## 7.13.27 - Square Logo Breathing Room Adjustment

- Reduced EVA/MAGI and WH40K square-cell render scale only, preserving the `162x162` cells and raw text assets.
- Updated square-cell bounds checks to use visible ASCII bounds and require target occupancy plus at least `8px` clearance.
- Kept Military, Arasaka, Janus, Helldivers, ARBITER, proposal, body layout, footer, and provider routing unchanged.

## 7.13.26 - Final Square Logo Scale Correction

- Increased EVA/MAGI and WH40K square-cell render scale without changing square-cell dimensions, raw logo assets, or header geometry.
- Preserved Military, Arasaka, Janus, Helldivers, ARBITER, proposal, body, footer, and provider routing.
- Tightened square-cell regression checks to require `0.91-0.94` visible-height occupancy with at least `3px` deterministic clearance.

## 7.13.25 - Square Logo Cells and EXCOMM Renderer Recovery

- Added explicit header logo layout modes: percentage, square, and historical.
- Moved EVA/MAGI and WH40K out of percentage splits into square logo cells derived from the fixed header logo height.
- Preserved WH40K source bytes and adjusted no other accepted theme assets.
- Restored Military/EXCOMM to the recovered `f7248fc` text renderer settings with the historical fixed logo box and font sizing.
- Added containment, glyph-coverage, renderer provenance, and frozen geometry tests while preserving ARBITER, proposal, body, footer, and provider routing.

## 7.13.24 - Narrow Logo and Verdict Bounds Correction

- Restored the larger historical EVA/MAGI and Military/EXCOMM GUI text assets without rasterizing or normalizing them.
- Added EVA and Military theme-specific header splits while leaving Janus, Helldivers, and Arasaka rendering unchanged.
- Reduced WH40K logo render scale only; the accepted WH40K asset and split remain unchanged.
- Compacted ARBITER verdict internals so context and reasoning lines clear the fixed footer at review viewports.
- Preserved `25 / 54 / 21` body layout, `PROPOSAL_HEIGHT = 270`, `FOOTER_HEIGHT = 58`, proposal internals, monolith cards, and provider routing.

## 7.13.23 - Historical Header Logo Restoration

- Restored EVA/MAGI, WH40K, and Military/EXCOMM GUI logo text assets directly from selected historical commits.
- Kept Arasaka source unchanged and restored its earliest working text-render settings.
- Added theme-aware header splits with default `23 / 77`, Arasaka `34 / 66`, and WH40K `28 / 72`.
- Preserved frozen body layout `25 / 54 / 21`, `PROPOSAL_HEIGHT = 270`, and `FOOTER_HEIGHT = 58`.
- Added regression coverage for historical asset byte integrity, text-based logo rendering, theme-specific header splits, and absence of GUI PNG logo assets.

## Documentation - Canonical MstyConsensusLauncher v1.1.3

- Updated canonical launcher documentation from `MstyConsensusLauncher v1.1.2` to `v1.1.3`.
- Recorded `msty_window_mode` with default `minimized` behavior.
- Documented `hidden` mode as best-effort and `MSTY_WINDOW_HANDLE_NOT_FOUND` as non-fatal.
- Clarified that Start Menu shortcut metadata may be warning-only without elevation, while the Windows Startup shortcut remains a critical self-test requirement.
- No CONSENSUS or launcher version bump; documentation-only update.

## 7.13.19 - CONSENSUS Launcher Environment Routing

- Bumped CONSENSUS to v7.13.19.
- Updated Msty provider routing to consume launcher-injected `CONSENSUS_MSTY_BASE_URL` first, then `MSTY_BASE_URL`, then configured/default endpoints.
- Confirmed AURELIUS provider routing uses `AURELIUS_MSTY_BASE_URL`, then `MSTY_BASE_URL`, then default degraded behavior when no endpoint is configured.
- Added provider diagnostics fields for selected backend, selected endpoint, and normalized endpoint source (`env`, `config`, or `default`).
- Added regression coverage for CONSENSUS and AURELIUS environment override behavior.

## 7.13.18 - Msty Consensus Launcher Operator Hardening

- Added read-only `--print-config` / `--print-config --json` to print the effective launcher config after default application without probing APIs or touching shortcuts.
- Added redaction for sensitive environment variable names before logging or status/config JSON output.
- Added `G:\Tools\MstyConsensusLauncher\regression-test.ps1` for read-only command checks and temporary malformed-config validation.
- Added versioned EXE backup packaging for the current launcher build.

## 7.13.17 - Msty Consensus Launcher CONSENSUS Environment Injection

- Bumped `MstyConsensusLauncher` to v1.1.2 with child-process-only environment injection for the selected semantically-ready Msty API endpoint.
- Added `consensus_environment_variables` and `enable_consensus_environment_injection` config fields, with `{selected_msty_api_url}` replacement at launch time.
- Added `CONSENSUS_ENV_INJECT_STARTED`, `CONSENSUS_ENV_SET`, `CONSENSUS_ENV_INJECT_COMPLETE`, `CONSENSUS_ENV_INJECT_DISABLED`, and `CONSENSUS_LAUNCH_ENDPOINT` logging.
- Extended `--status` / `--status --json` with CONSENSUS launch endpoint, environment injection state, and configured environment variable templates.
- Extended `--self-test` with critical validation for malformed environment variable configuration and warning behavior for an empty environment map.

## 7.13.16 - Msty Consensus Launcher Fallback API Selection

- Bumped `MstyConsensusLauncher` to v1.1.1 with fallback Msty API endpoint support controlled by `fallback_msty_api_urls` and `allow_fallback_api`.
- Added semantic endpoint selection order: primary `msty_api_url` first, then configured fallbacks, selecting the first `/v1/models` endpoint with HTTP 200, valid JSON, a `data` array, and at least one model.
- Extended `--diagnose-api` to show primary and fallback probe results plus the selected endpoint.
- Extended `--status` / `--status --json` with selected API endpoint, fallback enablement, fallback URLs, and fallback probe results.
- Extended `--self-test` with fallback URL syntax validation, warning when fallback is disabled and critical failure when fallback is enabled.

## 7.13.15 - Msty Consensus Launcher API Model Readiness

- Bumped `MstyConsensusLauncher` to v1.1.0 with `--diagnose-api` for read-only diagnostics against `<msty_api_url>/v1/models`.
- Changed launch readiness to require HTTP 200, valid JSON, a `data` array, and at least one detected model before launching CONSENSUS.
- Extended `--status` / `--status --json` with the models endpoint, semantic API readiness, model count, and model IDs.
- Extended `--self-test` so API down or empty model state remains a warning while config, path, and shortcut checks remain critical.

## 7.13.14 - Msty Consensus Launcher Port Diagnostics

- Bumped `MstyConsensusLauncher` to v1.0.9 with `--diagnose-port` for read-only Msty API port ownership diagnostics.
- Added configured API URL parsing, API readiness reporting, TCP listener detection, listener PID/process/path output, and logging for `PORT_OCCUPIED_API_NOT_READY` and `PORT_NOT_LISTENING`.
- Extended `--status` / `--status --json` with Msty API host/port and port listener ownership fields.
- Extended `--self-test` with a warning when the configured Msty API port is occupied while the API is not ready.

## 7.13.13 - Msty Consensus Launcher Shortcut Repair

- Bumped `MstyConsensusLauncher` to v1.0.8 with `--install-shortcuts` for creating or repairing the Windows Startup shortcut and the user Start Menu shortcut.
- Added shortcut install logging for `SHORTCUT_INSTALL_STARTED`, `SHORTCUT_CREATED`, `SHORTCUT_REPAIRED`, `SHORTCUT_ALREADY_VALID`, and `SHORTCUT_INSTALL_COMPLETE`.
- Hardened `--self-test` to validate shortcut target path, arguments, and working directory instead of checking existence only.
- Updated `--status` / `--status --json` to report shortcut states as `VALID`, `INVALID`, or `MISSING`, and added shortcut paths to JSON output.

## 7.13.12 - Msty Consensus Launcher Mutex and Log Rotation

- Bumped `MstyConsensusLauncher` to v1.0.7 with a named Windows mutex, `Global\MstyConsensusLauncher`, so only one launcher instance can execute launch, recovery, startup, status, self-test, open-logs, or tail-log logic at a time.
- Added `INSTANCE_ALREADY_RUNNING` handling with a clear operator message and exit code `0` when another launcher instance already owns the mutex.
- Added launcher log rotation controlled by `log_retention_days` and `max_log_files`, deleting only `msty-consensus-launcher-*.log` files and logging `LOG_ROTATION_STARTED`, `LOG_ROTATION_DELETED`, and `LOG_ROTATION_COMPLETE`.
- Extended `--status` / `--status --json` with single-instance lock and log-retention fields, and extended `--self-test` with mutex and log-rotation config validation.

## 7.13.11 - Msty Consensus Launcher External Config

- Bumped `MstyConsensusLauncher` to v1.0.6 with external JSON configuration at `G:\Tools\MstyConsensusLauncher\launcher.config.json`.
- Added automatic default config creation, config loading, malformed-config detection with `CONFIG_INVALID`, and missing-field default fallback logging with `CONFIG_DEFAULT_USED`.
- Routed Msty API URL, CONSENSUS executable path, log directory, startup delay, stale recovery timeout, stale relaunch delay, known Msty process names, and stale recovery enablement through config while preserving default runtime behavior when no config exists.
- Extended `--self-test` to validate config and `--status` / `--status --json` to report config path and validity.

## 7.13.10 - Msty Consensus Launcher Maintenance Commands

- Bumped `MstyConsensusLauncher` to v1.0.5 with read-only maintenance commands for operator upkeep.
- Added `--open-logs` to open `G:\Msty\logs` in Windows Explorer without launching Msty, launching CONSENSUS, or terminating processes.
- Added `--tail-log` to print the last 80 lines of the latest launcher log with exit codes `0` for log found, `1` for no log found, and `2` for unexpected exceptions.
- Added `--help` output listing all supported flags: `--startup`, `--no-recover`, `--self-test`, `--status`, `--status --json`, `--open-logs`, `--tail-log`, and `--help`.

## 7.13.9 - Msty Consensus Launcher Status Mode

- Bumped `MstyConsensusLauncher` to v1.0.4 with a read-only `--status` mode for compact operator-facing runtime status.
- Added `--status --json` for machine-readable status output covering launcher version, Msty API readiness, known Msty process state, CONSENSUS process state, Startup shortcut, Start Menu shortcut, and last log path.
- Kept `--status` non-invasive: it does not launch Msty, terminate processes, or launch CONSENSUS, and returns `0` for operational or partially operational states, `1` for critical path failures, and `2` for unexpected exceptions.

## 7.13.8 - Msty Consensus Launcher Self-Test

- Bumped `MstyConsensusLauncher` to v1.0.3 with a read-only `--self-test` mode that does not launch Msty, terminate processes, or launch CONSENSUS.
- Added PASS/WARN/FAIL checks for launcher version, Msty endpoint configuration, port `11964` readiness, known Msty/MstyClaw processes, `CONSENSUS.exe` presence/running state, log directory presence, Startup shortcut `--startup`, and Start Menu pinning shortcut presence.
- Added self-test result logging under `G:\Msty\logs` with exit code `0` for critical pass, `1` for critical failures, and `2` for unexpected exceptions.

## 7.13.7 - Msty Consensus Launcher Stale Recovery

- Bumped `MstyConsensusLauncher` to v1.0.2 with stale-Msty recovery for cases where known Msty/MstyClaw processes are running but `http://127.0.0.1:11964` never becomes ready.
- Added `STALE_MSTY_DETECTED` logging, allowlisted Msty/MstyClaw process termination, a randomized 3-5 second recovery pause, Msty relaunch, and a second readiness wait before launching CONSENSUS.
- Added `--no-recover` to disable process termination while still logging stale-state detection and preventing CONSENSUS launch until Msty readiness is restored.

## 7.13.6 - Msty Consensus Launcher Duplicate Protection

- Added `MstyConsensusLauncher` v1.0.1 with explicit startup-stage logging under `G:\Msty\logs`.
- Prevented duplicate Msty startup when a known Msty process is already running or the Msty Local AI API at `http://127.0.0.1:11964` is already ready.
- Prevented duplicate `G:\CONSENSUS_SYSTEM\dist\CONSENSUS.exe` launches by checking the running executable path before starting CONSENSUS.
- Confirmed the Windows Startup shortcut uses `--startup` for randomized boot-delay launch behavior while the launcher starts child processes detached and exits without terminating Msty services.

## 7.13.5 - CONSENSUS MCP AURELIUS Path Fix

- Fixed CONSENSUS MCP AURELIUS path resolution to use `G:\CONSENSUS_SYSTEM\_ARBITER\Bot` from `PROJECT_ROOT` instead of the obsolete external `G:\CONSENSUS_SYSTEM_ARBITER\Bot` path.
- Restored `consensus_status` key-file detection for `aurelius_bot.py` and `aurelius_launcher.bat`.
- Added MCP regression coverage for the corrected AURELIUS root and launcher/bot file presence.

## 7.13.4 - CONSENSUS MCP Server for MstyClaw

- Added local CONSENSUS MCP server for MstyClaw integration with read-only status, logs, model discovery, project tree, safe file read, and text search tools.
- Added `integrations/mcp/run_consensus_mcp.bat` and MCP registration documentation for local command transport.
- Added MCP self-test coverage for path traversal rejection, `.env` redaction, Msty health/model discovery shape, AURELIUS log reads, and project tree exclusions.

## 7.13.3 - Theme-Safe UI Scaling Pass

- v7.13.3: Theme-safe UI scaling pass. Enlarged proposal panel, fixed telemetry/header clipping, added bounded logo profiles, and protected long system-status strings.
- Separated GUI header logo registry from boot-logo assets so the WAR ROOM header uses only `static/logos/gui/*` while BIOS/startup keeps `static/logos/*`.
- Added explicit full/compact/micro GUI header fallback handling without arbitrary ASCII cropping.
- Tightened ARBITER voice dispatch reporting so generated audio without confirmed playback is logged as degraded instead of successful.
- Separated normal operator boot from release validation: `boot.bat` launches quickly, `--safe` runs diagnostics only, `--validate` runs tests/compile/screenshots, and `--test-theme` runs targeted theme/layout checks.

## 7.13.2 - AURELIUS Telegram Cleanup

- Retired the active legacy ANIMA Telegram bootstrap and archived it under `archive/legacy_bots/anima_bot.py`.
- Added the clean `_ARBITER/Bot/aurelius_bot.py` entrypoint with Msty-only provider routing through `integrations/msty/aurelius_provider.py`.
- Preserved the 08:00 Morning Brief and 18:00 End-of-Day Shutdown schedules while suppressing repeated scheduled Telegram errors when Msty is missing or unavailable.
- Removed direct IBKR imports from Telegram startup, refreshed launch files, and declared the active Telegram dependencies without `ib_insync`.

## 7.13.1 - RSS Intelligence Backbone

- Added the RSS-first Bellator intelligence backbone with a local SQLite FTS5 cache at `_ARBITER/cache/data_sources/intelligence.db`, configurable 20-minute polling, conditional HTTP requests, per-source backoff, and explicit feed health states.
- Added strict RSS/Atom probe tooling with official-directory discovery, XML structure validation, content-type checks, and redirect-to-HTML detection. Reuters and AP remain quarantined until valid current XML endpoints are confirmed.
- Added GUID, canonical-URL, and stable-content-hash deduplication plus bounded Bellator retrieval packets with taxonomy filtering, freshness weighting, citations, and marked `CACHE_FALLBACK` behavior.
- Registered Tier 1 institutional and Tier 2 editorial/OSINT feeds, kept Tier 3 APIs as enrichment only, and added RSS health/sample artifacts to runtime snapshots and bundles.
- Added offline regression coverage for probing, conditional headers, FTS retrieval, deduplication, backoff, quarantine, bounded packet construction, and cache fallback.

## 7.13.0 - Real Data Layer Foundation

- Added a normalized, environment-configured data-source registry with TTL cache fallback, freshness reporting, source health, and secret redaction.
- Added guarded ACLED, GDELT, Factal, Ground News, IBKR, public RSS, and configured-search adapters. Credentialed sources remain disabled by default, Ground News scraping is prohibited, and IBKR is read-only.
- Added cache-only BELLATOR and AETERNUM enrichment packets with explicit unavailable states and anti-fabrication instructions for tribunal prompts.
- Added data-source health and feed overlays to the command palette, runtime snapshot observability, and redacted runtime bundle artifacts.
- Bundled the source configuration for frozen executable builds and documented optional source environment variables.

## 7.12.1 - Standalone Operator Executable

- Added the PyInstaller build pipeline (`build_exe.py`, `build_exe.bat`, and `CONSENSUS.spec`) for a one-file `dist/CONSENSUS.exe` operator build.
- Routed frozen static resources through the PyInstaller extraction root while preserving writable runtime state beside the executable.
- Bundled theme assets, ASCII logos, icon assets, tracked genesis configuration, and voice profile configuration.
- Added Windows executable metadata for CONSENSUS SYSTEM by CONSENSUS project.
- Added frozen asset, executable boot entrypoint, and PyInstaller specification regression coverage.

## 7.12.0 - Simulation Workflow

- Activated the deterministic operator-driven simulation workflow with create, history, branch-tree, branch expansion, and dossier export overlays.
- Added Markdown and JSON simulation dossier exports plus runtime snapshot and runtime bundle simulation integration.
- Added canonical `boot.bat` and `boot.ps1` operator launchers with dependency/provider checks, random or configured startup theme selection, BIOS/POST transition, GUI startup, and diagnostics-only safe mode.
- Restored the SESSION header row across every theme and raised the top-right status/telemetry content slightly without changing theme assets, colors, or lower-right diagnostics layout.

## 7.11.13 - ARBITER Verdict Voice Dispatch

- Added a dedicated ARBITER/GLaDOS verdict voice dispatcher for every terminal tribunal outcome, including NO_CONSENSUS and classification failure.
- Routed GUI terminal verdict announcements through the ARBITER voice path instead of the AURELIUS operator voice path.
- Added once-per-proposal dispatch guards, non-blocking GUI dispatch, and success/failure/degraded voice logging.
- Added runtime snapshot and diagnostics voice status with the latest voice announcement metadata.
- Added a manual ARBITER voice test script for terminal verdict announcements.

## 7.11.12 - Telemetry Relocation and Diagnostics Freeze Fix

- Moved live telemetry into the top-right header system area with compact theme-specific summary lines and widened text graphs.
- Converted the lower-right telemetry slot into the health/system diagnostics summary area while preserving provider, active model, memory, context, and lifecycle visibility.
- Made diagnostics drawer toggling use cached GUI snapshot state and avoid fresh runtime snapshot work on the UI thread.
- Added overlay replacement/reentrant regression coverage so repeated diagnostics opens do not stack drawers or freeze the interface.

## 7.11.11 - WAR ROOM Layout Consistency Refinement

- Tightened WH40K, EVA/NERV, HELLDIVERS, and ARASAKA header logo containers through theme metadata without changing ASCII assets or color palettes.
- Expanded right-column telemetry presentation by stretching the panel across available width and widening theme-specific text graphs.
- Removed the Helldivers header `SESSION` status row for consistency with the other system status presentations.
- Improved ARASAKA proposal template dropdown contrast with black/red option styling while preserving the existing proposal title and theme palette.
- Reordered displayed and registered tribunal monoliths to `BELLATOR`, `AETERNUM`, `RATIONALIS`, then `ARBITER`, and enforced an explicit console boot gap after the ARASAKA logo.

## 7.11.10 - Editable Install Packaging Fix

- Added explicit setuptools package discovery for active Python packages so `python -m pip install -e .` no longer treats archive, reports, static assets, or future implementation roots as installable packages.
- Preserved `psutil`, `requests`, `flet`, and `flet-desktop` runtime dependencies from the v7.11.9 GUI launch fix, with Flet constrained to the supported `0.28.x` desktop API line.
- Declared Pillow for the existing theme gallery/logo verification path so venv-based release verification does not depend on globally installed packages.
- Added regression coverage for editable-install package discovery metadata.

## 7.11.9 - Flet Desktop Runtime Dependency Fix

- Declared `flet`, `flet-desktop`, and `requests` as runtime dependencies so editable installs provision the desktop GUI runtime instead of relying on Flet auto-install behavior.
- Added a GUI launch preflight that checks for the importable `flet_desktop` module and raises a clear install command before opening the WAR ROOM.
- Updated dependency diagnostics to include `flet_desktop` as a required runtime dependency.

## 7.11.8 - User ASCII Header Assets

- Replaced the EVA/NERV and HELLDIVERS GUI header ASCII assets with the user-provided final framebuffer text files as canonical sources.
- Preserved exact asset bytes for the new headers, including leading spaces, trailing spaces, and line breaks, and updated header rendering to use non-wrapping non-selectable monospace text.
- Updated theme header metadata so the taller EVA framebuffer and HELLDIVERS emblem fit their header boxes without changing theme colors or WAR ROOM body proportions.
- Added regression coverage rejecting the previous generated EVA/HELLDIVERS caption tokens and enforcing byte-level asset hashes, whitespace preservation, and no-wrap rendering.

## 7.11.7 - AURELIUS Msty Provider Migration

- Removed AURELIUS Telegram bot dependency on direct Ollama endpoints and moved provider resolution to a central Msty-only resolver.
- Added environment-driven AURELIUS Msty endpoint configuration with fallback disabled by default and clear degraded messaging when the endpoint is not configured.
- Updated scheduled Morning Brief and End-of-Day Shutdown jobs to log provider configuration failures once and avoid repeated Telegram error spam.
- Updated active AURELIUS config defaults to Msty and removed active port 11434 endpoint configuration from the Telegram/CONSENSUS workflow.

## 7.11.6 - WAR ROOM UI Correction

- Tightened the Arbiter Verdict panel with fixed padding, fixed section spacing, bounded timeline/vector/reasoning regions, synthesis line limits, and hard clipping to prevent overlap or floating controls.
- Removed the visible Aurelius voice-loop switch from the footer command bar so Diagnostics remains visible in the right-side auxiliary control region.
- Replaced the EVA/NERV GUI header with a NERV-reference-derived ASCII mark and replaced the HELLDIVERS header with a tighter skull/wings ASCII mark based on the provided emblem reference.
- Tightened WH40K header presentation by reducing the WH40K-only logo box width while preserving the restored v7.10.13 gothic ASCII asset and colors.
- Enforced exactly one deterministic blank line between the ARASAKA logo and `ARASAKA EXECUTIVE SECURITY BIOS...` boot text.
- Added regression coverage for footer diagnostics visibility, absence of footer controls in the Arbiter panel, bounded verdict panel sections, reference-derived ASCII headers, and exact BIOS spacing.

## 7.11.5 - Active Tribunal Flow

- Added explicit tribunal processing phases from `IDLE` through classification, dispatch, analysis, deliberation, synthesis, terminal outcome, and export-ready state.
- Added bounded tribunal phase events, phase duration tracking, convergence percentage, and status-only reasoning stream metadata to runtime logs, decision traces, runtime snapshots, and GUI state.
- Expanded the Arbiter Verdict panel with a phase timeline, convergence meter, and compact active reasoning-state stream without exposing hidden reasoning.
- Restored the WH40K header to the v7.10.13 gothic ASCII asset and made it fit through WH40K-only header metadata rather than global layout changes.
- Replaced the EVA/MAGI GUI header with a blocky rectangular MAGI cube-style ASCII asset and tightened Super Earth ASCII header symmetry while preserving all theme colors.
- Preserved telemetry no-scroll behavior, WAR ROOM 2:6:2 structure, canonical ASCII rendering, Msty local defaults, and screenshot-loop constraints.
- Added regression coverage for tribunal lifecycle ordering, convergence visualization, bounded reasoning stream history, lifecycle runtime snapshots, WH40K full visibility, and updated header identity contracts.

## 7.11.4 - WAR ROOM Layout Correction

- Rebalanced GUI header metadata and replaced the WH40K, HELLDIVERS, and EVA compact ASCII headers with fit-safe tactical text assets that remain fully visible in the fixed WAR ROOM header.
- Centered footer shortcut guidance between fixed left theme selection and right operator controls without changing the 2:6:2 body layout.
- Increased proposal-to-verdict spacing, normalized proposal panel padding, and reduced proposal input height to prevent visual collision with the Arbiter Verdict panel.
- Redesigned telemetry into fixed-height, no-scroll text metrics with compact bars and theme-specific telemetry style labels for all core CPU/RAM/DISK/GPU/VRAM/TEMP values.
- Added layout metadata for proposal spacing, telemetry height, footer alignment, and WH40K-specific compaction permissions.
- Added regression coverage for WH40K visibility, footer centering, proposal/verdict separation, telemetry visibility, and EVA/HELLDIVERS ASCII quality.

## 7.11.3 - Randomized BIOS Boot Phrase System

- Added modular boot phrase registries under `ui.boot` for rotating device detection, POST checks, cosmetic sync/warn states, and monolith initialization phrases.
- Adapted legacy CLAUDSENSUS/NERV boot material into active BIOS atmosphere without modifying archive roots or pasting legacy boot code into UI startup.
- Expanded theme-aware boot vocabulary for MAGI/NERV, ARASAKA, EXCOMM/MILITARY, WH40K, HELLDIVERS/Super Earth, and JANUS while preserving the stable boot structure.
- Added deterministic fallback and seeded randomization support so tests remain reproducible while live boots avoid repetitive device/POST/tribunal sequences.
- Added regression coverage for boot phrase registry completeness, randomization, theme vocabulary selection, structured boot output, and duplicate-line prevention.

## 7.11.2 - Application Icon Identity

- Added dedicated CONSENSUS War Room application icon assets in PNG and ICO formats using a compact tribunal triad and central verdict-node mark.
- Wired the Flet desktop window icon through a guarded app-icon resolver with fallback behavior when icon assets are unavailable.
- Added app icon validation coverage for asset presence, readable/non-empty files, configured Flet window usage, and replacement of the old default arrow-style icon.
- Preserved theme logos, theme colors, WAR ROOM 2:6:2 layout, Msty local defaults, and screenshot-loop constraints.

## 7.11.1 - WAR ROOM Visual Refinement Pass

- Refined header logo layout metadata with deterministic box widths, centered alignment, balanced padding, and fixed header constraints across all GUI themes.
- Replaced the HELLDIVERS GUI header with a sparse ASCII Super Earth-style emblem while preserving the text-only terminal identity system and existing color palette.
- Increased WH40K header readability through metadata sizing without changing its canonical gothic ASCII asset.
- Constrained telemetry panel height and line flow so telemetry cannot collide with lower UI boundaries.
- Tightened proposal panel spacing and padding while preserving template and lifecycle behavior.
- Added visual structure regression coverage for header alignment, header constraints, telemetry containment, proposal spacing, HELLDIVERS logo quality, theme consistency, and vertical logo budget.

## 7.11.0 - Simulation Layer Foundation

- Added deterministic simulation architecture under `core.simulation` with scenario models, branch models, registry definitions, branch probability/risk scaffolding, and JSONL simulation history.
- Added command palette actions and overlay plumbing for creating and viewing simulation scaffolds without mutating the WAR ROOM 2:6:2 layout.
- Added simulation status to runtime snapshots and runtime bundles.
- Improved ARASAKA SYSTEM STATUS readability by using readable secondary text for low-emphasis header labels while preserving the black/red aesthetic and accent red.
- Added architecture regression coverage for simulation models, branch generation/scoring, simulation store/registry, GUI simulation actions, runtime snapshot simulation status, and ARASAKA readability.

## 7.10.17 - Proposal Verdict Lifecycle

- Linked proposal records to finalized decision traces with append-only JSONL revisions, terminal decision status, decision timestamps, and linked verdict export paths.
- Added proposal lifecycle helpers for trace linking, status transitions, verdict export attachment, and proposal decision summaries.
- Added dossier export tooling for combined proposal and verdict briefing packages in Markdown and JSON.
- Enhanced the Proposal History overlay with decision-status badges, linked-verdict availability, Open Verdict, Export Dossier, and Reopen Draft actions without changing the 2:6:2 WAR ROOM layout.
- Added proposal lifecycle counts and latest dossier export metadata to runtime snapshots and runtime bundles.
- Added regression coverage for automatic linking, corrupt JSONL tolerance, status mapping, dossier exports, GUI verdict status, reopen-as-draft immutability, lifecycle counts, and bundle dossier artifacts.

## 7.10.16 - Proposal Lifecycle UX

- Added canonical proposal templates for geopolitical, market/finance, technical, operational-risk, and general tribunal queries with validation and non-mutating rendering helpers.
- Added JSONL proposal history storage with corrupt-line tolerance, draft/submitted/resubmitted/archive lifecycle states, resend, duplicate/edit, and archive operations.
- Added proposal template selection and proposal history overlays to the WAR ROOM operator flow while preserving the 2:6:2 body layout and existing theme colors/logos.
- Added latest verdict export to Markdown and JSON, plus command-palette and diagnostics access for proposal history and verdict export status.
- Integrated proposal history and latest verdict exports into runtime snapshots and runtime bundles.
- Added compact footer shortcut guidance for Ctrl+K, Ctrl+D, Ctrl+T, Ctrl+H, and Ctrl+E without changing the footer contract.
- Added regression coverage for proposal templates, rendering, history storage, resend/duplicate/archive behavior, verdict exports, GUI empty states, footer shortcuts, runtime snapshots, and runtime bundles.

## 7.10.14 - Manual Header Refinement

- Moved theme-specific GUI logo/header placement into `ui.assets.registry` as explicit header layout metadata for font size, top/bottom padding, alignment, and scroll behavior.
- Replaced only the WH40K GUI header asset with a compact cogitator/eagle mark that preserves canonical WH40K tokens while fitting the header box at readable size.
- Reverted the rejected WH40K compact skull/cogitator mark back to the v7.10.13 gothic ASCII header after manual review.
- Adjusted ARASAKA, HELLDIVERS/Super Earth, MILITARY, and JANUS header presentation through layout metadata only; canonical non-WH40K assets and all theme colors remain unchanged.
- Preserved extra ARASAKA boot spacing between the logo block and the executive security BIOS text.
- Added regression coverage for header layout metadata, WH40K compact asset dimensions/tokens, boot logo spacing, header vertical offsets, and unchanged theme colors.
- Kept screenshot automation disabled for this review path and marked affected themes for manual visual review.

## 7.10.13 - Slow-Budget Cleanup and Header Presentation

- Isolated Msty runtime provider tests from live backend latency by mocking provider health/send paths while preserving provider-branch runtime coverage under PROVIDER and ALL test runs.
- Added a FAST-only Msty mock runtime path and runner category safeguards so routine FAST verification excludes live/provider-heavy runtime checks.
- Reworked the hidden GUI launch smoke path to render a deterministic WAR ROOM state inside a real hidden Flet app and return immediately after readiness is confirmed.
- Added readiness regression coverage for the GUI smoke marker and provider category selection.
- Adjusted header logo presentation only: ARASAKA and JANUS are centered/lowered in the header box, tall WH40K/Super Earth/MILITARY headers use theme-specific font sizing, and ARASAKA boot output has clearer separation between logo and BIOS text.
- Preserved canonical logo asset contents, WAR ROOM 2:6:2 body layout, screenshot-loop constraints, JANUS asset content, Msty local defaults, and integrity tooling.

## 7.10.12 - GUI Heavy-Test Optimization

- Added a shared GUI/Flet test harness that builds deterministic `GuiState` fixtures without live provider, telemetry, memory, or runtime refresh work.
- Refactored the heaviest GUI regression tests to inspect components and window-mode behavior through the harness while preserving checks for compact header logos, window modes, canonical logo rendering, and the 2:6:2 body layout contract.
- Added harness regression coverage so future GUI tests can reuse the fast state setup without weakening overlay or layout assertions.
- Extended verification manifests with optional before/after duration comparison data when a previous manifest is available.
- Preserved canonical ASCII assets, JANUS visuals, Msty local defaults, integrity tooling, and the manual-screenshot review workflow.

## 7.10.11 - Verification Runtime Optimization

- Added category-aware script test execution to `tools/run_tests.py` with FAST, GUI, SLOW, PROVIDER, and INTEGRATION filters.
- Added `--fast`, `--gui`, `--slow`, `--provider`, `--integration`, `--all`, `--list`, and `--json` runner modes while preserving full-suite default behavior.
- Added duration reporting with slowest-test output, slow-test budget warnings, strict budget mode, and GUI launch-heavy test reporting.
- Extended verification manifests and runtime bundles with duration report data for follow-up test consolidation work.
- Added regression tests for category selection, duration reports, budget warnings, and verification manifest duration fields.

## 7.10.10 - Telemetry Dependency Hardening

- Added `tools/check_dependencies.py` for JSON and human-readable dependency diagnostics across required runtime modules and optional GPU telemetry backends.
- Made telemetry psutil failures explicit with `DEGRADED` status, `psutil missing` degraded reason, and install hints for local remediation.
- Updated GUI telemetry text to show CPU/RAM/DISK unavailable states and degraded reasons instead of silent blanks.
- Added dependency status to runtime snapshots and runtime bundles, including required/optional dependency availability.
- Added regression coverage for dependency checks, psutil-missing telemetry degradation, runtime snapshot dependencies, and GUI degraded telemetry messaging.

## 7.10.9 - Manual Visual Review and Telemetry Layer

- Added a manual visual review registry and `tools/record_visual_review.py` so operator-provided screenshots can be tracked without restarting screenshot automation loops.
- Added diagnostics and command palette access for visual review status, including pending and needs-fix/rejected counts, while preserving the WAR ROOM 2:6:2 body layout.
- Added failure-safe system telemetry collection for CPU, RAM, disk, and optional GPU/VRAM/temperature data with bounded 60-sample history.
- Added a theme-specific telemetry panel and command palette telemetry snapshot overlay with text-readable metrics and lightweight sparklines.
- Included manual visual review and telemetry summaries in runtime snapshots and runtime export bundles.
- Added regression coverage for manual review registry updates, telemetry collection/history/no-GPU behavior, GUI telemetry, GUI visual review status, and runtime snapshot telemetry.

## 7.10.8 - Canonical Theme Identity Stabilization

- Added canonical token and dimension enforcement for every active WAR ROOM header logo asset.
- Preserved canonical ARASAKA and EXCOMM/MILITARY full ASCII assets while extending validation to EVA/NERV, WH40K, HELLDIVERS, and JANUS.
- Forced active GUI logo rendering through a single fixed-width `Consolas` family with explicit no-wrap text styling to prevent crooked ASCII fallback rendering.
- Replaced interim WH40K and HELLDIVERS banners with the user-provided canonical gothic/eagle and Super Earth skull-style ASCII assets; JANUS was left unchanged.
- Preserved the WAR ROOM 2:6:2 body layout with no layout mutation; tall header ASCII is handled inside the logo box rather than by resizing the page structure.
- Added regression tests for canonical tokens, panel labels, ASCII dimensions, header rendering guarantees, and placeholder-logo prevention.
- Kept canonical token tests active and marked visual screenshot review as `MANUAL_REVIEW_REQUIRED` for this pass.

## 7.10.7 - Logo Rendering Audit and Repair

- Added theme graphic asset registry validation for active WAR ROOM logo assets.
- Added logo normalization utilities for BOM stripping, line-ending normalization, width/height measurement, and optional line padding.
- Repaired ARASAKA and EXCOMM/MILITARY header rendering around canonical full-size assets.
- Hardened header logo rendering with a fixed monospace font stack, no wrapping, preserved whitespace, and selectable text.
- Added theme and logo screenshot gallery export tooling for visual audit artifacts.
- Added visual regression coverage for logo registry validation, logo normalization, theme logo rendering, scrambled ASCII detection, and gallery paths.

## 7.10.6 - Integrity and Self-Audit Layer

- Added active tree manifest tooling with SHA256 hashes, file sizes, and modification timestamps while excluding archive, legacy, runtime, generated, cache, and log roots.
- Added active manifest verification with CLEAN, DRIFT, and UNKNOWN reporting plus approval mode for writing a new baseline.
- Integrated active manifest and integrity verification output into runtime bundles.
- Added GUI diagnostics integrity status and a command palette action for integrity verification.
- Added regression coverage for active manifests, integrity drift detection, runtime bundle integrity artifacts, and GUI integrity status.

## 7.10.5 - Operator Workflow Layer

- Added a Ctrl+K command palette overlay for runtime snapshots, provider status, latest verdict, diagnostics, runtime bundle export, verification, theme toggling, and decision trace viewing.
- Added runtime bundle export tooling with snapshot, provider report, latest trace, verification manifest, GUI screenshots, runtime log tails, and changelog excerpt.
- Added a decision trace viewer overlay with recent trace listing and proposal_id filtering.
- Added a header health badge sourced from the runtime snapshot health contract.
- Added operator workflow regression coverage for the command palette, runtime bundle export, decision trace viewer, and health badge.

## 7.10.4 - GUI Visual Runtime Verification

- Added hidden Flet GUI smoke tooling for startup validation.
- Added GUI screenshot capture tooling for initial WAR ROOM and diagnostics drawer states, with explicit MOCK mode for unit-only checks.
- Added visual invariant checks for the 2:6:2 layout, diagnostics overlay behavior, provider status block, active model list, and duplicate panel guards.
- Added GUI launch, screenshot export, and visual invariant regression tests.

## 7.10.3 - Operational Observability Layer

- Added runtime snapshot tooling with provider status, model state, render/layout guards, latest decision trace, latest runtime log, and verification manifest path.
- Added a decision trace reader that tolerates missing files and corrupt JSONL lines.
- Added a GUI diagnostics drawer exposed as an overlay so the main WAR ROOM layout proportions remain unchanged.
- Added observability regression tests for runtime snapshots, decision trace reads, and the diagnostics drawer.

## 7.10.2 - Local Verification Tooling

- Added `tools/run_tests.py` for pytest-free script test discovery, execution, PASS/FAIL summaries, and verification manifest export.
- Added optional pytest dev extra without adding pytest to runtime dependencies.
- Added `reports/verification_v7.10.2.json` manifest output with version, timestamp, Python executable, tests run, pass/fail, and durations.
- Added `tools/provider_status_report.py` for local provider/backend/endpoint/model/degraded-state reporting.

## 7.10.1 - Provider and Voting Hardening

- Consolidated provider resolution around a single Msty-first resolver, added endpoint validation metadata, and exposed model availability reports.
- Enforced closed proposal taxonomy, confidence thresholds, quorum filtering, and deterministic NO_CONSENSUS/ESCALATE classifier failure behavior.
- Added JSONL decision trace logging with proposal_id, taxonomy, votes, and final verdict.
- Extended the WAR ROOM status panel with provider models and Codex/dev runtime status while keeping the existing layout proportions.
- Added provider resolver, classifier failure, GUI repaint regression, and active compile coverage.

## 7.10.0 - Deterministic Arbiter Consensus

- Added spec-shaped voting fields for evidence quality, critical risk, Arbiter-assigned domain relevance, and validation errors.
- Reworked consensus resolution around deterministic majority, CAUTION, NO_CONSENSUS, and priority tie-break branches.
- Updated monolith prompts, vote parsing, mock runtime output, UI status colors, TTS mappings, runtime config, and focused consensus tests.
- Routed Bellator feed packet versions through the canonical system version.

## 7.9.5 - ACLED OAuth Auth Fix

- Migrated ACLED feed authentication to OAuth/access-token resolution with legacy API key compatibility gated behind explicit opt-in.

## 7.9.4 - Bellator Geospatial Relevance

- Added Bellator geospatial filtering, strategic region presets, and strategic relevance scoring for feed intelligence.

## 7.9.3 - Active Tree Compile Hygiene

- Added active-tree compile hygiene script excluding archive/runtime directories.

## 7.9.2 - Bellator Feed Health Diagnostics

- Added Bellator feed API key health validation and PowerShell setup diagnostics.

## 7.9.1 - Bellator Intelligence Diagnostics

- Added Bellator Intelligence diagnostics UI summary and anti-fabrication feed handling guard.

## 7.9.0 - Bellator Feed Intelligence Layer

- Added Bellator Feed Intelligence Layer with ACLED, NASA FIRMS, Cloudflare Radar, and URLHaus Phase 1 clients.

## 7.7.7 - War Room Refresh Cadence and Boot Phrase Variation

- Reduced automatic GUI page rebuild cadence so footer controls and the theme selector are no longer interrupted by aggressive background refresh.
- Added an interaction hold around the GUI theme dropdown so ambient/status polling does not steal focus while the user is selecting a theme.
- Added a theme-specific BIOS node phrase bank with 50+ possible boot phrases per visual family; runtime boot now selects deterministic seeded or randomized phrases while static previews remain stable.
- Added regression coverage for GUI refresh cadence and boot phrase variation.

## 7.7.6 - Original Compact Header Logo Redesign

- Replaced the previous EVA, WH40K, and HELLDIVERS compact GUI headers with stronger original ASCII marks.
- Kept all changes confined to GUI-only compact header assets; boot, BIOS, preview, export, provider, and War Room runtime behavior remain unchanged.

## 7.7.5 - Originalized Compact Header Marks

- Replaced the EVA, WH40K, and HELLDIVERS compact GUI header examples with original compact marks inspired by each theme's operational identity.
- Kept the same GUI-only asset paths and left all boot, BIOS, preview, and export logos unchanged.

## 7.7.4 - Expanded GUI Compact Header Logos

- Added dedicated GUI-only compact header logo assets for EVA/NERV/MAGI, WH40K/Cogitator, and HELLDIVERS/Managed Democracy.
- Extended the GUI compact logo registry so EVA and NERV share `eva_header.txt`, WH40K aliases resolve to `wh40k_header.txt`, and HELLDIVERS aliases resolve to `helldivers_header.txt`.
- Kept boot, BIOS, preview, and export flows on their full theme logo assets.
- Added alias regression coverage for EVA/NERV/MAGI, WH40K/WARHAMMER/COGITATOR, and HELLDIVERS/SUPER_EARTH/DEMOCRACY.

## 7.7.3 - GUI Compact Header Logos

- Added dedicated GUI-only compact header logo assets under `static/logos/gui/` for ARASAKA, MILITARY, and JANUS.
- Updated the Flet header to prefer dedicated GUI compact logos while preserving the existing derived compact fallback for themes without a dedicated asset.
- Kept boot, BIOS, preview, and export logos on the full `static/logos/*.txt` assets.
- Centered compact header logo content inside the existing logo box without resizing the header or changing War Room layout structure.
- Added regression coverage proving dedicated compact assets are selected, full boot logos are not used in the GUI header when a compact logo exists, and compact logos fit declared header constraints.

## 7.7.2 - Msty LLaMA.cpp Readiness Retry

- Added a short readiness retry window for `msty-llama-cpp` so temporary startup races do not immediately force Ollama fallback.
- `msty-llama-cpp` now reports intermediate `warming_up` probe entries and retries up to 3 times with a 2 second delay before declaring the endpoint unreachable.
- If the backend becomes ready during retry, the active backend remains `msty-llama-cpp`, fallback stays inactive, and diagnostics report `READY_AFTER_RETRY`.
- If retry fails, fallback remains transparent with reason `endpoint unreachable after readiness retry`.
- Provider verbose diagnostics and health verbose output now include readiness retry metadata.
- Cached model lists are still gated by live reachability; stale cache is not used as proof of readiness while a backend is offline or warming.
- Added readiness retry, warmup state, retry-before-fallback, and cache-safety regression tests.

## 7.7.1 - War Room Visual Polish

- Strengthened GUI visual hierarchy without changing layout: ARBITER verdict now has stronger border weight, larger verdict typography, more internal breathing room, and a theme-aware lifecycle banner.
- Improved proposal input ergonomics with clearer placeholder text, focused border/cursor colors, padding, monospace text styling, and the `CTRL+ENTER = Submit to Tribunal` hint.
- Added active monolith emphasis for thinking/analyzing/voting/synchronizing states via stronger borders, intensified pulse markers, brighter titles, distinct monolith glyphs, and monolith-specific idle phrases.
- Cleaned up the right-side status panel into Provider, Memory, Context, and Lifecycle sections while preserving diagnostic metadata.
- Made log display more compact for repeated health, vote, and verdict events while preserving tail behavior and severity colors.
- Added future lifecycle hook declarations for proposal received, vote received, consensus locked, and error cues without implementing audio.
- Added visual hierarchy, proposal ergonomics, monolith identity, status section, and lifecycle hook regression tests.

## 7.7.0 - War Room Operational Presence

- Added lightweight War Room activity pulses, tactical latency indicators, and idle activity text for monolith cards without changing the GUI layout structure.
- Added explicit GUI monolith activity states: `IDLE`, `THINKING`, `ANALYZING`, `VOTING`, `SYNCHRONIZING`, `ERROR`, and `OFFLINE`.
- Added a bounded tribunal timeline feed inside the existing logs panel for proposal ingestion, vote progress, ARBITER synchronization, ambient heartbeat events, and consensus lock-in.
- Enhanced verdict synthesis typing with cursor frames, deterministic test mode, slight pacing variance, and final `[CONSENSUS LOCKED]` state.
- Added theme-specific ambient messages for MILITARY, EVA/NERV, WH40K, HELLDIVERS, ARASAKA, and JANUS.
- Added `_ARBITER/logs/war_room_runtime.log` for GUI state transitions, proposal lifecycle events, ambient heartbeats, and UI refresh anomalies.
- Added regression coverage for the War Room state machine, verdict typing animation, idle pulses, ambient messages, and proposal lifecycle flow.

## 7.6.2 - Provider Model Cache

- Added a short-lived disk-backed provider model cache keyed by backend, endpoint, and API shape.
- Default model cache TTL is 120 seconds and can be overridden with `CONSENSUS_MODEL_CACHE_TTL` or runtime config.
- Added `--refresh-model-cache` to bypass cache, perform live model enumeration, and replace the cached entry.
- Provider status, model checks, health, GUI startup health, and runtime health now reuse cached model lists after confirming the endpoint is still reachable.
- Verbose diagnostics now show model cache hit/miss/refresh state, cache age, TTL, original enumeration latency, and current check latency.
- Cache safety rule: stale cache is never used as READY health truth when the backend endpoint is unreachable.
- Added model cache regression coverage for cache hits, refresh bypass, offline safety, health reuse, and backend/endpoint cache separation.

## 7.6.1 - Provider Resolution and Diagnostic Clarity

- Fixed backend resolution so explicit CLI/runtime backend selection is probed first, followed by `msty-local`, `msty-llama-cpp`, `ollama-direct`, then mock fallback if enabled.
- Promoted reachable Msty LLaMA.cpp service at `http://localhost:11454` ahead of Ollama direct fallback when Msty Local AI at `http://localhost:11964` is offline.
- Added transparent provider fallback metadata: requested backend/endpoint/status, resolved backend/endpoint, fallback activation, fallback reason, probe chain, API shape, and model source.
- Clarified Msty roles: `msty-claw` at `http://127.0.0.1:11964` is treated as a tool/orchestration bridge, while `msty-llama-cpp` at `http://localhost:11454` is the default local model inference runtime.
- Added model alias matching before declaring configured monolith models missing, including GGUF/path-style model names and normalized quantization suffixes.
- Added `--verbose` provider diagnostics for `--health`, `--provider-status`, and `--check-models`.
- Preserved the v7.5.3 BIOS/provider synchronization rule: BIOS consumes the central resolved provider object and performs no independent provider checks.
- Added regression coverage for backend override priority, fallback chain ordering, Msty LLaMA.cpp preference, and v7.6.1 provider consistency.

## 7.6.0 - AURELIUS Assistant Runtime

- Added the `assistant/` runtime layer for AURELIUS operator assistance without introducing any independent provider, model, or BIOS health checks.
- Added `assistant/aurelius_persona.yaml` to define AURELIUS as an operator assistant that can acknowledge requests and optionally route work through the existing CONSENSUS path.
- Added `voice/attenborough_tts_adapter.py` with configured-script, local `pyttsx3`, and dry-run manifest output modes. The adapter provides calm documentary-style pacing hooks and does not clone living-person voices.
- Added `voice/riko_adapter.py` for optional local push-to-talk/ASR input, with soft failure when no audio file or ASR endpoint is available.
- Added an AURELIUS Voice Loop toggle to the Flet War Room footer, wired to GUI state and runtime state without changing tribunal voting or provider resolution.
- Added active compile coverage for `assistant/` and `voice/`, plus runtime and GUI toggle regression tests.

## 7.5.3 - Boot Provider Resolution Consistency

- Removed independent provider/model probing from the BIOS boot renderer.
- Routed boot-demo, GUI boot, and normal interactive boot through the same resolved provider object used by provider status and model checks.
- Added regression coverage proving READY provider state renders `[OK]` in BIOS POST, degraded state does not survive through stale cache, and BIOS code has no independent Ollama/Msty fallback path.

## 7.5.2 - BIOS Logo Spacing Polish

- Added two renderer-level blank lines between the full BIOS logo block and BIOS header for all themes.
- Added BIOS formatting coverage to keep logo assets untouched while preserving clearer boot composition spacing.

## 7.5.1 - ASCII Logo Whitespace Preservation

- Fixed BIOS logo centering so ASCII assets keep their original leading whitespace instead of being stripped before rendering.
- Refined BIOS logo rendering to center each ASCII logo as a single preformatted block with outer padding only, preserving internal wordmark alignment.
- Centered the BIOS header block during runtime boot demos so the header no longer snaps to column zero after a centered logo.
- Verified the Arasaka logo asset remains in its supplied legacy shape and added regression coverage across all boot logo assets.
- Added tests to prevent logo loaders from using full-content strip/dedent/lstrip normalization.

## 7.5.0 - Persistent Memory and Doctrinal Reasoning Stack

- Added persistent session memory at `_ARBITER/memory/session_memory.json` and context index generation at `_ARBITER/memory/context_index.json`.
- Added keyword/tag/latest-decision context retrieval for prior proposals and decisions before monolith voting.
- Added doctrinal monolith profiles for RATIONALIS, AETERNUM, BELLATOR, and ARBITER under `monoliths/profiles/`.
- Added prompt assembly that combines proposal, monolith doctrine, selected model, retrieved memory context, and the existing parseable vote schema.
- Added GUI memory indicators for session memory, context retrieval, prior decisions used, and current session id.
- Added memory CLI commands: `--memory-status`, `--session-summary`, `--export-session`, and `--search-decisions`.
- Added regression tests for session memory, context retrieval, prompt assembly, monolith profiles, memory CLI, and GUI memory indicators.

## 7.4.9 - Msty Endpoint Diagnostics

- Clarified provider endpoint roles: Msty Local AI Service at `http://localhost:11964`, Ollama Direct at `http://127.0.0.1:11434`, and Msty LLaMA.cpp Service at `http://localhost:11454`.
- Updated provider priority so Msty Local AI Service remains the default CONSENSUS endpoint, Ollama Direct is the fallback, and LLaMA.cpp is only used when explicitly configured or selected.
- Added `--provider-diagnose` to probe known endpoints and report reachability plus `/api/tags` and `/v1/models` API shapes.
- Added optional `msty_llama_cpp_base_url` and `--msty-llama-cpp-base-url` for explicit lower-level backend selection.
- Added provider diagnostics regression coverage.

## 7.4.8 - BIOS POST Presentation Cleanup

- Shortened BIOS provider POST output to compact theme-specific runtime labels such as `MAGI Runtime`, `Corporate Runtime`, and `Cogitator Runtime`.
- Removed provider endpoint, backend, and model-count details from BIOS POST output; detailed provider data remains in CLI and GUI telemetry.
- Restored consistent block-centering for POST lines by centering trimmed POST entries as one fixed-width block.
- Added BIOS POST formatting coverage for compact runtime labels, endpoint suppression, centering, and GUI provider detail preservation.

## 7.4.6 - Dynamic BIOS Provider POST

- Replaced the hardcoded BIOS provider warning with a dynamic POST line sourced from the same provider health path used by `--provider-status` and `--health`.
- BIOS POST now reports provider READY as `[OK]`, DEGRADED as `[WARN]`, and OFFLINE as either fallback warning or provider error depending on fallback policy.
- Added provider boot context fields for active backend, endpoint, status, model count, and missing model count.
- Added deterministic BIOS provider status tests for ready, degraded, offline fallback, and offline strict paths.

## 7.4.5 - Per-Monolith Model Assignment CLI

- Added `--set-model MONOLITH MODEL` for persistent ARBITER, RATIONALIS, AETERNUM, and BELLATOR model assignment.
- Added `--show-model-config` to print the effective configured model per monolith.
- Kept `--set-all-models MODEL` for quick testing and bulk remap setup.
- Added validation for unknown monolith names and provider availability warnings when a selected model is not currently listed.
- Added regression coverage for per-monolith model assignment, model config display, unknown-monolith rejection, unavailable-model warnings, and `--check-models` success with configured available models.

## 7.4.4 - Ollama Direct Runtime Fallback

- Added active provider probing with Msty-first and Ollama-direct fallback precedence.
- Labeled reachable Ollama endpoints as `ollama-direct` in CLI, provider payloads, and GUI status output.
- Added default Ollama fallback endpoint `http://127.0.0.1:11434` while keeping Msty at `http://127.0.0.1:11964`.
- Added `use_available_model_fallback` for temporary degraded model remapping to the first available provider model.
- Added `--set-all-models MODEL` to persistently update ARBITER and tribunal monolith model overrides.
- Added Ollama-direct backend and model-remap regression tests.

## 7.4.3 - Safe Provider CLI Offline Handling

- Hardened provider model discovery so offline Msty/Ollama endpoints return structured OFFLINE payloads instead of leaking raw connection exceptions.
- Updated `--list-models`, `--provider-status`, and `--check-models` to print endpoint, model count, and offline guidance without a traceback.
- Normalized request connection, timeout, and request failures in the Ollama-compatible backend.
- Added offline provider CLI regression coverage using mocked connection failures.

## 7.4.2 - Arasaka Contrast Tokens

- Added contrast-safe theme text tokens for muted text, secondary text, panel labels, and panel values.
- Updated readiness and status panels to use readable panel text tokens instead of structural dark colors.
- Improved ARASAKA left-panel contrast so readiness labels and values remain visible on dark corporate panels.
- Added contrast-token tests covering ARASAKA readability and readiness row color binding.

## 7.4.1 - GUI Readiness Containment

- Compacted the left-column `TRIBUNAL READINESS` rows to short labels: SESSION, MEMORY, THEME, PROVIDER, LAST VERDICT, and LIFECYCLE.
- Made readiness rows scroll inside the bounded panel so long WH40K status values cannot render outside the border.
- Tightened readiness typography and spacing while preserving the expanding left-column layout.
- Added WH40K-focused readiness containment regression coverage.

## 7.4.0 - Msty Provider Hardening

- Added structured provider discovery for Msty/Ollama-compatible endpoints, including endpoint resolution, available models, latency, model count, missing required models, and ready/degraded/offline state.
- Added endpoint precedence: `MSTY_BASE_URL`, then `OLLAMA_BASE_URL`, then `_ARBITER/genesis_config.json` values.
- Added `mock_fallback_enabled` and `strict_provider_mode` runtime config options.
- Added CLI provider commands: `--provider-status`, `--list-models`, and `--check-models`.
- Hardened `MstyRuntime` fallback policy so missing/offline models use mock fallback when enabled and fail in strict mode.
- Updated GUI provider panel with endpoint, latency, available model count, missing models, and fallback state.
- Updated provider recheck to refresh model availability and mark monoliths degraded when required models are missing.
- Added Windows-safe unique temp file/retry behavior for decision history writes.
- Added provider discovery, model availability, fallback policy, and GUI provider status panel tests.

## 7.3.6 - GUI Hierarchy and Monolith Naming Doctrine

- Changed GUI monolith cards to lead with the selected theme's monolith name and show the canonical system ID underneath.
- Applied the naming hierarchy across EVA/NERV, WH40K, ARASAKA, JANUS, HELLDIVERS, MILITARY, and ARBITER fallback cards.
- Added tactical status color categories and state glyphs for ONLINE, THINKING, DEGRADED, OFFLINE, ERROR, and vote states.
- Added lifecycle to the tribunal readiness block and improved readiness row spacing/markers.
- Refined log severity color handling for INFO, WARN, ERROR, SUCCESS/OK, DECISION, and VOTE events.
- Added ambient GUI heartbeat text rotation without log spam.
- Added monolith naming, status color, and heartbeat regression tests.

## 7.3.5 - Live Deliberation Behavior

- Added GUI proposal lifecycle states: IDLE, PROPOSAL RECEIVED, MONOLITHS DELIBERATING, VOTES RECEIVED, ARBITER SYNTHESIZING, VERDICT ISSUED, and ERROR / DEGRADED.
- Added live monolith states so RATIONALIS, AETERNUM, and BELLATOR show THINKING during submission and then reveal vote, confidence, reasoning snippet, and response time.
- Added `ui/animations/typewriter.py` for deterministic async/sync synthesis text reveal.
- Animated GUI confidence display through a displayed-confidence state with theme-colored confidence levels.
- Updated verdict and status panels to show lifecycle state and degraded fallback messaging.
- Added `RECHECK PROVIDER` to refresh provider status, monolith availability, header telemetry, and status panel state.
- Kept degraded provider operation non-fatal with visible `PROVIDER DEGRADED - MOCK FALLBACK ACTIVE` messaging.
- Added tests for live deliberation states, typewriter behavior, and provider recheck/fallback.

## 7.3.4 - Fullscreen War Room Layout

- Added GUI window mode flags: `--fullscreen`, `--maximized`, and `--windowed`.
- Made maximized mode the default for every GUI theme family, with fullscreen/windowed behavior handled in shared Flet setup.
- Rebalanced the dashboard body into responsive 20/60/20 left/center/right regions instead of fixed narrow side columns.
- Reduced the compact header height and added `ACTIVE MODE: GUI WAR ROOM` to telemetry.
- Added a left-column `TRIBUNAL READINESS` block so the monolith column uses available vertical space.
- Split the center column into proposal and verdict regions with proportional expansion.
- Added window-mode and responsive-layout regression tests.

## 7.3.3 - GUI Footer and Decision Polish

- Reduced the GUI footer theme selector footprint with a dense fixed-width dropdown.
- Kept the GUI selector de-duplicated so the EVA/NERV family appears only as `MAGI Consensus Array`.
- Rendered recent decisions as individual rows with verdict-aware colors for faster scanning.
- Added regression coverage for compact selector sizing and verdict-colored recent decisions.

## 7.3.2 - GUI Theme Selector De-Duplication

- Added `get_gui_theme_options()` for GUI-facing visual theme families.
- Collapsed EVA/NERV into one GUI selector entry, `MAGI Consensus Array`, while keeping internal `nerv` compatibility for boot and preview commands.
- Updated the GUI theme switcher to show display names only and store canonical GUI family IDs internally.
- Routed `--gui --theme NERV` through the MAGI GUI family so boot and GUI runtime theme remain aligned.
- Added GUI theme selector tests covering duplicate removal, hidden aliases, NERV compatibility, MAGI styling, and boot-to-GUI alignment.

## 7.3.1 - GUI Layout Containment

- Bounded the Flet War Room header to a compact fixed-height region so the main dashboard is visible without scrolling past the logo.
- Switched the GUI header to compact logo rendering; full ASCII logos remain reserved for BIOS boot, static preview, and text exports.
- Reworked the GUI shell into fixed header, expanding main body, and fixed footer regions.
- Disabled page-level vertical scrolling by default and kept scrolling inside log/recent-decision content.
- Added `python main.py --gui --theme EVA --compact-header` compatibility for the compact header path, which is now the default.
- Added a GUI layout contract test for bounded header height, compact logo use, expanding body, internal log scrolling, and no default page scroll.

## 7.3.0 - Flet War Room GUI

- Added `python main.py --gui` to run the selected-theme BIOS boot and then launch the Flet War Room GUI.
- Added modular Flet GUI shell in `ui/flet_app.py` with components under `ui/components/`.
- Added GUI panels for header/status, monolith cards, proposal submission, verdict display, logs, recent decisions, and theme switching.
- Kept backend ownership outside components: GUI proposal submission routes through `Tribunal -> MstyRuntime -> VotingOrchestrator -> ConsensusEngine -> decision_history.json`.
- Added lightweight GUI status refresh for provider health, memory status, recent logs, recent decisions, and monolith availability.
- Added GUI export actions for decision history, current session logs, and opening the theme preview folder.
- Bound GUI theme state to the same boot-selected canonical theme, with live theme switching limited to UI state.
- Added Flet import, GUI theme binding, and GUI mock submission tests.
- Tuned BIOS boot presentation with tighter logo/header spacing, fixed-block MB memory checks, shorter provider warning text, theme-specific loading bar labels, staggered ONLINE timing, and runtime checksum/recalibration diagnostics.
- Refined the Flet War Room surface with a logo-plus-telemetry header, exact-width ASCII logo preservation, stronger monolith card hierarchy, terminal-styled buttons, confidence/vote breakdown in the verdict panel, and timestamped level-aware live logs.

## 7.2.6 - Centered BIOS Boot and Interactive Handoff

- Centered selected-theme logos in the animated BIOS boot renderer while keeping static logo assets unchanged.
- Added real build/version metadata to BIOS headers, plus real local date for non-WH40K themes.
- Changed memory test output from fixed kilobyte simulation to detected system memory in MB, preferring `psutil` when available and marking fallback memory clearly.
- Centered POST and tribunal initialization sections in boot output.
- Added console status coloring for `[OK]` and `ONLINE` lines, with `[WARN]` and `OFFLINE` shown in red when `colorama` is available.
- Added typewriter-style rendering for POST and tribunal status checks.
- Slowed boot/loading timing slightly and kept randomized loading speed reproducible with `--seed`.
- Added a non-blocking-in-automation user interaction prompt, `PRESS ENTER TO ENTER THE WAR ROOM`, before transferring control to the main Consensus interface.
- Routed normal interactive Consensus startup through the selected-theme BIOS boot renderer so boot visuals match the active theme.
- When no theme is supplied, boot resolves one random canonical theme and carries that same theme into the active runtime interface.

## 7.2.5 - Theme-Colored Logos and Loading Bars

- Colorized console boot logos by selected theme when `colorama` is available, with plain-text fallback.
- Updated Flet boot preparation so logo text uses theme color metadata while preserving monospace spacing.
- Replaced the generic boot loading bar with theme-specific loading styles, labels, stages, and bar formats.
- Added `--speed random` and `--seed` support for reproducible randomized boot/loading timing.
- Added `python main.py --loading-demo --theme THEME` for isolated loading animation checks.
- Kept text previews and exported preview snapshots free of ANSI color codes by default.
- Added tests for unique loading style IDs, theme-specific loading stages, seeded random timing, WH40K visual language, and plain-text exports.
- Replaced WH40K, HELLDIVERS, and MILITARY logo assets with the final supplied ASCII/UTF-8 silhouettes and added regression coverage for those shapes.
- Changed Helldivers to a blue/white command palette and moved Janus to a distinct violet-magenta palette so their logo colors do not overlap.

## 7.2.4 - BIOS Render Order and Logo De-Duplication

- Refactored BIOS boot generation so the selected theme logo renders once at the top before the BIOS header.
- Removed repeated logo rendering after tribunal initialization and before loading.
- Added `include_logo` and `include_loading` controls to `generate_bios_boot_lines(...)` for preview/export reuse.
- Updated static theme previews so `THEME BIOS SAMPLE` does not repeat the logo already shown at the top.
- Added theme-specific authority lines for EVA/NERV, ARASAKA, JANUS, WH40K, HELLDIVERS, and MILITARY BIOS headers.
- Added tests for logo order, logo de-duplication, preview sample de-duplication, and WH40K Imperial visible time.

## 7.2.3 - Theme-Scoped Preview and Boot Correction

- Removed global NERV/Arasaka samples from normal `--preview-theme` output.
- Normal previews now show only selected theme logo, metadata, labels, colors, `THEME BIOS SAMPLE`, and `THEME LOADING SAMPLE`.
- Kept the old NERV to Arasaka sequence only in `--export-legacy-visuals` as `LEGACY_REFERENCE_SEQUENCE`.
- Updated `--boot-demo --theme THEME` to use selected-theme BIOS headers, selected-theme display device labels, selected-theme logo, and selected-theme loading labels.
- Added regression tests for preview contamination and selected-theme boot samples.

## 7.2.2 - BIOS-Style Animated Boot

- Added `ui/animations/bios_boot.py` with console and Flet-ready BIOS boot renderers.
- Added `python main.py --boot-demo`, with `--theme` and `--speed fast|normal|slow` options.
- Added generated BIOS boot stages for memory testing, device detection, POST, tribunal initialization, NERV logo handoff, and Arasaka loading.
- Kept `--preview-theme` as a static visual inspection command; animated runtime boot now lives under `--boot-demo`.
- Added `tests/test_bios_boot.py` to verify boot content and provider-independent WARN behavior.
- Finalized logo mappings: EVA/NERV use `nerv_logo.txt`, ARASAKA uses `arasaka_logo.txt`, JANUS uses `janus_logo.txt`, WH40K uses `cogitator_logo.txt`, HELLDIVERS uses `helldivers_logo.txt`, and MILITARY uses `consensus_logo.txt`.
- Changed normal theme previews to show only the selected theme logo, selected theme BIOS sample, and selected theme loading sample.
- Limited the recovered NERV to Arasaka sequence to `--export-legacy-visuals` under `LEGACY_REFERENCE_SEQUENCE`.
- Added WH40K/Cogitator Imperial timestamp language using `0918015.M03` for visual output.

## 7.2.1 - Active Compile Boundary and Legacy Visual Recovery

- Added `python main.py --compile-active` for active modular source compilation without traversing `archive/`, `_ARBITER/Bot/`, generated caches, or legacy broken files.
- Added health-check coverage for active-source compilation while keeping Msty/Ollama provider degradation acceptable.
- Added text preview exports with `python main.py --preview-theme THEME --export-preview` under `_ARBITER/theme_previews/`.
- Added `python main.py --export-legacy-visuals` for recovered NERV, Arasaka, Janus, CONSENSUS, boot, and loading reference output.
- Recovered large legacy NERV, Arasaka, Janus Security Consortium, and CONSENSUS War Room ASCII logo assets in `static/logos/`.
- Restored legacy theme language for EXCOMM, MAGI, Imperial Gothic, Super Earth, Arasaka counterintelligence, and Janus dual-front identities.
- Restored the default global visual boot flow: NERV tactical BIOS / WAR ROOM INIT first, then Arasaka loading screen labeled `INITIALIZING CONSENSUS WAR ROOM`.
- Added active compile, theme completeness, static asset integrity, and legacy visual identity tests.

## 7.2.0 - Phase 3A Visual Audit and Root Cleanup

- Audited canonical themes: MILITARY, EVA, NERV, WH40K, HELLDIVERS, ARASAKA, and JANUS.
- Expanded theme metadata with canonical aliases, colors, font family, logo asset, boot profile, loading animation, panel/border style, and monolith display labels.
- Added dedicated boot/loading modules and boot profiles for tactical, MAGI/NERV, Imperial cogitator, Super Earth, Arasaka, and JANUS identities.
- Moved ASCII logos into `static/logos/`, including dedicated `static/logos/nerv_logo.txt`.
- Added `main.py --list-themes` and `main.py --preview-theme THEME_NAME`.
- Archived obsolete root files and historical root directories under `archive/` without deletion.
- Added `archive/ARCHIVE_MANIFEST.md` and `tests/test_root_hygiene.py`.

## 7.2.0 - Msty Runtime Layer

- Added `MstyRuntime` with isolated per-agent sessions, streaming facade, provider fallback, and token/latency telemetry hooks.
- Added canonical agent profiles for ARBITER, RATIONALIS, AETERNUM, BELLATOR, and AURELIUS.
- Routed tribunal voting through `VotingOrchestrator -> MstyRuntime -> vote parser -> ConsensusEngine`.
- Added AURELIUS operator scaffolding for Msty Claw style system state, proposal submission, memory query, workflow handoff, and response preparation.
- Added Knowledge Stack interfaces for source registration, source listing, and metadata-only retrieval.
- Added Msty runtime, agent profile, and voting-runtime integration tests.

## 7.1.0 - Modular Coherence Pass

- Split the Genesis runtime into dedicated `core`, `config`, `integrations`, `ui`, and `monoliths` modules.
- Preserved `consensus_war_room_genesis.py` as a compatibility launcher.
- Added canonical agent IDs for ARBITER, RATIONALIS, AETERNUM, BELLATOR, and AURELIUS.
- Added module health checks, unified memory scaffolding, and Msty integration boundaries.
- Added runtime smoke testing for proposal, vote, verdict, and decision-history persistence.
