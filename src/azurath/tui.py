"""A split-screen terminal UI for Azurath, built with Textual.

``azurath tui`` (or ``uv run --extra tui azurath tui``) shows the same game as
``azurath play``, laid out in panes:

* the story on the left: room descriptions, mentors, lesson pages and command
  output, with the command box underneath;
* a sidebar on the right with the quest and its live checklist, buttons for the
  exits and the common commands, the map with your progress, and your items.

Every command still works by typing it. The buttons just type it for you. To play
in a browser instead: ``azurath tui --browser`` (see :mod:`azurath.tui_web`).

It drives the game through :class:`azurath.session.Session`, the headless API
the other front ends use too.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
from pathlib import Path

from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Footer, Header, Input, Label, RichLog, Static, Tree

from azurath.content import Dungeon
from azurath.editor import choose_editor
from azurath.session import Result, Session, Snapshot
from azurath.settings import AzurathSettings

STATUS_ICONS = {"complete": "✔", "visited": "◐", "undiscovered": "🔒"}
COMMON = [
    ("look", "Look"),
    ("read", "Read"),
    ("talk", "Talk"),
    ("quest", "Quest"),
    ("scaffold", "Scaffold"),
    ("hint", "Hint"),
    ("check", "Check"),
]


def inline(text: str, style: str = "") -> Text:
    """`code` and **bold** from the game's messages, without the punctuation."""
    out = Text(style=style)
    for part in re.split(r"(`[^`]+`|\*\*[^*]+\*\*)", text):
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(part[1:-1], style="bold cyan")
        elif part.startswith("**") and part.endswith("**") and len(part) > 3:
            out.append(part[2:-2].strip("`"), style="bold")
        else:
            out.append(part)
    return out


def quest_panel(snap: Snapshot) -> Text:
    """The quest, and what the last check said: what's left to do, the done items folded."""
    if not snap.quest:
        return Text("No quest here. Explore!", style="dim")
    status = ("✔ complete", "green") if snap.quest_done else ("open", "yellow")
    text = Text.assemble((snap.quest, "bold"), "  ", status)
    if snap.quest_done:
        order = {r.id: r.order for r in snap.map}
        here = order.get(snap.room, 0)
        forward = [e for e in snap.exits if not e.locked and order.get(e.room, 0) > here]
        where = ", ".join(f"{e.direction} to {e.name}" for e in forward)
        text.append(f"\n\nWell done! Off you go: {where}." if where else "\n\nWell done!")
        return text
    if snap.last_check is None:
        first = next((line for line in (snap.quest_brief or "").splitlines() if line.strip()), "")
        if first:
            text.append("\n")
            text.append_text(inline(first.strip().rstrip(":")))
        text.append(
            "\n\nPress Quest for the whole task, then Check to see what's left.", style="dim"
        )
        return text
    done = [c for c in snap.last_check if c.ok]
    todo = [c for c in snap.last_check if not c.ok and not c.optional]
    bonus = [c for c in snap.last_check if not c.ok and c.optional]
    if done:
        text.append(f"\n✔ {len(done)} thing{'s' if len(done) != 1 else ''} done", style="green")
    for item in todo:
        text.append("\n✘ ", style="bold red")
        text.append_text(inline(item.description))
    for item in bonus:
        text.append("\n○ ", style="bold yellow")
        text.append_text(inline(item.description + " (bonus)"))
    if todo:
        text.append("\n\nThe story pane says why. Fix the first ✘, then Check.", style="dim")
    return text


def status_line(snap: Snapshot) -> Text:
    done = sum(r.status == "complete" for r in snap.map)
    return Text.assemble(
        (snap.player, "bold"),
        " the ",
        (snap.title, "italic"),
        f"\n⭐ {snap.xp} XP · {done}/{len(snap.map)} rooms done",
    )


YES_NO = re.compile(r"\s*\[(Y/n|y/N)\]\s*$")


class QuestionScreen(ModalScreen[str]):
    """A question the game asks mid-command ("Create it now?", "Your name for commits:")."""

    DEFAULT_CSS = """
    QuestionScreen { align: center middle; }
    #question {
        width: 70; height: auto; border: thick $accent; background: $surface; padding: 1 2;
    }
    #question Label { width: 100%; margin-bottom: 1; }
    #question Horizontal { height: auto; }
    #question Button { margin-right: 2; }
    """

    def __init__(self, prompt: str) -> None:
        super().__init__()
        match = YES_NO.search(prompt)
        self.yes_no = match is not None
        self.default_yes = bool(match) and match.group(1) == "Y/n"
        self.prompt = YES_NO.sub("", prompt).strip()

    def compose(self) -> ComposeResult:
        with Vertical(id="question"):
            yield Label(self.prompt)
            if self.yes_no:
                with Horizontal():
                    yield Button(
                        "Yes", id="yes", variant="primary" if self.default_yes else "default"
                    )
                    yield Button(
                        "No", id="no", variant="default" if self.default_yes else "primary"
                    )
            else:
                yield Input(placeholder="Type here, then press Enter", id="answer")

    def on_mount(self) -> None:
        if self.yes_no:
            self.query_one("#yes" if self.default_yes else "#no", Button).focus()
        else:
            self.query_one("#answer", Input).focus()

    @on(Button.Pressed)
    def chose(self, event: Button.Pressed) -> None:
        self.dismiss("y" if event.button.id == "yes" else "n")

    @on(Input.Submitted, "#answer")
    def answered(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip())


class AzurathApp(App[None]):
    """The game, in panes."""

    TITLE = "Azurath"
    CSS = """
    #story { width: 2fr; }
    #log { height: 1fr; border: round $primary; padding: 0 1; }
    #command { dock: bottom; }
    #sidebar { width: 1fr; min-width: 36; }
    #sidebar > * { margin-bottom: 1; }
    .card { border: round $secondary; padding: 0 1; height: auto; }
    #exits Button, #actions Button { min-width: 8; margin-right: 1; }
    #exits, #actions { height: auto; layout: grid; grid-size: 4; grid-gutter: 0 1; }
    #map { height: auto; max-height: 20; border: round $secondary; }
    """
    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit"),
        Binding("f5", "command('check')", "Check"),
        Binding("f2", "command('hint')", "Hint"),
        Binding("f3", "command('read')", "Read"),
    ]

    def __init__(self, settings: AzurathSettings, dungeon: Dungeon) -> None:
        super().__init__()
        self.settings = settings
        self.session = Session(
            settings, dungeon=dungeon, width=96, open_file=self.open_file, ask=self.ask_player
        )
        self.busy = False
        self.question: str | None = None  # a question waiting for the player
        self._pending: tuple[threading.Event, list[str], str] | None = None

    # --- layout ------------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            with Vertical(id="story"):
                yield RichLog(id="log", wrap=False, markup=False, highlight=False, min_width=20)
                yield Input(placeholder="Type a command (help, look, read, check…)", id="command")
            with VerticalScroll(id="sidebar"):
                yield Static(id="status", classes="card")
                yield Static(id="quest", classes="card")
                yield Static("Exits", classes="label")
                yield Horizontal(id="exits")
                yield Horizontal(id="actions")
                yield Tree("Map", id="map")
                yield Static(id="inventory", classes="card")
        yield Footer()

    def on_mount(self) -> None:
        actions = self.query_one("#actions", Horizontal)
        for verb, label in COMMON:
            actions.mount(Button(label, id=f"do-{verb}", variant="primary"))
        self.query_one("#command", Input).focus()
        self.call_after_refresh(self._begin)

    def _begin(self) -> None:
        self.fit_output()
        self.run_command("start")

    # --- running commands --------------------------------------------------------------

    @work(thread=True, exclusive=True)
    def run_command(self, line: str) -> None:
        """Run a command off the UI thread (checks can take a while)."""
        self.busy = True
        try:
            result = self.session.start() if line == "start" else self.session.run(line)
            snap = self.session.snapshot()
        finally:
            self.busy = False
        self.call_from_thread(self.show, line, result, snap)

    def show(self, line: str, result: Result, snap: Snapshot) -> None:
        log = self.query_one("#log", RichLog)
        log.write(Text.from_ansi(result.ansi.rstrip("\n")))
        self.refresh_sidebar(snap)
        if result.quit:
            self.exit()

    def ask_player(self, prompt: str) -> str:
        """Called from the worker thread: show what the command printed so far, then ask."""
        so_far = self.session.take_output()
        answered = threading.Event()
        answer: list[str] = []

        def show() -> None:
            if so_far.strip():
                self.query_one("#log", RichLog).write(Text.from_ansi(so_far.rstrip("\n")))
            self.push_screen(
                QuestionScreen(prompt), lambda value: (answer.append(value or ""), answered.set())
            )

        self.question = prompt
        self._pending = (answered, answer, prompt)
        self.call_from_thread(show)
        answered.wait()
        self.question = None
        self._pending = None
        return answer[0]

    def on_unmount(self) -> None:
        """Quitting with a question open: say no (the safe answer), so the game can finish."""
        if self._pending is not None:
            answered, answer, prompt = self._pending
            answer.append("n" if YES_NO.search(prompt) else "")
            answered.set()

    def fit_output(self) -> None:
        """Draw the game's panels exactly as wide as the story pane."""
        width = self.query_one("#log", RichLog).scrollable_content_region.width
        if width > 20:
            self.session.console.width = width - 1  # leave room for the scrollbar

    def on_resize(self) -> None:
        self.fit_output()  # the next command's output fits the new size

    def action_command(self, line: str) -> None:
        if not self.busy:
            self.fit_output()
            log = self.query_one("#log", RichLog)
            log.write(Text(f"› {line}", style="bold magenta"))
            verb = line.split(" ", 1)[0].lower()
            if verb in {
                "check",
                "verify",
                "pytest",
                "test",
                "tests",
                "python",
                "py",
            } or verb.startswith("!"):
                log.write(
                    Text(
                        "⏳ working… (if this takes ages, a loop in your code may never end)",
                        style="dim",
                    )
                )
            self.run_command(line)

    @on(Input.Submitted, "#command")
    def submitted(self, event: Input.Submitted) -> None:
        line = event.value.strip()
        event.input.value = ""
        if line:
            self.action_command(line)

    @on(Button.Pressed)
    def pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        name = event.button.name or ""
        if button_id.startswith("do-"):
            self.action_command(button_id.removeprefix("do-"))
        elif name.startswith("go-"):
            self.action_command(name.removeprefix("go-"))

    @on(Tree.NodeSelected, "#map")
    def map_selected(self, event: Tree.NodeSelected) -> None:
        room_id = event.node.data
        if room_id:
            self.action_command(f"goto {room_id}")

    # --- sidebar -------------------------------------------------------------------------

    def refresh_sidebar(self, snap: Snapshot) -> None:
        self.sub_title = f"{snap.dungeon_name} · {snap.room_name}"
        self.query_one("#status", Static).update(status_line(snap))
        self.query_one("#quest", Static).update(quest_panel(snap))
        self.query_one("#do-scaffold", Button).disabled = not snap.scaffold

        exits = self.query_one("#exits", Horizontal)
        exits.remove_children()
        for exit_ in snap.exits:
            label = f"{exit_.direction}{' 🔒' if exit_.locked else ''}"
            # A name, not an id: the old buttons are still being removed while these mount.
            button = Button(label, name=f"go-{exit_.direction}", disabled=exit_.locked)
            button.tooltip = exit_.name
            exits.mount(button)

        tree = self.query_one("#map", Tree)
        tree.clear()
        tree.root.expand()
        # One heading per lesson: its guided rooms come first, then the lesson room, whose
        # zone names the lesson.
        zone_of: dict[str, str] = {}
        waiting: list[str] = []
        for room in snap.map:
            waiting.append(room.id)
            if not room.guided:
                for room_id in waiting:
                    zone_of[room_id] = room.zone
                waiting = []
        for room_id in waiting:  # guided rooms with no lesson room after them
            zone_of[room_id] = next(r.zone for r in snap.map if r.id == room_id)
        lessons: dict[str, list] = {}
        for room in snap.map:
            lessons.setdefault(zone_of[room.id], []).append(room)
        # A room you haven't visited is open (not locked) once a finished room leads to it.
        open_now = {
            target
            for r in snap.map
            if r.status == "complete" or (r.here and not snap.quest)
            for target in r.exits.values()
        }

        def icon_for(room) -> str:
            if room.here:
                return "▶"
            if room.status == "undiscovered" and room.id in open_now:
                return "○"
            return STATUS_ICONS[room.status]

        here_node = None
        for zone, rooms in lessons.items():
            done = sum(r.status == "complete" for r in rooms)
            current = any(r.here for r in rooms)
            mark = (
                "✔"
                if done == len(rooms)
                else "🔒"
                if all(r.status == "undiscovered" and r.id not in open_now for r in rooms)
                else "◐"
            )
            name = zone if len(zone) <= 24 else zone[:23] + "…"  # keep the count in view
            heading = Text.assemble(
                f"{mark} ", (name, "bold" if current else ""), f"  {done}/{len(rooms)}"
            )
            # Only the lesson you're in is open; the others fold away (click to open them).
            node = tree.root.add(heading, expand=current)
            for room in rooms:
                icon = icon_for(room)
                label = Text.assemble(f"{icon} ", (room.name, "bold magenta" if room.here else ""))
                leaf = node.add_leaf(label, data=room.id if room.status != "undiscovered" else None)
                if room.here:
                    here_node = leaf
        if here_node is not None:
            self.call_after_refresh(tree.scroll_to_node, here_node)

        items = ", ".join(snap.inventory) or "nothing yet"
        self.query_one("#inventory", Static).update(
            Text.assemble(("Items: ", "bold"), items, "  ", ("(examine <item>)", "dim"))
        )

    # --- opening files -------------------------------------------------------------------

    def open_file(self, path: Path, rel: str) -> bool:
        """Open a file for `edit`: suspend the UI for terminal editors like vim."""
        choice = choose_editor(path, self.settings.editor)
        in_browser = os.environ.get("AZURATH_IN_BROWSER") == "1"
        if choice is None or (choice.blocking and in_browser):
            # A browser tab can't hand its screen to vim: point at the file instead.
            self.call_from_thread(
                self.query_one("#log", RichLog).write,
                Text(
                    f"Open {rel} (in your {self.session.game.ws.root.name} folder) in your "
                    "text editor, like Mousepad or VS Code. Save it, then press Check.",
                    style="yellow",
                ),
            )
            return True
        if choice.blocking:
            # Called from the worker thread: the suspend has to happen on the UI thread.
            self.call_from_thread(self._edit_blocking, choice.argv)
        else:
            subprocess.Popen(choice.argv, cwd=self.session.game.ws.root)
        return True

    def _edit_blocking(self, argv: list[str]) -> None:
        with self.suspend():
            subprocess.call(argv, cwd=self.session.game.ws.root)


def run_tui(settings: AzurathSettings, dungeon: Dungeon) -> None:
    AzurathApp(settings, dungeon).run()
