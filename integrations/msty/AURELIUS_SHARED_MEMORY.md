# Aurelius shared memory

Telegram and mobile Aurelius share the native Msty Go Memory Bank pack
`aurelius-shared-persistent-memory`. The same pack is attached to both agents
and their existing conversations. Existing working briefs remain untouched.

The CONSENSUS MCP tools provide fresh recall, verified single-fact saves and
explicit single-fact forgetting. The helper `aurelius_memory.py` implements
these operations; it is not a background service and does not poll Telegram.

Ask Aurelius to remember a concise, non-secret fact or preference. It should
call `aurelius_memory_remember` and confirm only after `saved: true`. Before
answering memory questions it should call `aurelius_memory_recall` rather than
depend on its current transcript. Saved data survives chat and app restarts.

Writes are transactional and append native revisions, preserving unrelated
facts and packs. Native search indexes are updated with each save. Concurrent
writes on different keys do not overwrite one another. A correction replaces
the active value for its key but keeps revision history.

Forgetting removes a fact from active recall, not from historical revisions
or backups. Do not use this store for credentials or promise permanent erasure.
Shared facts are not shared complete transcripts, and do not automatically
combine active task state. Permission controls and existing report schedules
remain independent and unchanged.

Validation: remember a harmless unique detail on Telegram, then ask for it in
a fresh mobile chat without including the answer. Repeat in the other direction.
The model must actually use the memory tools; a prose acknowledgment alone is
not proof of a save. If an operation needs approval or fails, the fact has not
been successfully saved and Aurelius must report that honestly.

## Claude and Codex share it (10.3.0)

Since 30 Nov 2026 the owner's coding assistants use the same pack ("Share everything", health details included).
Claude Code and Codex each start this server as a memory-only connection:

    G:\CONSENSUS_SYSTEM\.venv\Scripts\python.exe G:\CONSENSUS_SYSTEM\integrations\mcp\consensus_mcp_server.py --only memory --origin claude

(`--origin codex` for Codex). It offers only `aurelius_memory_recall`, `aurelius_memory_remember` and
`aurelius_memory_forget` and refuses every other tool, and each save says "User-confirmed via claude" or "via
codex". Their standing instructions (kept on the PC, outside this repository) tell them to save lasting facts the
owner states, to look facts up before answering personal questions, and never to save credentials. Claude and
Codex run on Anthropic's and OpenAI's servers, so a fact they read is sent there; the owner accepted that.
To disconnect: `claude mcp remove aurelius-memory -s user` and `codex mcp remove aurelius_memory`.

## Private facts and Obsidian (10.4.0)

Health and financial facts are private: their key starts with `health.` or `financial.`, and anything that looks
like health or money is marked so even when nobody says it. Aurelius reads them as before. Claude's and Codex's
ordinary look-up hides them and says only how many matched; `aurelius_memory_recall_private` returns them and may be
used only after the owner says yes (Claude's settings ask the owner before every call; for Codex it is an
instruction). Saving a private fact needs no permission.

The memory is also readable in Obsidian. Every save rewrites two pages in the vault: `10 Personal/Shared Memory.md`
with the ordinary facts, and `10 Personal/Private/Health and Money.md` with the private ones. Do not edit them by
hand; tell Aurelius, Claude or Codex instead. `python -m integrations.msty.aurelius_memory obsidian` rewrites both,
and `... mark-private` marks existing facts (it reports counts only).

## Hermes connection (10.43.0)

`integrations/mcp/hermes_mcp_server.py` exposes the same CONSENSUS tool catalog
and memory store through a dedicated stdio entry point. Memory writes carry
the `hermes` origin. Ordinary recall hides private facts, as it does for Claude
and Codex; private recall requires explicit consent for the current question.
Personal-review tools remain restricted to local-model sessions.

## What AURELIUS sees in every chat (10.5.1)

Msty Go puts only two things from the attached pack into AURELIUS's prompt: the pack's `durable_summary` (cut at
1,200 characters) and its first 6 current facts. It also loads at most 32 facts of a pack, so its own memory screens
show no more than that; these tools read every fact. Every save therefore puts the facts needed in every chat first
(`ALWAYS_SHOWN` in `aurelius_memory.py`: name, reply language, response style, chat shortcuts, briefing preferences,
occupation), private facts last, and writes an index of the other topics into `durable_summary`. A look-up that
finds nothing, or more than 30 facts, also returns the topics there are. To change which facts are always shown,
edit `ALWAYS_SHOWN` and run `python -m integrations.msty.aurelius_memory arrange`.

## The guard against Msty Go's own saves (10.5.2)

The 32-fact limit is fixed in Msty Go's program and cannot be changed by a setting. It matters when Msty Go saves
this pack itself (its `save_conversation_memory` tool or "Save to memory" in a chat, both after the owner's
approval, or a tag edit): it rebuilds the pack keeping only the first 32 facts and cutting values at 400 characters.
These tools' own versions carry the reasons `remember:…`, `forget:…`, `arrange`, `repair` and `Shared memory
setup`; any other reason means Msty wrote it. Then the guard puts back every fact and full value from the last
version these tools wrote, keeps what Msty added, changed or marked as no longer current, and saves a `repair`
version. It runs at the next look-up, before the next save or forget, and at the start of the nightly learning run;
`python -m integrations.msty.aurelius_memory repair` runs it by hand.

## Privacy and corrections (10.6.0)

The saved briefing is added only to AURELIUS's own look-up, never to Claude's or Codex's. When the guard repairs
a save by Msty Go, a fact that looks like health, money or beliefs moves under its private key. The nightly
learning run lets the local model mark a learned fact private (`private`: health, financial or beliefs), marks
existing facts the word lists now recognise, and skips a learned fact that changed after the run read the memory,
so a correction made through Telegram, Claude or Codex in the meantime stays.

## Politics and beliefs (10.5.0)

Since 10.5.0 a third category, `beliefs.`, keeps political views and activity, religion and memberships (such as
a lodge or a party) private in the same way. Only facts that clearly state one are marked by themselves; work facts
about geopolitics stay ordinary. They appear on the same private page, which keeps its file name, under "Politics
and beliefs".

## Learning on its own (9.15.0)

Every night at 23:15 the Windows task `\CONSENSUS\Aurelius memory learning` runs
`python -m integrations.msty.memory_learning run`. It reads the owner's new
messages to both Aurelius agents (Telegram and mobile) from the local Msty Go
database, asks the local model for lasting facts (preferences, people, places,
ongoing matters, plans, decisions) and saves them to this same pack without an
approval step. Forwarded content, tool prompts and short replies are skipped;
passwords, codes, account and card numbers are refused. Since 10.4.0 health and money matters are kept, as
private facts.

Learned facts carry the note "Learned from a telegram chat"; facts the user
asked to keep still say "User-confirmed". After a run that learned something,
Aurelius sends one Telegram message listing the facts with a Forget button per
fact (buttons last 18 hours; asking Aurelius to forget works any time).
Where the last run stopped is kept in the private store
(`memory-learning.json`), so each message is read once. Try it without saving:
`python -m integrations.msty.memory_learning run --dry`.
