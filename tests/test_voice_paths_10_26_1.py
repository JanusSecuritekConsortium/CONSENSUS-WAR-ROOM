"""10.26.1: the desktop program (in <repository>\\dist) finds the voice models and tools in the repository.

Before, it looked only inside dist, so ARBITER's spoken verdict fell back to Windows' default voice (owner, 12 Dec
2026: "it's just a generic voice"). Example folders only."""
from __future__ import annotations

from pathlib import Path

from voice import glados_native, voice_profiles
from voice.voice_profiles import in_voice_root, resolve_voice_path


def program_in_dist(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    repository = tmp_path / "CONSENSUS_SYSTEM"
    dist = repository / "dist"
    (repository / "_ARBITER").mkdir(parents=True)
    (dist / "_ARBITER" / "tts_audio").mkdir(parents=True)
    monkeypatch.setattr(voice_profiles, "VOICE_ROOTS", (dist, repository))
    return repository, dist


def test_model_found_in_the_repository_when_dist_has_none(tmp_path, monkeypatch):
    repository, dist = program_in_dist(tmp_path, monkeypatch)
    model = repository / "voice" / "models" / "arbiter_glados" / "glados" / "glados.pth"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"model")
    assert Path(resolve_voice_path("voice/models/arbiter_glados/glados/glados.pth")) == model


def test_programs_own_folder_comes_first_and_missing_paths_stay_there(tmp_path, monkeypatch):
    repository, dist = program_in_dist(tmp_path, monkeypatch)
    (repository / "_ARBITER" / "tts_audio").mkdir(parents=True)
    assert Path(resolve_voice_path("_ARBITER/tts_audio")) == dist / "_ARBITER" / "tts_audio"
    assert in_voice_root("voice/models/none.pth") == dist / "voice" / "models" / "none.pth"


def test_native_glados_project_found_in_the_repository(tmp_path, monkeypatch):
    repository, dist = program_in_dist(tmp_path, monkeypatch)
    project = repository / "external" / "glados-tts" / "glados-tts-main"
    project.mkdir(parents=True)
    assert glados_native.default_native_project_dir() == project


def test_voice_roots_when_run_from_the_repository_itself():
    assert voice_profiles.VOICE_ROOTS[0] == voice_profiles.SYSTEM_ROOT
    assert len(voice_profiles.VOICE_ROOTS) == len(set(voice_profiles.VOICE_ROOTS))
