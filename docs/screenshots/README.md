# CONSENSUS War Room in pictures

These pictures show the War Room desktop app step by step: the menu themes, how a proposal goes to a vote,
and the other main screens.

Every picture uses **example data only**. The app ran from source with the mock backend, so no real model
answered and no real decision, name or personal detail appears. The example proposal is a made-up library
pilot. LIVE DELIBERATION marks such answers as `SIMULATION — mock assessments`.

To take the pictures again (it opens one window per picture for a few seconds):

```powershell
.venv\Scripts\python.exe tools\capture_doc_screenshots.py --all
```

`--check` builds every screen in memory without opening a window, and `--list` names the screens. Before
saving, the tool checks that no screen shows this PC's user name, computer name, home folder or an email
address.

Each picture shows one screen. Screens that open on top of the main screen (LIVE DELIBERATION, DIRECTORATE,
system checks, world map, talk, online voters, diagnostics and the command palette) are cut out on their own,
without the main screen around them.

## 1. The main screen in each theme

The same War Room in its seven menu themes. On the left are the three voters (RATIONALIS, AETERNUM and
BELLATOR) with their last vote. In the middle are the proposal box and the verdict. On the right are the
system status, the DIRECTORATE's latest report and the log. The bar at the bottom switches the theme and opens
the other screens with Ctrl+letter shortcuts.

### Military

![Main screen, military theme](theme-military.png)

### EVA

![Main screen, EVA theme](theme-eva.png)

### NERV

![Main screen, NERV theme](theme-nerv.png)

### WH40K

![Main screen, WH40K theme](theme-wh40k.png)

### Helldivers

![Main screen, Helldivers theme](theme-helldivers.png)

### Arasaka

![Main screen, Arasaka theme](theme-arasaka.png)

### Janus

![Main screen, Janus theme](theme-janus.png)

## 2. A decision, from proposal to verdict

**Writing a proposal.** The proposal goes in the box in the middle; a template can fill in the usual parts.
"Watch the deliberation" opens LIVE DELIBERATION as soon as the vote starts.

![Writing a proposal](vote-1-proposal.png)

**LIVE DELIBERATION during the vote.** The tribunal board at the top shows each voter's state: RATIONALIS has
already approved, AETERNUM is answering now and BELLATOR waits its turn. The countdown beside the board shows
how long AETERNUM's answer may still take before its backup model is asked. Each finished answer appears as a
card below the board.

![LIVE DELIBERATION during the vote](vote-2-deliberating.png)

**The same moment in a MAGI theme (EVA).** The board and the countdown follow the theme; in EVA and NERV the
countdown reads "活動限界まで" with its English meaning, "until activity limit", underneath.

![LIVE DELIBERATION in the EVA theme](vote-3-deliberating-magi.png)

**After the verdict.** All three voters have voted and the ARBITER's verdict stands in the middle of the board.

![LIVE DELIBERATION after the verdict](vote-4-board-verdict.png)

**The verdict on the main screen.** The verdict panel shows the ARBITER's decision, its confidence and the
reasons, with the conditions the voters set.

![The verdict on the main screen](vote-5-verdict.png)

**The verdict as a report.** The same verdict as a plain report ("cable") that can be copied or saved.

![The verdict as a report](vote-6-report.png)

## 3. Other screens

**Decision Explorer.** The evidence behind the latest verdict: each voter's assessment, the sources it used, a
replay of the vote and the system's state. Opened from the command palette or with **INSPECT** in LIVE
DELIBERATION. More in [DECISION_EXPLORER.md](../DECISION_EXPLORER.md).

![Decision Explorer](screen-decision-explorer.png)

Its **DECISION** tab shows the verdict and **ARBITER RULE FLOW**: ARBITER's seven fixed checks in order, which ones
the vote passed, the one that decided it and the ones never reached, read from the recorded result.

![ARBITER rule flow](screen-decision-rule-flow.png)

**DIRECTORATE (Ctrl+P).** The roll of decision reports, newest last, with search, copy and export.

![DIRECTORATE](screen-directorate.png)

**System checks.** The start-up checks of configuration, models, memory, AURELIUS and the scheduled jobs.
Opened from Diagnostics.

![System checks](screen-system-checks.png)

**World map (Ctrl+M).** BELLATOR's world map: feed events (x) and news events (+ * #) by severity, the
strategic regions, and the strongest events listed underneath. The events shown here are examples.

![World map](screen-world-map.png)

**TALK TO A MONOLITH.** A conversation with one voter outside a vote. Each answer can be read aloud with SPEAK.

![TALK TO A MONOLITH](screen-talk.png)

**Online voters (Ctrl+O).** Which online model each voter uses instead of its local model, whether it is
ready, and a TEST button. The choices shown are an example line-up.

![Online voters](screen-online-voters.png)

**Diagnostics (Ctrl+D).** The model server, the models in use, the last verdict and exports, the voice and
the data sources, at a glance.

![Diagnostics](screen-diagnostics.png)

**Command palette (Ctrl+K).** Every command in one place, chosen with the mouse or the arrow keys.

![Command palette](screen-command-palette.png)
