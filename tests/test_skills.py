"""Keep the repo's Claude Code and Junie content workflows working."""

import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / ".claude" / "skills" / "verify-room" / "verify_room.py"


def read_frontmatter(path: Path) -> tuple[list[str], str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    frontmatter, separator, body = text[4:].partition("\n---\n")
    assert separator, f"{path} has no closing frontmatter delimiter"
    return frontmatter.splitlines(), body


@pytest.fixture
def verify_room(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PATH", os.environ.get("PATH", ""))  # the script prepends a shim; undo it
    spec = importlib.util.spec_from_file_location("verify_room", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_verify_room_passes_an_early_room(verify_room, capsys: pytest.CaptureFixture[str]) -> None:
    assert verify_room.main(["hall_of_basics"]) == 0
    out = capsys.readouterr().out
    assert "[PASS] gatehouse" in out
    assert "VERIFIED: hall_of_basics" in out


def test_setup_only_leaves_a_playable_workspace(verify_room, tmp_path: Path) -> None:
    from azurath.state import PlayerState

    assert verify_room.main(["hall_of_basics", "--setup-only", str(tmp_path)]) == 0
    state = PlayerState.load(tmp_path / "questboard")
    assert state.room == "hall_of_basics"
    assert "gatehouse" in state.completed and state.xp == 100
    assert not (tmp_path / "questboard" / "basics.py").exists()  # the target room is untouched


def test_unknown_room_is_rejected(verify_room) -> None:
    assert verify_room.main(["no_such_room"]) == 2


def test_junie_skills_have_manifests_and_use_the_canonical_verifier() -> None:
    skill_dir = ROOT / ".junie" / "skills"
    for name in ("add-room", "verify-room", "playtest"):
        frontmatter, _ = read_frontmatter(skill_dir / name / "SKILL.md")
        assert f"name: {name}" in frontmatter
        assert any(line.startswith("description: ") for line in frontmatter)

    verifier_skill = (skill_dir / "verify-room" / "SKILL.md").read_text(encoding="utf-8")
    add_room_skill = (skill_dir / "add-room" / "SKILL.md").read_text(encoding="utf-8")
    canonical_runner = ".claude/skills/verify-room/verify_room.py"
    assert (ROOT / canonical_runner).is_file()
    assert canonical_runner in verifier_skill
    assert canonical_runner in add_room_skill
    assert ".junie/skills/verify-room/verify_room.py" not in verifier_skill


def test_junie_agent_prompts_have_junie_metadata_and_tool_groups() -> None:
    agent_dir = ROOT / ".junie" / "agents"
    for name in ("lesson-reviewer", "playtester", "quest-breaker"):
        frontmatter, _ = read_frontmatter(agent_dir / f"{name}.md")
        assert f"name: {name}" in frontmatter
        assert any(line.startswith("description: ") for line in frontmatter)
        assert any(line.startswith("tools: [") and line.endswith("]") for line in frontmatter)

    playtester = (agent_dir / "playtester.md").read_text(encoding="utf-8")
    quest_breaker = (agent_dir / "quest-breaker.md").read_text(encoding="utf-8")
    assert ".junie/skills/playtest/SKILL.md" in playtester
    assert ".claude/skills/playtest/" not in playtester
    assert ".claude/skills/verify-room/verify_room.py" in quest_breaker


def test_junie_playtest_skill_documents_both_shell_families() -> None:
    playtest = (ROOT / ".junie" / "skills" / "playtest" / "SKILL.md").read_text(encoding="utf-8")
    assert "```powershell" in playtest
    assert "```sh" in playtest
    assert "PYTHONUTF8" in playtest
    assert "PowerShell:" in playtest
    assert "macOS/Linux:" in playtest
