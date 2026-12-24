# CONSENSUS MCP

Shared local MCP server for CONSENSUS tools and AURELIUS memory. MCP clients use
the same server entry point and underlying stores.

## MstyClaw Registration

Name:

```text
CONSENSUS MCP
```

Transport:

```text
Local command
```

Command:

```text
G:\CONSENSUS_SYSTEM\.venv\Scripts\python.exe
```

Arguments:

```text
G:\CONSENSUS_SYSTEM\integrations\mcp\consensus_mcp_server.py
```

Fallback launcher:

```text
G:\CONSENSUS_SYSTEM\integrations\mcp\run_consensus_mcp.bat
```

For Claude Code and Codex, the same server runs as a memory-only connection (10.3.0): add
`--only memory --origin claude` (or `codex`). It then offers just the four AURELIUS shared-memory tools and
labels every save with that assistant's name (integrations/msty/AURELIUS_SHARED_MEMORY.md).

### Lumo

Lumo Desktop: Customize > Connectors > Add MCP server, transport "Local (command)", the same Python command and this one
argument:

```text
G:\CONSENSUS_SYSTEM\integrations\mcp\lumo_mcp_server.py
```

Lumo runs on Proton's servers and approves tool calls by itself by default, so this entry point offers only reading
tools (`LUMO_TOOLS`), hides private facts and cannot save, send or start anything. Setting `aurelius_memory_recall`,
`vault_search` and `vault_read` to "Ask human" in the connector's Functions tab shows each look-up first.

### Searching the vault

`vault_search` and `vault_read` cover the vault's `20 Projects`, `30 Areas`, `50 Agents` and `60 Journal` folders.
`CONSENSUS_VAULT_FOLDERS` adds folders for one connection, separated by semicolons, for example
`40 Sources/MstyWiki`. The private pages listed in `core/knowledge/vault_search.py` (`NEVER`) and notes with
`sensitivity: sensitive` stay closed whatever it says, and private-looking paragraphs are left out.

### Hermes

Use the same Python command with this argument:

```text
G:\CONSENSUS_SYSTEM\integrations\mcp\hermes_mcp_server.py
```

This dedicated entry point shares the full CONSENSUS catalog and underlying
stores. It fixes memory writes to the `hermes` origin and hides private facts
from ordinary memory recall, since Hermes may use a cloud provider. Private
recall requires the owner's explicit consent for that question. Tools marked
for local-model use, such as personal reviews, must not be used by a cloud model.
The entry point does not copy memories or run a second backend implementation.

Hermes configuration (use actual local paths for your checkout):

```yaml
mcp_servers:
  consensus:
    command: G:\CONSENSUS_SYSTEM\.venv\Scripts\python.exe
    args:
      - G:\CONSENSUS_SYSTEM\integrations\mcp\hermes_mcp_server.py
    connect_timeout: 30
    timeout: 120
```

New sessions discover the connection after Hermes reloads its configuration.

The full connection includes tools that save memory, start tribunal work, record outcomes,
and perform explicit user-command actions. Publishing a briefing can send a message;
follow that tool's restrictions. Tool descriptions and annotations identify these effects.
Use `--only memory` or a comma-separated list of tool names to restrict a connection.
Cloud assistants must use their configured cloud origin and obtain the owner's consent
before private-memory recall. Ordinary recall on those origins hides private facts.

## Diagnostics

The stdio server writes JSONL diagnostics to:

```text
G:\CONSENSUS_SYSTEM\logs\consensus_mcp.log
```

Set `CONSENSUS_MCP_LOG` to override the path. The log records process startup, MCP `initialize`, `tools/list`, `resources/list`, `prompts/list`, and `tools/call` start/end/error events. It never writes diagnostics to stdout because stdout is reserved for JSON-RPC.

Tool and internal exception diagnostics record the exception type, without copying
the exception's contents into the log. Tool failures still return their explanation
to the requesting client in an MCP result with `isError: true`.

The stdio transport distinguishes malformed JSON (`-32700`), invalid request envelopes
(`-32600`), unknown methods (`-32601`), invalid call parameters or unavailable tools
(`-32602`), and unexpected internal errors (`-32603`). Invalid input does not stop
the connection. Notifications produce no reply and cannot invoke tools; tool calls
require a request id. Omitted tool arguments default to an empty object, while
explicit non-object arguments are rejected before invoking a handler.

## Tools

- `consensus_status`
- `aurelius_status`
- `aurelius_recent_logs`
- `msty_models`
- `msty_health`
- `consensus_tree`
- `read_project_file`
- `search_project_text`

### Tribunal

The tribunal is CONSENSUS, not AURELIUS; these tools only relay questions and results.

- `tribunal_deliberate` puts a decision question to the tribunal and returns a ticket at once. One deliberation
  runs at a time, in its own process, because the voters share one GPU. On local 33-34B models a full
  deliberation can take an hour. Unfilled templates (two or more `[FIELD]` blanks) are refused, and so is a
  start when the largest voter model would not fit in free RAM and graphics memory (`not_started`, with the reason).
- `tribunal_verdict` reads a ticket: queued, running (with elapsed minutes), finished with the verdict and each
  vote, or failed.
- `tribunal_track_record` lists recent real decisions with their outcomes, verdicts a week old still awaiting an
  outcome, and each member's record. Read-only.
- `tribunal_record_outcome` records whether a verdict was followed and whether it turned out good, mixed or bad.
  It writes only the local outcome store.

Job records are kept in the git-ignored `_ARBITER/memory/tribunal_jobs` folder.

Before a first live deliberation on a machine, check that every voter's model loads:

```powershell
G:\CONSENSUS_SYSTEM\.venv\Scripts\python.exe -m integrations.mcp.voter_check
```

It loads RATIONALIS, AETERNUM, BELLATOR and the base model one at a time. For each it reports ready, with the
time to the first answer and the speed, or the model server's error. A llama.cpp update can refuse files converted
for an older version. It starts no deliberation, and it refuses to run while a deliberation is running.

To check the ARBITER and AURELIUS voices' files (voice models, the voice conversion Python, ffmpeg):

```powershell
G:\CONSENSUS_SYSTEM\.venv\Scripts\python.exe -m voice.voice_check
```

It makes no sound and sends nothing. It warns when a voice file is inside `archive/`, which a clean-up could
remove. The health check runs the same check; missing voice files mark it degraded, not failed. Paths in
`voice/voice_config.json` are relative to the checkout, or start with `{drive}/` for the portable SSD.

## Self-Test

```powershell
G:\CONSENSUS_SYSTEM\.venv\Scripts\python.exe G:\CONSENSUS_SYSTEM\integrations\mcp\test_consensus_mcp.py
```
