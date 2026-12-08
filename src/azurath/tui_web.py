"""Play the split-screen TUI in a web browser: ``azurath tui --browser``.

The browser shows the *same* Textual app as the terminal, through Textual's own web
driver and `textual-serve <https://github.com/Textualize/textual-serve>`_: each browser
tab starts ``azurath tui`` and draws it with xterm.js. Nothing is installed in the
browser and nothing is hosted anywhere: it all runs on this computer.

textual-serve on its own has no access control: any web page open in the same browser
could connect to its websocket and drive the game, which can run shell commands (`!`).
So :class:`GuardedServer` adds three locks:

* it listens on 127.0.0.1 only, and refuses requests whose ``Host`` isn't that address
  (so a malicious site can't reach it through DNS rebinding);
* the page needs a random token from the address the game prints (it is then kept in
  a ``SameSite=Strict`` cookie, so reloading works and other sites can't send it);
* the websocket also checks ``Origin``: only the game's own page may open it.
"""

from __future__ import annotations

import secrets
import shlex
import socket
import subprocess
import sys
import webbrowser
from collections.abc import Awaitable, Callable

from aiohttp import web
from textual_serve.server import Server

COOKIE = "azurath_token"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class GuardedServer(Server):
    """textual-serve, locked to this computer and to whoever has the token."""

    def __init__(self, command: str, port: int, token: str, title: str = "Azurath") -> None:
        self.origin = f"http://127.0.0.1:{port}"
        super().__init__(command, host="127.0.0.1", port=port, title=title, public_url=self.origin)
        self.token = token
        self.playing = 0  # open game tabs: one at a time, or two games would share a save

    async def _make_app(self) -> web.Application:
        app = await super()._make_app()
        app.middlewares.append(self._guard)
        return app

    @web.middleware
    async def _guard(
        self, request: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]
    ) -> web.StreamResponse:
        if request.host != f"127.0.0.1:{self.port}":
            return web.Response(status=403, text="Open the game from the address it printed.")
        if request.path.startswith("/static/"):
            return await handler(request)  # fonts, xterm.js: nothing secret
        given = request.query.get("t") or request.cookies.get(COOKIE, "")
        if not secrets.compare_digest(given, self.token):
            return web.Response(status=403, text="Open the game from the address it printed.")
        if request.path == "/ws":
            if request.headers.get("Origin") != self.origin:
                return web.Response(status=403, text="Only the game's own page may connect.")
            if self.playing:
                return web.Response(status=409, text="The game is already open in another tab.")
            self.playing += 1
            try:
                return await handler(request)  # returns when the tab closes
            finally:
                self.playing -= 1
        if request.path == "/" and self.playing:
            return web.Response(
                status=409,
                content_type="text/html",
                text=(
                    "<!doctype html><title>Azurath</title><body style='font:20px sans-serif;"
                    "background:#0b1620;color:#eee;padding:3em'><h1>Azurath is already open"
                    "</h1><p>The game is open in another tab or window. Use that one, or "
                    "close it and reload this page.</p>"
                ),
            )
        response = await handler(request)
        if request.query.get("t"):
            response.set_cookie(COOKIE, self.token, httponly=True, samesite="Strict")
        return response


def tui_command(args: list[str]) -> str:
    """The command each browser tab runs: this Python, `azurath`, the same options."""
    argv = [sys.executable, "-m", "azurath", *args, "tui"]
    # textual-serve runs it through the shell: cmd.exe on Windows, sh elsewhere.
    return subprocess.list2cmdline(argv) if sys.platform == "win32" else shlex.join(argv)


BROWSER_ENV = "AZURATH_IN_BROWSER"


def serve(args: list[str], *, port: int | None = None, open_browser: bool = True) -> None:
    import os

    os.environ[BROWSER_ENV] = "1"  # the game in each tab knows there's no terminal to lend
    port = port or free_port()
    token = secrets.token_urlsafe(24)
    server = GuardedServer(tui_command(args), port=port, token=token)
    url = f"{server.origin}/?t={token}"
    print(f"Azurath is running at {url}\n(only this computer can open it; Ctrl+C stops it)")
    if open_browser:
        webbrowser.open(url)
    server.serve()
