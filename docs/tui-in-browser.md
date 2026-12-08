# Running the TUI in a browser

The split-screen TUI (`azurath tui`) is a [Textual](https://textual.textualize.io/) app,
and Textual apps can draw into a browser as well as a terminal. Here are the ways to do
it, and what we chose.

## Options

| Option | How it works | Verdict |
|---|---|---|
| **textual-serve**, wrapped (`azurath tui --browser`) | Textualize's small aiohttp server. Each browser tab starts `azurath tui` with Textual's web driver; xterm.js draws it. Everything runs on your own computer. | **Chosen.** Same app, same features, no rewrite. On its own it's unsafe, so we wrapped it (see below). |
| `textual serve "azurath tui"` (from `textual-dev`) | A developer tool built on the same machinery. | Fine for a developer trying it out. Same safety problem, and an extra developer dependency. |
| textual-web (textual-web.io) | Textualize's hosted relay: your app connects out, and the service gives you a public URL. | Not for kids. It needs an account, and it puts a game that can run shell commands on a public URL. |
| ttyd / gotty | A general "terminal in a browser" server for any program (`ttyd azurath tui`). | Works, but needs `apt install ttyd`. Its safety (`--credential`, `--check-origin`) is opt-in. The browser sees a raw terminal: Textual draws with escape codes instead of its web driver, so the experience is worse. |
| WebAssembly (Pyodide) | Run Python itself in the page. | Not possible here. The game needs subprocesses, git, uv and the player's real files. |
| The map-first web UI (#20, `azurath web`) | A different, browser-native UI over the same `Session` API. | A separate design: it has a map and STEP cards, but isn't the TUI. Both can exist. |
| Hosted (Codespaces, or a container per player) | The TUI runs in the cloud, in a browser terminal. | Possible later for classrooms. It needs hosting, sign-in and sandboxing (see #15). |

## Why textual-serve needs wrapping

textual-serve has **no authentication and no origin check** on its websocket. While it
runs, any web page open in the same browser could open `ws://localhost:8000/ws` and type
into the game. The game can run shell commands (`!…`), so that would let any website run
commands on the kid's laptop. `azurath.tui_web.GuardedServer` adds these locks:

- **This computer only:** it listens on `127.0.0.1`. It refuses any `Host` header that
  isn't `127.0.0.1:<port>`, which blocks DNS-rebinding attacks.
- **A secret token:** the page needs the random token from the address the game prints
  (`/?t=…`). The token is then kept in an `HttpOnly`, `SameSite=Strict` cookie, so
  reloading works and other sites can't send it.
- **Same-origin websocket:** the websocket also has to come from the game's own page
  (the `Origin` header).
- **One tab at a time:** a second tab gets "Azurath is already open". Two games on one
  save would trample each other.

## What's different in the browser

- **Editors:** a tab can't hand its screen to vim the way a terminal can. In browser
  mode, `edit` uses a desktop editor (VS Code, or `$EDITOR` if it's a GUI one). Otherwise
  it says which file to open: "Open practice/signpost.py (in your critter-quest folder)
  in your text editor…".
- **`!` commands and `python`/`pytest`** run as before, with their output in the story
  pane. They can't read keyboard input, same as in the terminal TUI.
- **Keyboard:** the browser keeps some shortcuts for itself (Ctrl+W, Ctrl+T). F5 reloads
  the page in most browsers, so use the **Check** button. Ctrl+Q quits the game, and the
  tab shows "Session ended".

## Try it

```bash
uv sync --extra tui
uv run azurath tui --browser            # opens a tab; --no-open / --port 8790 to change that
```

## For the Xubuntu plan

The desktop launcher in `docs/plans/xubuntu-install.md` could open `azurath tui --browser`
in Firefox instead of a terminal window. That means no window-size problems and a
familiar app for the kid. One open choice: F5 reloads the page instead of checking, so
the browser version should advertise the buttons, not the F-keys.
