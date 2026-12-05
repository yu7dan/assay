"""Modal screens: trust, help, command palette, quit confirmation."""

from __future__ import annotations

from typing import Sequence

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from .contracts import CommandSpec


class TrustScreen(ModalScreen[str]):
    """The exact default extension prompt from ``v1-ux.md``."""

    BINDINGS = [
        Binding("t", "trust_this_run", "trust this run"),
        Binding("a", "trust_always", "always trust"),
        Binding("n", "no_extensions", "no extensions"),
        Binding("question_mark", "details", "details"),
        Binding("q", "no_extensions", "no extensions", show=False),
        Binding("escape", "no_extensions", "no extensions", show=False),
    ]

    def __init__(self, path: str, entries: int) -> None:
        super().__init__()
        self.path = path
        self.entries = entries

    def compose(self) -> ComposeResult:
        body = Text()
        body.append("This repository contains .assay/ code.\n")
        body.append("Loading it will run Python with your user permissions.\n\n")
        body.append(f"Path: {self.path}\n")
        body.append(f"{self.entries} project {'entry' if self.entries == 1 else 'entries'}\n\n")
        body.append("[t] trust this run   [a] always trust this path   [n] run without extensions   [?] details\n")
        body.append("Default: n", style="bold")
        with Vertical(id="trust-sheet"):
            yield Static(body, id="trust-copy")

    def action_trust_this_run(self) -> None:
        self.dismiss("trust_once")

    def action_trust_always(self) -> None:
        self.dismiss("trust_always")

    def action_no_extensions(self) -> None:
        self.dismiss("no")

    def action_details(self) -> None:
        self.notify("Trust is per path + content hash; editing a project extension re-prompts.")


class HelpScreen(ModalScreen[None]):
    BINDINGS = [
        Binding("question_mark", "close", "close"),
        Binding("escape", "close", "close", show=False),
    ]

    def compose(self) -> ComposeResult:
        body = Text()
        body.append("assay keys\n\n", style="bold")
        rows = [
            ("j / k", "move navigator / rows"),
            ("enter", "open / run"),
            ("← / →", "reference line 0.20–0.60"),
            ("tab", "navigator → rule → detail"),
            (":", "command palette"),
            ("?", "this help"),
            ("esc", "close / cancel run"),
            ("q", "quit"),
        ]
        for key, summary in rows:
            body.append(f"{key:<8} {summary}\n")
        body.append("\nStates: empty / loading / running / error / read-only / no-color.\n")
        body.append("Status always has text + symbol; colour is never the only signal.")
        with Vertical(id="help-sheet"):
            yield Static(body, id="help-copy")

    def action_close(self) -> None:
        self.dismiss(None)


class CommandPalette(ModalScreen[tuple[CommandSpec, str] | None]):
    """Searchable command list; executing is the app's job."""

    BINDINGS = [Binding("escape", "cancel", "close", show=False)]

    def __init__(self, commands: Sequence[CommandSpec]) -> None:
        super().__init__()
        self.commands = tuple(commands)
        self.selected = 0
        self.filtered = list(self.commands)
        self.error = ""

    def compose(self) -> ComposeResult:
        with Vertical(id="palette-sheet"):
            yield Input(placeholder="type a command; ↑/↓ then enter", id="palette-input")
            yield Static("", id="palette-results")
            yield Static(
                "enter run · esc close · unknown command is an error, not a prompt",
                id="palette-hint",
            )

    def on_mount(self) -> None:
        self._render_results()
        self.query_one("#palette-input", Input).focus()

    def _render_results(self) -> None:
        body = Text()
        if self.error:
            body.append(self.error + "\n", style="red")
        if not self.filtered:
            body.append("no match")
        for index, command in enumerate(self.filtered):
            marker = "▸ " if index == self.selected else "  "
            body.append(f"{marker}{command.name:<22} {command.summary}\n")
        self.query_one("#palette-results", Static).update(body)

    def on_input_changed(self, event: Input.Changed) -> None:
        needle = event.value.lower().strip()
        self.filtered = [
            command
            for command in self.commands
            if needle in command.name.lower() or needle in command.summary.lower()
            or any(needle in alias.lower() for alias in command.aliases)
        ]
        self.selected = 0
        self.error = ""
        self._render_results()

    def on_key(self, event) -> None:
        if event.key == "down":
            event.stop()
            self.selected = min(self.selected + 1, max(0, len(self.filtered) - 1))
            self._render_results()
        elif event.key == "up":
            event.stop()
            self.selected = max(0, self.selected - 1)
            self._render_results()
        elif event.key == "enter":
            event.stop()
            self._execute(self.query_one("#palette-input", Input).value)

    def _execute(self, raw: str) -> None:
        text = raw.strip()
        command: CommandSpec | None = None
        args = ""
        if not text:
            if not self.filtered:
                self.error = "unknown command: (empty) · ? lists commands"
                self._render_results()
                return
            command = self.filtered[max(0, min(self.selected, len(self.filtered) - 1))]
        else:
            # Longest name first so "rule test" wins over "rule".
            for candidate in sorted(
                self.commands, key=lambda item: max([len(item.name), *(len(a) for a in item.aliases)]), reverse=True
            ):
                names = (candidate.name, *candidate.aliases)
                for name in names:
                    if text == name or text.startswith(name + " "):
                        command = candidate
                        args = text[len(name):].strip()
                        break
                if command is not None:
                    break
        if command is None:
            self.error = f"unknown command: {text} · ? lists commands"
            self._render_results()
            return
        if args and not command.allow_args:
            self.error = "command does not accept arguments"
            self._render_results()
            return
        self.dismiss((command, args))

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmQuit(ModalScreen[bool]):
    BINDINGS = [
        Binding("y", "yes", "yes"),
        Binding("n", "no", "no"),
        Binding("escape", "no", "no", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="quit-sheet"):
            yield Static("A run is in flight. Discard it and quit?\n\n[y] quit   [n] cancel", id="quit-copy")

    def action_yes(self) -> None:
        self.dismiss(True)

    def action_no(self) -> None:
        self.dismiss(False)
