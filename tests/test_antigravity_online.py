import json
from types import SimpleNamespace

import pytest
from config.names import BELLATOR
from core.llm import online


def fake_result():
    return {"event": "result", "result": {"status": "SUCCESS", "response": "READY", "num_turns": 1,
                                         "usage": {"input_tokens": 11118, "output_tokens": 25, "total_tokens": 11143}}}


def test_antigravity_single_turn_uses_restricted_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(online, "_cli_path", lambda _: "agy")
    monkeypatch.setenv("GEMINI_API_KEY", "unused-secret")
    route = online.parse_route(BELLATOR, "antigravity-cli:default")
    assert route is not None and route.provider.subscription

    def spawn(command, **kwargs):
        from pathlib import Path
        assert "--sandbox" in command and "--disable-slash-commands" in command
        assert command[command.index("--model") + 1] == "gemini-4-hydrogen-medium"
        assert "test proposal" not in str(command)
        assert "GEMINI_API_KEY" not in kwargs["env"]
        assert list(kwargs["cwd"].iterdir()) == []
        perms = json.loads(Path(command[command.index("--settings") + 1]).read_text())["permissions"]
        assert perms["allow"] == []
        assert set(perms["deny"]) == {"read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)",
                                      "download_url(*)", "command(*)", "mcp(*)"}
        def communicate(stdin):
            assert json.loads(stdin)["message"]["content"] == "system\n\ntest proposal"
            return json.dumps(fake_result()), ""
        return SimpleNamespace(communicate=communicate, poll=lambda: 0, returncode=0)

    monkeypatch.setattr("subprocess.Popen", spawn)
    assert online.complete(route, "system", "test proposal") == online.OnlineResult("READY", 11118, 25)


def test_antigravity_rejects_tool_steps_and_other_models(tmp_path):
    route = online.parse_route(BELLATOR, "antigravity-cli:default")
    partial = {"event": "step_update", "step_update": {"tool_info": {"name": "read_file"}}}
    with pytest.raises(online.OnlineModelError, match="attempted to use a tool"):
        online._cli_result(route, json.dumps(partial) + "\n" + json.dumps(fake_result()), tmp_path / "answer")
    other = online.parse_route(BELLATOR, "antigravity-cli:claude")
    with pytest.raises(online.OnlineModelError, match="must select a Gemini"):
        online.cli_command(other, "", tmp_path / "p", tmp_path / "s", tmp_path / "o")
