"""Fixes from the kid playtests (docs/playtest-kids.md): clearer checks and hints."""

from __future__ import annotations

import ast
from pathlib import Path

from azurath.checks import run_check
from azurath.content import load_dungeon
from azurath.dungeons.pythonwood.checks import guided, tidy
from azurath.workspace import Workspace

PYTHONWOOD = load_dungeon("pythonwood")


def text(room: str, kind: str, name: str) -> str:
    return PYTHONWOOD.room_text(room, kind, name)


def failures(room: str, ws: Workspace) -> list[str]:
    report = run_check(PYTHONWOOD, room, ws)
    return [
        f"{c.description}\n{c.detail or ''}" for c in report.items if not c.ok and not c.optional
    ]


# --- guided rooms say WHICH step is wrong -------------------------------------------------


def test_the_reference_solutions_have_no_choice_problems() -> None:
    for room in PYTHONWOOD.ordered():
        if not room.guided or not room.quest:
            continue
        for source in room.quest.scaffold.values():
            if source in room.quest.solution.files.values():
                start, right = text(room.id, "scaffold", source), text(room.id, "solution", source)
                assert guided.choice_problems(start, right, right) == [], room.id


def test_a_wrong_choice_left_on_is_caught(tmp_path: Path) -> None:
    """Riley switched on the right line AND a wrong one, and the check passed."""
    right = text("crossroads_guided", "solution", "fork.py")
    both = right.replace("# is_dozen = acorns = 12", "is_dozen = acorns = 12")
    ws = Workspace(tmp_path)
    ws.write("practice/fork.py", both)
    found = failures("crossroads_guided", ws)
    assert any("STEP 3" in f and "isn't the right choice" in f for f in found), found


def test_the_first_wrong_step_is_named(tmp_path: Path) -> None:
    """Sam got STEP 1 wrong, and the check blamed STEP 4."""
    starter = text("variable_grove_guided_math", "scaffold", "abacus.py")
    right = text("variable_grove_guided_math", "solution", "abacus.py")
    start_lines, right_lines = starter.splitlines(), right.splitlines()
    first = next(i for i, (a, b) in enumerate(zip(start_lines, right_lines, strict=True)) if a != b)
    wrong = next(  # a wrong choice in the same STEP
        i
        for i in range(first - 3, first + 4)
        if i != first
        and start_lines[i].lstrip().startswith("# ")
        and "STEP" not in start_lines[i]
        and right_lines[i] == start_lines[i]
    )
    lines = right_lines[:]
    lines[first] = start_lines[first]
    lines[wrong] = start_lines[wrong].replace("# ", "", 1)
    problems = guided.choice_problems(starter, right, "\n".join(lines) + "\n")
    assert problems and problems[0].startswith("STEP 1"), problems


def test_a_stray_space_is_pointed_at() -> None:
    starter = "if True:\n#     print('hi')\n    pass\n"
    current = "if True:\n     print('hi')\n    pass\n"  # only the # deleted
    found = guided.stray_spaces(starter, current)
    assert found and found[0].startswith("line 2")


# --- plain-English messages ---------------------------------------------------------------


def test_syntax_errors_get_a_plain_english_line() -> None:
    assert "missing its partner" in tidy.explain_syntax("unterminated string literal (line 1)")
    assert "==" in tidy.explain_syntax(
        "invalid syntax. Maybe you meant '==' or ':=' instead of '='?"
    )


def test_braces_without_f_are_spotted() -> None:
    tree = ast.parse('name = "Pip"\nprint("{name} is here")\nprint(f"{name} ok")\n')
    found = tidy.braces_without_f(tree)
    assert len(found) == 1 and "line 2" in found[0]


def test_a_return_only_inside_the_if_is_explained() -> None:
    tree = ast.parse(
        "def feed(health, snack):\n"
        "    new = health + snack\n"
        "    if new > 100:\n"
        "        new = 100\n"
        "        return new\n"
    )
    found = tidy.returns_only_inside_if(tree)
    assert found and "line 5" in found[0] and "under the `if`" in found[0]
    fine = ast.parse("def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n")
    assert tidy.returns_only_inside_if(fine) == []


def test_shortcut_messages_use_the_players_own_names() -> None:
    found = tidy.bool_shortcut_problems(ast.parse("is_dry = is_raining == False\n"), "gap.py")
    assert "`not is_raining`" in found[0]


def test_a_missing_import_in_tests_is_explained(tmp_path: Path) -> None:
    from azurath.checks import Report
    from azurath.checks.testing import run_pytest

    ws = Workspace(tmp_path)
    ws.write("actions.py", "def rest(e, h):\n    return e\n")
    ws.write("tests/test_a.py", "def test_rest():\n    assert rest(1, 1) == 1\n")
    report = Report()
    run_pytest(ws, report, "tests/test_a.py", "green")
    assert "add `rest` to the `from ... import ...` line" in report.items[0].detail


# --- the game ------------------------------------------------------------------------------


def test_the_page_count_is_pages_read_not_the_bookmark(make_player) -> None:
    player = make_player(dungeon="pythonwood")
    total = len(player.game.room.pages)
    for _ in range(total + 1):  # read every page, then once more (wraps to page 1)
        player("read")
    assert f"{total}/{total} read" in player("look")


def test_scaffold_points_at_the_file_with_the_work(make_player) -> None:
    player = make_player(dungeon="pythonwood")
    game = player.game
    room = next(r for r in game.dungeon.ordered() if r.id == "tidy_treehouse_guided")
    game.state.visit(room.id)
    out = player("scaffold")
    assert "Next: `edit" in out and "__init__.py`" not in out.split("Next:")[1]


# --- round 2 (Leo) -------------------------------------------------------------------------


def test_print_instead_of_return_is_caught_even_with_pass_deleted() -> None:
    """Leo switched on `print` and deleted the `pass`, so the files no longer lined up."""
    starter = text("function_falls_guided", "scaffold", "stones.py")
    right = text("function_falls_guided", "solution", "stones.py")
    wrong = right.replace("    # print(number * 2)\n", "    print(number * 2)\n", 1)
    wrong = wrong.replace("    return number * 2\n    pass\n", "    # return number * 2\n", 1)
    assert wrong.count("\n") == right.count("\n") - 1
    problems = guided.choice_problems(starter, right, wrong)
    assert problems and problems[0].startswith("STEP 1") and "print(number * 2)" in problems[0]


def test_a_two_space_choice_is_named() -> None:
    starter = "def shout(word):\n#   return word.upper()\n    pass\n"
    current = "def shout(word):\n  return word.upper()\n    pass\n"
    found = guided.badly_indented_choices(starter, current)
    assert found and found[0].startswith("line 2 is pushed in by 2 spaces")


def test_tests_without_the_test_prefix_are_spotted() -> None:
    tree = ast.parse(
        "def describe_works():\n    assert describe('a', 1)\n\n"
        "def test_feed():\n    assert feed(1, 1) == 2\n\n"
        "def helper():\n    return 1\n"
    )
    found = tidy.tests_missing_prefix(tree, "tests/test_actions.py")
    assert len(found) == 1 and "describe_works" in found[0]
    assert tidy.calls_in_tests(tree) == {"feed"}  # describe isn't really tested


def test_pytest_output_is_trimmed_to_what_matters() -> None:
    from azurath.checks.testing import _pytest_summary

    output = "\n".join(
        [
            "=" * 20,
            "Captured stdout call",
            "5",
            "tests/test_a.py:3: in test_x",
            "E   assert 1 == 2",
            "FAILED tests/test_a.py::test_x",
            "=== 1 failed, 2 passed ===",
        ]
    )
    lines = _pytest_summary(output, "fallback")
    assert "Captured stdout call" not in lines and "E   assert 1 == 2" in lines
    assert lines[-1] == "1 failed, 2 passed"


# --- round 2 (Priya, Alex) -----------------------------------------------------------------


def test_a_docstring_below_other_lines_is_explained() -> None:
    tree = ast.parse('def rest(e, h):\n    return e\n    """Sleep a while."""\n')
    found = tidy.missing_docstrings(tree, "critters/actions.py")
    assert "very FIRST line" in found[0] and "line 3" in found[0]


def test_a_return_inside_a_loop_is_explained() -> None:
    tree = ast.parse(
        "def total(team):\n    t = 0\n    for c in team:\n        t += 1\n        return t\n"
    )
    found = tidy.returns_inside_loop(tree)
    assert found and "inside the loop" in found[0]
    ok = ast.parse(
        "def total(team):\n    t = 0\n    for c in team:\n        t += 1\n    return t\n"
    )
    assert tidy.returns_inside_loop(ok) == []


def test_yaml_mistakes_are_explained_in_plain_words() -> None:
    import yaml

    from azurath import yamlstrict
    from azurath.dungeons.pythonwood.checks.quests import explain_yaml

    def explain(source: str) -> str:
        try:
            yamlstrict.load(source, "tests.yml")
        except yamlstrict.StrictYAMLError as exc:
            cause = exc.__cause__ if isinstance(exc.__cause__, yaml.YAMLError) else None
            return explain_yaml(cause, str(exc))
        raise AssertionError("expected a YAML error")

    steps = "on: push\njobs:\n  t:\n    steps:\n      - uses: a\n"
    assert "its own `- `" in explain(steps + "        uses: b\n")
    assert "same column" in explain(steps + "    - uses: b\n")


def test_code_that_never_finishes_gets_a_plain_message(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    ws.write("loop.py", "while True:\n    pass\n")
    result = ws.run_python("loop.py", timeout=1)
    assert "without finishing" in result.output and "`while` loop" in result.output


# --- round 3 (Ben) -------------------------------------------------------------------------


def test_print_instead_of_return_says_why() -> None:
    starter = text("function_falls_guided", "scaffold", "stones.py")
    right = text("function_falls_guided", "solution", "stones.py")
    wrong = right.replace("    # print(number * 2)\n", "    print(number * 2)\n", 1)
    problems = guided.choice_problems(starter, right, wrong)
    assert "must `return` it" in problems[0] and "Only one choice per STEP" in problems[0]


def test_assert_with_one_equals_gets_a_tip(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    ws.write("actions.py", "def feed(h, s):\n    return min(h + s, 100)\n")
    ws.write(
        "tests/test_actions.py",
        "from actions import feed\n\ndef test_feed():\n    assert feed(1, 1) = 2\n",
    )
    found = failures("testing_meadow", ws)
    assert any("two equals signs" in f for f in found), found


def test_imports_with_dots_tip_in_probes(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    result = ws.probe("import no_such_module_here")
    assert any("joined with dots, without `.py`" in f for f in result.failures)


# --- round 2 (Maya) ------------------------------------------------------------------------


def test_a_choice_put_back_without_the_space_counts_as_off() -> None:
    starter = text("trailhead_guided", "scaffold", "signpost.py")
    right = text("trailhead_guided", "solution", "signpost.py")
    # Maya switched a wrong choice back off as `#print(...)`, without the space.
    wrong_line = next(line for line in starter.splitlines() if line.startswith("# print("))
    current = right.replace(wrong_line, "#" + wrong_line[2:], 1)
    assert current != right
    assert guided.choice_problems(starter, right, current) == []


def test_mood_done_line_in_the_else_gets_one_clear_message(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    mood = text("crossroads", "solution", "mood.py").replace(
        '\n\nprint("Mood check done!")', '\n    print("Mood check done!")'
    )
    ws.write("mood.py", mood)
    found = failures("crossroads", ws)
    joined = "\n".join(found)
    assert "only prints some of the time" in joined
    assert "['" not in joined  # no Python list syntax shown to the kid


def test_missing_quotes_and_text_numbers_are_explained(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    ws.write("hello.py", "print(Hello, Pythonwood!)\n")
    assert any("need quotes around them" in f for f in failures("trailhead", ws))
    assert "Numbers don't have quotes" in tidy.explain_runtime(
        "TypeError: unsupported operand type(s) for -=: 'str' and 'int'"
    )


def test_the_hello_bonus_needs_a_comment_of_your_own(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    starter = text("trailhead", "scaffold", "hello.py")
    ws.write("hello.py", starter + 'print("Hello, Pythonwood!")\n')
    report = run_check(PYTHONWOOD, "trailhead", ws)
    bonus = next(c for c in report.items if c.optional)
    assert not bonus.ok


def test_no_indentation_item_before_blocks_exist(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    ws.write("hello.py", '# my program\nprint("Hello, Pythonwood!")\n')
    report = run_check(PYTHONWOOD, "trailhead", ws)
    assert not any("pushed in" in c.description for c in report.items)


def test_quitting_with_a_pop_up_open_does_not_hang(tmp_path: Path) -> None:
    import asyncio

    import pytest

    pytest.importorskip("textual")
    from azurath import gitcheck
    from azurath.settings import AzurathSettings
    from azurath.tui import AzurathApp

    assert gitcheck.set_global_identity("Ada Lovelace", "ada@example.com").ok
    app = AzurathApp(AzurathSettings(workspace=tmp_path / "proj", dungeon="pythonwood"), PYTHONWOOD)

    async def quit_mid_question() -> None:
        async with app.run_test() as pilot:
            for _ in range(100):
                await pilot.pause(0.05)
                if app.question:
                    break
            assert app.question  # "Create it now?"

    asyncio.run(quit_mid_question())
    import time

    for _ in range(100):  # the game thread was told "no" and finishes, instead of waiting forever
        if app._pending is None:
            break
        time.sleep(0.05)
    assert app._pending is None
    assert not (tmp_path / "proj" / ".azurath").exists()  # quitting said no to "Create it now?"


# --- rounds 3 and 4 (Ava, Omar, Zoe) -------------------------------------------------------


def test_a_step_with_uses_and_run_is_refused(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    ws.write(
        ".github/workflows/tests.yml",
        "on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - uses: astral-sh/setup-uv@v6\n        run: uv run pytest\n",
    )
    found = failures("robot_tower", ws)
    assert any("not both" in f for f in found), found


def test_a_crash_names_the_input_that_caused_it(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    ws.write("critters/__init__.py", "")
    ws.write(
        "critters/team.py",
        'def total_health(team):\n    """Add up."""\n    total = 0\n    for c in team:\n'
        '        total += c["health"]\n    return total\n\n\n'
        'def strongest(team):\n    """Best."""\n    best = team[0]\n    for c in team:\n'
        '        if c["health"] > best["health"]:\n            best = c\n'
        '    return best["name"]\n\n\n'
        'def roll_call(team):\n    """Names."""\n    names = []\n    for c in team:\n'
        '        names.append(c["name"])\n    return names\n',
    )
    found = "\n".join(failures("looping_lagoon", ws))
    assert "`strongest([])` crashed" in found and "has no item 0" in found


def test_the_right_answer_typed_over_another_line_counts() -> None:
    starter = text("variable_grove_guided", "scaffold", "acorns.py")
    right = text("variable_grove_guided", "solution", "acorns.py")
    # Zoe "fixed" `# pet name = "Pip"` into `pet_name = "Pip"` instead of switching on line 9.
    current = starter.replace('# pet name = "Pip"', 'pet_name = "Pip"', 1)
    problems = guided.choice_problems(starter, right, current)
    assert problems is not None and not any(p.startswith("STEP 1") for p in problems)


def test_hints_follow_the_failing_function_name(make_player) -> None:
    from azurath.checks import Report

    player = make_player(dungeon="pythonwood")
    game = player.game
    room = game.dungeon.rooms["looping_lagoon"]
    game.state.visit(room.id)
    report = Report()
    report.require(False, "the team functions work", "`strongest([])` crashed: IndexError")
    game.last_report, game.last_report_room = report, room.id
    index = next(i for i, h in enumerate(room.quest.hints) if "strongest([])" in h)
    assert f"Hint {index + 1}/" in player("hint")


# --- round 5 (Mia) -------------------------------------------------------------------------


def test_a_loop_variable_that_never_updates_is_explained() -> None:
    tree = ast.parse(
        "def winner(first, second):\n"
        "    second_health = second['health']\n"
        "    while second_health > 0:\n"
        "        second_health = second['health'] - first['power']\n"
    )
    found = tidy.loop_variables_never_update(tree)
    assert found and "never mentions `second_health`" in found[0]
    good = ast.parse(
        "def winner(first, second):\n    h = 10\n    while h > 0:\n        h = h - 3\n"
    )
    assert tidy.loop_variables_never_update(good) == []


def test_a_hung_program_shows_what_it_printed_before_it_stopped(tmp_path: Path) -> None:
    from rich.console import Console

    from azurath.session import CapturingWorkspace

    console = Console(record=True, width=100)
    ws = CapturingWorkspace(tmp_path, console)
    ws.write("hang.py", "print('test_one PASSED', flush=True)\nwhile True:\n    pass\n")
    import sys

    code = ws.interactive([sys.executable, "hang.py"], timeout=2)
    out = console.export_text()
    assert code == 124 and "test_one PASSED" in out and "without finishing" in out
