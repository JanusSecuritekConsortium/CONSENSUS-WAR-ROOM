# Decision Explorer

Open **Decision Explorer** from the command palette, **INSPECT** in Live Deliberation, or **INSPECT RECORD** in the
Decision Trace Viewer. **SAVED RECORDS** opens that viewer when there is no current vote to inspect.

## Evidence and individual assessments

Each voter lane contains only sources cited by that voter's latest recorded assessment at the selected point.
Source buttons show the stored detail/quote and the citing voter. Selecting a source or voter brings its
public details into view; changing tabs returns to the top. The reading pane has a visible scrollbar. These are reported citations, not a fresh
verification of the source; source freshness/full archived passages are marked unavailable here. No URL, file,
private memory page or provider is opened by selecting a citation. Reported peer links identify their source and
target voter without inferring an unrecorded influence relationship.

Selecting a voter shows its reported model, stated confidence and public assessment parts. TALK uses the existing
individual conversation. SPEAK uses the exact existing live assessment key; archived live voice keys are disabled.
Arbiter is a deterministic rules layer, with the recorded final result in DECISION, rather than a fourth voter.

## Replay

FIRST, PREVIOUS, NEXT, the slider and each voter track select a completed assessment. FOLLOW LATEST resumes the
current live position. No timer or model is started. Earlier snapshots hide later evidence and final decisions;
future track cells say LATER. Empty or older records say when assessment history was not retained. Missing
confidence is unavailable, rather than zero. Invalid answers expose no assessment content or citation links.
Unavailable navigation is visibly dimmed. A new live session says when no assessments have completed,
while older archives separately report missing retained history. Source links show the latest selected assessments; older/superseded links can be inspected by stepping back.

## System and decision

SYSTEM shows each voter's recorded execution route → voter/model → Arbiter topology and current cached observations. These are not
new probes or proof of a connection/model load. Historical inspection omits runtime health; it cannot substitute
today's service state for the archived vote. OPEN SYSTEM CHECKS deliberately opens the existing diagnostics flow.

DECISION shows every retained Settled, Your Decision, Optional Suggestions and Before Reassessment item without
the compact panel's line limit. Reassessment steps appear only when recorded. It does not mark tasks complete,
edit the verdict or automatically rerun a proposal.

## Theme adaptation

All themes share the functions, with their own existing design tokens and monolith names:

| Theme | Presentation |
|---|---|
| EVA/NERV | MAGI Decision Circuit, amber/red/cyan, public assessment replay |
| Military | Intelligence Links and deliberation after-action review, tactical green/amber |
| Arasaka | Decision Audit and executive review, restrained red/black |
| WH40K | Cogitator Evidence Archive and Council Record, gold/ivory |
| Helldivers | Mission Evidence and Council Debrief, yellow/blue |
| Janus | Mirror Evidence and Dual-channel Review, magenta/mirrored identity |

The useful EVA carryovers are explicit state, measured request budgets, repair indicators, telemetry and clear
decision hierarchy. Their information belongs in every theme; EVA-specific Japanese lettering, warning flashes,
glow and sound remain tied to that theme and existing motion/sound preferences. The new inspector adds no motion.

Design inspiration: [EVA-UI Logic Flow](https://www.ff.bio/ui/evangelion/components/flow),
[Offset Strips](https://www.ff.bio/ui/evangelion/components/offset-strips) and
[System Map](https://www.ff.bio/ui/evangelion/components/system-map). This implementation uses native Flet controls;
it adds no React dependency or downloaded assets. Existing third-party notices remain applicable.
