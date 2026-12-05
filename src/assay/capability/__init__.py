"""Typed capabilities, providers, and priority-based item loading.

The public surface mirrors the small part of omp's capability registry that
assay v1 needs:

    cap = define_capability(id="adapter", display_name="Adapters", key=lambda item: item.name)
    register_provider("adapter", provider)
    result = load_capability("adapter", ctx)

An item carries its origin in ``_source``. Loading a capability is pure data
work: providers read files or call APIs, the registry deduplicates, validates,
and explains why an item is inactive.
"""

from .registry import (
    CapabilityError,
    define_capability,
    evaluate_items,
    get_capability,
    list_capabilities,
    load_capability,
    register_provider,
)
from .types import (
    Capability,
    CapabilityResult,
    Classification,
    EvaluatedItem,
    ItemStatus,
    Level,
    LoadContext,
    LoadOptions,
    LoadResult,
    Provider,
    SourceMeta,
)

__all__ = [
    "Capability",
    "CapabilityError",
    "CapabilityResult",
    "Classification",
    "EvaluatedItem",
    "ItemStatus",
    "Level",
    "LoadContext",
    "LoadOptions",
    "LoadResult",
    "Provider",
    "SourceMeta",
    "define_capability",
    "evaluate_items",
    "get_capability",
    "list_capabilities",
    "load_capability",
    "register_provider",
]
