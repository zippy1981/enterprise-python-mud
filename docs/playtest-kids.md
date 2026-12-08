# Kid playtests of the Pythonwood (Textual UI)

Simulated playtesters play the Pythonwood in `azurath tui` as **12-year-olds who have
never coded**. Each plays a stretch of the dungeon from the screen alone. When a kid is
stuck (doesn't know what to do next, or fails `check` twice without understanding why),
**Dad**, a senior developer, steps in. He helps, and he writes down what went wrong.
Each round's notes drive the next round's fixes. Testers play through
`.claude/skills/playtest/tui_play.py`, which drives the real TUI headlessly.

## Where it ended up

| Stretch | Last tester (round) | Verdict | Dad stepped in |
|---|---|---|---|
| The Signpost → The Crossroads | Zoe (4), never coded, never used Scratch | playable with occasional help | once |
| The Stepping Stones → The Testing Meadow | Omar (4) | playable with occasional help | twice (both `None`, since fixed) |
| The Practice Pen → The Backpack Burrow | Ben (3) | playable with occasional help | once (since fixed) |
| The Lily Pad Steps → The Critter Arena | Mia (5) | playable with occasional help | once (the never-ending loop, since fixed) |

Over the rounds, Dad's interventions went from "the game can't continue" to "explain one idea once". Every stretch was last rated playable on a recent build. The fixes after Omar's and Mia's notes come after their runs, and haven't been played since.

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

### Alex: The Lily Pad Steps → The Critter Arena (the end)
Reached the epilogue, no `solution`. Dad stepped in three times.

**Dad's notes**
1. **Looping Lagoon: `return total` indented inside the `for`.** The check said "total_health gave 30… should be 165" while ✔ "every block is pushed in by exactly 4 spaces" made Alex think his indentation was fine.
2. **Robot Tower: a `- ` step indented 4 spaces instead of 6.** PyYAML said `expected <block end>, but found '-'`. Alex deleted the dash, and the next error pointed at a correct line.
3. **Critter Arena: a `while` loop that never ended froze the game.** In-game `pytest` hung, and `check` sat on "The runes examine your code…" for 8+ minutes. Alex had recomputed `attack()` on dictionaries that never change.

**Other findings**
- The Lily Pad Steps quizzes lists and `for` before the Lagoon teaches them. The Robot Workshop asks what CI stands for, and where workflows live, before the Tower explains either.
- "Run the file to see what it does" in quiz rooms, where the file prints nothing.
- The Robot Tower hint "starts with `- ` and lines up" rendered as "-  and lines up".

### Changes after round 1

**Talking to the kid**
- The TUI asks the game's questions in **pop-ups** (Yes/No buttons, or a text box). Before, they were silently answered with defaults, so git never learned the kid's name and the first save failed. Whatever the command printed so far shows first, so the kid knows what's being asked.
- `hint` shows **one new hint**, aimed at the first STEP the last `check` failed, not the next one in order. `hints` lists the ones already seen.
- Typing `uv add rich` (or `git`, `pip`, `mkdir`…) without `!` gets "put `!` in front: `!uv add rich`".
- `log` with no commits says "No save points yet" instead of git's `fatal:` message.
- "(using the game's Python; your project has no .venv yet)" became "(using the game's Python)".
- `scaffold`'s "Next: edit …" points at the file with STEPs or TODOs, never an empty `__init__.py`.
- Paths in output are shown relative to the project (`practice/x.py`, not a 100-character temp path).
- The tome's "read · n/N" counts pages actually read, not where the bookmark is.

**Checks that explain the real problem**
- Guided rooms compare your file to the starter and the answer, **STEP by STEP**:
  - "STEP 3: `is_dozen = acorns = 12` (line 33) is switched on, but it isn't the right choice";
  - "STEP 1: the right line is still switched off";
  - "line 16: you deleted the `#` but not the space after it".
  - This fixes the two-answers pass and the STEP 4 blame for a STEP 1 mistake.
- SyntaxErrors get a plain-English line ("A quote is missing its partner…", "One `=` stores a value. To ASK… use `==`").
- Indentation errors explain themselves ("The line after one ending in `:` must be pushed in 4 spaces").
- f-strings:
  - `"{name}"` without the `f` is spotted ("put `f` before the first quote");
  - the NAMES check no longer ticks ✔ when there's no f-string at all;
  - the sentence failures have their own heading.
- Function Falls: "your `return` on line 10 is inside the `if`, so it only runs when the `if` is True…".
- Calls show as `feed(50, 10)`, not `feed(50, 10,)`, and "returned nothing (`None` means 'no answer')".
- Shortcut messages use the player's own names: "`is_raining == False` asks the same question twice… just write `not is_raining`".
- pytest `NameError: name 'rest' is not defined` adds "add `rest` to the `from ... import ...` line".

**Lessons**
- The Stepping Stones opens with **"What's a function?"** (recipe, `def`, ingredients, `return`, calling).
- The full "How a guided path works" page is only in the first guided room; later rooms get a one-line reminder plus a page on their own topic:
  - "What's a test?" (test, `assert`, pytest, red/green, importing what you test);
  - "Files, folders and imports" (module, package, import, docstring, magic number);
  - "Borrowing code with uv" (the second meaning of *package*, uv, `--no-workspace`, `.venv`, the dev pocket, the lock file).
- The Testing Meadow says to add `rest` to the import line, and calls `is_tired(20)` a bonus, as the check does.
- The Tidy Treehouse no longer asks for `!mkdir critters` after `scaffold` has made it.
- Fixed:
  - the "4 spaces between # and print" hint;
  - "four functions" (there are five);
  - the broken one-line `if … else` tables;
  - Hazel's stray ```` ``` ````.
- Explained before use: `elif`, `pass`, *string*, *snake_case*.
- Expected output goes in a code block.

**TUI**
- Quest and Starter buttons in a tidy 4-wide grid.
- The checklist folds done items ("✔ 5 things done"), shows only what's left, renders `code` and **bold** without the punctuation, and says "Well done! Off you go: north to …" once the quest is complete.
- It's remembered per room between sessions.
- The map has one heading per lesson ("◐ Functions 1/2"). Only the current lesson is open, and it scrolls to ▶ you.


## Round 2

Three new kids on the round 1 fixes. They made **at least one realistic mistake in every room** on purpose, and rated each error message.

### Maya: The Signpost → The Crossroads (fresh computer, never used Scratch)
Ten rooms finished; Dad stepped in three times. Rated *helped*:
- "you deleted the `#` but not the space after it";
- "A bracket is missing its partner";
- "has { } but no `f` in front of the quote… Put `f` before the first quote" (her favourite);
- "One `=` stores a value. To ASK… use `==`";
- "pushed in by 2 spaces, but it should be exactly 4".

**Dad's notes**
1. **"Put its `#` back" failed when Maya typed `#print(...)` without the space.** The game still counted the line as switched on.
2. **She "fixed" a wrong choice (`height = 1,5` → `1.5`) instead of switching the right one on.** The message said the right code "isn't the right choice".
3. **Crossroads: `Mood check done!` inside the `else`.** Seven near-identical lines in Python list syntax (`['I'm doing OK.']`). "But I DID print Mood check done!"

**Other findings**
- `print(Hello, Pythonwood!)` gave only "invalid syntax". `health = "50"` gave a raw `TypeError … 'str' and 'int'`.
- Abacus Hollow still blamed STEP 4 for a STEP 1 mistake, in a second ✘ after the STEP message.
- The hello.py starter's own comment ticked the "you left a comment" bonus.
- Hello World showed an indentation item before indentation is taught.
- The harness, and the real TUI, never exited while a pop-up was open.
- The game opened with git questions before any story. "Commit" wasn't explained when it happened.
- The intro assumed Scratch ("If you've made things in Scratch…").
- Some pages opened with a bare table or code block. The Signpost said "Remember, Python skips anything after a #" before comments are taught.

### Leo: The Stepping Stones → The Testing Meadow
Six rooms finished; Dad stepped in once. The new messages rated *helped me fix it*:
- "This line needs a colon";
- "your `return` on line 9 is inside the `if`…";
- "line 17 is indented with a TAB";
- "STEP 2: `print(basket + picked)` … isn't the right choice";
- "add `rest` to the `from ... import ...` line".

**Dad's note:** a test called `describe_says_name_and_health` (no `test_`) got ✔ "there are tests for describe", but pytest never ran it, so Grizzle got through and Leo couldn't see why.

**Other findings**
- **Stepping Stones gave ✔ for `print` instead of `return`.** Leo had also deleted a `pass` line, so the files no longer lined up and the STEP comparison quietly passed.
- A 2-space choice gave "unexpected indent" at the `pass` below it, not at the line Leo changed.
- Friendly messages were buried under 20–25 lines of raw pytest output, and "returned None" was repeated about 7 times.
- The Testing Meadow's examples used `== True`, one room after the Shortcut Trail said not to.
- The button said "Starter", but every message says `scaffold`. It stayed enabled in rooms with no starter files.

### Priya: The Sorting Shed → The Training Ring
Nine rooms finished; Dad stepped in twice. The STEP messages, the `!uv` tip and the "Change `from actions import ...` to `from critters.actions import ...`" message all *helped*.

**Dad's notes**
1. **"`rest()` has no docstring": "It DOES have one!"** It was on the line after `return`.
2. **Robot Tower: two steps written without their `- `.** PyYAML said "found '?'". Once the YAML was valid, the duplicate `uses:` had silently replaced the checkout step, and the check said the checkout was missing.
3. The Lily Pad Steps, Robot Workshop and Training Ring quiz lists/`for`, CI/`.github/workflows` and `while`/`__name__` before teaching them.

**Other findings**
- `import Cowsay` got ✔ "imports a package you borrowed" next to ✘ "No module named 'Cowsay'".
- Forgetting to uncomment `main()` gave "look for a choice with the right number of spaces".
- `!git mv` prints nothing, so it isn't clear whether it worked.
- Map headings lost their counts off the right edge, and the Items box was cut off.

### Changes after Alex (round 1) and round 2

**Checks and messages**
- **Code that never finishes is stopped, in plain words.** "Your code ran for 20 seconds without finishing… Is there a `while` loop that never ends? Check that the thing it tests changes each time round." pytest inside `check` stops after 60 s, each Grizzle run after 60 s, and programs in the TUI after 120 s. The Arena also suggests changing health variables, not re-running `attack()`.
- **Guided rooms line files up even when a `pass` or blank line was deleted.** If the files can't be lined up, the STEP item is left out rather than ticked. A choice line that was edited by hand is called out.
- A choice pushed in by 2 or 3 spaces is named by its own line number. "Expected an indented block" now asks whether the line under the `:` is still switched off.
- In guided output, "`None` means a function handed nothing back. Did a STEP use `print` where it should `return`?"
- Each function's wrong answer is reported once, not once per test value.
- pytest output in `check`:
  - the plain-English line comes first;
  - then only the failure locations, the `E` lines and the score;
  - no captured output or dividers.
- Test files:
  - tests that `assert` but don't start with `test_` get "…so pytest skips it. Rename it `test_…`";
  - "there are tests for…" only counts calls inside real tests.
- Late docstrings: "`rest()` has a note on line 28, but a docstring only counts as the very FIRST line under `def`. Move it up".
- `return` inside a loop: "the `return` on line 9 is inside the loop, so the function stops on the very first go round" (Lagoon and Arena).
- Robot Tower YAML errors come first in plain words. "Two 'uses' lines ended up in the same step… Each step starts with its own `- `" and "the spaces don't line up. Every step's `- ` must start in the same column as `- uses: actions/checkout@v4`" come before the parser's message. Duplicate keys are now an error instead of silently replacing a step.
- `import Cowsay` gets "Python cares about capital letters… Try `import cowsay`".

**Lessons**
- The Lily Pad Steps opens with "Lists and loops", the Robot Workshop with "Save points and robots" (commit, push, CI, YAML, `.github/workflows`), and the Training Ring with "Loops that wait, and main()" (`while`, Ctrl+C, `__name__`).
- Quiz rooms say "this file doesn't print anything, so there's no need to run it". The Practice Pen says `pytest practice`.
- The Testing Meadow's examples and starter use `assert is_tired(19)` and `assert not is_tired(20)`.
- The Robot Tower dash hint is reworded so it renders properly.

**TUI and game**
- `read` after the last page says "That was the last page (3/3). `read 1` starts again…" instead of silently starting over.
- The **Scaffold** button (was "Starter") is greyed out when a quest has no starter files.
- Wrapped lines in the check panel line up under their own text.
- A `!` command that prints nothing says "✔ done (it printed nothing, which means it worked)".
- Map headings are shortened so the "1/2" count stays visible. The map shrinks to fit, so the Items box shows.

## Round 3

### Ben: The Practice Pen → The Backpack Burrow
**"All six rooms can be finished by a 12-year-old with occasional help."** No room blocked, and Dad stepped in once.

Messages rated *helped*, several *excellent*:
- "…its name doesn't start with `test_`, so pytest skips it";
- "add `rest` to the `from ... import ...` line";
- "a docstring only counts as the very FIRST line under `def`";
- "Python cares about capital letters… Try `import rich`";
- the `!uv` tip;
- the STEP messages.

**Dad's note:** the Packing Porch taught `uv add rich`, but the Burrow's `fun.py` only shows `cowsay`, so Ben didn't know what to call on `rich`.

**Other findings**
- `assert feed(1, 1) = 2` gave only "invalid syntax".
- A probe's `ModuleNotFoundError` was labelled "Unexpected error", which sounds like the game crashed, and didn't say "dots, no `.py`".
- A wrong guided choice said *that* it's wrong but not *why* (`print` vs `return`). Two choices switched on in one STEP weren't called out.
- In-game `pytest` collection errors printed 30 lines of `importlib` internals.
- `!git rm -r --cached .venv` printed 726 lines into the story pane.
- The TUI showed `**dev**` with its asterisks.
- Barnaby's Backpack ran two lines together.
- The map still showed 🔒 on a room whose way had opened.

### Ava: The Lily Pad Steps → The Critter Arena (the end)
Finished the game, no `solution`. Dad stepped in three times. Rated *helped*:
- "the `return` on line 13 is inside the loop, so the function stops on the very first go round" (*excellent*);
- the YAML "same column" message;
- the STEP messages;
- "Is the line under it still switched off?"

**Dad's notes**
1. **Looping Lagoon: `strongest([])` crashed with "Unexpected error: IndexError: list index out of range".** Ava didn't know which team caused it. Hint 1 was about something the scaffold had already done.
2. **Robot Tower: a step with both `uses:` and `run:` passed `check`,** though GitHub refuses it.
3. **Critter Arena: a `while` loop that never ended.** In the TUI, the story pane stayed blank for 81 s: no echo of the command, no "working…". The plain-English message that the plain terminal game shows never reached her through the playtest driver, which stopped waiting after 30 s.

### Changes after round 3 (Ben)
- **Guided messages:**
  - The Packing Porch's example is `uv add cowsay`, matching the Burrow.
  - A wrong `print` choice says "`print` only shows the answer on the screen; the function must `return` it".
  - Two choices switched on in one STEP say "Only one choice per STEP should be switched on".
  - Messages end with full stops.
- **Errors in plain words:**
  - `assert x = y` adds "`assert` compares, so it needs two equals signs: `==`".
  - Probe errors say "Your code stopped with an error: …", plus "Imports name the folders and the file joined with dots, without `.py`" for `ModuleNotFoundError`.
  - In-game `pytest` defaults to `-q --tb=short`.
- **TUI:**
  - Program output over 60 lines shows the first 20 and last 10 lines, with "… (N more lines) …" between.
  - `**bold**` renders in check lines in both panes.
  - Barnaby's Backpack is a bullet list.
  - The map shows ○ (open) for a room you can now walk to, instead of 🔒.

### Changes after Maya (round 2)
- **Guided STEP comparison:**
  - A line put back with `#` and no space counts as switched off.
  - A wrong choice typed over another line is recognised as that wrong choice.
  - Where one STEP has several problems, the wrong line that's switched on is reported first.
  - A choice that's been edited is still reported as "doesn't match any of the choices".
- **When a guided room finds a wrong STEP, it stops there.** The room's own value checks (the Abacus "STEP 4: the remainder of 13…") no longer add a second, misleading ✘.
- **Crossroads:**
  - When only `Mood check done!` is missing in some cases, one message: "only prints some of the time. It's pushed in under one of the blocks; move it back to the left edge".
  - Otherwise at most two cases, written as plain text (`should print: I'm doing OK. / Mood check done!`).
- Plain-English help:
  - "Words that Python should print need quotes around them" for `print(Hello…)`;
  - "One side is text (it has quotes) and the other is a number…" for `TypeError … 'str' and 'int'`;
  - a NameError note in run failures.
- The hello.py bonus needs a comment *of your own*. Files with no blocks yet don't get an indentation item.
- **Quitting the TUI with a pop-up open answers it "no", so nothing hangs.** For "Create it now?" that means no project gets created after you've left. The harness exits promptly too.
- The forest welcome comes **before** the git questions. A save point is announced as "💾 Save point made: git commit -m …".
- The intro adds "if you've never coded at all, you're ready too". The Signpost explains that a `#` makes a **comment**.
- Lead-in sentences for the Abacus, Tally Tree (with *incrementing*/*decrementing*), Forked Path and Crossroads pages.


## Round 4

Two fresh kids on the newest build, on the first half of the game, which had changed the most.

### Zoe: The Signpost → The Crossroads (never coded, never used Scratch)
**"Yes, this stretch is playable for a 12-year-old who has never coded, with occasional help."** Ten rooms finished, with Dad needed once. Variable Grove's errors "taught well".

Rated *helped*:
- "One side is text (it has quotes) and the other is a number… `health = 50`, not `health = "50"`" (*the best message in this stretch*);
- "Words that Python should print need quotes around them";
- "Only one choice per STEP should be switched on";
- "'Mood check done!' only prints some of the time… move it back to the left edge".

**Dad's note:** Zoe "fixed" `# pet name = "Pip"` in place to `pet_name = "Pip"` instead of switching on the right line. The check said "the right line is still switched off", but her code was right.

**Other findings**
- Bramble and Fern assume you've used Scratch.
- The Forked Path's STEP 4 bullet packs `elif`, `pass`, "placeholder" and "empty block" together.
- "(change it with --workspace PATH or the AZURATH_WORKSPACE env var)" means nothing at 12. Every `quest` printed the full workspace path.
- An end-of-line `# comment` didn't count for the hello.py bonus.
- "Off you go: west to The Forked Path, east to…" offered the way back.

### Omar: The Stepping Stones → The Testing Meadow
**"Yes, this stretch is playable for a 12-year-old first-time coder with occasional help."** Dad stepped in twice, both for the same idea: a function giving back `None`.

**Dad's notes**
1. **Practice Pen: "STEP 2: add_berries(2, 3) should be 5, not None".** pytest's captured output showed `5`, so Omar thought it *was* 5. The `print` choice wasn't explained.
2. **Testing Meadow: `rest` with its only `return` inside the `if`** got "Is there a `return` that always runs?" Omar could *see* a `return`.

**Other findings**
- Function Falls showed ✔ "every function always reaches a `return`" for a `describe` with no `return` at all.
- `ask if` at Function Falls gave away the whole `is_tired` answer.
- The Meadow showed Part 2 (`rest`) ✘ rows while Omar was still on Part 1.
- "Edge case" and "mutation testing" were never explained.
- Wrong `== True` choices weren't told *why*.

### Changes after rounds 3 and 4 (Ava, Zoe, Omar)
- **The TUI shows the command straight away**, plus "⏳ working… (if this takes ages, a loop in your code may never end)" for `check`, `pytest`, `python` and `!` commands. The stray "The runes examine your code…" spinner line is gone. The playtest driver waits up to 3 minutes.
- **Explaining `None`:**
  - The Practice Pen says "(`None` means it handed nothing back: `print` only shows the answer, the function must `return` it)".
  - The Testing Meadow (and Function Falls) say "your `return` on line N is pushed in under the `if`, so it only runs when the `if` is True… Move it back out to 4 spaces".
  - A function with no `return` at all gets "has no `return` at all, so it hands back nothing (`None`)".
- **The Testing Meadow goes in order.** Part 1 must have tests for `feed`, `describe` and `is_tired` before any Part 2 rows appear. Then "Part 2: there are tests for `rest`", then "Part 2: `actions.py` has a `rest` function… Your rest tests should be red now".
- **Guided rooms:**
  - The right answer typed over a neighbouring line counts.
  - A wrong `== True` choice explains "It asks the same question twice…".
- **Looping Lagoon:**
  - "`strongest([])` crashed: IndexError… An empty list has no item 0, so `team[0]` fails. Handle the empty team first."
  - Hint 1 is now about the empty team.
- **Robot Tower:** a step with both `uses:` and `run:` fails, with "give the `run:` its own step".
- **Hints:** with no STEP to match, `hint` picks the one that names the same function as the first ✘ (`strongest`, `rest`…).
- **No Scratch assumed:** Bramble ("like a labelled box in your room. (If you've used Scratch…)") and Fern ("*if* it's raining, take an umbrella… (In Scratch, it's the if then block.)").
- The Forked Path's STEP 4 is split into three short bullets.
- No `--workspace`/env-var line on first run. `quest` says "`workspace` shows where your files are" instead of printing a long path.
- The hello.py bonus counts an end-of-line `# comment`, and says how to earn it.
- "Off you go" lists only the way forward.
- `ask if` uses `is_hungry`, not the quest's answer. *Edge case* and *mutation* are explained where they first appear.


## Round 5

### Mia: The Lily Pad Steps → The Critter Arena (the end, newest build)
**"Yes, this stretch is playable for a 12-year-old first-time coder with occasional help."** Five rooms were smooth. Dad stepped in once, in the Arena.

Every deliberate slip got a precise message, rated *helped*:
- `snacks[1]`;
- a `return` inside the loop (*excellent*);
- `strongest([])` crashing;
- a stray space;
- a wrong quiz answer;
- YAML out of line;
- `uses:` + `run:` in one step;
- a forgotten `main()`.

**Dad's notes**
1. **Arena: the never-ending loop.** Mia had written `second_health = second["health"] - first["power"]` inside the `while`. The check said "keep it in variables and change those", and she said "I DO!". What she needed to hear was that the new health must start from the old one.
2. **After Dad's fix it still hung, in her 0-power draw test.** The timeout threw away pytest's output, so nothing said which test was stuck. In-game `pytest` waited 2 minutes, then said "exit code 124".

### Changes after round 5 (Mia)
- **The Arena now spots the exact mistake:** "line 14: `second_health = second['health'] - first['power']` starts again from scratch each time round: the right-hand side never mentions `second_health`, so it gets the same number every time and the loop never ends. Work the new value out from the old one…" The first Arena hint is about this, and about the 0-power draw.
- **Shorter waits:**
  - In-game `python` and `pytest` in the TUI stop after 30 s.
  - pytest inside `check` stops after 30 s, as does each Grizzle run.
- **A program that's stopped still shows what it printed first.** In-game `pytest` now runs with `-v`, so the last `PASSED` names the test before the one that hung. The game says so instead of "exit code 124".
- The YAML reader's raw text is gone from the Robot Tower message; the plain-words line is enough.
- Before the first check, the sidebar quest card shows the task's first line ("Make a file called `hello.py` that prints exactly…").
