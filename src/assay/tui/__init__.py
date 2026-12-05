"""The optional Textual TUI.

Importing this package requires the ``tui`` extra; the CLI and core commands
never import it.
"""

from .app import AssayTui

__all__ = ["AssayTui"]
