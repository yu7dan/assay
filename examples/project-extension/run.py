"""Run the example adapter through assay's public extension API."""

from __future__ import annotations

from pathlib import Path

from assay import Batch, Response
from assay.ext import load_plugin


def main() -> None:
    root = Path(__file__).resolve().parent
    extension = load_plugin(root / ".assay" / "adapters" / "hello.py", cwd=root)
    if extension.entrypoint is None:
        raise RuntimeError("hello.py has no entrypoint")
    batch = Batch(
        round_index=0,
        responses=(
            Response(0, b"alice", 0.0, 0),
            Response(1, b"bob", 0.0, 0),
        ),
    )
    print(extension.entrypoint(batch, lambda response: 0.0))


if __name__ == "__main__":
    main()
