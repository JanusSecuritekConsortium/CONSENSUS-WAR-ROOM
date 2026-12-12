"""10.25.0: Lumo's morning brief is read from the briefing vault's Lumo folder and sent first, unchanged."""
from datetime import datetime, timedelta, timezone
import json
import os
from unittest.mock import patch

from integrations.msty.personal import lumo_brief
from integrations.msty.personal import publication as p

NOW = datetime(2026, 9, 27, 8, 0, tzinfo=timezone.utc)   # 10:00 in Madrid


def write(folder, name, text, when):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding='utf-8')
    os.utime(path, (when.timestamp(), when.timestamp()))
    return path


def test_folder_not_set_up_is_reported_quietly(tmp_path):
    assert lumo_brief.latest(tmp_path, NOW)['status'] == 'not_set_up'


def test_newest_brief_saved_today_is_read_and_front_matter_dropped(tmp_path):
    folder = tmp_path / 'Lumo'
    write(folder, 'old.md', 'Yesterday headline.', NOW - timedelta(days=1))
    write(folder, 'early.md', 'Early draft.', NOW - timedelta(hours=3))
    write(folder, 'today.md', '---\ntitle: brief\n---\nExample headline one.\n\nExample headline two.', NOW - timedelta(hours=1))
    write(folder, 'notes.pdf', 'not text', NOW - timedelta(minutes=5))
    entry = lumo_brief.latest(tmp_path, NOW)
    assert entry['status'] == 'found' and entry['file'] == 'today.md'
    assert entry['text'] == 'Example headline one.\n\nExample headline two.'


def test_only_older_files_count_as_missing(tmp_path):
    write(tmp_path / 'Lumo', 'old.md', 'Yesterday headline.', NOW - timedelta(days=1))
    assert lumo_brief.latest(tmp_path, NOW)['status'] == 'missing'
    assert 'no file from Lumo' in lumo_brief.vault_line({'status': 'missing'})


def test_message_keeps_text_unchanged_or_cuts_at_a_paragraph_to_fit_telegram():
    entry = {'file': 'today.md', 'modified': NOW.isoformat(), 'text': 'Example headline one.'}
    text = lumo_brief.message(entry)
    assert text.startswith('LUMO · MORNING BRIEF · 27/09 10:00') and text.endswith('Example headline one.')
    entry['text'] = '\n\n'.join('Paragraph %d. ' % n + 'word ' * 60 for n in range(40))
    long = lumo_brief.message(entry)
    assert lumo_brief.units(long) <= 4096
    assert long.endswith('Full text: Aurelius Briefings/Lumo/today.md]')
    body = long.split('\n\n[Shortened')[0]
    assert body.split('\n\n')[-1].count('word') == 60   # the last paragraph kept is whole


def api_recorder(calls, fail_first_send=False):
    def api(route, method, data):
        calls.append((method, data.get('text', '')))
        if method == 'getChat':
            return {'id': 123, 'type': 'private'}
        if fail_first_send and sum(1 for m, _ in calls if m == 'sendMessage') == 1:
            raise RuntimeError('network')
        return {'message_id': len(calls), 'chat': {'id': 123}}
    return api


def publish_morning(vault, calls, fail_first_send=False, runs=1):
    report = {'body_text': 'AURELIUS details', 'telegram_text': 'AURELIUS · DAILY PLAN',
              'generated_at': datetime.now(timezone.utc).isoformat(), 'coverage': []}
    with patch('integrations.msty.personal.store.load', return_value={'telegram_briefing_format': 'text'}), \
         patch('integrations.msty.personal.review.build', return_value=report), \
         patch.object(p, 'telegram_route', return_value={'chat_id': '123', 'token': 'dummy'}), \
         patch.object(p, 'telegram_call', side_effect=api_recorder(calls, fail_first_send)), \
         patch('integrations.msty.aurelius_memory.remember'):
        return [p.publish('morning', True, vault=vault) for _ in range(runs)]


def test_lumo_brief_goes_first_and_neither_message_is_sent_twice(tmp_path):
    write(tmp_path / 'Lumo', 'brief.md', 'Example headline one.', datetime.now(timezone.utc) - timedelta(seconds=5))
    calls = []
    first, second = publish_morning(tmp_path, calls, runs=2)
    sends = [text for method, text in calls if method == 'sendMessage']
    assert len(sends) == 2
    assert sends[0].startswith('LUMO · MORNING BRIEF') and sends[0].endswith('Example headline one.')
    assert sends[1] == 'AURELIUS · DAILY PLAN'
    assert first['status'] == 'delivered' and first['lumo'] == 'delivered'
    assert second['status'] == 'already_delivered'
    receipt = json.loads(next((tmp_path / 'Deliveries').glob('*-morning.json')).read_text(encoding='utf-8'))
    assert 'LUMO\'S BRIEF: brief.md' in receipt['body_text']


def test_failed_lumo_send_does_not_stop_aurelius(tmp_path):
    write(tmp_path / 'Lumo', 'brief.md', 'Example headline one.', datetime.now(timezone.utc) - timedelta(seconds=5))
    calls = []
    (result,) = publish_morning(tmp_path, calls, fail_first_send=True)
    assert result['status'] == 'delivered' and result['lumo'] == 'uncertain'
    assert [text for method, text in calls if method == 'sendMessage'][-1] == 'AURELIUS · DAILY PLAN'


def test_missing_brief_is_mentioned_once_the_folder_exists(tmp_path):
    (tmp_path / 'Lumo').mkdir()
    calls = []
    (result,) = publish_morning(tmp_path, calls)
    sends = [text for method, text in calls if method == 'sendMessage']
    assert sends == ['AURELIUS · DAILY PLAN\n\nNo brief from Lumo saved today.'] and 'lumo' not in result
