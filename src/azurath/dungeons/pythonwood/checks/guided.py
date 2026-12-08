"""Checks for the Pythonwood's guided rooms ("uncomment the right answer").

Each guided room's starter file has numbered STEPs with commented-out choices. The
player uncomments the right line in each step. Checks look at what the code *does*
(its output and values), so uncommenting a wrong choice, or two choices, fails with a
message about that step.
"""

from __future__ import annotations

import ast
import re

from azurath.checks import Report, checks_for, has_main_guard
from azurath.checks.testing import mutation_survives, run_pytest, stub_out
from azurath.content import load_dungeon
from azurath.dungeons.pythonwood.checks import tidy
from azurath.workspace import Workspace

check = checks_for("pythonwood")

UNCOMMENT_TIP = (
    "When you uncomment a line, delete the `#` AND the space after it, and nothing else. "
    "The easiest way: click the line and press Ctrl+/ (Cmd+/ on a Mac)."
)


COMMENTED = re.compile(r"^(\s*)#(.*)$")
STEP = re.compile(r"#\s*STEP\s+(\d+)")


def _switched_on(line: str) -> str | None:
    """A commented line as it reads with `# ` removed (None if it isn't commented)."""
    m = COMMENTED.match(line)
    return None if not m else m.group(1) + m.group(2).removeprefix(" ")


def _hash_removed(line: str) -> str | None:
    """A commented line with only the `#` removed: the classic slip leaves a space."""
    m = COMMENTED.match(line)
    return None if not m or not m.group(2).startswith(" ") else m.group(1) + m.group(2)


def _step_of(lines: list[str], index: int) -> str:
    for i in range(index, -1, -1):
        m = STEP.search(lines[i])
        if m:
            return f"STEP {m.group(1)}"
    return "a STEP"


def stray_spaces(starter: str, current: str) -> list[str]:
    """Lines where the player deleted the `#` but not the space after it."""
    start, now = _comparable(starter.splitlines()), _comparable(current.splitlines())
    if len(start) != len(now):
        return []
    start_lines = starter.splitlines()
    found = []
    for (i, before), (j, after) in zip(start, now, strict=True):
        stray = _hash_removed(before)
        if stray is not None and after == stray and stray != _switched_on(before):
            found.append(
                f"line {j + 1} ({_step_of(start_lines, i)}): you deleted the `#` but not the "
                "space after it, so the line is pushed in one space too far"
            )
    return found


def _comparable(lines: list[str]) -> list[tuple[int, str]]:
    """The lines that matter, with their line numbers: players often delete the `pass`
    placeholders and blank lines, which shouldn't stop us lining the files up."""
    return [(i, line) for i, line in enumerate(lines) if line.strip() not in ("", "pass")]


def choice_problems(starter: str, solution: str, current: str) -> list[str] | None:
    """Which STEPs have the wrong line switched on, or the right one still off.

    None means the file was changed by hand too much to line it up with the starter.
    """
    start = _comparable(starter.splitlines())
    right = _comparable(solution.splitlines())
    now = _comparable(current.splitlines())
    if not (len(start) == len(right) == len(now)):
        return None
    start_lines = starter.splitlines()
    problems: dict[str, str] = {}
    on_lines: dict[str, int] = {}  # how many choices each STEP has switched on
    right_answers: dict[str, list[str]] = {}  # each STEP's right lines
    choices: dict[str, dict[str, bool]] = {}  # each STEP's choices: text -> is it right?
    satisfied: set[str] = set()  # STEPs whose right answer was typed in by hand
    for (i, before), (_, answer), (_, line) in zip(start, right, now, strict=True):
        on = _switched_on(before)
        step = _step_of(start_lines, i)
        if (
            on is not None
            and line in (on, _hash_removed(before))
            and not line.lstrip().startswith("#")
        ):
            on_lines[step] = on_lines.get(step, 0) + 1
        if on is not None and answer != before:
            right_answers.setdefault(step, []).append(answer)
        if on is not None:
            choices.setdefault(step, {})[on.strip()] = answer != before
    for (i, before), (_, answer), (j, line) in zip(start, right, now, strict=True):
        on = _switched_on(before)
        if on is None or before == answer and line == before:
            continue  # not a choice, or a wrong choice left alone
        step = _step_of(start_lines, i)
        if step in problems and not problems[step].endswith("Uncomment one choice."):
            continue  # one message per STEP; a wrong line switched on beats "still off"
        should_be_on = answer != before
        is_on = line in (on, _hash_removed(before))
        if line.lstrip().startswith("#"):
            line = before  # commented out, even if the space after `#` went missing: off
        typed = choices.get(step, {}).get(line.strip())  # another choice of this STEP?
        if line != before and not is_on and typed is True:
            satisfied.add(step)  # the right answer, typed on a neighbouring line: fine
            continue
        if line != before and not is_on and typed is False:
            is_on, should_be_on = True, False  # a wrong choice, typed over this line
        if line != before and not is_on:
            problems[step] = (
                f"{step}: line {j + 1} doesn't match any of the choices. Switch a choice on "
                "exactly as it is: just delete the `# ` (or press Ctrl+/)."
            )
        elif is_on and not should_be_on:
            why = ""
            if line.strip().startswith("print(") and any(
                "return" in a for a in right_answers.get(step, [])
            ):
                why = " `print` only shows the answer on the screen; the function must `return` it."
            elif re.search(r"==\s*(True|False)\b", line):
                why = (
                    " It asks the same question twice: a True/False value already answers "
                    "it, so `x == True` is just `x` (and `x == False` is `not x`)."
                )
            two = (
                " Only one choice per STEP should be switched on."
                if on_lines.get(step, 0) > 1
                else ""
            )
            problems[step] = (
                f"{step}: `{line.strip()}` (line {j + 1}) is switched on, but it isn't the "
                f"right choice.{why}{two} Put its `#` back and try another."
            )
        elif should_be_on and not is_on and step not in problems:
            problems[step] = f"{step}: the right line is still switched off. Uncomment one choice."
    return [
        msg
        for step, msg in problems.items()
        if not (step in satisfied and msg.endswith("Uncomment one choice."))
    ]


def badly_indented_choices(starter: str, current: str) -> list[str]:
    """Uncommented lines pushed in by a number of spaces that isn't a multiple of 4."""
    start, now = starter.splitlines(), current.splitlines()
    found = []
    for j, line in enumerate(now):
        if not line.strip() or line.lstrip().startswith("#") or line in start:
            continue
        spaces = len(line) - len(line.lstrip(" "))
        if spaces % 4:
            found.append(
                f"line {j + 1} is pushed in by {spaces} spaces. Lines inside an `if` or a "
                "`def` need exactly 4 (8 inside both). Was it the right choice?"
            )
    return found


def guided_file(ws: Workspace, r: Report, room: str, rel: str, scaffold: str) -> ast.Module | None:
    """Require the practice file exists, parses, and has been changed from the starter."""
    if not r.file(ws, rel, "Type `scaffold` to get the practice file."):
        return None
    dungeon = load_dungeon("pythonwood")
    starter = dungeon.room_text(room, "scaffold", scaffold)
    current = ws.read(rel) or ""
    tree, error = ws.parse(rel)
    if tree is None:
        raw = error or ""
        # Guided rooms explain indentation themselves (they know which line you switched on).
        detail = raw if "indent" in raw else tidy.explain_syntax(raw)
        strays = stray_spaces(starter, current) or badly_indented_choices(starter, current)
        if strays:
            detail += "\n" + "\n".join(strays) + "\n" + UNCOMMENT_TIP
        elif "expected an indented block" in detail:
            detail += (
                "\nA line ending in `:` needs a line pushed in by 4 spaces underneath it. "
                "Is the line under it still switched off (it starts with `#`)? Or is there a "
                "choice with the right number of spaces?"
            )
        elif any(clue in detail for clue in ("indent", "unindent")):
            detail += "\n" + UNCOMMENT_TIP
        else:
            detail += (
                "\nOne of the lines you uncommented isn't valid Python. Was it the right choice?"
            )
        r.require(False, f"`{rel}` is valid Python", detail)
        return None
    r.require(True, f"`{rel}` is valid Python")
    changed = current.strip() != starter.strip()
    r.require(changed, "you've uncommented your answers", "Uncomment the right line in each STEP.")
    if not changed:
        return None
    quest = dungeon.rooms[room].quest
    source = quest.solution.files.get(rel) if quest else None
    if source:
        problems = choice_problems(starter, dungeon.room_text(room, "solution", source), current)
        if problems is not None:  # None: changed too much to compare; the other checks say why
            r.require(not problems, "each STEP has the right line switched on", "\n".join(problems))
            if problems:
                return (
                    None  # the STEP messages say exactly what to fix; the rest would only blur it
                )
    return tree


def output_is(ws: Workspace, r: Report, rel: str, expected: list[str]) -> bool:
    run = ws.run_python(rel, timeout=20)
    got = [line.rstrip() for line in run.stdout.strip().splitlines()]
    if not run.ok:
        detail = tidy.explain_runtime(run.tail(6))
        if "NameError" in run.output:
            detail += (
                "\nA NameError means Python doesn't know a name. Check that you picked the "
                "right line in every STEP (spelling and capital letters matter)."
            )
        return r.require(False, f"`python {rel}` runs without errors", detail)
    want = "\n".join(expected)
    note = ""
    if any("None" in line for line in got) and not any("None" in line for line in expected):
        note = (
            "\n`None` means a function handed nothing back. Did a STEP use `print` where it "
            "should `return`?"
        )
    return r.require(
        got == expected,
        f"`python {rel}` prints the right thing",
        f"expected:\n{want}\nbut it printed:\n" + ("\n".join(got) or "(nothing)") + note,
    )


def quiz(ws: Workspace, r: Report, module: str, answers: dict[str, tuple[object, str]]) -> None:
    """Each variable must hold the right answer; ``answers`` maps name -> (value, step)."""
    lines = [
        "import importlib",
        f"quiz = importlib.import_module({module!r})",
    ]
    for name, (value, step) in answers.items():
        lines.append(
            f"expect(getattr(quiz, {name!r}, None) == {value!r}, "
            f"{f'{step}: ' + 'pick the right answer for `' + name + '`'!r} "
            f"+ ('' if hasattr(quiz, {name!r}) else ' (nothing is uncommented yet)'))"
        )
    r.probe(ws.probe("\n".join(lines)), "every STEP has the right answer")


# --- the nine guided rooms ---------------------------------------------------------------


@check("trailhead_guided")
def trailhead_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/signpost.py"
    if guided_file(ws, r, "trailhead_guided", rel, "signpost.py") is None:
        return
    output_is(ws, r, rel, ["Hello from the Signpost!", "I am ready to code!"])


@check("variable_grove_guided")
def variable_grove_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/acorns.py"
    if guided_file(ws, r, "variable_grove_guided", rel, "acorns.py") is None:
        return
    if not output_is(ws, r, rel, ["<class 'float'>", "Pip 3 1.5 True"]):
        return
    r.probe(
        ws.probe("""
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                from practice import acorns
            expect(acorns.pet_name == "Pip", "STEP 1: pet_name should hold the text Pip")
            expect(type(acorns.age) is int, "STEP 2: age should be the whole number 3 (an int), no quotes")
            expect(type(acorns.height) is float, "STEP 3: height should be 1.5 with a DOT (a float), no quotes")
            expect(acorns.is_hungry is True, "STEP 4: is_hungry should be True (capital T, no quotes)")
        """),
        "each variable holds the right type of value",
    )


@check("variable_grove_guided_math")
def variable_grove_guided_math(ws: Workspace, r: Report) -> None:
    rel = "practice/abacus.py"
    if guided_file(ws, r, "variable_grove_guided_math", rel, "abacus.py") is None:
        return
    if output_is(ws, r, rel, ["acorns=26 share=4 leftover=1"]):
        return
    r.probe(
        ws.probe("""
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                from practice import abacus
            share = getattr(abacus, "each_share", None)
            expect(type(share) is int, f"STEP 3: each_share should be a WHOLE number. `/` gives {13 / 3}, `//` gives {13 // 3}")
            expect(getattr(abacus, "leftover", None) == 1, "STEP 4: the remainder of 13 shared by 3 is 1 (that's `%`)")
        """),
        "the sums use the right operators",
    )


@check("variable_grove_guided_strings")
def variable_grove_guided_strings(ws: Workspace, r: Report) -> None:
    rel = "practice/words.py"
    tree = guided_file(ws, r, "variable_grove_guided_strings", rel, "words.py")
    if tree is None:
        return
    output_is(
        ws, r, rel, ["PIP ACORNSWORTH", "P", "Pip Acornsworth has 15 characters", "hiphiphip"]
    )
    problems = tidy.braces_without_f(tree) or tidy.values_in_fstring_braces(tree)
    r.require(
        not problems, "STEP 5: the f-string has variable NAMES in its { }", "\n".join(problems)
    )


@check("variable_grove_guided_order")
def variable_grove_guided_order(ws: Workspace, r: Report) -> None:
    rel = "practice/brackets.py"
    if guided_file(ws, r, "variable_grove_guided_order", rel, "brackets.py") is None:
        return
    quiz(
        ws,
        r,
        "practice.brackets",
        {
            "answer_one": (2 + 3 * 4, "STEP 1 (times happens before plus)"),
            "answer_two": ((2 + 3) * 4, "STEP 2"),
            "average": ((8 + 4) / 2, "STEP 3 (brackets first, then divide)"),
            "answer_four": (2**3 * 2, "STEP 4 (powers happen before times)"),
            "total": (3 * 2 + 1, "STEP 5"),
        },
    )
    output_is(ws, r, rel, ["14 20 6.0 16 7"])


@check("variable_grove_guided_increment")
def variable_grove_guided_increment(ws: Workspace, r: Report) -> None:
    rel = "practice/tally.py"
    tree = guided_file(ws, r, "variable_grove_guided_increment", rel, "tally.py")
    if tree is None:
        return
    if not output_is(ws, r, rel, ["16 Hi!"]):
        return
    operators = {type(n.op).__name__ for n in ast.walk(tree) if isinstance(n, ast.AugAssign)}
    r.require(
        {"Add", "Sub", "Mult"} <= operators,
        "you used `+=`, `-=` and `*=`",
        "Each STEP has a choice using one of them.",
    )


@check("crossroads_guided")
def crossroads_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/fork.py"
    if guided_file(ws, r, "crossroads_guided", rel, "fork.py") is None:
        return
    expected = ["Lots of acorns!", "Off we go!", "A dozen acorns!", "The squirrel is busy."]
    if not output_is(ws, r, rel, expected):
        got = ws.run_python(rel, timeout=20).stdout
        if "Off we go!" not in got:
            r.require(
                False,
                "STEP 2: `Off we go!` is after the if",
                'It\'s rainy, so a line pushed in under `if weather == "sunny":` never runs. '
                "Pick the choice that isn't pushed in.",
            )
        return
    quiz(
        ws,
        r,
        "practice.fork",
        {"is_dozen": (True, "STEP 3"), "mood": ("busy", "STEP 4"), "acorns": (12, "STEP 3")},
    )
    r.require(
        not tidy.indentation_problems(ws.read(rel) or "", rel),
        "every block is pushed in by exactly 4 spaces",
        "\n".join(tidy.indentation_problems(ws.read(rel) or "", rel)),
    )


@check("function_falls_guided")
def function_falls_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/stones.py"
    if guided_file(ws, r, "function_falls_guided", rel, "stones.py") is None:
        return
    if not output_is(ws, r, rel, ["42"]):
        return
    r.probe(
        ws.probe("""
            import contextlib, io
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                from practice import stones
                d, g, big, small = stones.double(4), stones.greet("Ada"), stones.is_big(11), stones.is_big(10)
                b = stones.bonus(2)
                loud = stones.shout("hi") if hasattr(stones, "shout") else None
            expect(d == 8, f"STEP 1: double(4) should return 8, but it returned {d!r}")
            expect(g == "Hi, Ada!", f"STEP 2: greet('Ada') should return 'Hi, Ada!', but it returned {g!r}")
            expect(big is True and small is False, "STEP 3: is_big should be True for 11 and False for 10")
            expect(b == 30, f"STEP 4: bonus(2) should be (2 + 1) * 10 = 30, but it returned {b!r}. Brackets first!")
            expect(loud == "HI", f"STEP 5: shout('hi') should return 'HI', but it returned {loud!r}")
            expect(out.getvalue().strip() == "42", "the functions should RETURN their answers, not print them")
        """),
        "every function returns the right answer",
    )
    problems = tidy.indentation_problems(ws.read(rel) or "", rel)
    r.require(not problems, "every function is pushed in by exactly 4 spaces", "\n".join(problems))


@check("shortcut_trail_guided")
def shortcut_trail_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/gap.py"
    tree = guided_file(ws, r, "shortcut_trail_guided", rel, "gap.py")
    if tree is None:
        return
    if not output_is(ws, r, rel, ["True False True False", "Take an umbrella!"]):
        return
    quiz(
        ws,
        r,
        "practice.gap",
        {"needs_umbrella": (True, "STEP 3"), "is_dry": (False, "STEP 4")},
    )
    problems = tidy.bool_shortcut_problems(tree, rel)
    r.require(not problems, "you took the shortcut every time", "\n".join(problems))


@check("testing_meadow_guided")
def testing_meadow_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/test_practice_pen.py"
    if guided_file(ws, r, "testing_meadow_guided", rel, "test_practice_pen.py") is None:
        return
    r.probe(
        ws.probe("""
            from practice.test_practice_pen import add_berries
            got = add_berries(2, 3)
            why = " (`None` means it handed nothing back: `print` only shows the answer, the function must `return` it)" if got is None else ""
            expect(got == 5, f"STEP 2: add_berries(2, 3) should be 5, not {got!r}{why}")
            expect(add_berries(4, 0) == 4, "STEP 2: add_berries(4, 0) should be 4")
        """),
        "`add_berries` is finished (GREEN step)",
    )
    if not run_pytest(ws, r, rel, "`pytest practice` is GREEN"):
        return
    survived, output = mutation_survives(ws, rel, rel, stub_out(["add_berries"]))
    r.require(
        not survived,
        "your tests catch a broken `add_berries` (they can go RED)",
        "Did you uncomment both tests (STEP 1 and STEP 3), with the right answers?\n" + output,
    )


@check("tidy_treehouse_guided")
def tidy_treehouse_guided(ws: Workspace, r: Report) -> None:
    for rel in ("practice/__init__.py", "practice/sorting_shed/__init__.py"):
        if not r.file(ws, rel, "Type `scaffold` to get the practice files."):
            return
    if (
        guided_file(ws, r, "tidy_treehouse_guided", "practice/sorting_shed/rules.py", "rules.py")
        is None
    ):
        return
    rel = "practice/sorting_shed/shed.py"
    tree = guided_file(ws, r, "tidy_treehouse_guided", rel, "shed.py")
    if tree is None:
        return
    r.probe(
        ws.probe("""
            from practice.sorting_shed import rules, shed
            expect(getattr(rules, "MAX_COINS", None) == 50, "STEP 1: rules.py needs MAX_COINS = 50")
            expect(shed.add_coins(40, 5) == 45, f"STEP 4: add_coins(40, 5) should be 45, not {shed.add_coins(40, 5)!r}")
            expect(shed.add_coins(45, 10) == 50, "STEP 4: add_coins(45, 10) should stop at MAX_COINS (50)")
        """),
        "the shed adds coins up to MAX_COINS",
    )
    fn = next((f for f in tidy.functions(tree) if f.name == "add_coins"), None)
    doc = ast.get_docstring(fn) if fn else None
    r.require(
        bool(doc) and "coin" in doc.lower(),
        "STEP 3: `add_coins` has a helpful docstring",
        "Pick the docstring that explains what the function does.",
    )
    magic = tidy.magic_numbers(tree, {50})
    r.require(not magic, "STEP 4: no magic number 50 in `shed.py`", "\n".join(magic))


@check("backpack_burrow_guided")
def backpack_burrow_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/packing_quiz.py"
    if guided_file(ws, r, "backpack_burrow_guided", rel, "packing_quiz.py") is None:
        return
    quiz(
        ws,
        r,
        "practice.packing_quiz",
        {
            "package": ("code someone else wrote that you can borrow", "STEP 1"),
            "backpack_folder": (".venv", "STEP 2"),
            "add_command": ("uv add cowsay", "STEP 3"),
            "dev_command": ("uv add --dev pytest", "STEP 4"),
            "save_in_git": (["pyproject.toml", "uv.lock"], "STEP 5"),
            "init_command": ("uv init --bare --no-workspace", "STEP 6"),
        },
    )


@check("looping_lagoon_guided")
def looping_lagoon_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/lily_pads.py"
    if guided_file(ws, r, "looping_lagoon_guided", rel, "lily_pads.py") is None:
        return
    if not output_is(ws, r, rel, ["BERRY", "14"]):
        return
    r.probe(
        ws.probe("""
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                from practice import lily_pads
            expect(lily_pads.snacks == ["berry", "acorn", "seed"], "STEP 1: snacks should be a LIST in square brackets")
            for words, want in ((["ab", "c"], 3), ([], 0), (["seed"], 4)):
                got = lily_pads.count_letters(words)
                expect(got == want, f"STEP 3: count_letters({words!r}) should be {want}, not {got!r}")
        """),
        "the list and the loop work",
    )


@check("robot_tower_guided")
def robot_tower_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/robot_quiz.py"
    if guided_file(ws, r, "robot_tower_guided", rel, "robot_quiz.py") is None:
        return
    quiz(
        ws,
        r,
        "practice.robot_quiz",
        {
            "commit": ("a save point of your whole project", "STEP 1"),
            "ci": ("Continuous Integration", "STEP 2"),
            "robot_runs": ("every time you push", "STEP 3"),
            "workflow_folder": (".github/workflows", "STEP 4"),
            "when_red": ("fix it before anything else", "STEP 5"),
        },
    )


@check("critter_arena_guided")
def critter_arena_guided(ws: Workspace, r: Report) -> None:
    rel = "practice/training_ring.py"
    tree = guided_file(ws, r, "critter_arena_guided", rel, "training_ring.py")
    if tree is None:
        return
    result = ws.probe(
        """
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            from practice import training_ring
        expect(out.getvalue() == "", "STEP 3: importing the file shouldn't run main(). Use the __name__ line")
        for health, power, want in ((10, 3, 4), (9, 3, 3), (1, 5, 1), (0, 5, 0)):
            got = training_ring.rounds_to_win(health, power)
            expect(got == want, f"STEPS 1-2: rounds_to_win({health}, {power}) should be {want}, not {got!r}")
    """,
        timeout=20,
    )
    if result.crashed and "without finishing" in result.output:
        r.require(
            False,
            "the loop finishes",
            "The loop never stopped. Did you uncomment BOTH lines of its body?",
        )
        return
    r.probe(result, "the while loop counts the hits")
    r.require(has_main_guard(tree), 'STEP 3: the `if __name__ == "__main__":` line is uncommented')
    output_is(ws, r, rel, ["It takes 4 hits to win."])
