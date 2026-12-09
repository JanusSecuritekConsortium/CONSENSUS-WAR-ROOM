"""10.20.5: AURELIUS finds Msty Go's own window, so it fetches the new key by itself after a restart (owner, 9 Dec
2026: "each time that you restart Misty Go, I need to go to Tools and copy the built-in server MCP").

The wake and copy scripts drove the window Windows called Msty Go's main one. After Msty Go was started minimized
that was a hidden, empty helper window ("ai.msty.go.desktop-siw"), so every button search failed for hours and the
owner had to copy the key by hand. They now look for the window named "Msty Go" first.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from integrations.msty.personal import msty_key

HERE = Path(msty_key.__file__).parent


@pytest.mark.parametrize("name", ["msty_wake.ps1", "msty_copy_key.ps1"])
def test_both_scripts_drive_msty_gos_own_window(name):
    script = (HERE / name).read_text(encoding="utf-8")
    assert ". (Join-Path $PSScriptRoot 'msty_window.ps1')" in script
    assert "$root = Get-MstyWindow" in script and "'no_window'" in script
    assert "MainWindowHandle" not in script  # only the helper's last resort uses it


def test_the_window_is_found_by_its_name_before_the_main_window():
    helper = (HERE / "msty_window.ps1").read_text(encoding="utf-8")
    by_name = helper.index("$_.Current.Name -eq 'Msty Go'")
    assert "ClassName -eq 'Tauri Window'" in helper and "ProcessIdProperty" in helper
    assert by_name < helper.index("MainWindowHandle -ne 0")  # the old way only as a last resort
    for never in ("Clipboard", "ValuePattern", "Auth", "Invoke"):  # it only finds the window
        assert never not in helper
