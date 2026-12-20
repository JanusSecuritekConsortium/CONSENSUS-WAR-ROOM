"""Theme-native decision inspection: evidence, manual replay and public result details."""
from __future__ import annotations

import flet as ft

from config.names import TRIBUNAL_AGENT_IDS
from core.voting.rule_flow import DECIDED, NONE_FOUND, PASSED, SKIPPED, WAIVED, rule_flow
from ui.decision_inspection import decision_summary, snapshot
from ui.deliberation import node_title, voice_controls
from ui.components.deliberation_style import style_for, stripe_strip, JANUS_COLD

TITLES = {"eva": ("MAGI DECISION CIRCUIT", "PUBLIC ASSESSMENT REPLAY"),
          "nerv": ("MAGI DECISION CIRCUIT", "PUBLIC ASSESSMENT REPLAY"),
          "military": ("INTELLIGENCE LINKS", "DELIBERATION AFTER-ACTION REVIEW"),
          "arasaka": ("DECISION AUDIT", "EXECUTIVE REVIEW"),
          "wh40k": ("COGITATOR EVIDENCE ARCHIVE", "COUNCIL RECORD"),
          "helldivers": ("MISSION EVIDENCE", "COUNCIL DEBRIEF"),
          "janus": ("MIRROR EVIDENCE", "DUAL-CHANNEL REVIEW")}
TABS = ("EVIDENCE", "REPLAY", "SYSTEM", "DECISION")


def build_explorer(theme, records, *, proposal="", result=None, index=-1, selection="", tab="EVIDENCE",
                   historical=False, observations=None, on_seek=None, on_select=None, on_tab=None,
                   on_close=None, on_history=None, on_checks=None, on_talk=None, on_speak=None, on_stop=None, voice_status=None):
    view = snapshot(records, index)
    summary = decision_summary(result)
    muted = theme.secondary_text or theme.text_color
    title, subtitle = TITLES.get(theme.key, ("EVIDENCE REVIEW", "DECISION INSPECTION"))
    skin = style_for(theme)

    def label(value, color=None, size=12, bold=False, **kwargs):
        return ft.Text(str(value), color=color or theme.text_color, size=size, font_family=theme.font_family,
                       weight=ft.FontWeight.BOLD if bold else None, selectable=True, **kwargs)

    def button(value, action, *, selected=False, disabled=False, data=None):
        return ft.OutlinedButton(value, on_click=action, disabled=disabled,
            style=ft.ButtonStyle(
                color={ft.ControlState.DISABLED: ft.Colors.with_opacity(0.45, muted),
                       ft.ControlState.DEFAULT: theme.primary_color if selected else theme.text_color},
                side={ft.ControlState.DISABLED: ft.BorderSide(1, ft.Colors.with_opacity(0.3, muted)),
                      ft.ControlState.DEFAULT: ft.BorderSide(2 if selected else 1, theme.primary_color if selected else muted)},
                shape=ft.RoundedRectangleBorder(radius=0)), data=data)

    def box(controls, *, data=None, accent=None, key=None):
        return ft.Container(ft.Column(controls, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
                            padding=14, bgcolor=theme.background_color,
                            border=ft.border.only(left=ft.BorderSide(3, accent or theme.primary_color)), data=data, key=key)

    def rule_flow_box(flow):
        """ARBITER RULE FLOW (MAGI idea 8, owner 19 Dec 2026): the fixed checks in order, from the recorded branch."""
        heading = label("ARBITER RULE FLOW", theme.primary_color, 13, True)
        if flow is None:
            return box([heading, label("This record does not say which rule decided.", muted, 11)],
                       data={"role": "explorer_rule_flow", "decided": ""})
        chips = []
        for stage in flow["stages"]:
            state = stage["state"]
            colour = theme.accent_color if state == DECIDED else theme.primary_color if state == PASSED else muted
            mark = {PASSED: "✓ ", DECIDED: "▶ ", SKIPPED: "– ", WAIVED: "~ ", NONE_FOUND: "✗ "}.get(state, "")
            after = {SKIPPED: " (skipped)", WAIVED: " (waived)", NONE_FOUND: " (none)"}.get(state, "")
            tooltip = {SKIPPED: "Not checked: a denial skips this check",
                       WAIVED: "Waived: the evidence gate does not apply to this low-stakes approval",
                       NONE_FOUND: "No majority: the vote went to the tie-break"}.get(state, stage["asks"])
            chips.append(ft.Container(
                label(mark + stage["title"] + after, colour, 11, state == DECIDED),
                padding=ft.padding.symmetric(horizontal=8, vertical=4),
                border=ft.border.all(2 if state == DECIDED else 1, colour),
                opacity=1.0 if state != "not_reached" else 0.45,
                tooltip=tooltip,
                data={"role": "explorer_rule_stage", "stage": stage["key"], "state": state}))
        decided = next(stage for stage in flow["stages"] if stage["state"] == DECIDED)
        notes = [label(flow["note"], muted, 11, data={"role": "explorer_rule_note"})] if flow.get("note") else []
        return box([heading,
                    ft.Row(chips, wrap=True, spacing=6, run_spacing=6),
                    label(f"Decided at {decided['title']}: {flow['words']}.", theme.text_color, 12),
                    *notes,
                    label("Checks after it were not reached. Read from the recorded result; nothing is recomputed.", muted, 11)],
                   data={"role": "explorer_rule_flow", "decided": flow["decided"]}, accent=theme.accent_color)

    def choose(value):
        return lambda _: on_select(value) if on_select else None

    def seek(value):
        return lambda _: on_seek(value) if on_seek else None

    def ballot(record):
        value = record["vote"] or "UNRECORDED"
        confidence = record.get("confidence")
        return value + (f" · stated confidence {confidence:.0%}" if confidence is not None else " · confidence unavailable")

    def parts(record):
        controls = [label(node_title(theme, record["agent_id"]), theme.primary_color, 16, True),
                    label(ballot(record), theme.accent_color),
                    label(f"Round {record['round']} · {record['phase']} · {record['timestamp'] or 'time unavailable'}", muted, 11),
                    label("Reported model: " + (record["model"] or "unavailable"), muted, 11)]
        for part in record["parts"]:
            heading = part["kind"].replace("_", " ").upper()
            if part["kind"] == "peer":
                heading += " · " + " ".join(x for x in (part.get("stance", "").upper(), part.get("peer", "")) if x)
            controls.extend([label(heading, theme.primary_color, 10, True),
                             label(part["text"])])
            if part.get("source"):
                controls.append(label("Cited source: " + part["source"], muted, 11))
            if part.get("quote") and part["quote"] != part["text"]:
                controls.append(label("Reported quote: " + part["quote"], muted))
        actions = []
        if on_talk:
            actions.append(button("TALK TO " + record["agent_id"], lambda _: on_talk(record["agent_id"])))
        if on_speak and record["valid"] and record["record_id"]:
            actions.append(voice_controls(theme, record["record_id"],
                                          (voice_status or {}).get(record["record_id"]), on_speak, on_stop))
        if actions:
            controls.append(ft.Row(actions, wrap=True))
        return box(controls, data={"role": "explorer_assessment", "agent": record["agent_id"], "index": record["index"]}, key="explorer_selection")

    body = []
    if any(r["simulation"] for r in records):
        body.append(label("SIMULATION · RECORDED MOCK ASSESSMENTS", theme.warning_color, 12, True))
    body.append(label(proposal or ("Proposal text was not retained in this record." if historical else "No proposal in this session."), size=15))
    if tab == "EVIDENCE":
        body += [label("PROPOSAL → CITED SOURCES → VOTERS → ARBITER", theme.primary_color, 11, True),
                 label("Links show citations reported by each voter. Select a source or voter to inspect the recorded text.", muted, 11)]
        for agent in TRIBUNAL_AGENT_IDS:
            record = view["latest"].get(agent)
            source_buttons = []
            if record:
                for source, citations in view["sources"].items():
                    if any(c["agent"] == agent for c in citations):
                        source_buttons.append(button(source, choose("source:" + source),
                            selected=selection == "source:" + source,
                            data={"role": "explorer_source", "source": source, "agent": agent}))
            lane = [ft.Column(source_buttons or [label("No cited source recorded", muted, 11)], width=250),
                    label("→" if source_buttons else "·", theme.accent_color, 20),
                    button(agent + " · " + (record["vote"] if record else "NOT YET RECORDED"), choose("agent:" + agent),
                           selected=selection == "agent:" + agent, disabled=record is None,
                           data={"role": "explorer_voter", "agent": agent})]
            body.append(box([ft.Row(lane, spacing=14, wrap=True)], data={"role": "explorer_lane", "agent": agent}))
            for part in record["parts"] if record else []:
                peer = part.get("peer", "").upper()
                if part["kind"] == "peer" and peer in TRIBUNAL_AGENT_IDS:
                    body.append(button(f"{agent} reports: {part.get('stance') or 'response to'} {peer}",
                                       choose("agent:" + peer), disabled=peer not in view["latest"],
                                       data={"role": "explorer_peer_link", "from": agent, "to": peer}))
        body.append(button("ARBITER · " + (summary["verdict"] if view["at_latest"] and summary["verdict"] else "FINAL VERDICT NOT YET AVAILABLE"),
                           lambda _: on_tab("DECISION") if on_tab else None,
                           data={"role": "explorer_arbiter"}))
        body.append(label(f"Latest valid recorded votes: {view['answered']}/3 · largest agreeing group: {view['agreement']}", muted, 11))
        if selection.startswith("source:") and selection[7:] in view["sources"]:
            source = selection[7:]
            details = [label(source, theme.accent_color, 15, True),
                       label("Source freshness and full archived passage are unavailable here. Quotes below were reported by voters.", muted, 11)]
            for citation in view["sources"][source]:
                details += [label(citation["agent"], theme.primary_color, 11, True), label(citation["text"])]
                if citation.get("quote") and citation["quote"] != citation["text"]:
                    details.append(label(citation["quote"], muted))
            body.append(box(details, data={"role": "explorer_source_detail", "source": source}, key="explorer_selection"))
        else:
            agent = selection[6:] if selection.startswith("agent:") else (records[view["index"]]["agent_id"] if records else "")
            if agent in view["latest"]:
                body.append(parts(view["latest"][agent]))
    elif tab == "REPLAY":
        body += [label("RECORDED ASSESSMENTS", theme.primary_color, 13, True),
                 label("Step or scrub through completed assessments. Replay reads this record and makes no model requests.", muted, 11)]
        for agent in TRIBUNAL_AGENT_IDS:
            row = [label(agent, theme.primary_color, 12, True, width=120)]
            for record in records:
                if record["agent_id"] != agent:
                    continue
                active = record["index"] == view["index"]
                value = (record["vote"] if record["index"] <= view["index"] else "LATER")
                row.append(button(f"R{record['round']} {record['phase']} · {value}", seek(record["index"]), selected=active,
                                  data={"role": "explorer_replay_cell", "index": record["index"], "agent": agent}))
            body.append(ft.Row(row, scroll=ft.ScrollMode.AUTO, spacing=8))
        for change in view["changes"]:
            body.append(box([label(f"{change['agent']}: {change['before']} → {change['after']}", theme.warning_color, 13, True),
                             label(change["reason"] or "No change explanation was retained.")],
                            data={"role": "explorer_vote_change", "index": change["index"]}))
        if records:
            body.append(parts(records[view["index"]]))
    elif tab == "SYSTEM":
        body += [label("RECORDED ROUTES / CACHED OBSERVATIONS", theme.primary_color, 13, True),
                 label("Each voter's recorded route and model, alongside cached service checks. Memory and speech are separate services.", muted, 11)]
        if historical:
            body.append(label("This historical record does not preserve runtime service health.", theme.warning_color))
        for agent in TRIBUNAL_AGENT_IDS:
            record = view["latest"].get(agent)
            route = record["backend"] or "Route not retained" if record else "No recorded route"
            voter = button(agent + " · " + (record["model"] or "model unavailable" if record else "no recorded model"),
                           choose("agent:" + agent), disabled=record is None,
                           data={"role": "explorer_system_voter", "agent": agent})
            voter.expand = True
            # Keep each arrow beside its destination; unconstrained route boxes used to consume the entire row.
            body.append(box([ft.ResponsiveRow([
                ft.Container(label(route, theme.accent_color, 12, True), col={"xs": 12, "md": 3}),
                ft.Container(ft.Row([label("→", theme.accent_color, 20), voter], spacing=10),
                             col={"xs": 12, "md": 6}),
                ft.Container(ft.Row([label("→", theme.accent_color, 20),
                                     label("ARBITER RULES", theme.primary_color, 12, True)], spacing=10),
                             col={"xs": 12, "md": 3}),
            ], spacing=14, run_spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)],
                data={"role": "explorer_topology", "agent": agent}))
        for service, value in (observations or {}).items() if not historical else []:
            body.append(box([label(service, theme.primary_color, 11, True), label(value)],
                            data={"role": "explorer_service", "service": service}))
        if on_checks and not historical:
            body.append(button("OPEN SYSTEM CHECKS", on_checks, data={"role": "explorer_checks"}))
        if selection.startswith("agent:") and selection[6:] in view["latest"]:
            body.append(parts(view["latest"][selection[6:]]))
    else:
        if not view["at_latest"]:
            body.append(label("Return to the latest assessment to inspect the final decision.", theme.warning_color))
        elif not summary["verdict"]:
            body.append(label("No final decision is recorded yet.", theme.warning_color))
        else:
            body.append(box([label("ARBITER · " + summary["verdict"], theme.primary_color, 24, True),
                             label(summary["reason"] or "No summary was retained.")], data={"role": "explorer_final"}))
            body.append(rule_flow_box(rule_flow(summary["terminal_branch"], summary["verdict"],
                                                summary["review_triggers"])))
            for key, heading in (("settled", "SETTLED"), ("decide", "YOUR DECISION"),
                                 ("next_steps", "BEFORE REASSESSMENT"), ("suggestions", "OPTIONAL SUGGESTIONS")):
                body.append(box([label(f"{heading} · {len(summary[key])}", theme.primary_color, 13, True),
                                 *[label("• " + item) for item in summary[key]],
                                 *([] if summary[key] else [label("No items retained in this record.", muted, 11)])],
                                data={"role": "explorer_decision_section", "kind": key}))
    if not records:
        body.insert(0, label("No assessment history was retained. Available decision details remain accessible." if historical
                             else "No completed assessments in this session.", theme.warning_color))
    controls = ft.Row([button("FIRST", seek(0), disabled=view["index"] <= 0),
                       button("PREVIOUS", seek(max(0, view["index"] - 1)), disabled=view["index"] <= 0),
                       label(f"{view['index'] + 1}/{len(records)} · " + ("FOLLOW LATEST" if index < 0 else "REPLAY PAUSED"), muted, 11),
                       button("NEXT", seek(view["index"] + 1), disabled=view["at_latest"]),
                       button("FOLLOW LATEST", seek(-1), selected=index < 0, disabled=not records)], wrap=True, spacing=8)
    slider = ft.Slider(min=0, max=max(1, len(records) - 1), value=max(0, view["index"]),
                       divisions=max(1, len(records) - 1), disabled=len(records) < 2,
                       on_change_end=lambda event: on_seek(int(float(event.control.value))) if on_seek else None,
                       active_color=theme.primary_color,
                       data={"role": "explorer_scrubber"})
    ornament = []
    if skin.card_mark == "stripe":
        ornament = [ft.Container(stripe_strip(theme), data={"role": "explorer_theme_mark", "mark": "hazard"})]
    elif skin.card_mark == "double":
        ornament = [ft.Column([ft.Container(height=1, bgcolor=theme.primary_color),
                               ft.Container(height=1, bgcolor=theme.primary_color)], spacing=3,
                              data={"role": "explorer_theme_mark", "mark": "double"})]
    elif skin.card_mark == "split":
        ornament = [ft.Row([ft.Container(height=3, bgcolor=theme.primary_color, expand=True),
                            ft.Container(height=3, bgcolor=JANUS_COLD, expand=True)], spacing=4,
                           data={"role": "explorer_theme_mark", "mark": "split"})]
    frame = (ft.border.only(left=ft.BorderSide(3, theme.primary_color), right=ft.BorderSide(3, JANUS_COLD))
             if skin.card_mark == "split" else ft.border.all(1 if skin.card_mark == "memo" else 2, theme.primary_color))
    return ft.Container(ft.Column([*ornament,
        ft.Row([ft.Column([label(title, theme.primary_color, 20, True), label(subtitle, muted, 10)], expand=True),
                *([button("SAVED RECORDS", on_history)] if on_history else []),
                button("CLOSE", on_close)], spacing=12),
        ft.Row([button(name, lambda _, name=name: on_tab(name) if on_tab else None, selected=tab == name,
                       data={"role": "explorer_tab", "tab": name}) for name in TABS], wrap=True),
        controls, slider, ft.Divider(color=theme.primary_color, height=2),
        ft.Column(body, expand=True, scroll=ft.ScrollMode.ALWAYS, spacing=12,
                  horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
    ], expand=True, spacing=10), padding=18, bgcolor=theme.surface_color,
        border=frame, data={"role": "decision_explorer", "theme": theme.key})
