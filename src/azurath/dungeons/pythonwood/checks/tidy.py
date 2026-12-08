"""Tidy-code rules for the Pythonwood: names, docstrings, short functions, no magic numbers.

Each helper returns a list of plain-language problems (empty means tidy), so a
check can show a young player exactly what to fix.
"""

from __future__ import annotations

import ast
import re

SNAKE_CASE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")
CONSTANT_CASE = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$")

Function = ast.FunctionDef | ast.AsyncFunctionDef


def functions(tree: ast.Module) -> list[Function]:
    return [n for n in ast.walk(tree) if isinstance(n, Function)]


def top_level_names(tree: ast.Module) -> list[str]:
    """Variable names assigned at the top of a file (not inside functions)."""
    names: list[str] = []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if isinstance(node, ast.AnnAssign | ast.AugAssign):
            targets = [node.target]
        names.extend(t.id for t in targets if isinstance(t, ast.Name))
    return names


def name_problems(names: list[str]) -> list[str]:
    problems = []
    for name in dict.fromkeys(names):  # keep order, drop repeats
        if CONSTANT_CASE.match(name):
            continue  # a CAPITALS setting is fine
        if len(name) < 3:
            problems.append(f"`{name}` is too short to explain itself; try a longer, clearer name")
        elif not SNAKE_CASE.match(name):
            problems.append(f"`{name}` isn't snake_case (lowercase words joined by underscores)")
    return problems


def missing_docstrings(tree: ast.Module, rel: str) -> list[str]:
    problems = []
    for fn in functions(tree):
        if ast.get_docstring(fn):
            continue
        late = next(
            (
                n
                for n in fn.body[1:]
                if isinstance(n, ast.Expr)
                and isinstance(n.value, ast.Constant)
                and isinstance(n.value.value, str)
            ),
            None,
        )
        if late is not None:
            problems.append(
                f"`{fn.name}()` in {rel} has a note on line {late.lineno}, but a docstring only "
                "counts as the very FIRST line under `def`. Move it up, so it sits right "
                f"under the `def` line (line {fn.lineno})."
            )
        else:
            problems.append(f"`{fn.name}()` in {rel} (line {fn.lineno}) has no docstring")
    return problems


def long_functions(tree: ast.Module, rel: str, limit: int = 25) -> list[str]:
    problems = []
    for fn in functions(tree):
        length = (fn.end_lineno or fn.lineno) - fn.lineno + 1
        if length > limit:
            problems.append(
                f"`{fn.name}()` in {rel} is {length} lines long (the limit is {limit}); "
                "split it into smaller helper functions"
            )
    return problems


def magic_numbers(tree: ast.Module, numbers: set[int]) -> list[str]:
    """Places where one of ``numbers`` appears as a bare literal inside a function."""
    found = []
    for fn in functions(tree):
        for node in ast.walk(fn):
            if isinstance(node, ast.Constant) and type(node.value) is int and node.value in numbers:
                found.append(f"line {node.lineno}: `{node.value}` (give it a name in rules.py)")
    return found


def prints_inside_functions(tree: ast.Module) -> list[str]:
    return [
        f"`{fn.name}()` calls print() (line {node.lineno}); return the value instead"
        for fn in functions(tree)
        for node in ast.walk(fn)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]


def has_loop(tree: ast.AST) -> bool:
    return any(isinstance(n, ast.For | ast.While | ast.comprehension) for n in ast.walk(tree))


def values_in_fstring_braces(tree: ast.Module) -> list[str]:
    """f-string ``{...}`` slots holding a plain value (``{30}``, ``{"Sparky"}``) instead of a name."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FormattedValue) and isinstance(node.value, ast.Constant):
            found.append(
                f"line {node.lineno}: `{{{node.value.value!r}}}` has a value in the braces. "
                "Put the variable's NAME there instead, like `{health}`"
            )
    return found


def indentation_problems(source: str, rel: str) -> list[str]:
    """Blocks that aren't indented with exactly 4 more spaces than the line that opens them.

    Python itself accepts any consistent indent (2 spaces, a tab, 8 spaces), but the
    Pythonwood insists on 4 spaces, the way almost every Python project does. Only the
    lines that *start* a block are checked, so lines that carry on inside brackets or a
    triple-quoted string may line up however they like.
    """
    import io
    import tokenize

    problems: list[str] = []
    levels = [0]
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return problems  # the "valid Python" check explains this one
    for tok in tokens:
        if tok.type == tokenize.INDENT:
            line = tok.start[0]
            if "\t" in tok.string:
                problems.append(
                    f"{rel} line {line} is indented with a TAB. Use 4 spaces instead "
                    "(in VS Code, the Tab key types 4 spaces for you in a .py file)"
                )
                levels.append(levels[-1] + 4)
                continue
            width, want = len(tok.string), levels[-1] + 4
            if width != want:
                problems.append(
                    f"{rel} line {line} is pushed in by {width} spaces, but it should be "
                    f"exactly {want} (4 more than the line that starts its block)"
                )
            levels.append(want)  # judge the lines inside by where this one should be
        elif tok.type == tokenize.DEDENT:
            levels.pop()
    return problems


def bool_shortcut_problems(tree: ast.Module, rel: str) -> list[str]:
    """Long ways of writing a True/False answer that have a shortcut.

    * ``if x < 20: return True`` / ``else: return False`` is just ``return x < 20``
    * ``x == True`` is just ``x``, and ``x == False`` is ``not x``
    """

    def returns_bool(body: list[ast.stmt]) -> bool | None:
        if len(body) == 1 and isinstance(body[0], ast.Return):
            value = body[0].value
            if isinstance(value, ast.Constant) and type(value.value) is bool:
                return value.value
        return None

    problems: list[str] = []
    for fn in functions(tree):
        statements = fn.body
        for i, node in enumerate(statements):
            if not isinstance(node, ast.If):
                continue
            first = returns_bool(node.body)
            other = returns_bool(node.orelse) if node.orelse else None
            if other is None and not node.orelse and i + 1 < len(statements):
                other = returns_bool([statements[i + 1]])
            if first is not None and other is not None and first != other:
                answer = "the comparison" if first else "`not` the comparison"
                problems.append(
                    f"`{fn.name}()` in {rel} (line {node.lineno}) uses an if to return True or "
                    f"False. Return {answer} directly, like `return energy < 20`"
                )
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for op, right in zip(node.ops, node.comparators, strict=True):
                if (
                    isinstance(op, ast.Eq | ast.NotEq | ast.Is | ast.IsNot)
                    and isinstance(right, ast.Constant)
                    and type(right.value) is bool
                ):
                    name = ast.unparse(node.left)
                    short = name if right.value is True else f"not {name}"
                    problems.append(
                        f"{rel} line {node.lineno}: `{ast.unparse(node)}` asks the same question "
                        f"twice. `{name}` is already True or False, so just write `{short}`"
                    )
    return problems


SYNTAX_HELP = [
    (
        "unterminated string literal",
        'A quote is missing its partner: every `"` needs a closing `"`.',
    ),
    ("unterminated triple-quoted", 'A `"""` is missing its closing `"""`.'),
    (
        "was never closed",
        "A bracket is missing its partner: every `(` needs a `)`, every `[` a `]`.",
    ),
    ("unmatched ')'", "There's a `)` with no `(` to match it."),
    ("expected ':'", "This line needs a colon `:` at the end (after `if`, `else`, `def`, `for`…)."),
    (
        "Maybe you meant '==' or ':=' instead of '='",
        'One `=` stores a value. To ASK "is it equal?" use two: `==`.',
    ),
    ("invalid decimal literal", "A name can't start with a number (`2nd_place` → `second_place`)."),
    ("unexpected indent", "This line is pushed in, but nothing above it asks for that."),
    (
        "invalid syntax. Perhaps you forgot a comma?",
        'Words that Python should print need quotes around them: `print("Hello")`.',
    ),
    ("unindent does not match", "This line's spaces don't line up with the lines above it."),
    ("expected an indented block", "The line after one ending in `:` must be pushed in 4 spaces."),
]


def explain_syntax(detail: str) -> str:
    """Add a plain-English line to a SyntaxError message, for the clues it recognises."""
    for clue, help_text in SYNTAX_HELP:
        if clue in detail:
            return f"{detail}\n{help_text}"
    return detail


def braces_without_f(tree: ast.Module) -> list[str]:
    """Plain strings with `{name}` in them: the player forgot the `f` of an f-string."""
    inside = {
        id(v) for node in ast.walk(tree) if isinstance(node, ast.JoinedStr) for v in ast.walk(node)
    }
    found = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in inside
            and re.search(r"\{[A-Za-z_]\w*\}", node.value)
        ):
            found.append(
                f"line {node.lineno}: {node.value!r} has {{ }} but no `f` in front of the quote, "
                "so Python prints the braces as they are. Put `f` before the first quote."
            )
    return found


def returns_only_inside_if(tree: ast.Module) -> list[str]:
    """Functions whose only `return`s sit inside an `if`, so they sometimes return None."""
    problems = []
    for fn in functions(tree):
        top = [n for n in fn.body if isinstance(n, ast.Return)]
        nested = [
            n
            for stmt in fn.body
            if isinstance(stmt, ast.If)
            for n in ast.walk(stmt)
            if isinstance(n, ast.Return)
        ]
        has_else = any(isinstance(s, ast.If) and s.orelse for s in fn.body)
        if not nested and not top and not any(isinstance(n, ast.Return) for n in ast.walk(fn)):
            problems.append(
                f"`{fn.name}()` has no `return` at all, so it hands back nothing (`None`). "
                "Use `return` to hand the answer back (not `print`)"
            )
            continue
        if nested and not top and not has_else:
            line = nested[-1].lineno
            problems.append(
                f"`{fn.name}()`: your `return` on line {line} is pushed in under the `if`, so it "
                "only runs when the `if` is True. The rest of the time the function hands back "
                "nothing (`None`). Move the `return` back out to 4 spaces, below the `if`"
            )
    return problems


def tests_missing_prefix(tree: ast.Module, rel: str) -> list[str]:
    """Functions in a test file that look like tests (they assert) but that pytest skips."""
    return [
        f"`{node.name}()` in {rel} (line {node.lineno}) has an `assert` but its name doesn't "
        f"start with `test_`, so pytest skips it. Rename it `test_{node.name}`"
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and not node.name.startswith("test")
        and any(isinstance(n, ast.Assert) for n in ast.walk(node))
    ]


def calls_in_tests(tree: ast.Module) -> set[str]:
    """Names called inside `test_...` functions (calls elsewhere don't test anything)."""
    names = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
            for call in ast.walk(node):
                if isinstance(call, ast.Call):
                    func = call.func
                    if isinstance(func, ast.Name):
                        names.add(func.id)
                    elif isinstance(func, ast.Attribute):
                        names.add(func.attr)
    return names


def loop_variables_never_update(tree: ast.Module) -> list[str]:
    """`while x_health > 0:` loops whose body sets `x_health` from scratch every time round."""
    problems = []
    for loop in (n for n in ast.walk(tree) if isinstance(n, ast.While)):
        watched = {n.id for n in ast.walk(loop.test) if isinstance(n, ast.Name)}
        for node in ast.walk(loop):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if not isinstance(target, ast.Name) or target.id not in watched:
                continue
            used = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)}
            if target.id not in used:
                problems.append(
                    f"line {node.lineno}: `{ast.unparse(node)}` starts again from scratch each "
                    f"time round: the right-hand side never mentions `{target.id}`, so it gets "
                    f"the same number every time and the loop never ends. Work the new value "
                    f"out from the old one, like `{target.id} = hit({target.id}, ...)`."
                )
    return problems


def returns_inside_loop(tree: ast.Module) -> list[str]:
    """A `return` in a loop's body (with nothing after the loop): it ends on the first go."""
    problems = []
    for fn in functions(tree):
        for i, stmt in enumerate(fn.body):
            if not isinstance(stmt, ast.For | ast.While):
                continue
            later_return = any(isinstance(n, ast.Return) for n in fn.body[i + 1 :])
            direct = [n for n in stmt.body if isinstance(n, ast.Return)]
            if direct and not later_return:
                problems.append(
                    f"`{fn.name}()`: the `return` on line {direct[0].lineno} is inside the loop, "
                    "so the function stops on the very first go round. Move it out to line up "
                    "with the `for`, so it runs after the loop has finished"
                )
    return problems


RUNTIME_HELP = [
    (
        "unsupported operand type(s)",
        "One side is text (it has quotes) and the other is a number. Numbers don't have "
        'quotes: `health = 50`, not `health = "50"`.',
    ),
    ("can only concatenate str", "You can't + text and a number. Use an f-string instead."),
    (
        "NameError",
        "A NameError means Python doesn't know that name. Check spelling and capitals, "
        "and words that are text need quotes around them.",
    ),
]


def explain_runtime(detail: str) -> str:
    """Add a plain-English line to an error a program stopped with."""
    for clue, help_text in RUNTIME_HELP:
        if clue in detail:
            return f"{detail}\n{help_text}"
    return detail
