# Evidence

Files here are inputs, not notes. Each one is either a read taken from the chain
or the recorded output of a command, and the page or tool that uses it names it.
Nothing here is typed from memory, and nothing is edited by hand — every file has
a generator, and `make status-check` fails when a committed copy stops matching
what the generator produces now.

| file | what it is | how it is made | what verifies it |
|---|---|---|---|
| `weights-sn64-2026-12-04.json` | one weight snapshot of SN64 on finney, read 2026-12-04 12:01Z at block 9,648,460: every validator's weight row, stake, incentive and permit set | `assay fidelity --netuid 64 --refresh --save docs/evidence/weights-sn64-2026-12-04.json` | `assay fidelity --snapshot <file>` recomputes the reward model from these bytes alone and prints the block they were read at, and its sha256 travels beside the transcript in `studio-samples.json` |
| `studio-samples.json` | the four Audit Studio transcripts (`conformance`, `init`, `report`, `fidelity`), each with the command that printed it and its exit code | `make studio-samples` → `tools/gen_studio_samples.py` | `make status-check`, and `tests/test_studio_samples.py` |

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
