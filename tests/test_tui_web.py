"""`azurath tui --browser`: the TUI in a browser, locked to this computer and the token."""

from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("textual_serve")

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from azurath.tui_web import COOKIE, GuardedServer, free_port, tui_command  # noqa: E402

TOKEN = "s3cret-token"
WS_HEADERS = {
    "Connection": "Upgrade",
    "Upgrade": "websocket",
    "Sec-WebSocket-Version": "13",
    "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ==",
}


def run(check) -> None:
    async def go() -> None:
        port = free_port()
        server = GuardedServer("true", port=port, token=TOKEN)
        app = await server._make_app()
        async with TestClient(TestServer(app, host="127.0.0.1", port=port)) as client:
            await check(client, server)

    asyncio.run(go())


def test_the_page_needs_the_token_and_sets_a_strict_cookie() -> None:
    async def check(client, server) -> None:
        assert (await client.get("/")).status == 403
        assert (await client.get("/?t=wrong")).status == 403
        page = await client.get(f"/?t={TOKEN}")
        assert page.status == 200
        cookie = page.headers["Set-Cookie"]
        assert COOKIE in cookie and "HttpOnly" in cookie and "SameSite=Strict" in cookie
        assert (await client.get("/", cookies={COOKIE: TOKEN})).status == 200  # reloading works

    run(check)


def test_other_hosts_and_other_sites_are_refused() -> None:
    async def check(client, server) -> None:
        foreign_host = await client.get(f"/?t={TOKEN}", headers={"Host": "evil.example"})
        assert foreign_host.status == 403  # DNS rebinding
        foreign_site = await client.get(
            "/ws", headers={**WS_HEADERS, "Origin": "http://evil.example"}, cookies={COOKIE: TOKEN}
        )
        assert foreign_site.status == 403  # another web page can't drive the game
        no_token = await client.get("/ws", headers={**WS_HEADERS, "Origin": server.origin})
        assert no_token.status == 403

    run(check)


def test_one_game_tab_at_a_time() -> None:
    async def check(client, server) -> None:
        server.playing = 1  # a tab is already open
        second = await client.get(
            "/ws", headers={**WS_HEADERS, "Origin": server.origin}, cookies={COOKIE: TOKEN}
        )
        assert second.status == 409
        page = await client.get(f"/?t={TOKEN}")
        assert page.status == 409 and "already open" in await page.text()

    run(check)


def test_static_files_need_no_token() -> None:
    async def check(client, server) -> None:
        assert (await client.get("/static/css/xterm.css")).status == 200

    run(check)


def test_each_tab_runs_this_python_with_the_same_options() -> None:
    import shlex
    import sys

    command = tui_command(["--dungeon", "pythonwood", "--workspace", "/tmp/my project"])
    if sys.platform == "win32":
        assert command.endswith('-m azurath --dungeon pythonwood --workspace "/tmp/my project" tui')
    else:
        assert shlex.split(command)[-6:] == [
            "azurath",
            "--dungeon",
            "pythonwood",
            "--workspace",
            "/tmp/my project",
            "tui",
        ]
