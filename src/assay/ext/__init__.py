"""Extension loading for assay adapters and scenarios.

A plugin is one Python file with::

    def create(api):
        return {"name": "...", "description": "...", "entry": "score"}

``api`` exposes exactly ``cwd``, ``read_text``, ``read_json``, ``run``,
``schema``, and ``version``.

Security boundary: a trusted extension is arbitrary Python running with the
user's permissions. Untrusted project code is never imported. Importing assay
internals is unsupported and may break across versions; it is not blocked and
is not a sandbox.
"""

from .api import AssayAPI, RunResult, build_api
from .loader import ExtEntry, ExtReport, build_report, read_extension_config
from .models import Extension
from .plugin import PluginLoadError, load_plugin
from .view import report_view, status_glyph, viewset_json

__all__ = [
    "AssayAPI",
    "ExtEntry",
    "ExtReport",
    "Extension",
    "PluginLoadError",
    "RunResult",
    "build_api",
    "build_report",
    "load_plugin",
    "read_extension_config",
    "report_view",
    "status_glyph",
    "viewset_json",
]
