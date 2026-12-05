"""Extension loading for assay adapters and scenarios.

A plugin is one Python file with::

    def create(api):
        return {"name": "...", "description": "...", "entry": "score"}

``api`` exposes exactly ``cwd``, ``read_text``, ``read_json``, ``run``,
``schema``, and ``version``. Plugins are not allowed to import ``assay.core``.
"""

from .api import AssayAPI, RunResult
from .loader import ExtEntry, ExtReport, build_report, read_extension_config
from .models import Extension
from .plugin import PluginLoadError, load_plugin
from .view import report_view, viewset_json

__all__ = [
    "AssayAPI",
    "ExtEntry",
    "ExtReport",
    "Extension",
    "PluginLoadError",
    "RunResult",
    "build_report",
    "load_plugin",
    "read_extension_config",
    "report_view",
    "viewset_json",
]
