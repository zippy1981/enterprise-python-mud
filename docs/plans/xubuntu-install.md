# Plan: installing Azurath on a 12-year-old's Xubuntu laptop

**Goal:** a grown-up runs one command, once. From then on the kid double-clicks an
**Azurath** icon and plays the Pythonwood in the split-screen UI. There are no terminal
commands, no `sudo`, no vim, and nothing to update by hand.

**Target:** Xubuntu 24.04 LTS (Xfce, `xfce4-terminal`, Mousepad), and the same steps on
22.04. The steps mostly carry over to other Ubuntu flavours.

## What it takes today, and why that's too much

Today a kid would need to:

1. Open a terminal and know what one is.
2. `sudo apt install git curl`. This needs a grown-up's password, and Ubuntu 24.04
   doesn't ship git or curl by default.
3. Paste `curl -LsSf https://astral.sh/uv/install.sh | sh`, then open a *new* terminal
   so `uv` is on `PATH`.
4. `git clone …`, `cd`, `uv sync --extra tui`, `uv run azurath tui --dungeon pythonwood`.
5. Come back next time: open the terminal, `cd` to the right folder, remember the command.

Other snags from the code and the playtests:

- **The editor.** Outside VS Code, `edit` falls back to `vim`, then `nano`.
  `choose_editor` doesn't know **Mousepad** (Xubuntu's own editor) or `xdg-open`. A kid
  who types `edit hello.py` lands in vim.
- **The project folder** defaults to `./critter-quest` *in whatever folder the game
  started in*. From a desktop icon, that's wherever the launcher happens to run.
- **The terminal window.** The TUI needs about 120×36 to fit. Xfce's terminal opens at
  80×24 with a small font.
- **Network.** The Backpack Burrow needs PyPI (`uv add cowsay`). School Wi-Fi can block it.
- **git identity.** The pop-ups handle it now, but a kid shouldn't have to decide on an
  email. A grown-up should set it during install.

## The plan

### Phase 1: one install command for the grown-up (`install-xubuntu.sh`)

A script in the repo, run with:

```bash
wget -qO- https://raw.githubusercontent.com/zippy1981/enterprise-python-mud/main/scripts/install-xubuntu.sh | bash
```

We use `wget`, not `curl`, because Ubuntu ships `wget` but not `curl`. The script is
idempotent and safe to run again. It explains each step in plain words.

1. **System packages (the only `sudo` step).** Check for `git`. If it's missing, run
   `sudo apt-get install -y git`, which asks for the grown-up's password once. This needs
   nothing else from apt: Python itself comes from uv.
2. **uv:** install it to `~/.local/bin` with the official installer, if it isn't there
   already.
3. **Azurath as a tool:** `uv tool install "azurath[tui] @ git+https://github.com/zippy1981/enterprise-python-mud"`.
   Later, once the package is published, this becomes `uv tool install "azurath[tui]"`.
   - The game gets its own isolated Python (uv fetches one if the system's is too old),
     and an `azurath` command lands in `~/.local/bin`.
   - There's no repo checkout for the kid to break.
4. **git identity:** ask the grown-up for the kid's first name and an email. Suggest a
   made-up `firstname@example.com` and explain that it's visible in commits. Set them
   with `git config --global`.
5. **Project folder:** write `~/.config/azurath/azurath.toml` with
   `dungeon = "pythonwood"`, `workspace = "~/critter-quest"` and
   `editor = "mousepad"`. Pydantic-settings already reads `azurath.toml`. We add
   `~/.config/azurath/` to its search path, so the settings don't depend on where the
   game starts.
6. **Desktop launcher:** write `~/.local/share/applications/azurath.desktop` and a copy
   on `~/Desktop`, marked trusted with `gio set … metadata::trusted true` so Xfce
   doesn't warn. It runs:
   ```
   xfce4-terminal --title=Azurath --geometry=130x40 --font="Monospace 13" --hide-menubar -x azurath tui
   ```
   It falls back to `x-terminal-emulator` on other desktops. The icon is a small PNG
   shipped in the package.
7. **Check that it works:** run `azurath --version` and `azurath dungeons`, and test
   network access to PyPI with `uv pip download --no-deps cowsay` into a temp folder.
   Print a green "All set! Double-click Azurath on the desktop." or a specific fix.
8. **Uninstall:** `install-xubuntu.sh --uninstall` removes the tool, the launcher and the
   config. It leaves `~/critter-quest` alone, because that's the kid's work.

### Phase 2: changes in the game so the launcher works well

- **Mousepad first on Linux desktops.** `choose_editor` gets a GUI-editor step, used
  when there's a display (`DISPLAY` or `WAYLAND_DISPLAY`):
  - `AZURATH_EDITOR`/config first;
  - then `code` if installed;
  - then `mousepad`, `gedit`, `gnome-text-editor`, `kate`;
  - then `xdg-open`;
  - and only then vim or nano.

  Mousepad isn't blocking, so the TUI keeps running beside it.
- **Mousepad settings for Python:** on first install, the installer sets 4-space soft
  tabs, line numbers and Python highlighting, via `xfconf-query -c mousepad` or
  Mousepad's settings file. Tab then types 4 spaces, as the Pythonwood expects.
- **Config from `~/.config/azurath/`:** read `azurath.toml` from the XDG config folder as
  well as the current folder.
- **A size check.** If the window is smaller than 110×32, the TUI shows "Make this window
  bigger (or press Ctrl+- to shrink the text)" instead of a squashed layout.
- **Offline-friendly Backpack Burrow.** If PyPI can't be reached, explain it ("the
  internet is blocked, ask a grown-up") instead of showing a raw uv error. Possibly
  pre-cache `cowsay` and `pytest` at install time with `uv cache`.
- **An `update` command and launcher action:** "Update Azurath" runs
  `uv tool upgrade azurath`. The `.desktop` file gets an *Update* action in its
  right-click menu.

### Phase 3 (optional): VS Code for older kids

`install-xubuntu.sh --with-vscode` installs VS Code from Microsoft's apt repository
(`sudo`) and sets up the game's **Pythonwood profile**, which turns off AI completions.
The launcher can then open the project in VS Code alongside the TUI. Phase 1 keeps
Mousepad as the default because it's light, has no extensions and has nothing to sign
into.

### Phase 4 (later): no terminal at all

Once the browser UI (#20) or a desktop wrapper (#16) lands, the launcher can open that
instead. Packaging as a `.deb`, Snap or Flatpak only makes sense then; for now
`uv tool install` is simpler to keep up to date.

## How we'll know it works

1. **CI job "xubuntu install":** an `ubuntu:24.04` container with `xfce4-terminal` and
   `mousepad` installed.
   - Run `install-xubuntu.sh` non-interactively (`--name Test --email test@example.com`).
   - Assert the launcher file, the config and `azurath --version`.
   - Play the first room headlessly with `.claude/skills/playtest/tui_play.py`.
   - Run `--uninstall`.
2. **A fresh Xubuntu 24.04 VM**, tested by hand once: install with a grown-up's
   password, then double-click the icon. Mousepad opens on `edit`, a quest commits, and
   the TUI fits the window.
3. **A kid playtest of the install itself.** A simulated grown-up follows only the
   one-page instructions. Then a simulated 12-year-old, who is never shown a terminal
   command, plays the first three rooms from the desktop icon. Record Dad's notes as in
   `docs/playtest-kids.md`.

## What the kid and the grown-up get

- **A one-page "For grown-ups" sheet** (`docs/setup-xubuntu.md`) that's printable. It
  covers:
  - the one command;
  - what it installs and where;
  - the email question;
  - how to update and uninstall;
  - the internet the game needs (GitHub and PyPI) and why;
  - GitHub's 13+ rule for the optional upload step.
- **A "How to play" card in the game** instead of a document. The first run already
  explains `look`, `read`, `talk`, `quest` and `check`, and the sidebar buttons cover
  the rest.

## Order of work

| Step | Size | Depends on |
|---|---|---|
| Mousepad / `xdg-open` in `choose_editor`, and XDG config path | small | — |
| `scripts/install-xubuntu.sh` (install, launcher, git identity, check, uninstall) | medium | the above |
| Size check in the TUI | small | — |
| CI job in an Ubuntu 24.04 container | medium | the script |
| `docs/setup-xubuntu.md` for grown-ups | small | the script |
| Offline message and `update` command | small | — |
| VM test, then a kid playtest of the install | medium | all of the above |
| `--with-vscode` | medium | optional |

## Open questions for you

1. **Publish to PyPI?** It makes the install line shorter and updates cleaner
   (`uv tool install "azurath[tui]"`). The name `azurath` would need checking.
2. **Mousepad, or VS Code by default?** Mousepad is lighter and has nothing to sign
   into. VS Code matches the rest of the game (`code` command, profile, extensions).
3. **Where should the project live?** `~/critter-quest` is visible and easy to back up.
4. **Is git setup at install time OK?** The grown-up would choose the commit name and
   email, not the kid.
