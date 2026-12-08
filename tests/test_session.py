"""The headless Session (and its JSON-lines protocol) that other front ends drive."""

from __future__ import annotations

import io
import json
import os
import shlex
import sys
import time
from pathlib import Path

import pytest

from azurath import gitcheck
from azurath.content import load_dungeon
from azurath.session import Session, serve
from azurath.settings import AzurathSettings


def make_session(tmp_path: Path, **kwargs) -> Session:
    assert gitcheck.set_global_identity("Ada Lovelace", "ada@example.com").ok
    settings = AzurathSettings(workspace=tmp_path / "proj", dungeon="pythonwood")
    return Session(settings, dungeon=load_dungeon("pythonwood"), **kwargs)


def test_start_creates_the_workspace_with_default_answers(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    result = session.start()
    assert not result.quit
    assert (tmp_path / "proj" / ".azurath").is_dir()
    assert "Create it now?" in result.text  # the question is shown, with its default taken
    snap = session.snapshot()
    assert snap.dungeon == "pythonwood" and snap.room == snap.map[0].id
    assert snap.map[0].here and snap.map[0].status == "visited"


def test_each_result_holds_only_its_own_output(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    first = session.run("help")
    second = session.run("status")
    assert "look" in first.text
    assert "look" not in second.text and "XP" in second.text
    assert "<span style=" in second.html  # an HTML fragment with inline styles
    assert "\x1b[" in second.ansi  # colours for front ends that draw ANSI


def test_answers_are_used_in_order(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start(answers=["y", "Grace"])
    assert session.snapshot().player == "Grace"


def test_editing_is_reported_not_launched(tmp_path: Path) -> None:
    seen: list[str] = []
    session = make_session(tmp_path, open_file=lambda path, rel: seen.append(rel) or True)
    session.start()
    session.run("scaffold")
    target = session.snapshot().quest and session.game.room.quest.scaffold
    rel = next(iter(target))
    result = session.run(f"edit {rel}")
    assert result.opened == [rel] and seen == [rel]
    assert "opened" in result.text


def test_programs_print_into_the_result(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    (tmp_path / "proj" / "hi.py").write_text('print("hello from the player")\n', encoding="utf-8")
    result = session.run("python hi.py")
    assert "hello from the player" in result.text


def test_check_results_are_data(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    session.run("check")
    snap = session.snapshot()
    assert snap.check_passed is False
    assert snap.last_check and any(not c.ok for c in snap.last_check)


def test_the_shell_command_is_refused(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    assert "no terminal" in session.run("shell").text


def test_json_lines_protocol(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    requests = [
        {"id": 1, "type": "start"},
        {"id": 2, "type": "run", "line": "look"},
        {"id": 3, "type": "snapshot"},
        {"id": 4, "type": "bogus"},
        {"id": 5, "type": "run", "line": "quit"},
        {"id": 6, "type": "run", "line": "look"},  # never reached: the game quit
    ]
    stdin = io.StringIO("".join(json.dumps(r) + "\n" for r in requests))
    stdout = io.StringIO()
    serve(session, stdin, stdout)
    replies = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert replies[0] == {"type": "ready", "protocol": 1}
    by_id = {r.get("id"): r for r in replies[1:]}
    assert by_id[2]["result"]["command"] == "look"
    assert by_id[2]["snapshot"]["room_name"] in by_id[2]["result"]["text"]
    assert by_id[3]["type"] == "snapshot"
    assert by_id[4]["type"] == "error"
    assert by_id[5]["result"]["quit"] is True
    assert 6 not in by_id


def test_a_folder_with_files_in_it_is_not_taken_over_by_default(tmp_path: Path) -> None:
    """Junie's review of #19: opening the panel on a folder must not commit what's in it."""
    folder = tmp_path / "proj"
    folder.mkdir()
    (folder / "secret-work.txt").write_text("not a game file\n", encoding="utf-8")
    session = make_session(tmp_path)
    result = session.start()
    assert result.quit  # the default answer is no
    assert "already has 1 thing(s) in it" in result.text
    assert not (folder / ".azurath").exists() and not (folder / ".git").exists()


def test_answers_for_says_yes_to_one_question_by_its_wording(tmp_path: Path) -> None:
    folder = tmp_path / "proj"
    folder.mkdir()
    (folder / "notes.txt").write_text("mine\n", encoding="utf-8")
    session = make_session(tmp_path)
    result = session.start(answers_for={"Create it now?": "y"})
    assert not result.quit and (folder / ".azurath").is_dir()


# --- Junie's review of #17 -------------------------------------------------------------


def test_answers_are_only_for_their_own_command(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    session.run("help", answers=["y", "y"], answers_for={"Overwrite": "y"})
    assert not session.answers and not session.answers_for
    # A later question takes its default; the leftover "y"s are gone.
    assert session.game.confirm("Overwrite your file?", default=False) is False


def test_a_declined_start_runs_nothing(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    result = session.run("scaffold", answers=["n"])  # the start's "Create it now?" first
    assert result.quit and "Farewell" in result.text
    assert not (tmp_path / "proj").exists()
    again = session.run("look")
    assert again.quit and not (tmp_path / "proj").exists()


def test_a_command_before_start_gives_its_answers_to_the_start_first(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    result = session.run("status", answers=["y", "Grace"])
    assert not result.quit and session.snapshot().player == "Grace"
    assert "XP" in result.text  # and then the command ran


def test_starting_twice_just_looks(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start(answers=["y", "Grace"])
    again = session.start(answers=["y", "Someone else"])
    assert not again.quit and session.snapshot().player == "Grace"
    assert session.snapshot().room_name in again.text


def test_program_output_keeps_its_own_lines(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    script = 'print("x" * 150)\nprint("end")\n'
    (tmp_path / "proj" / "wide.py").write_text(script, encoding="utf-8")
    text = session.run("python wide.py").text
    assert "x" * 150 + "\n" in text  # not wrapped at the console's width


def test_endless_output_is_bounded(tmp_path: Path) -> None:
    from azurath.session import OUTPUT_LIMIT, run_captured

    code, output, stopped = run_captured(
        [sys.executable, "-c", "for _ in range(3000): print('y' * 999)"],
        tmp_path,
        dict(os.environ),
    )
    assert code == 0 and not stopped
    assert len(output) < 2 * OUTPUT_LIMIT + 200
    assert "more characters not shown" in output and output.rstrip().endswith("y")


def test_a_slow_program_is_stopped_but_its_output_kept(tmp_path: Path) -> None:
    from azurath.session import run_captured

    code, output, stopped = run_captured(
        [sys.executable, "-c", "import time\nprint('before', flush=True)\ntime.sleep(30)"],
        tmp_path,
        dict(os.environ),
        timeout=1,
    )
    assert stopped and code == 124 and "before" in output


@pytest.mark.skipif(sys.platform == "win32", reason="uses POSIX shell syntax (& and wait)")
def test_a_stopped_program_takes_what_it_started_with_it(tmp_path: Path) -> None:
    from azurath.session import run_captured

    late = tmp_path / "late.txt"
    child = f"import time; time.sleep(2); open({str(late)!r}, 'w').close()"
    script = f"{shlex.quote(sys.executable)} -c {shlex.quote(child)} & wait"
    _code, _output, stopped = run_captured(["sh", "-c", script], tmp_path, dict(os.environ), 0.5)
    assert stopped
    time.sleep(3)
    assert not late.exists()  # the background child was stopped too


def test_pages_read_counts_every_page_opened(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    if len(session.game.room.pages) < 2:
        pytest.skip("the first room has one page")
    session.run("read 2")
    session.run("read 1")
    assert session.snapshot().pages_read == 2


def test_a_bad_line_gets_an_error_without_the_previous_id(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    stdin = io.StringIO(json.dumps({"id": 5, "type": "snapshot"}) + "\n{not json\n")
    stdout = io.StringIO()
    serve(session, stdin, stdout)
    replies = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert replies[-1]["type"] == "error" and replies[-1]["id"] is None


def test_a_saved_game_picks_its_own_dungeon(tmp_path: Path) -> None:
    make_session(tmp_path).start()  # a pythonwood save in proj
    session = Session(AzurathSettings(workspace=tmp_path / "proj"))
    assert session.game.dungeon.id == "pythonwood"


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM; Windows front ends use taskkill /T")
def test_stopping_the_game_stops_the_program_it_is_running(tmp_path: Path) -> None:
    import signal
    import subprocess

    assert gitcheck.set_global_identity("Ada Lovelace", "ada@example.com").ok
    folder = tmp_path / "proj"
    late = tmp_path / "late.txt"
    game = subprocess.Popen(
        [sys.executable, "-m", "azurath.session", "-d", "pythonwood", "-w", str(folder)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert game.stdin and game.stdout
    game.stdout.readline()  # ready
    game.stdin.write(json.dumps({"id": 1, "type": "start"}) + "\n")
    game.stdin.flush()
    game.stdout.readline()
    (folder / "slow.py").write_text(
        f"import time\ntime.sleep(3)\nopen({str(late)!r}, 'w').close()\n", encoding="utf-8"
    )
    game.stdin.write(json.dumps({"id": 2, "type": "run", "line": "python slow.py"}) + "\n")
    game.stdin.flush()
    time.sleep(1)
    game.send_signal(signal.SIGTERM)
    game.wait(timeout=10)
    time.sleep(3)
    assert not late.exists()


def test_a_check_is_only_shown_in_its_own_room(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    session.start()
    session.run("check")
    first = session.snapshot()
    assert first.last_check is not None
    other = next(r.id for r in first.map if r.id != first.room)
    session.game.state.visit(other)  # walk somewhere else, however it happens
    assert session.snapshot().last_check is None and session.snapshot().check_passed is None
    session.game.state.visit(first.room)
    assert session.snapshot().last_check is not None
