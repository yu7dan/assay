#!/usr/bin/env bash
# One-command publish to PyPI.
#
# Usage:
#   ./publish.sh                    # prompts for the token, hidden input
#   ./publish.sh pypi-AgEIcHlwa...  # token as an argument
#
# The token is never written to disk or to shell history by this script.

set -euo pipefail
cd "$(dirname "$0")"

TOKEN="${1:-}"

if [ -z "$TOKEN" ]; then
  echo "Paste your PyPI API token (starts with pypi-), then press Enter."
  echo "It will not be echoed and will not be saved."
  printf 'Token: '
  read -rs TOKEN
  echo
fi

if [ -z "$TOKEN" ]; then
  echo "No token given, aborting." >&2
  exit 1
fi

case "$TOKEN" in
  pypi-*) ;;
  *) echo "That does not look like a PyPI token (should start with 'pypi-')." >&2; exit 1 ;;
esac

# --- sanity checks before touching the network ------------------------------

VERSION=$(python3 -c "
import re, pathlib
s = pathlib.Path('pyproject.toml').read_text()
print(re.search(r'^version = \"([^\"]+)\"', s, re.M).group(1))
")
echo "Package: assay-bittensor"
echo "Version: $VERSION"
echo

if [ -n "$(git status --porcelain)" ]; then
  echo "warning: working tree is dirty; publishing uncommitted state" >&2
fi

echo "==> running tests"
if [ -x .venv/bin/python ]; then
  .venv/bin/python -m pytest -q
else
  echo "no .venv found; skipping tests (run 'make install' first to enable them)" >&2
fi

echo
echo "==> building"
rm -rf dist/
if [ -x .venv/bin/python ] && .venv/bin/python -c "import build" 2>/dev/null; then
  .venv/bin/python -m build
else
  uvx --from build pyproject-build
fi

echo
echo "==> verifying the wheel installs and runs"
TMPVENV=$(mktemp -d)
uv venv "$TMPVENV" --python 3.12 -q
uv pip install --python "$TMPVENV/bin/python" dist/*.whl -q
"$TMPVENV/bin/assay" --version
"$TMPVENV/bin/assay" list > /dev/null
rm -rf "$TMPVENV"
echo "ok"

echo
echo "==> uploading to https://pypi.org/project/assay-bittensor/"
uvx twine upload dist/* -u __token__ -p "$TOKEN"

echo
echo "published. check it at:"
echo "  https://pypi.org/project/assay-bittensor/$VERSION/"
