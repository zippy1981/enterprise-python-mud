---
name: playtest
description: Drive the Azurath MUD non-interactively to see exactly what a player sees, for checking rendering, command behaviour, lesson flow and quest feedback after a change. Use when asked to try, run, demo or screenshot the game, or to confirm a gameplay change works in the real CLI rather than just in unit tests.
---

# Playtest the game

The game reads commands from stdin, so you can script a session by piping input. Run it
in a scratch directory so the project folder it creates is disposable. Pick the dungeon
with `--dungeon` (`uv run azurath dungeons` lists them); without it, a fresh folder shows a
menu, which takes one more line of input. Use the command block for your shell.

PowerShell:

```powershell
$repo = (Get-Location).Path
$play = Join-Path $env:TEMP ("azurath-playtest-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $play | Out-Null
Push-Location $play
$env:COLUMNS = '100'
$env:PYTHONUTF8 = '1'
@('y', 'Tester', 'look', 'read', 'talk', 'quest', 'scaffold', 'check', 'hint', 'map', 'quit') -join "`n" |
    uv run --project $repo azurath --dungeon pythonwood
Pop-Location
Remove-Item Env:COLUMNS
Remove-Item Env:PYTHONUTF8
```

macOS/Linux:

```sh
REPO=$(pwd)
PLAY=$(mktemp -d) && cd "$PLAY"
printf 'y\nTester\nlook\nread\ntalk\nquest\nscaffold\ncheck\nhint\nmap\nquit\n' \
  | PYTHONUTF8=1 COLUMNS=100 uv run --project "$REPO" azurath --dungeon pythonwood
cd "$REPO"
```

* On a fresh workspace the first two answers are **"Create it now? → y"** and **your
  name**. On later runs the game greets you and goes straight to the prompt.
* `COLUMNS=100` gives stable wrapping. Add `--no-color` for plain text, or leave colour on
  to check styling.
* State persists in `<project>/.azurath/save.json` (`questboard/` for enterprise,
  `critter-quest/` for pythonwood), so a second piped session resumes
  where the first stopped.
* Editors are interactive. On macOS/Linux, set `EDITOR=cat` (or `true`) to stand in for
  a blocking editor. Use a noninteractive executable appropriate to Windows on Windows.

## Jump to a room without solving everything

Forward exits only open once the earlier quests are complete. To start a session standing
in a later room, with every earlier room solved, committed and marked complete in the save,
run the following from the repository root with a **new empty** scratch directory:

PowerShell:

```powershell
$repo = (Get-Location).Path
$play = Join-Path $env:TEMP ("azurath-playtest-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $play | Out-Null
uv run python .claude/skills/verify-room/verify_room.py <room_id> --dungeon <id> --setup-only $play
Push-Location $play
$env:COLUMNS = '100'
$env:PYTHONUTF8 = '1'
@('look', 'read', 'quest', 'scaffold', 'check', 'quit') -join "`n" |
    uv run --project $repo azurath
Remove-Item Env:COLUMNS
Remove-Item Env:PYTHONUTF8
Pop-Location
```

macOS/Linux:

```sh
REPO=$(pwd)
PLAY=$(mktemp -d)
uv run python .claude/skills/verify-room/verify_room.py <room_id> --dungeon <id> --setup-only "$PLAY"
cd "$PLAY"
printf 'look\nread\nquest\nscaffold\ncheck\nquit\n' | PYTHONUTF8=1 COLUMNS=100 uv run --project "$REPO" azurath
cd "$REPO"
```

The scratch directory must not already contain that dungeon's project folder.

After inspecting the scratch workspace, return to the repository root and remove only that
directory (using `$play` in PowerShell or `"$PLAY"` on macOS/Linux):

```text
uv run python -c "from pathlib import Path; from azurath.workspace import remove_tree; import sys; remove_tree(Path(sys.argv[1]))" <scratch-directory>
```

This handles read-only git objects on Windows.

## What to look for

* Markdown renders cleanly: tables have no stray `|`, code blocks are highlighted, and
  nothing in square brackets has vanished (rich markup eats unescaped `[...]`).
* `check` output: every ✘ explains what was expected and what was found, and the hint
  text points somewhere useful.
* Completing a quest shows the XP, the item, the git commit and the unlocked exit.
* Lock behaviour: forward exits are blocked until the quest passes; backward exits are
  always open.

For automated assertions, prefer the `make_player` fixture in `tests/conftest.py`, which
drives `Game.handle()` and returns the captured output of each command. See
`tests/test_game.py` for examples.
