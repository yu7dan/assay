"""Workspace discovery and project trust.

Three layers, in increasing precedence: builtin, user (``~/.config/assay``),
and project (``.assay/``). Project code is not imported until the workspace's
absolute-path hash and extension manifest hash are remembered as trusted.
"""

from .layers import Candidate, discover_candidates
from .trust import (
    ProjectEntries,
    ProjectEntry,
    TrustProbe,
    TrustRecord,
    TrustStore,
    default_config_dir,
    discover_project_entries,
    manifest_hash,
    manifest_hash_from_entries,
    workspace_hash,
)

__all__ = [
    "Candidate",
    "ProjectEntries",
    "ProjectEntry",
    "TrustProbe",
    "TrustRecord",
    "TrustStore",
    "default_config_dir",
    "discover_candidates",
    "discover_project_entries",
    "manifest_hash",
    "manifest_hash_from_entries",
    "workspace_hash",
]
