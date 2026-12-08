"""Play the Textual UI (`azurath tui`) headlessly, one batch of actions at a time.

    uv run --extra tui python .claude/skills/playtest/tui_play.py WORKDIR [options] -- ACTION...

WORKDIR holds the player's project folder (and a private git config, so it behaves
like a brand-new computer). Progress is saved there, so each run carries on from the
last. Each ACTION is one of:

    look                 type a command into the command box and press Enter
    "edit hello.py"      (quote commands with spaces)
    @check               press a sidebar button: @look @read @talk @quest @scaffold @hint @check
    @go:north            press an exit button
    @map:<room id>       click a room on the map
    key:f5               press a key (f5 check, f2 hint, f3 read)
    answer:Sam           answer the question the game is asking in its pop-up
    answer:y / answer:n  press Yes / No in a yes-or-no pop-up (answer: alone = default)

After the actions it prints what appeared in the story pane, then the sidebar as
text. --png FILE also saves a screenshot. `edit` doesn't open an editor here: it
prints which file the editor would show, and you edit that file yourself.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from pathlib import Path

from rich.console import Console


def parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--dungeon", default="pythonwood")
    parser.add_argument("--size", default="150x48", help="terminal size, COLSxROWS")
    parser.add_argument("--png", type=Path, help="also save a screenshot here")
    parser.add_argument("--name", help="pretend git already knows this name (otherwise it doesn't)")
    parser.add_argument("actions", nargs="*")
    return parser.parse_args()


def svg_to_png(svg: Path, png: Path) -> None:
    import subprocess

    text = re.sub(r"@font-face\s*\{[^}]*\}", "", svg.read_text(encoding="utf-8"))
    svg.write_text(text, encoding="utf-8")
    page = svg.with_suffix(".html")
    page.write_text(
        f'<html><body style="margin:0"><img src="{svg.name}" style="width:1500px"></body></html>',
        encoding="utf-8",
    )
    script = (
        "const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
        "const p=await b.newPage({viewport:{width:1500,height:960}});"
        f"await p.goto('file://{page.resolve()}');await p.waitForTimeout(300);"
        f"await p.screenshot({{path:'{png.resolve()}'}});await b.close()}})()"
    )
    subprocess.run(["node", "-e", script], check=True, timeout=90)


async def play(args: argparse.Namespace) -> None:
    workdir = args.workdir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    gitconfig = workdir / ".gitconfig-player"
    if args.name and not gitconfig.exists():
        gitconfig.write_text(
            f"[user]\n\tname = {args.name}\n\temail = player@example.com\n", encoding="utf-8"
        )
    gitconfig.touch()
    os.environ["GIT_CONFIG_GLOBAL"] = str(gitconfig)
    os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
    os.chdir(workdir)

    from azurath.content import load_dungeon
    from azurath.settings import AzurathSettings
    from azurath.tui import AzurathApp

    dungeon = load_dungeon(args.dungeon)
    settings = AzurathSettings(dungeon=args.dungeon, workspace=workdir / dungeon.workspace)
    opened: list[str] = []

    class HeadlessApp(AzurathApp):
        def open_file(self, path: Path, rel: str) -> bool:
            opened.append(rel)
            return True

    app = HeadlessApp(settings, dungeon)
    cols, rows = (int(n) for n in args.size.split("x"))

    async def settle(pilot) -> None:
        await pilot.pause(0.05)
        for _ in range(3600):  # up to 3 minutes: a check on code that loops forever takes a while
            await pilot.pause(0.05)
            if app.question is not None or (not app.busy and not app.workers):
                await pilot.pause(0.1)
                return

    def log_lines() -> list[str]:
        return [strip.text.rstrip() for strip in app.query_one("#log").lines]

    async with app.run_test(size=(cols, rows)) as pilot:
        await settle(pilot)
        seen = 0 if not args.actions else len(log_lines())
        if args.actions:
            print("\n".join(log_lines()))  # the welcome, so the player sees it once
            print("\n" + "=" * 30 + " your actions " + "=" * 30)
            seen = len(log_lines())

        def show_question() -> None:
            if app.question is not None:
                new = log_lines()
                print("\n".join(new[shown[0] :]))
                shown[0] = len(new)
                print(f"\n[a pop-up asks: {app.question}]")

        shown = [seen]
        if args.actions:
            show_question()
        for action in args.actions:
            if action.startswith("answer:"):
                if app.question is None:
                    print("[there's no question to answer]")
                    continue
                reply = action[7:]
                screen = app.screen
                if getattr(screen, "yes_no", False):
                    if reply.lower().startswith("y"):
                        await pilot.click("#yes")
                    elif reply.lower().startswith("n"):
                        await pilot.click("#no")
                    else:
                        await pilot.press("enter")
                else:
                    await pilot.press(*reply, "enter")
                await settle(pilot)
                show_question()
                continue
            if app.question is not None:
                print(f"[a pop-up is in the way: {app.question}. Answer it with answer:...]")
                continue
            if action.startswith("@go:"):
                buttons = [b for b in app.query("#exits Button") if b.name == f"go-{action[4:]}"]
                if not buttons:
                    print(f"[there's no {action[4:]} exit button]")
                    continue
                if buttons[0].disabled:
                    print(f"[the {action[4:]} button is greyed out and does nothing]")
                    continue
                buttons[0].press()
            elif action.startswith("@map:"):
                tree = app.query_one("#map")
                nodes = [n for n in tree._tree_lines if getattr(n.node, "data", None) == action[5:]]
                if not nodes:
                    print(f"[can't click {action[5:]} on the map]")
                    continue
                tree.select_node(nodes[0].node)
            elif action.startswith("@"):
                await pilot.click(f"#do-{action[1:]}")
            elif action.startswith("key:"):
                await pilot.press(action[4:])
            else:
                await pilot.click("#command")
                await pilot.press(*action, "enter")
            await settle(pilot)
            show_question()
        if not args.actions:
            show_question()
        lines = log_lines()
        print("\n".join(lines[shown[0] :]) if args.actions else "\n".join(lines))
        if app.question is not None:
            print(f"\n[a pop-up is waiting for your answer: {app.question}]")
            print("[the game is paused until you answer; this run ends here and nothing is saved]")
        for rel in opened:
            print(f"\n[the editor would open {rel} now: edit {settings.workspace / rel} yourself]")
        print("\n" + "=" * 30 + " sidebar " + "=" * 30)
        console = Console(width=60, color_system=None, file=sys.stdout)
        from azurath.tui import quest_panel, status_line

        snap = app.session.snapshot()
        console.print(status_line(snap))  # the same Text the sidebar shows, wrapped not clipped
        console.print()
        console.print(quest_panel(snap))
        console.print()
        exits = [
            f"[{b.label}{' (greyed out)' if b.disabled else ''}]"
            for b in app.query("#exits Button")
        ]
        print("Exit buttons: " + (" ".join(exits) or "none"))
        print("Buttons: " + " ".join(f"[{b.label}]" for b in app.query("#actions Button")))
        print("Map:")
        tree = app.query_one("#map")
        for zone in tree.root.children:
            print(f"  {zone.label}{'' if zone.is_expanded else '   (folded: click to open)'}")
            if zone.is_expanded:
                for leaf in zone.children:
                    print(f"    {leaf.label}")
        console.print(app.query_one("#inventory").render())
        print(f"(sub-title: {app.sub_title})")
        if args.png:
            svg = args.png.with_suffix(".svg")
            app.save_screenshot(svg.name, path=str(svg.parent.resolve()))
            svg_to_png(svg, args.png)
            print(f"screenshot: {args.png}")


if __name__ == "__main__":
    asyncio.run(play(parse()))
    sys.stdout.flush()
    os._exit(0)  # don't wait for a game thread that's still waiting on an unanswered pop-up
