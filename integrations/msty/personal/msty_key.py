"""Fetch Msty Go's current built-in server key when the server rejects the saved one.

Msty Go makes a new key for its Built-in Server from time to time (seen after restarts) and does not
keep it anywhere readable on disk. When the awake server rejects the saved key, the relay presses Msty
Go's own copy button next to the key (msty_copy_key.ps1), reads the key from the clipboard, puts the
owner's clipboard text back, checks the key against the server and saves it encrypted with Windows DPAPI,
like the setup form does. Then it removes the key from Windows clipboard history (msty_forget_key.ps1).
The key is never printed, logged or sent anywhere else.

Set refresh_msty_key to false in the local account store to turn this off; the setup form then opens as
before.
"""
import json
import subprocess
import time
from pathlib import Path
from . import store
from .msty_local import Client

DEFAULT_URL = 'http://127.0.0.1:6274/mcp'
HERE = Path(__file__).resolve().parent


def _powershell(script, *args, timeout=90):
    """Run one of the helper scripts windowless and return its last output line."""
    try:
        done = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                               '-File', str(HERE / script), *args], capture_output=True, text=True, timeout=timeout,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        return 'failed'
    lines = done.stdout.strip().splitlines()
    return lines[-1].strip() if lines else 'failed'


def _clipboard():
    import win32clipboard
    for _ in range(20):
        try:
            win32clipboard.OpenClipboard()
            return win32clipboard
        except Exception:
            time.sleep(0.1)
    raise OSError('The clipboard is in use')


def _format_count(cb):
    # pywin32 raises (with Windows error 0) instead of returning 0 when the clipboard is empty.
    try:
        return cb.CountClipboardFormats()
    except Exception as error:
        if getattr(error, 'winerror', None) == 0:
            return 0
        raise


def clipboard_snapshot():
    """The owner's clipboard text ('' when empty), or None when it holds only something else, such as an image.

    Rich formatting of copied text is not kept, but the text is; Windows clipboard history keeps the original.
    """
    cb = _clipboard()
    try:
        if cb.IsClipboardFormatAvailable(cb.CF_UNICODETEXT):
            return cb.GetClipboardData(cb.CF_UNICODETEXT)
        return '' if _format_count(cb) == 0 else None
    finally:
        cb.CloseClipboard()


def clipboard_text():
    cb = _clipboard()
    try:
        return cb.GetClipboardData(cb.CF_UNICODETEXT) if cb.IsClipboardFormatAvailable(cb.CF_UNICODETEXT) else ''
    finally:
        cb.CloseClipboard()


def restore_clipboard(text):
    cb = _clipboard()
    try:
        cb.EmptyClipboard()
        if text:
            cb.SetClipboardData(cb.CF_UNICODETEXT, text)
    finally:
        cb.CloseClipboard()


def looks_like(key, first, last):
    """True when the copied text is the key Msty Go shows masked as first....last."""
    return (isinstance(key, str) and 16 <= len(key) <= 200 and not any(c.isspace() for c in key)
            and key.startswith(first) and key.endswith(last))


def saved_url():
    try:
        url = store.secret_read('msty-local-mcp').get('url', '')
    except Exception:
        url = ''
    return url if isinstance(url, str) and url.startswith('http://') else DEFAULT_URL


def refresh():
    """Fetch, check and save the current key. Returns 'refreshed' or the reason it did not."""
    if store.load().get('refresh_msty_key', True) is False:
        return 'disabled'
    try:
        before = clipboard_snapshot()
    except Exception:
        return 'clipboard_busy'
    if before is None:
        return 'clipboard_holds_other_content'  # do not replace the owner's image or files
    key = ''
    try:
        line = _powershell('msty_copy_key.ps1')
        parts = line.split()
        if len(parts) != 3 or parts[0] != 'copied':
            return line or 'failed'
        first, last = parts[1], parts[2]
        try:
            key = clipboard_text().strip()
        except Exception:
            return 'clipboard_busy'
    finally:
        try:
            restore_clipboard(before)
        except Exception:
            pass
    if key.lower().startswith('bearer '):
        key = key[7:].strip()
    if not looks_like(key, first, last):
        return 'copied_text_is_not_the_key'
    url = saved_url()
    client = Client({'url': url, 'token': key})
    try:
        client.initialize()
        tools = client.tools()
    except Exception:
        return 'rejected'
    finally:
        client.close()
    store.secret_write('msty-local-mcp', {'url': url, 'token': key})
    store.ROOT.mkdir(parents=True, exist_ok=True)
    (store.ROOT / 'msty-local-tools.json').write_text(json.dumps(tools, ensure_ascii=False, indent=2), encoding='utf-8')
    _powershell('msty_forget_key.ps1', '-First', first, '-Last', last, timeout=60)
    return 'refreshed'
