"""Global capability registry.

The registry is deliberately small. It owns definitions, provider order, and
the dedupe/validate rules from the v1 contract. It does no file discovery and
knows nothing about adapters, scenarios, or plugins.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar, cast

from .types import (
    Capability,
    CapabilityResult,
    Classification,
    EvaluatedItem,
    ItemStatus,
    LoadContext,
    LoadOptions,
    Provider,
    Sourced,
)


class CapabilityError(RuntimeError):
    """A capability definition or lookup failed."""


T = TypeVar("T", bound=Sourced)

_capabilities: dict[str, Capability[Sourced]] = {}


def define_capability(
    id: str,
    display_name: str,
    key: Callable[[T], str],
    validate: Callable[[T], str | None] | None = None,
    classify: Callable[[T], Classification | None] | None = None,
    to_extension_id: Callable[[T], str] | None = None,
    description: str = "",
) -> Capability[T]:
    """Define a capability once."""

    if not id:
        raise CapabilityError("capability id must not be empty")
    if id in _capabilities:
        raise CapabilityError(f'capability "{id}" is already defined')
    capability: Capability[T] = Capability(
        id=id,
        display_name=display_name,
        key=key,
        validate=validate,
        classify=classify,
        to_extension_id=to_extension_id,
        description=description,
    )
    _capabilities[id] = cast("Capability[Sourced]", capability)
    return capability


def register_provider(capability_id: str, provider: Provider[T]) -> None:
    """Attach a provider to an existing capability, highest priority first."""

    capability = _capabilities.get(capability_id)
    if capability is None:
        raise CapabilityError(
            f'unknown capability "{capability_id}"; define it before registering a provider'
        )
    providers = cast("list[Provider[Sourced]]", capability.providers)
    if any(existing.id == provider.id for existing in providers):
        raise CapabilityError(
            f'provider "{provider.id}" is already registered for capability "{capability_id}"'
        )
    providers.append(cast("Provider[Sourced]", provider))
    providers.sort(key=lambda entry: entry.priority, reverse=True)


def get_capability(capability_id: str) -> Capability[Sourced] | None:
    return _capabilities.get(capability_id)


def list_capabilities() -> tuple[str, ...]:
    return tuple(_capabilities)


def load_capability(
    capability_id: str,
    ctx: LoadContext,
    options: LoadOptions[T] | None = None,
) -> CapabilityResult[T]:
    """Load every provider for ``capability_id`` and evaluate the combined set."""

    capability = _capabilities.get(capability_id)
    if capability is None:
        raise CapabilityError(f'unknown capability "{capability_id}"')

    opts: LoadOptions[T] = options or LoadOptions()
    allowed = set(opts.providers) if opts.providers is not None else None
    items: list[T] = []
    warnings: list[str] = []

    for raw_provider in capability.providers:
        provider = cast("Provider[T]", raw_provider)
        if allowed is not None and provider.id not in allowed:
            continue
        try:
            result = provider.load(ctx)
        except Exception as exc:
            warnings.append(f"[{provider.display_name}] failed to load: {exc}")
            continue
        warnings.extend(result.warnings)
        items.extend(result.items)

    evaluated = evaluate_items(cast("Capability[T]", capability), tuple(items), opts)
    return CapabilityResult(
        items=evaluated.items,
        entries=evaluated.entries,
        warnings=tuple(warnings) + evaluated.warnings,
        providers=evaluated.providers,
    )


def evaluate_items(
    capability: Capability[T],
    items: Sequence[T],
    options: LoadOptions[T] | None = None,
) -> CapabilityResult[T]:
    """Apply filter/suppress/disable/dedupe/validate to already-loaded items.

    Items are expected in provider priority order. The first claimant of a key
    wins; later same-key entries are ``shadowed`` and do not validate.
    """

    opts: LoadOptions[T] = options or LoadOptions()
    entries: list[EvaluatedItem[T]] = []
    claims: dict[str, EvaluatedItem[T]] = {}
    warnings: list[str] = []

    for item in items:
        if opts.filter is not None and not opts.filter(item):
            continue

        classification = capability.classify(item) if capability.classify else None
        if classification is None:
            extension_id = (
                capability.to_extension_id(item) if capability.to_extension_id else None
            )
            if extension_id is not None and extension_id in opts.disabled:
                classification = Classification(
                    ItemStatus.DISABLED,
                    f"disabled by config: {extension_id}",
                    claims_key=True,
                )
            elif opts.suppress is not None and opts.suppress(item):
                classification = Classification(
                    ItemStatus.SUPPRESSED,
                    "suppressed by policy",
                    claims_key=True,
                )

        status = classification.status if classification else ItemStatus.ACTIVE
        claims_key = classification.claims_key if classification else True
        reason = classification.reason if classification else ""
        key = capability.key(item)

        if claims_key and key in claims:
            winner = claims[key]
            entries.append(
                EvaluatedItem(
                    item,
                    ItemStatus.SHADOWED,
                    f"shadowed by {winner.source.provider_name} ({winner.source.path})",
                )
            )
            continue

        if claims_key:
            # Claim first, then validate. An invalid high-priority item still
            # owns its key, so a broken project file cannot silently reveal a
            # lower-priority same-named entry.
            entry = EvaluatedItem(item, status, reason)
            claims[key] = entry
            if status is ItemStatus.ACTIVE and capability.validate is not None:
                error = capability.validate(item)
                if error:
                    entry = EvaluatedItem(item, ItemStatus.INVALID, error)
                    claims[key] = entry
                    warnings.append(
                        f"[{entry.source.provider_name}] invalid item at "
                        f"{entry.source.path}: {error}"
                    )
            entries.append(entry)
        else:
            entries.append(EvaluatedItem(item, status, reason))

    active = tuple(entry.item for entry in entries if entry.status is ItemStatus.ACTIVE)
    contributing = tuple(
        dict.fromkeys(
            entry.source.provider
            for entry in entries
            if entry.status is ItemStatus.ACTIVE
        )
    )
    return CapabilityResult(
        items=active,
        entries=tuple(entries),
        warnings=tuple(warnings),
        providers=contributing,
    )
