# Working on Azurath

Azurath is a Python MUD that teaches Python by having the player build a real project.
The game, its dungeons, and the players' projects all have to work on **Windows, macOS
and Linux** (CI runs all three), so follow these rules.

## Rules

- **No symbolic links. Ever.** Don't commit symlinks, and don't create them in code,
  tests, scripts or the reference solutions (`os.symlink`, `Path.symlink_to`,
  `ln -s`, `mklink`). On Windows, creating a symlink needs admin rights or Developer
  Mode, and git checks them out as plain text files unless `core.symlinks` is on.
  Instead:
  - to put a command on PATH, use `azurath.workspace.write_python_shim()` (it writes a
    `python.cmd` on Windows and an executable `sh` script elsewhere)
  - to share a file between places, copy it, or read it from its one real location
  - `tests/test_portability.py` fails if a symlink is tracked or a symlink call
    appears in the code
- **Delete folders with `azurath.workspace.remove_tree()`**, not `shutil.rmtree()`. git
  marks its object files read-only, and Windows refuses to delete read-only files.
- **Shell commands differ per OS.** Player-facing `!` commands run in PowerShell on
  Windows and `$SHELL` elsewhere. Tests that rely on POSIX shell syntax must be skipped
  on Windows (`@pytest.mark.skipif(sys.platform == "win32", ...)`), and lesson text
  should give PowerShell variants.
- **Paths:** use `pathlib`, always open text files with `encoding="utf-8"`, and never
  hard-code `/` or `\\` separators in paths you build.

- **YAML schemas are JSON Schema**, in `src/azurath/schemas/*.schema.json`, not Python
  code. Every tracked `.yaml`/`.yml` needs a rule in `tests/test_yaml_schemas.py`. Load
  YAML with `azurath.yamlstrict` (rejects duplicate keys) and validate with
  `azurath.yamlschema`.

## Checks before you finish

Run the following from the repository root. PowerShell:

```powershell
uv run ruff check .
if ($LASTEXITCODE -eq 0) { uv run ruff format --check . }
uv run pytest -q          # fast tests
uv run pytest -m slow -q  # plays every dungeon with the reference solutions
```

On macOS and Linux, the equivalent commands are:

```sh
uv run ruff check . && uv run ruff format --check .
uv run pytest -q
uv run pytest -m slow -q
```

Content work has Junie guidance in `.junie/skills/` (`add-room`, `verify-room`,
`playtest`) and review prompts in `.junie/agents/` (`lesson-reviewer`, `playtester`,
`quest-breaker`). See `docs/dungeons.md` for how dungeons are laid out. The room verifier
script is maintained at `.claude/skills/verify-room/verify_room.py`; Junie instructions
reuse that canonical script instead of maintaining a second copy.

When the current Junie client cannot delegate to a project agent, read the matching
`.junie/agents/<name>.md` prompt and follow it in the current session. Report that this
was a self-review rather than an independent agent run; do not claim a delegation occurred.
