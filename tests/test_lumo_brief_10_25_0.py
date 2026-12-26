"""10.25.0: Lumo's morning brief is read from the briefing vault's Lumo folder and sent first, unchanged."""
from datetime import datetime, time, timedelta, timezone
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


def brief(text):
    return {'file': 'today.md', 'modified': NOW.isoformat(), 'text': text}


def body(message):
    return message.split('\n\n', 1)[1]


def test_a_short_brief_is_one_unnumbered_message():
    (text,) = lumo_brief.messages(brief('Example headline one.'))
    assert text.startswith('LUMO · MORNING BRIEF · 27/09 10:00\n') and text.endswith('Example headline one.')


def test_a_long_brief_goes_out_whole_in_numbered_messages_split_between_paragraphs():
    paragraphs = [('Paragraph %d. ' % n + 'word ' * 60).strip() for n in range(40)]
    parts = lumo_brief.messages(brief('\n\n'.join(paragraphs)))
    assert len(parts) > 2 and all(lumo_brief.units(part) <= 4096 for part in parts)
    assert [part.split('\n')[0].split(' · ')[-1] for part in parts] == ['%d/%d' % (n + 1, len(parts)) for n in range(len(parts))]
    assert [paragraph for part in parts for paragraph in body(part).split('\n\n')] == paragraphs
    assert not any('Shortened' in part for part in parts)


def test_no_character_is_lost_without_paragraphs_or_spaces_and_emoji_count_double():
    for text in ('word ' * 2000 + 'end', 'x' * 9000, '\U0001F600' * 5000):
        parts = lumo_brief.messages(brief(text))
        assert all(lumo_brief.units(part) <= 4096 for part in parts)
        assert ''.join(body(part) for part in parts).replace(' ', '') == text.replace(' ', '')


def test_only_a_runaway_file_is_shortened_and_it_names_the_full_text():
    parts = lumo_brief.messages(brief('word ' * 20000))
    assert len(parts) == lumo_brief.MAX_MESSAGES and all(lumo_brief.units(part) <= 4096 for part in parts)
    assert parts[-1].endswith('Full text: Aurelius Briefings/Lumo/today.md]')
    assert not any('Shortened' in part for part in parts[:-1])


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
    assert second['status'] == 'already_delivered' and second['lumo'] == 'delivered'
    receipt = json.loads(next((tmp_path / 'Deliveries').glob('*-morning.json')).read_text(encoding='utf-8'))
    assert 'LUMO\'S BRIEF: brief.md' in receipt['body_text']


def test_failed_lumo_send_does_not_stop_aurelius(tmp_path):
    write(tmp_path / 'Lumo', 'brief.md', 'Example headline one.', datetime.now(timezone.utc) - timedelta(seconds=5))
    calls = []
    (result,) = publish_morning(tmp_path, calls, fail_first_send=True)
    assert result['status'] == 'delivered' and result['lumo'] == 'uncertain'
    assert [text for method, text in calls if method == 'sendMessage'][-1] == 'AURELIUS · DAILY PLAN'


def test_every_part_is_sent_once_and_in_order_before_aurelius(tmp_path):
    text = '\n\n'.join('Paragraph %d. ' % n + 'word ' * 60 for n in range(25))
    write(tmp_path / 'Lumo', 'brief.md', text, datetime.now(timezone.utc) - timedelta(seconds=5))
    calls = []
    first, second = publish_morning(tmp_path, calls, runs=2)
    sends = [text for method, text in calls if method == 'sendMessage']
    assert [send.split('\n')[0][-3:] for send in sends[:-1]] == ['1/3', '2/3', '3/3']
    assert sends[-1] == 'AURELIUS · DAILY PLAN' and first['lumo'] == 'delivered'
    assert second['status'] == 'already_delivered'


def test_a_failed_part_is_not_repeated_and_does_not_stop_the_rest(tmp_path):
    texts, calls = ['one', 'two', 'three'], []
    route = {'chat_id': '123', 'token': 'dummy'}
    with patch.object(p, 'telegram_call', side_effect=api_recorder(calls, fail_first_send=True)):
        assert p.deliver_lumo(texts, tmp_path, 'day-morning', route) == 'uncertain'
        assert p.deliver_lumo(texts, tmp_path, 'day-morning', route) == 'uncertain'
    assert [text for _, text in calls] == ['one', 'two', 'three']


def test_missing_brief_is_mentioned_once_the_folder_exists(tmp_path):
    (tmp_path / 'Lumo').mkdir()
    calls = []
    (result,) = publish_morning(tmp_path, calls)
    sends = [text for method, text in calls if method == 'sendMessage']
    assert sends == ['AURELIUS · DAILY PLAN\n\nNo brief from Lumo saved today.'] and 'lumo' not in result


def test_a_lumo_folder_that_cannot_be_listed_does_not_stop_aurelius(tmp_path):
    folder = tmp_path / 'Lumo'
    folder.mkdir()
    listing = type(folder).iterdir

    def refused(path):
        if path == folder:
            raise PermissionError('access denied')
        return listing(path)

    calls = []
    with patch.object(type(folder), 'iterdir', refused):
        assert lumo_brief.latest(tmp_path, NOW)['status'] == 'unreadable'
        (result,) = publish_morning(tmp_path, calls)
    sends = [text for method, text in calls if method == 'sendMessage']
    assert sends == ['AURELIUS · DAILY PLAN\n\nLumo\'s brief could not be read today.']
    assert result['status'] == 'delivered' and 'lumo' not in result
    receipt = json.loads(next((tmp_path / 'Deliveries').glob('*-morning.json')).read_text(encoding='utf-8'))
    assert 'the Lumo folder could not be read today' in receipt['body_text']


def test_a_later_run_still_reports_an_incomplete_lumo_delivery_and_sends_nothing(tmp_path):
    write(tmp_path / 'Lumo', 'brief.md', 'Example headline one.', datetime.now(timezone.utc) - timedelta(seconds=5))
    calls = []
    first, second = publish_morning(tmp_path, calls, fail_first_send=True, runs=2)
    assert first['lumo'] == second['lumo'] == 'uncertain' and second['status'] == 'already_delivered'
    assert sum(1 for method, _ in calls if method == 'sendMessage') == 2


def test_a_day_without_a_lumo_brief_reports_nothing_about_it(tmp_path):
    first, second = publish_morning(tmp_path, [], runs=2)
    assert second['status'] == 'already_delivered' and 'lumo' not in first and 'lumo' not in second


def test_the_scheduled_job_passes_the_lumo_status_on():
    from integrations.attention import backup
    always = {'morning': (time(0, 0), time.max)}
    for result, expected in (({'status': 'delivered', 'lumo': 'uncertain'}, {'status': 'delivered', 'lumo': 'uncertain'}),
                             ({'status': 'delivered'}, {'status': 'delivered'})):
        with patch.object(backup, 'BRIEFING_WINDOWS', always), patch.object(p, 'publish', return_value=result):
            assert backup.briefing('morning') == expected


def test_each_part_of_the_day_and_the_english_copies_are_kept_apart(tmp_path):
    folder = tmp_path / 'Lumo'
    for name in ('2026-09-27', '2026-09-27-morning-en', '2026-09-27-afternoon', '2026-09-27-afternoon-en'):
        write(folder, name + '.md', name, NOW - timedelta(minutes=5))
    write(folder, 'private-en.md', 'private', NOW - timedelta(minutes=1))
    assert lumo_brief.latest(tmp_path, NOW)['text'] == '2026-09-27'
    assert lumo_brief.latest(tmp_path, NOW, 'afternoon')['text'] == '2026-09-27-afternoon'
    for part in ('morning', 'afternoon'):
        assert lumo_brief.english(tmp_path, NOW, part) == '2026-09-27-' + part + '-en'
        assert lumo_brief.english(tmp_path, NOW + timedelta(days=1), part) == ''


def test_an_afternoon_brief_goes_before_the_evening_news_and_its_absence_is_silent(tmp_path):
    for vault, saved in ((tmp_path / 'a', True), (tmp_path / 'b', False)):
        now, calls = datetime.now(timezone.utc), []
        if saved:
            write(vault / 'Lumo', 'x-afternoon.md', 'Example headline one.', now - timedelta(seconds=5))
        with patch('integrations.msty.personal.store.load', return_value={'telegram_briefing_format': 'text'}), \
             patch.object(p, 'news_section', return_value='5. NEWS'), \
             patch('integrations.msty.personal.shared_news.collect', return_value=([], [])), \
             patch('integrations.msty.personal.shared_news.render', return_value=''), \
             patch.object(p, 'telegram_route', return_value={'chat_id': '123', 'token': 'dummy'}), \
             patch.object(p, 'telegram_call', side_effect=api_recorder(calls)), \
             patch('integrations.msty.aurelius_memory.remember'):
            p.publish('evening', True, vault=vault)
        sends = [text for method, text in calls if method == 'sendMessage']
        assert [send.startswith('LUMO · AFTERNOON BRIEF') for send in sends] == ([True, False] if saved else [False])
        assert 'Lumo' not in sends[-1]
