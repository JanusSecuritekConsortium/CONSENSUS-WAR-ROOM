"""9.24.0: when Msty Go rejects the saved key, AURELIUS fetches the new one itself (owner, 29 Nov 2026)."""
from pathlib import Path
import pytest
from integrations.msty.personal import msty_key

KEY = 'b5b6aaaa-1111-2222-3333-444455559107'


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """A fake clipboard, helper scripts and Msty Go server; nothing real is touched."""
    state = {'clipboard': 'owner text', 'saved': None, 'scripts': [], 'server_accepts': True,
             'copy_line': 'copied b5b6 9107', 'copied': KEY}
    monkeypatch.setattr(msty_key.store, 'ROOT', tmp_path)
    monkeypatch.setattr(msty_key.store, 'load', lambda: {})
    monkeypatch.setattr(msty_key, 'screen_locked', lambda: False)
    monkeypatch.setattr(msty_key.store, 'secret_read', lambda account: {'url': 'http://127.0.0.1:6274/mcp'})
    monkeypatch.setattr(msty_key.store, 'secret_write', lambda account, value: state.update(saved=(account, value)))
    monkeypatch.setattr(msty_key, 'clipboard_snapshot', lambda: state['clipboard'])
    monkeypatch.setattr(msty_key, 'clipboard_text', lambda: state['copied'])
    monkeypatch.setattr(msty_key, 'restore_clipboard', lambda text: state.update(clipboard=text, restored=text))

    def powershell(script, *args, timeout=90):
        state['scripts'].append((script, args))
        return state['copy_line'] if script == 'msty_copy_key.ps1' else 'removed 1'
    monkeypatch.setattr(msty_key, '_powershell', powershell)

    class Client:
        def __init__(self, config): state['checked_with'] = config['token']
        def initialize(self):
            if not state['server_accepts']: raise RuntimeError('401')
        def tools(self): return [{'name': 'chat'}]
        def close(self): pass
    monkeypatch.setattr(msty_key, 'Client', Client)
    return state


def test_new_key_is_checked_saved_encrypted_and_the_clipboard_put_back(fake):
    assert msty_key.refresh() == 'refreshed'
    assert fake['checked_with'] == KEY
    assert fake['saved'] == ('msty-local-mcp', {'url': 'http://127.0.0.1:6274/mcp', 'token': KEY})
    assert fake['restored'] == 'owner text'
    assert ('msty_forget_key.ps1', ('-First', 'b5b6', '-Last', '9107')) in fake['scripts']


def test_text_that_is_not_the_masked_key_is_never_saved(fake):
    fake['copied'] = 'something the owner copied'
    assert msty_key.refresh() == 'copied_text_is_not_the_key'
    assert fake['saved'] is None and fake['restored'] == 'owner text'


def test_a_key_the_server_rejects_is_not_saved(fake):
    fake['server_accepts'] = False
    assert msty_key.refresh() == 'rejected'
    assert fake['saved'] is None and fake['restored'] == 'owner text'


def test_a_failed_copy_step_still_puts_the_clipboard_back(fake):
    fake['copy_line'] = 'not_found:Auth'
    assert msty_key.refresh() == 'not_found:Auth'
    assert fake['saved'] is None and fake['restored'] == 'owner text'


def test_an_image_on_the_clipboard_is_never_replaced(fake):
    fake['clipboard'] = None
    assert msty_key.refresh() == 'clipboard_holds_other_content'
    assert fake['scripts'] == [] and 'restored' not in fake


def test_owner_can_turn_it_off(fake, monkeypatch):
    monkeypatch.setattr(msty_key.store, 'load', lambda: {'refresh_msty_key': False})
    assert msty_key.refresh() == 'disabled'
    assert fake['scripts'] == []


def test_msty_go_copies_the_key_with_its_bearer_prefix(fake):
    # Msty Go's copy button puts "Bearer <key>" on the clipboard.
    fake['copied'] = 'Bearer ' + KEY
    assert msty_key.refresh() == 'refreshed'
    assert fake['saved'][1]['token'] == KEY


class _Error(Exception):
    def __init__(self, winerror):
        super().__init__(winerror, 'CountClipboardFormats', 'No error message is available')
        self.winerror = winerror


class _FakeClipboard:
    CF_UNICODETEXT = 13
    def __init__(self, count_error=None, count=0, text=None):
        self.count_error, self.count, self.text = count_error, count, text
    def IsClipboardFormatAvailable(self, fmt): return self.text is not None
    def GetClipboardData(self, fmt): return self.text
    def CountClipboardFormats(self):
        if self.count_error is not None: raise _Error(self.count_error)
        return self.count
    def CloseClipboard(self): pass


def test_an_empty_clipboard_counts_as_empty_not_busy(monkeypatch):
    # pywin32 raises with Windows error 0 when the clipboard is empty; that once made every fetch fail.
    monkeypatch.setattr(msty_key, '_clipboard', lambda: _FakeClipboard(count_error=0))
    assert msty_key.clipboard_snapshot() == ''
    monkeypatch.setattr(msty_key, '_clipboard', lambda: _FakeClipboard(count=2))
    assert msty_key.clipboard_snapshot() is None
    monkeypatch.setattr(msty_key, '_clipboard', lambda: _FakeClipboard(text='owner text'))
    assert msty_key.clipboard_snapshot() == 'owner text'
    monkeypatch.setattr(msty_key, '_clipboard', lambda: _FakeClipboard(count_error=5))
    with pytest.raises(_Error):
        msty_key.clipboard_snapshot()


def test_only_text_shaped_like_the_masked_key_counts():
    assert msty_key.looks_like(KEY, 'b5b6', '9107')
    assert not msty_key.looks_like('b5b6 with spaces 9107 and more', 'b5b6', '9107')
    assert not msty_key.looks_like('b5b6short9107'[:10], 'b5b6', '9107')


def test_scripts_never_read_or_print_the_key():
    here = Path(msty_key.__file__).parent
    copy = (here / 'msty_copy_key.ps1').read_text(encoding='utf-8')
    forget = (here / 'msty_forget_key.ps1').read_text(encoding='utf-8')
    # The copy script presses Msty Go's own button; only the relay reads the clipboard, in memory.
    assert 'Clipboard' not in copy and 'ValuePattern' not in copy and "'Auth'" in copy
    assert '"copied $($ends[0]) $($ends[1])"' in copy
    # The history clean-up prints only a count.
    assert 'DeleteItemFromHistory' in forget and '"removed $removed"' in forget
    assert 'Write-Host' not in forget and '$text"' not in forget


# ---- 10.23.4: the failure says which step and why, waits longer, and an unreadable clipboard is not a stop ------

def test_a_busy_clipboard_names_the_step_and_the_error(fake, monkeypatch):
    def busy(): raise OSError('The clipboard is in use')
    monkeypatch.setattr(msty_key, 'clipboard_snapshot', busy)
    assert msty_key.refresh() == 'clipboard_busy:before:OSError'
    assert fake['scripts'] == []


def test_a_failed_read_after_the_copy_names_its_step_and_puts_the_clipboard_back(fake, monkeypatch):
    def broken(): raise RuntimeError('cannot read')
    monkeypatch.setattr(msty_key, 'clipboard_text', broken)
    assert msty_key.refresh() == 'clipboard_busy:after:RuntimeError'
    assert fake['saved'] is None and fake['restored'] == 'owner text'


def test_each_result_is_recorded_without_the_key(fake, tmp_path):
    import json
    assert msty_key.refresh() == 'refreshed'
    text = (tmp_path / msty_key.RESULT_FILE).read_text(encoding='utf-8')
    assert json.loads(text)['result'] == 'refreshed' and 'at' in json.loads(text)
    assert KEY not in text and 'b5b6' not in text
    fake['copy_line'] = 'not_found:Auth'
    msty_key.refresh()
    assert json.loads((tmp_path / msty_key.RESULT_FILE).read_text(encoding='utf-8'))['result'] == 'not_found:Auth'


class _UnreadableText(_FakeClipboard):
    def GetClipboardData(self, fmt): raise _Error(1418)


def test_listed_text_that_cannot_be_read_counts_as_empty(monkeypatch):
    # The program that copied it was closed before handing the text over; nobody can paste it.
    monkeypatch.setattr(msty_key, '_clipboard', lambda: _UnreadableText(text='listed'))
    assert msty_key.clipboard_snapshot() == ''


def test_a_held_clipboard_is_waited_for_ten_seconds(monkeypatch):
    import sys, types
    tries = []
    module = types.SimpleNamespace(OpenClipboard=lambda: tries.append(1) or (_ for _ in ()).throw(OSError('held')))
    monkeypatch.setitem(sys.modules, 'win32clipboard', module)
    monkeypatch.setattr(msty_key.time, 'sleep', lambda seconds: None)
    with pytest.raises(OSError):
        msty_key._clipboard()
    assert len(tries) == 100 and msty_key.CLIPBOARD_WAIT == 10


# ---- 10.23.5: nothing is tried behind a locked screen ----------------------------------------------------------------

def test_a_locked_screen_is_not_tried_and_the_clipboard_is_untouched(fake, monkeypatch, tmp_path):
    import json
    monkeypatch.setattr(msty_key, 'screen_locked', lambda: True)
    assert msty_key.refresh() == 'screen_locked'
    assert fake['scripts'] == [] and 'restored' not in fake and fake['saved'] is None
    assert json.loads((tmp_path / msty_key.RESULT_FILE).read_text(encoding='utf-8'))['result'] == 'screen_locked'


def test_the_lock_check_answers_true_false_or_none():
    assert msty_key.screen_locked() in (True, False, None)
