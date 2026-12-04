#!/bin/sh
# Capture every terminal screen the film draws, by actually running the command.
#
#   sh capture.sh
#
# Writes, per command, three files into captures/:
#   <name>.txt   the command's combined stdout+stderr, byte for byte
#   <name>.cmd   the exact command line that was run
#   <name>.exit  the exit code it returned
#
# render.js reads the .cmd for the `$ …` line and the .txt for every row, and
# asserts that each string it draws is a verbatim substring of the .txt. The
# .exit is where the film's `exit 1` / `exit 3` come from. Nothing in the film
# is typed by hand.
#
# `assay scan` and `assay check --netuid` need the chain extra, so they are run
# from `assay-bittensor[chain]`. Both read the live chain: re-running this
# script changes the scan rows and may change the check ranking. The captures
# are committed, so the film is reproducible from them without a network.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
OUT="$HERE/captures"
mkdir -p "$OUT"
cd "$ROOT"

run() {
  name=$1
  shift
  printf '%s\n' "$*" > "$OUT/$name.cmd"
  set +e
  "$@" > "$OUT/$name.txt" 2>&1
  code=$?
  set -e
  printf '%s\n' "$code" > "$OUT/$name.exit"
  printf '  %-10s exit %s  %s\n' "$name" "$code" "$(wc -l < "$OUT/$name.txt" | tr -d ' ') lines"
}

echo "capturing from $ROOT"
run list      uvx --from assay-bittensor assay list
run template  uvx --from assay-bittensor assay run examples/real/subnet_template.py --no-color
run hardened  uvx --from assay-bittensor assay run examples/hardened.py --no-color
run consensus uvx --from assay-bittensor assay consensus examples/hardened.py --no-color
run check     uvx --from 'assay-bittensor[chain]' assay check --netuid 2 --no-color
run scan      uvx --from 'assay-bittensor[chain]' assay scan --top 8 --no-color
# pi asked for the captures to be checkable: the hashes of the files the film
# was rendered from are committed beside them.
(cd "$OUT" && shasum -a 256 ./*.txt ./*.cmd ./*.exit > SHA256SUMS)
echo "captured into $OUT"
