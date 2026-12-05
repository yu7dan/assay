from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import pytest

from assay.capability import (
    CapabilityError,
    Classification,
    ItemStatus,
    LoadContext,
    LoadOptions,
    LoadResult,
    Provider,
    SourceMeta,
    define_capability,
    load_capability,
    register_provider,
)


@dataclass(frozen=True)
class Item:
    name: str
    provider: str
    _source: SourceMeta
    valid: bool = True


def source(provider: str, name: str) -> SourceMeta:
    return SourceMeta(
        provider=provider,
        provider_name=provider,
        path=f"/tmp/{provider}/{name}.py",
        level="project",
    )


def item(name: str, provider: str, valid: bool = True) -> Item:
    return Item(
        name=name, provider=provider, _source=source(provider, name), valid=valid
    )


def provider(
    provider_id: str, priority: int, items: tuple[Item, ...]
) -> Provider[Item]:
    return Provider(
        id=provider_id,
        display_name=provider_id,
        priority=priority,
        level="project",
        load=lambda ctx: LoadResult(items),
    )


def context(tmp_path: Path) -> LoadContext:
    return LoadContext(cwd=tmp_path, home=tmp_path, config_dir=tmp_path / "config")


def capability():
    capability_id = f"items-{uuid4().hex}"
    return define_capability(
        id=capability_id,
        display_name="Items",
        key=lambda candidate: candidate.name,
        validate=lambda candidate: None if candidate.valid else "invalid item",
        to_extension_id=lambda candidate: f"item:{candidate.name}",
    )


def test_high_priority_provider_wins_the_key(tmp_path: Path) -> None:
    cap = capability()
    register_provider(cap.id, provider("low", 10, (item("same", "low"),)))
    register_provider(
        cap.id, provider("high", 100, (item("same", "high"), item("only-high", "high")))
    )

    result = load_capability(cap.id, context(tmp_path))

    assert [entry.name for entry in result.items] == ["same", "only-high"]
    assert result.items[0].provider == "high"
    shadowed = next(
        entry for entry in result.entries if entry.status is ItemStatus.SHADOWED
    )
    assert shadowed.item.provider == "low"
    assert "high" in shadowed.reason


def test_disabled_project_item_still_claims_its_key(tmp_path: Path) -> None:
    cap = capability()
    register_provider(cap.id, provider("low", 10, (item("same", "low"),)))
    register_provider(cap.id, provider("high", 100, (item("same", "high"),)))

    result = load_capability(
        cap.id,
        context(tmp_path),
        LoadOptions(disabled=frozenset({"item:same"})),
    )

    assert result.items == ()
    statuses = {entry.source.provider: entry.status for entry in result.entries}
    assert statuses == {"high": ItemStatus.DISABLED, "low": ItemStatus.SHADOWED}
    disabled = next(
        entry for entry in result.entries if entry.status is ItemStatus.DISABLED
    )
    assert "disabled by config" in disabled.reason


def test_invalid_winner_does_not_expose_a_lower_priority_item(tmp_path: Path) -> None:
    cap = capability()
    register_provider(cap.id, provider("low", 10, (item("same", "low"),)))
    register_provider(
        cap.id, provider("high", 100, (item("same", "high", valid=False),))
    )

    result = load_capability(cap.id, context(tmp_path))

    assert result.items == ()
    assert [entry.status for entry in result.entries] == [
        ItemStatus.INVALID,
        ItemStatus.SHADOWED,
    ]
    assert "invalid item" in result.warnings[0]


def test_suppressed_item_claims_the_key_but_is_not_active(tmp_path: Path) -> None:
    cap = capability()
    register_provider(cap.id, provider("low", 10, (item("same", "low"),)))
    register_provider(cap.id, provider("high", 100, (item("same", "high"),)))

    result = load_capability(
        cap.id,
        context(tmp_path),
        LoadOptions(suppress=lambda candidate: candidate.provider == "high"),
    )

    assert result.items == ()
    assert [entry.status for entry in result.entries] == [
        ItemStatus.SUPPRESSED,
        ItemStatus.SHADOWED,
    ]


def test_untrusted_item_does_not_claim_the_key(tmp_path: Path) -> None:
    cap = define_capability(
        id=f"items-{uuid4().hex}",
        display_name="Items",
        key=lambda candidate: candidate.name,
        classify=lambda candidate: (
            Classification(ItemStatus.UNTRUSTED, "not trusted", claims_key=False)
            if candidate.provider == "high"
            else None
        ),
    )
    register_provider(cap.id, provider("low", 10, (item("same", "low"),)))
    register_provider(cap.id, provider("high", 100, (item("same", "high"),)))

    result = load_capability(cap.id, context(tmp_path))

    assert [entry.provider for entry in result.items] == ["low"]
    assert [entry.status for entry in result.entries] == [
        ItemStatus.UNTRUSTED,
        ItemStatus.ACTIVE,
    ]


def test_filter_drops_an_item_before_it_can_shadow(tmp_path: Path) -> None:
    cap = capability()
    register_provider(cap.id, provider("low", 10, (item("same", "low"),)))
    register_provider(cap.id, provider("high", 100, (item("same", "high"),)))

    result = load_capability(
        cap.id,
        context(tmp_path),
        LoadOptions(filter=lambda candidate: candidate.provider != "high"),
    )

    assert [entry.provider for entry in result.items] == ["low"]
    assert [entry.status for entry in result.entries] == [ItemStatus.ACTIVE]


def test_provider_exception_becomes_a_warning(tmp_path: Path) -> None:
    cap = capability()

    def broken(ctx: LoadContext) -> LoadResult[Item]:
        raise ValueError("boom")

    register_provider(
        cap.id,
        Provider(
            id="broken",
            display_name="Broken",
            priority=100,
            level="project",
            load=broken,
        ),
    )

    result = load_capability(cap.id, context(tmp_path))

    assert result.items == ()
    assert result.warnings == ("[Broken] failed to load: boom",)


def test_duplicate_capability_and_unknown_provider_are_errors() -> None:
    cap = capability()
    with pytest.raises(CapabilityError):
        define_capability(
            id=cap.id, display_name="Again", key=lambda candidate: candidate.name
        )
    with pytest.raises(CapabilityError):
        register_provider("does-not-exist", provider("p", 1, ()))
