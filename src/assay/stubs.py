"""Import a subnet's module on a machine that does not have its dependencies.

Every real reward function imports `bittensor`, and often the subnet's own
package tree, which drags in `torch` and a dozen things a laptop does not have.
Dying at the first `ImportError` means the tool has nothing to say about almost
every repository in the category.

So a *missing* module is replaced with a placeholder that answers any attribute
and any call, and the import is retried. The placeholder cannot do arithmetic:
`stub * 0.5` raises `TypeError`. That is deliberate — a rule that actually
computes with the missing dependency must fail loudly ("this needs numpy") rather
than produce a confident verdict about a stub.

This lives in the package rather than being copied into every generated file so
that the generated wrapper and the generated scaffold stub the same way. A file
that has to be filled in by hand should be three TODOs, not ninety lines of
import machinery.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from contextlib import contextmanager
from pathlib import Path

#: Modules that were replaced by a placeholder, in the order they were hit.
#: A verdict obtained with these in the list describes the rule *as it runs
#: without them*, and the report is expected to say so.
STUBBED: list[str] = []


class _Any:
    """Answers any attribute, any call, any subscript. Refuses arithmetic."""

    __slots__ = ("_label",)

    def __init__(self, label):
        object.__setattr__(self, "_label", label)

    def __getattr__(self, attr):
        if attr.startswith("__") and attr.endswith("__"):
            raise AttributeError(attr)
        return _Any(object.__getattribute__(self, "_label") + "." + attr)

    def __call__(self, *a, **k):
        return _Any(object.__getattribute__(self, "_label") + "()")

    def __getitem__(self, key):
        return _Any(object.__getattribute__(self, "_label") + "[]")

    def __iter__(self):
        return iter(())

    def __bool__(self):
        return False

    def __repr__(self):
        return f"<stub {object.__getattribute__(self, '_label')}>"


class _StubModule(types.ModuleType):
    def __getattr__(self, attr):
        if attr.startswith("__") and attr.endswith("__"):
            raise AttributeError(attr)
        return _Any(self.__name__ + "." + attr)


class _StubLoader:
    def create_module(self, spec):
        return _StubModule(spec.name)

    def exec_module(self, module):
        module.__path__ = []
        module.__all__ = ()


class _StubFinder:
    def __init__(self):
        self.roots: set[str] = set()

    def find_spec(self, fullname, path=None, target=None):
        import importlib.machinery

        if fullname.split(".")[0] not in self.roots:
            return None
        return importlib.machinery.ModuleSpec(fullname, _StubLoader())


_FINDER = _StubFinder()
sys.meta_path.append(_FINDER)


class _SilentLogging:
    """Swallow bittensor's logger.

    Real reward functions log every call, and bittensor v11 removed
    `bt.logging` entirely. A subnet's rule being un-runnable because its logging
    call is out of date is a compatibility problem, not a mechanism problem.
    """

    def __getattr__(self, _name):
        return lambda *a, **k: None


def silence_logging() -> None:
    """Make `bt.logging.*` a no-op when bittensor is importable."""
    try:
        import bittensor as bt

        bt.logging = _SilentLogging()
    except Exception:
        pass


def install(root: str) -> None:
    """Register `root` (a top-level package name) as stubbed, now and on import."""
    if root in _FINDER.roots:
        return
    _FINDER.roots.add(root)
    module = _StubModule(root)
    module.__path__ = []
    module.__all__ = ()
    sys.modules[root] = module
    STUBBED.append(root)


@contextmanager
def fresh_import_state():
    """The import table a new process starts with: nothing stubbed, nothing replaced.

    A recorded transcript has to be what a reader's own `assay <cmd>` prints, and
    that process starts here — `STUBBED` empty, no root registered with the
    finder, no placeholder sitting in `sys.modules` under a real package's name.
    This process may hold all three, because a test that ran earlier stubbed
    something. A placeholder for `bittensor` is exactly the state that makes
    `conformance` print SKIP rows (`bittensor is stubbed in this environment`),
    which no reader outside the test run would see.

    The caller's stubs are borrowed, not cleared: the names, the finder's roots
    and the replaced modules all go back on exit.
    """
    saved_modules = {
        name: module
        for name, module in list(sys.modules.items())
        if isinstance(module, _StubModule)
    }
    saved_roots = set(_FINDER.roots)
    saved_stubbed = list(STUBBED)

    for name in saved_modules:
        del sys.modules[name]
    _FINDER.roots.clear()
    STUBBED.clear()
    try:
        yield
    finally:
        _FINDER.roots.update(saved_roots)
        # The capture may have stubbed a module of its own; keep that one, because
        # the module is still in `sys.modules` and the list is how a command says
        # which dependencies a verdict was measured without.
        STUBBED[:] = saved_stubbed + [n for n in STUBBED if n not in saved_stubbed]
        sys.modules.update(saved_modules)


def load_module(path: Path | str, *, allow_stubs: bool = True, attempts: int = 12):
    """Import the module at `path` by file location, stubbing what is missing.

    `allow_stubs=False` is the strict mode: the first `ModuleNotFoundError`
    propagates, so the caller can tell the reader exactly which dependency the
    subnet needs instead of scoring the rule without it.
    """
    path = Path(path)
    for _ in range(attempts):
        spec = importlib.util.spec_from_file_location("_assay_target", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {path}")
        candidate = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(candidate)
        except ModuleNotFoundError as exc:
            root = (getattr(exc, "name", "") or "").split(".")[0]
            if not allow_stubs or not root or root == "assay":
                raise
            install(root)
            continue
        return candidate
    raise ImportError(
        "gave up after %d missing dependencies: %s" % (attempts, ", ".join(STUBBED))
    )
