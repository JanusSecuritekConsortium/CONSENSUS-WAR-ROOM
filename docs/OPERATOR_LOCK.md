# Operator lock: profiles and a PIN before boot

CONSENSUS can ask who is starting it before the boot sequence runs. Each person
has a named profile with their own PIN. Proposals and decisions record the name
of whoever was signed in.

The lock is **off until the first profile is created**. With no profiles,
CONSENSUS starts exactly as before.

## Switching it on

1. Run `tools\launchers\manage_users.cmd` (or `CONSENSUS.exe --users`).
2. Choose **1 Add profile**, type a name and a PIN twice. The PIN is not shown
   while typing. The first profile becomes the **owner**.
3. From the next start, the boot window shows `IDENTITY CHECK` and asks for the
   PIN before anything else appears.

Later changes in the same menu (add people, change a PIN, remove a profile,
Windows Hello on or off) need an owner's PIN first.

## What a PIN must look like

4 to 64 characters; letters and symbols are allowed, so a passphrase works. One
character repeated (`1111`) is refused.

## Wrong PINs

Three wrong PINs for a profile start a wait of 5 seconds, which doubles with each
further wrong PIN up to 5 minutes. The wait is stored with the profile, so
closing and reopening CONSENSUS does not clear it. A correct PIN resets it.

## Profiles for the phone page only (PC check off)

The profiles can serve the phone page (docs/PHONE_ACCESS.md) without the check
at the PC. In the menu, an owner chooses **5 PC check on/off**. With the check
off, `CONSENSUS.exe`, the command line and the local API open straight away on this PC, signed in as nobody (as
before any profile existed, so `submitted_by` stays empty), while the phone page
still asks for a profile and PIN. The menu shows whether the check is on. The
setting is stored as `"pc_check": false` in `_ARBITER/users.json`; a file without
it keeps the check on. Choose 5 again to switch it back on.

## The command line and the local API (since 10.50.0)

Both follow the same switch as `CONSENSUS.exe`: they ask when profiles exist and
the PC check is on.

- **Command line** (`python consensus_war_room_genesis.py`): asks before a vote,
  the window (`--gui`), the API (`--api`), reading saved decisions
  (`--search-decisions`, `--session-summary`, `--export-session`,
  `--pending-outcomes`, `--track-record`), recording an outcome, importing the old
  history or changing settings. Health and provider checks, `--memory-status`,
  `--show-model-config`, source compilation, theme previews and demos do not ask.
- **Local API** (`--api`): asks once, in its own window, when it starts. While it
  runs, any program on this PC can use it without a PIN, as Msty does. Its votes
  record the person who unlocked it.

### Unattended votes: the vote key

A scheduled vote, such as the night vote, has nobody to type a PIN. It uses a
**vote key** instead. Without one it is refused at once.

1. In the profile menu, an owner chooses **6 New vote key**. The key is saved in
   `_ARBITER/vote_key.txt`, which is not published; the profiles keep only its
   digest.
2. Add this to the scheduled command:
   `--vote-key-file "G:\CONSENSUS_SYSTEM\_ARBITER\vote_key.txt"`

The key opens a command-line vote and nothing else: not the window, the API,
saved decisions or settings. Such a vote records `submitted_by` as
"Unattended vote". Choosing 6 again makes a new key and the old one stops working.
Whoever can read the file can start a vote with it. With the PC check off the key
is not needed, and giving it does no harm.

## Windows Hello (fingerprint, face or the Windows PIN)

An owner can switch Windows Hello on for a profile. At start, Windows then shows
its own prompt; if it confirms, no CONSENSUS PIN is asked. If it is cancelled or
fails, CONSENSUS asks for the PIN as usual.

Windows Hello confirms **whoever is signed in to Windows on this PC**, not a
particular CONSENSUS profile. Switch it on only for the person who owns that
Windows account. Windows performs the check; CONSENSUS never sees a fingerprint.
On a PC without Windows Hello set up, the PIN is asked.

## Roles

- **owner**: may manage profiles. The last owner cannot be removed while other
  profiles exist.
- **operator**: may use CONSENSUS.

Inside the War Room both roles can currently do the same things. The role is
recorded so that limits can be added later.

## What is recorded

- Each proposal in `reports/proposal_history.jsonl` has `submitted_by`.
- Each decision in the system log has `submitted_by`.
- Both are empty (`null`) while the lock is off.

## What this does and does not protect

Profiles live in `_ARBITER/users.json` in the project folder, which is not
published to GitHub. `CONSENSUS.exe` in the project's `dist` folder uses that same
file, so the desktop lock and the phone page (docs/PHONE_ACCESS.md) know the same
people. A copy of `CONSENSUS.exe` placed anywhere else keeps its own
`_ARBITER\users.json` beside it. A PIN
is never stored: the file holds a salted scrypt digest, so reading it does not
reveal the PIN.

This is a **door lock for the application**. It does not encrypt anything:
decision records, logs and settings on the drive stay readable in File Explorer,
and someone with access to the files can delete `_ARBITER/users.json` to switch
the lock off. To protect the data if the drive is lost, encrypt the drive (for
example with BitLocker).

The lock covers `CONSENSUS.exe`, `consensus_launcher.py`, the command line and the
start of the local API. It does not cover votes asked for through MCP (Claude,
Codex) or the guest door, which has its own password.

While a profile is being changed (a PIN checked, a profile added), a small
`_ARBITER/users.json.lock` file exists for a fraction of a second, so the phone
page and the profile menu never change the file at the same moment (since
10.12.4). One left behind by a program that stopped is cleared after 30 seconds.

## Forgotten PIN

Another owner can set a new PIN in the menu. If the only owner forgot theirs,
delete `_ARBITER/users.json` and create the profiles again.
