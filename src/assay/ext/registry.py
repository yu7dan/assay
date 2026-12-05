"""Define the adapter/scenario capabilities and register their providers."""

from __future__ import annotations

from typing import cast

from ..capability.registry import define_capability, get_capability, register_provider
from ..capability.types import (
    Capability,
    Classification,
    ExtensionKind,
    ItemStatus,
    Level,
)
from .models import Extension, validate_extension
from .providers import provider_for

_LEVELS: tuple[Level, ...] = ("builtin", "user", "project")
_registered = False


def _classify(item: Extension) -> Classification | None:
    if item.state == "untrusted":
        return Classification(ItemStatus.UNTRUSTED, item.reason, claims_key=False)
    if item.state == "disabled":
        return Classification(ItemStatus.DISABLED, item.reason, claims_key=False)
    if item.state == "invalid":
        return Classification(ItemStatus.INVALID, item.reason, claims_key=True)
    return None


def _definition(kind: ExtensionKind) -> Capability[Extension]:
    existing = get_capability(kind)
    if existing is not None:
        return cast("Capability[Extension]", existing)
    return define_capability(
        id=kind,
        display_name=f"{kind.title()}s",
        key=lambda item: item.name,
        validate=validate_extension,
        classify=_classify,
        to_extension_id=lambda item: f"{item.kind}:{item.name}",
        description=f"Subnet {kind}s supplied by builtin, user, and project plugins",
    )


def ensure_extensions_registered() -> None:
    """Idempotently register the two v1 capabilities and their six providers."""

    global _registered
    if _registered:
        return
    for kind in ("adapter", "scenario"):
        capability = _definition(kind)
        registered = {provider.id for provider in capability.providers}
        for level in _LEVELS:
            provider = provider_for(level, kind)
            if provider.id not in registered:
                register_provider(kind, provider)
    _registered = True
