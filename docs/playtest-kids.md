# Kid playtests of the Pythonwood (Textual UI)

Simulated playtesters play the Pythonwood in `azurath tui` as **12-year-olds who have
never coded**. Each plays a stretch of the dungeon from the screen alone. When a kid is
stuck (doesn't know what to do next, or fails `check` twice without understanding why),
**Dad**, a senior developer, steps in. He helps, and he writes down what went wrong.
Each round's notes drive the next round's fixes. Testers play through
`.claude/skills/playtest/tui_play.py`, which drives the real TUI headlessly.

## Round 1

Four testers, one per quarter of the dungeon.

### Sam: The Signpost → The Forked Path (fresh computer)
Nine rooms finished, no `solution`. Dad stepped in twice.

**Dad's notes**
1. **The git questions answered themselves.** "Set them now? [Y/n]", "Your name for commits:", then at once "No problem. The game can't commit…": the TUI couldn't take an answer. After the first QUEST COMPLETE, raw `fatal: unable to auto-detect email address` appeared. Dad typed the `!git config` commands himself.
2. **Abacus Hollow blamed the wrong STEP.** Sam got STEP 1 wrong, but the check said "STEP 4: the remainder of 13 shared by 3 is 1". STEP 4 was already right, so Sam broke it trying to fix it.
3. **The f-string checks ticked ✔ "variable NAMES in its { }" when there was no `f` at all.** The "sentence should include the name" failures were filed under "your variables hold the right kinds of values".

**Other findings**
- Hints come in STEP order. Sam's mistake was in STEP 5, so it took all three hints to reach it.
- "SyntaxError: unterminated string literal" is jargon for a missing quote.
- Forked Path STEP 1: picking the 0-space choice gave the tip "delete the # AND the space". Sam had done that; the real problem was the 4 spaces.
- Words before they're taught: `elif`, `pass`, snake_case.
- Tracebacks show a 100-character temp path that wraps over 2–3 lines.
- TUI: no Quest or Scaffold buttons. The checklist forgets the last check on relaunch. The map pushes Items off the screen.

### Riley: The Forked Path → The Shortcut Trail
Six rooms finished, no `solution`. Dad stepped in twice.

**Dad's notes**
1. **The Stepping Stones has Riley finish functions before anything says what a function is.** `def`, "call" and `return` are explained at Function Falls, the *next* room. Riley got through by matching hint text to the choices.
2. **"`feed(50, 10)` returned nothing (None). Did you forget `return`?"** But Riley *had* a `return`, indented inside the `if`. The ✔ on indentation made this more confusing.
3. **An indentation error pointed at a line Riley never touched.** She'd deleted only the `#`, leaving a stray space; Python complained at the next line.

**Other findings**
- A guided check passed with a **wrong choice still uncommented** alongside the right one (`is_dozen = acorns = 12`).
- The hint said "4 spaces between the # and print", but there are 5 (`# ` plus 4).
- Hidden Gap and Shortcut Trail tables squeezed `if … return True else: return False` onto one line, which isn't valid Python.
- Hazel's talk ended in a stray ```` ``` ```` (a code fence closed on the same line as a quote).
- The page counter went backwards ("read · 1/2 read" after reading both).
- Words before they're taught: "condition", `None`, `python -c "from actions import …"`.
- The map opened at the top, not at the current room. Lesson headings repeated ("Variables: …" ×5).

### Jordan: The Practice Pen → The Backpack Burrow
Six rooms finished, no `solution`. Dad stepped in twice.

**Dad's notes**
1. **Testing Meadow: `NameError: name 'rest' is not defined`.** Jordan had added `rest` to actions.py but not to the test file's `from actions import …` line. Four hints, none about the import.
2. **The Packing Porch quizzes uv, `.venv` and `--no-workspace` before the Backpack Burrow teaches them.** "Package" also means two different things in two rooms (your own folder vs code you download).

**Other findings**
- Words before they're taught: test/assert/pytest in the Pen; import/docstring/package/module in the Shed.
- `scaffold` said "Next: edit practice/__init__.py", which is a file with nothing to do.
- Tidy Treehouse: after `scaffold` made `critters/`, the quest said `!mkdir critters`, which fails with "File exists" in red.
- Typing `uv add …` without `!` gave "I don't know how to 'uv'".
- `hint` reprints every earlier hint, building a wall of text.
- "(using the game's Python; your project has no .venv yet)" on every `python`, before .venv is taught.
- The quest says the edge `is_tired(20)` is required, but `check` treats it as a bonus.
- The TUI showed `**dev**` with its asterisks; a 20-item checklist pushed the buttons and map off-screen; the quest box stayed "Type check…" after the quest was done.

### Alex: The Lily Pad Steps → The Critter Arena
(pending)
