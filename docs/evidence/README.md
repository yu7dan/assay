# Evidence

Files here are inputs, not notes. Each one is either a read taken from the chain
or the recorded output of a command, and the page or tool that uses it names it.
Nothing here is typed from memory, and nothing is edited by hand — every file has
a generator, and `make status-check` fails when a committed copy stops matching
what the generator produces now.

| file | what it is | how it is made | what verifies it |
|---|---|---|---|
| `weights-sn64-2026-12-04.json` | one weight snapshot of SN64 on finney, read 2026-12-04 12:01Z at block 9,648,460: every validator's weight row, stake, incentive and permit set | `assay fidelity --netuid 64 --refresh --save docs/evidence/weights-sn64-2026-12-04.json` | `assay fidelity --snapshot <file>` recomputes the reward model from these bytes alone and prints the block they were read at, and its sha256 travels beside the transcript in `studio-samples.json` |
| `health-board.json` | the whole board `assay health -f json` writes from the committed reads: 130 subnets, each with its stage, slots, burn and payout, plus the two dates it was joined from (`as_of_scan` for the payout, `as_of_registry` for the capacity) | `make studio-samples` → `tools/gen_studio_samples.py`, which runs the command and keeps its bytes | `make status-check` re-runs the command and fails when the bytes stop being what it prints; `assay health --snapshot docs/evidence/health-board.json --netuid 82 -f markdown` renders it with no chain access, which is what the studio's panel shows |
| `studio-samples.json` | the six Audit Studio transcripts (`conformance`, `health`, `init`, `report`, `fidelity`, `diff`), each with the command that printed it and its exit code | `make studio-samples` → `tools/gen_studio_samples.py` | `make status-check`, and `tests/test_studio_samples.py` |
| `run-single-sample.json` | one `assay run -f json` of `examples/single_sample.py` — the mechanism as it is | `make studio-samples` → `tools/gen_studio_samples.py`, which runs the adapter and keeps the CLI's own bytes | `make status-check` re-runs the adapter and fails when these bytes stop being what it prints; `tests/test_studio_samples.py` reads it as the `--diff` baseline |
| `run-per-coldkey.json` | one `assay run -f json` of `examples/per_coldkey.py` — the same suite against the coldkey-aggregating variant; the numbers are in the file, and the panel shows the command's own comparison of the two | same generator | same check; the two files record the same seed and sigma, which is what lets `--diff` compare them instead of refusing |

Two rules hold for anything added here:

- **A reading, not a model.** A snapshot is what the chain returned at a moment;
  an output is what the command printed on a commit. If a file here cannot be
  reproduced from the repository, it does not belong in `docs/evidence/`.
- **Cite the hash.** A page that shows a figure from one of these files carries
  the hash of the bytes it came from, so a reader can check that the input they
  downloaded is the input the page used.
- **A date is not a state.** A reading taken from the chain names the block it
  was taken at, so the rows belong to a state someone else can re-read. A file
  written before that field existed says `not recorded in this snapshot` rather
  than pretending the numbers are timeless.

What is *not* here: the recording series. It is published where it is served —
`reports/series-<date>.csv` in this repository and in `site/reports/` — because a
report whose CSV did not travel with it links to a 404.
