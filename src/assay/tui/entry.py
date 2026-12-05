"""Production entry for the TUI: open a real Session, trust discovery, real commands.

This module is deliberately thin over four public surfaces:

* ``assay.discovery`` — project entries, never imported to build the prompt;
* ``assay.ext.loader`` — the only place project code is executed, and only after
  a ``trust_project``/``trust_always`` decision;
* ``assay.session.Session`` — the journaled workspace state;
* ``assay.commands.registry`` — the one command table; the TUI fixture is only
  the fallback while that table is empty.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from assay.commands import registry
from assay.discovery import discover_project_entries
from assay.ext.loader import build_report
from assay.records import RunPayload
from assay.session import Session
from assay.views import source_view, views_for

from .app import AssayTui
from .commands import default_commands
from .contracts import CommandSpec


def _registry_handler(name: str):
    def handler(app: "EntryTui", args: str) -> None:
        if app.session is None:
            app.notice("command", f"{name}: no workspace open")
            return
        if args.strip():
            app.notice("command", f"{name}: arguments are not wired in the TUI yet")
            return
        try:
            record = app.session.run(name)
        except Exception as exc:  # the session/registry owns the sentence
            app.notice("command", f"{name}: {exc}")
            return
        app._last_record = record  # type: ignore[attr-defined]
        if isinstance(record.payload, RunPayload):
            app._run_payload = record.payload  # type: ignore[attr-defined]
        app._apply_views(views_for(record))  # type: ignore[attr-defined]
        app.mode = "rule"
        app._render_all()  # type: ignore[attr-defined]

    return handler


def command_provider() -> Sequence[CommandSpec]:
    """Real registry commands, or the fixture while the registry is empty."""
    if not registry.names():
        return default_commands()
    specs: list[CommandSpec] = []
    for name in registry.names():
        spec = registry.require(name)
        specs.append(
            CommandSpec(
                name=spec.name,
                summary=spec.summary,
                handler=_registry_handler(spec.name),
                aliases=spec.aliases,
                allow_args=True,
            )
        )
    return tuple(specs)


class EntryTui(AssayTui):
    """The TUI with real open/trust/session/command wiring."""

    def __init__(self) -> None:
        super().__init__(
            trust_probe=discover_project_entries,
            commands=command_provider(),
        )
        self.trust_decision: str | None = None

    def _load_workspace(self, path: str) -> None:
        self._open_workspace(path, trust=None)

    def _trust_result(self, result: str | None) -> None:
        self.trust_decision = result or "no"
        path = self._pending_trust_path or self.workspace_path
        self._open_workspace(path, trust=self.trust_decision)

    def _open_workspace(self, path: str, *, trust: str | None) -> None:
        root = Path(path).expanduser()
        old = self.session
        if old is not None:
            old.close()
            self.session = None
        try:
            if trust in {"trust_once", "trust_always"}:
                build_report(
                    root,
                    trust_project=True,
                    trust_always=trust == "trust_always",
                )
            session = Session.open(root, journal=True)
        except Exception as exc:
            self.session = None
            self.workspace_path = str(root)
            self.mode = "empty"
            self.pane = "navigator"
            self.notice("open", f"open failed: {exc}")
            self._render_all()
            return

        self.session = session
        self.workspace_path = str(session.workspace.root)
        state = session.state
        self.subnets = [state.subnet] if state.subnet is not None else []
        self.selected_subnet = state.subnet
        self._rule = state.rule
        self.selected_row = 0
        self._last_record = None
        self._run_payload = None
        self._source_rule_id = None
        self.views = None
        run_record = None
        if state.last_run is not None:
            run_record = next(
                (
                    record
                    for record in session.records
                    if record.payload == state.last_run
                ),
                None,
            )
        if run_record is not None:
            try:
                self.views = views_for(run_record)
            except Exception as exc:
                self.error_text = f"run.error · {exc}"
                self.mode = "error"
                self._render_all()
                return
            self._last_record = run_record
            self._run_payload = state.last_run
        if self._rule is not None:
            try:
                source = source_view(self._rule, session.workspace.root)
            except ValueError as exc:
                self.error_text = f"source.invalid · {exc}"
                self.mode = "error"
                self._render_all()
                return
            from assay.records import ViewSet

            existing = tuple(self.views.views) if self.views is not None else ()
            self.views = ViewSet(views=existing + (source,))
            self._source_rule_id = self._rule.rule_id
            self.mode = "rule"
            self.pane = "rule"
        else:
            self.views = None
            self.mode = "workspace"
            self.pane = "navigator"
        self._render_all()

    def on_unmount(self) -> None:
        if self.session is not None:
            self.session.close()
            self.session = None


def run_entry() -> None:
    EntryTui().run()


__all__ = ["EntryTui", "command_provider", "run_entry"]
