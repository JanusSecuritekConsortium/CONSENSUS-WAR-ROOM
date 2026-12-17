"""Synthetic interaction and history regressions; no model, voice engine or window."""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

import flet as ft
import pytest

from config.runtime import RuntimeConfig
from ui import flet_app as gui
from ui.components.decision_explorer import build_explorer
from ui.decision_inspection import records_from, snapshot
from ui.themes.catalog import THEMES


def entries():
    return [dict(agent_id='RATIONALIS', round=1, phase='assessment', vote='APPROVE', confidence=.8,
                 reasoning='Initial assessment', model='fixture-a',
                 argument={'claim': 'Label the cables', 'evidence': [dict(source='proposal', detail='The proposal labels cables', quote='label cables')]},
                 conditions=['Use removable labels']),
            dict(agent_id='AETERNUM', round=1, phase='assessment', vote='DENY', confidence=.7,
                 reasoning='Labels need a lifespan', model='fixture-b'),
            dict(agent_id='RATIONALIS', round=2, phase='revision', vote='DENY', confidence=.9,
                 reasoning='The labels would not survive', model='fixture-a', vote_change_reason='The new source contradicts the proposal',
                 argument={'evidence': [dict(source='new-reference', detail='Heat removes the adhesive')]})]


def walk(control):
    if control is None:
        return
    yield control
    for child in [getattr(control, 'content', None), *(getattr(control, 'controls', None) or [])]:
        if isinstance(child, ft.Control):
            yield from walk(child)


def find(control, role):
    return [c for c in walk(control) if isinstance(c.data, dict) and c.data.get('role') == role]


def words(control):
    return '\n'.join(str(c.value) for c in walk(control) if isinstance(c, ft.Text))


def test_snapshot_does_not_leak_future_evidence_or_changes():
    rows = records_from(entries())
    original = deepcopy(rows)
    before = snapshot(rows, 1)
    assert before['latest']['RATIONALIS']['vote'] == 'APPROVE'
    assert 'new-reference' not in before['sources'] and before['changes'] == []
    after = snapshot(rows)
    assert after['latest']['RATIONALIS']['vote'] == 'DENY'
    assert 'proposal' not in after['sources'] and 'new-reference' in after['sources']
    assert after['changes'][0]['reason'] == 'The new source contradicts the proposal'
    assert rows == original


def test_projection_excludes_provider_internals_and_invalid_answer_content():
    raw = entries()
    raw[0].update(raw_response='RAW_SECRET', context={'secret': 'CONTEXT_SECRET'}, system_prompt='PROMPT_SECRET')
    raw[1].update(validation_errors=['PRIVATE_DIAGNOSTIC'], reasoning='INVALID_SECRET')
    raw.append(dict(agent_id='AURELIUS', round=1, vote='APPROVE', reasoning='NOT_A_VOTER'))
    rows = records_from(raw)
    assert len(rows) == 3 and rows[1]['vote'] == 'INVALID'
    combined = str(rows)
    assert all(value not in combined for value in ('RAW_SECRET', 'CONTEXT_SECRET', 'PROMPT_SECRET', 'INVALID_SECRET', 'PRIVATE_DIAGNOSTIC', 'NOT_A_VOTER'))


def test_live_card_parts_are_allowlisted_and_missing_confidence_is_not_zero():
    rows = records_from([dict(agent_id='BELLATOR', round={'bad': 'NESTED_SECRET'}, phase='assessment', vote='ABSTAIN',
                             parts=[{'kind': 'claim', 'text': 'Recorded claim'},
                                    {'kind': 'raw_response', 'text': 'PART_SECRET'}, {'kind': {}, 'text': 'MALFORMED'}])])
    assert rows[0]['round'] == '?' and rows[0]['confidence'] is None
    assert 'PART_SECRET' not in str(rows) and 'NESTED_SECRET' not in str(rows)


@pytest.mark.parametrize('theme', list(THEMES))
@pytest.mark.parametrize('tab', ['EVIDENCE', 'REPLAY', 'SYSTEM', 'DECISION'])
def test_all_theme_views_build_with_their_own_tokens(theme, tab):
    control = build_explorer(THEMES[theme], records_from(entries()), tab=tab, historical=True,
                             result={'final_verdict': 'DENY', 'decision_points': {'decide': ['Resolve the label lifespan']}},
                             on_seek=lambda value: None, on_tab=lambda value: None, on_close=lambda _: None)
    assert control.data == {'role': 'decision_explorer', 'theme': theme}
    assert control.bgcolor == THEMES[theme].surface_color
    assert len(find(control, 'explorer_tab')) == 4
    if theme not in {'eva', 'nerv'}:
        assert 'MAGI DECISION CIRCUIT' not in words(control)


def test_source_and_seek_buttons_dispatch_exact_selection():
    selected, sought = [], []
    control = build_explorer(THEMES['eva'], records_from(entries()), index=0, on_select=selected.append,
                             on_seek=sought.append, on_close=lambda _: None)
    source = find(control, 'explorer_source')[0]
    source.on_click(None)
    assert selected == ['source:proposal']
    scrubber = find(control, 'explorer_scrubber')[0]
    scrubber.value = 2
    scrubber.on_change_end(SimpleNamespace(control=scrubber))
    assert sought == [2]


def test_source_detail_and_early_decision_do_not_display_future_data():
    rows = records_from(entries())
    control = build_explorer(THEMES['military'], rows, index=0, selection='source:proposal')
    assert 'label cables' in words(control) and 'Heat removes' not in words(control)
    control = build_explorer(THEMES['military'], rows, index=0, tab='DECISION', result={'verdict': 'DENY'})
    assert not find(control, 'explorer_final')
    assert 'Return to the latest' in words(control)


def test_invalid_records_never_contribute_source_links_or_agreement():
    raw = entries()
    raw[2]['validation_errors'] = ['invalid']
    view = snapshot(records_from(raw))
    assert 'new-reference' not in view['sources']
    assert view['answered'] == 1


def test_empty_legacy_record_keeps_available_decision_details():
    control = build_explorer(THEMES['arasaka'], [], tab='DECISION', historical=True,
                             result={'verdict': 'APPROVE', 'decision_points': {'settled': ['Use removable labels']},
                                     'next_steps': ['Inspect labels after a week']})
    assert 'No assessment history was retained' in words(control)
    assert 'Use removable labels' in words(control) and 'Inspect labels after a week' in words(control)
    system = build_explorer(THEMES['arasaka'], [], tab='SYSTEM', historical=True, observations={'PROVIDER': 'READY'})
    assert not find(system, 'explorer_service')


def test_live_selected_assessment_uses_exact_existing_voice_key():
    raw = entries()
    raw[0]['record_id'] = 'exact-original-key'
    spoken = []
    control = build_explorer(THEMES['wh40k'], records_from(raw), index=0,
                             on_speak=spoken.append, on_stop=lambda: None)
    find(control, 'voice_button')[0].on_click(None)
    assert spoken == ['exact-original-key']


def test_gui_archive_selection_is_read_only_and_talk_uses_selected_agent(monkeypatch):
    state = gui.create_gui_state('janus', RuntimeConfig(theme='janus', backend='mock'))
    monkeypatch.setattr(gui, '_render_page', lambda *args: None)
    monkeypatch.setattr(gui, '_refresh_live_page', lambda *args: None)
    page = SimpleNamespace()
    handlers = gui._page_handlers(page, state)
    trace = {'query': 'Archive question', 'deliberation_transcript': entries(), 'raw_response': 'TRACE_SECRET',
             'final_verdict': 'DENY', 'decision_points': {'decide': ['Resolve lifespan']}}
    before = deepcopy(trace)
    handlers.inspect_trace(trace)
    assert state.explorer_open and state.explorer_saved['proposal'] == 'Archive question'
    assert 'TRACE_SECRET' not in str(state.explorer_saved) and trace == before
    handlers.seek_explorer(0)
    assert state.explorer_index == 0
    handlers.tab_explorer('REPLAY')
    assert state.explorer_tab == 'REPLAY'
    handlers.talk_from_explorer('AETERNUM')
    assert state.talk_open and state.talk_agent == 'AETERNUM' and not state.explorer_open
    handlers.explorer_history()
    assert state.trace_viewer_open and not state.explorer_open


def test_saved_view_disables_live_voice_and_shows_all_decision_items():
    state = gui.create_gui_state('eva', RuntimeConfig(theme='eva', backend='mock'))
    state.explorer_saved = {'records': records_from(entries()), 'proposal': 'Archive',
                            'result': {'verdict': 'APPROVE', 'decision_points': {'settled': [f'Condition {i}' for i in range(12)]}}}
    state.explorer_tab = 'DECISION'
    control = gui.build_decision_explorer_view(state, on_speak=lambda _: pytest.fail('must not speak historical live key'))
    assert 'Condition 11' in words(control)
    assert not find(control, 'voice_button')


def test_command_opens_explorer_without_running_inference():
    state = gui.create_gui_state('military', RuntimeConfig(theme='military', backend='mock'))
    assert 'Decision Explorer' in gui.COMMAND_PALETTE_ACTIONS
    assert gui.execute_command_palette_action(state, 'Decision Explorer') == 'Decision explorer opened'
    assert state.explorer_open and state.explorer_index == -1


def test_vote_change_survives_an_intervening_invalid_assessment():
    raw = entries()
    invalid = dict(raw[0], validation_errors=['invalid'])
    raw.insert(2, invalid)
    view = snapshot(records_from(raw))
    assert view['changes'][0]['before'] == 'APPROVE'
    assert view['changes'][0]['after'] == 'DENY'


def test_peer_links_use_only_reported_relationships():
    raw = entries()
    raw[2]['peer_responses'] = [dict(peer='AETERNUM', stance='accept', reason='The lifespan objection holds')]
    control = build_explorer(THEMES['janus'], records_from(raw))
    links = find(control, 'explorer_peer_link')
    assert len(links) == 1 and links[0].data['from'] == 'RATIONALIS' and links[0].data['to'] == 'AETERNUM'


@pytest.mark.parametrize('theme', list(THEMES))
def test_explorer_mounts_serializes_and_closes_without_a_window(theme):
    from tools.gui_smoke_check import SmokePage
    class Page(SmokePage):
        width, height = 1200, 800
        def update(self, *controls):
            self.updated += 1
    state = gui.create_gui_state(theme, RuntimeConfig(theme=theme, backend='mock'))
    state.explorer_open = True
    state.deliberation_records = entries()
    page = Page()
    gui._render_page(page, state)
    overlays = [c for c in page.overlay if c.data == 'decision_explorer']
    assert len(overlays) == 1
    assert overlays[0]._build_add_commands(indent=0, index={})
    panel = state.live_panels['decision_explorer'][0]
    reading_surface = panel.content.controls[-1]
    state.explorer_index = 0
    gui._refresh_live_page(page, state)
    assert panel.content.controls[-1] is reading_surface
    handlers = gui._page_handlers(page, state)
    assert handlers.close_top_viewer()
    assert not state.explorer_open


def test_trace_row_inspection_dispatches_the_exact_record():
    state = gui.create_gui_state('military', RuntimeConfig(theme='military', backend='mock'))
    trace = {'proposal_id': 'example-record', 'deliberation_transcript': entries()}
    selected = []
    view = gui.build_decision_trace_viewer(state, traces=[trace], on_inspect=selected.append)
    find(view, 'inspect_trace')[0].on_click(None)
    assert selected == [trace]


def test_new_live_vote_resets_replay_without_changing_a_saved_snapshot():
    state = gui.create_gui_state('military', RuntimeConfig(theme='military', backend='mock'))
    state.explorer_index, state.explorer_selection = 1, 'source:old'
    gui.submit_proposal_live_for_gui(state, 'Should the spare cables have removable labels?', skip_animations=True)
    assert state.explorer_index == -1 and state.explorer_selection == ''
    saved = {'records': records_from(entries()), 'proposal': 'Archive', 'result': {}}
    state.explorer_saved, state.explorer_index = saved, 0
    gui.submit_proposal_live_for_gui(state, 'Should the spare labels have a date?', skip_animations=True)
    assert state.explorer_saved is saved and state.explorer_index == 0


def test_live_header_exposes_the_inspection_entry():
    from ui.deliberation import build_deliberation_header
    called = []
    control = build_deliberation_header(THEMES['eva'], lambda _: None, on_inspect=lambda _: called.append(True))
    button = next(c for c in walk(control) if isinstance(c, ft.TextButton) and c.text == 'INSPECT')
    button.on_click(None)
    assert called == [True]


def test_system_view_uses_recorded_routes_without_inventing_a_local_provider():
    raw = entries()
    raw[0]['backend'] = 'online:fixture-provider'
    control = build_explorer(THEMES['military'], records_from(raw), index=0, tab='SYSTEM')
    assert 'online:fixture-provider' in words(control)
    assert 'No recorded route' in words(control)
    assert len(find(control, 'explorer_topology')) == 3


@pytest.mark.parametrize('theme,mark', [('wh40k', 'double'), ('helldivers', 'hazard'), ('janus', 'split')])
def test_theme_motifs_are_preserved_in_shared_controls(theme, mark):
    control = build_explorer(THEMES[theme], records_from(entries()))
    assert find(control, 'explorer_theme_mark')[0].data['mark'] == mark


def test_empty_live_session_is_distinguished_from_missing_archive_history():
    live = build_explorer(THEMES['military'], [], historical=False)
    assert 'No completed assessments in this session.' in words(live)
    assert 'No proposal in this session.' in words(live)
    assert 'was retained' not in words(live)
    archived = build_explorer(THEMES['military'], [], historical=True)
    assert 'No assessment history was retained' in words(archived)


def test_unavailable_navigation_is_disabled_and_visually_distinct():
    empty = build_explorer(THEMES['arasaka'], [])
    buttons = {c.text: c for c in walk(empty) if isinstance(c, ft.OutlinedButton)}
    assert all(buttons[name].disabled for name in ('FIRST', 'PREVIOUS', 'NEXT', 'FOLLOW LATEST'))
    disabled = ft.ControlState.DISABLED
    default = ft.ControlState.DEFAULT
    assert buttons['FIRST'].style.color[disabled] != buttons['FIRST'].style.color[default]
    assert buttons['FIRST'].style.side[disabled].color != buttons['FIRST'].style.side[default].color
    first = build_explorer(THEMES['arasaka'], records_from(entries()), index=0)
    buttons = {c.text: c for c in walk(first) if isinstance(c, ft.OutlinedButton)}
    assert buttons['FIRST'].disabled and buttons['PREVIOUS'].disabled
    assert not buttons['NEXT'].disabled and not buttons['FOLLOW LATEST'].disabled


def test_topology_keeps_each_arrow_with_its_destination_and_bounds_the_route():
    control = build_explorer(THEMES['eva'], records_from(entries()), tab='SYSTEM')
    for lane in find(control, 'explorer_topology'):
        rows = [c for c in walk(lane) if isinstance(c, ft.ResponsiveRow)]
        assert len(rows) == 1
        route, voter, arbiter = rows[0].controls
        assert route.col == {'xs': 12, 'md': 3}
        assert voter.col == {'xs': 12, 'md': 6}
        assert arbiter.col == {'xs': 12, 'md': 3}
        assert isinstance(voter.content, ft.Row) and not voter.content.wrap
        assert voter.content.controls[0].value == '→'
        assert voter.content.controls[1].expand
        assert arbiter.content.controls[0].value == '→'
    assert control.content.controls[-1].scroll == ft.ScrollMode.ALWAYS


def test_explicit_selection_reveals_details_and_tab_change_returns_to_top(monkeypatch):
    state = gui.create_gui_state('wh40k', RuntimeConfig(theme='wh40k', backend='mock'), initialize=False)
    monkeypatch.setattr(gui, '_refresh_live_page', lambda *args: None)
    moves = []
    surface = SimpleNamespace(scroll_to=lambda **position: moves.append(position))
    state.live_panels['decision_explorer'] = (SimpleNamespace(content=SimpleNamespace(controls=[surface])), None)
    handlers = gui._page_handlers(SimpleNamespace(), state)
    handlers.select_explorer('source:proposal')
    assert moves == [{'duration': 0, 'key': 'explorer_selection'}]
    handlers.tab_explorer('SYSTEM')
    assert moves[-1] == {'duration': 0, 'offset': 0}


def test_source_and_voter_details_have_a_scroll_target():
    rows = records_from(entries())
    source = build_explorer(THEMES['wh40k'], rows, index=0, selection='source:proposal')
    assert find(source, 'explorer_source_detail')[0].key == 'explorer_selection'
    voter = build_explorer(THEMES['wh40k'], rows, selection='agent:RATIONALIS')
    assert find(voter, 'explorer_assessment')[0].key == 'explorer_selection'
