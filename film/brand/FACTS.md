# FACTS — every string in the film, and where it comes from

Checked on 2026-12-05 against this working tree. Nothing in the film is modelled,
estimated or forecast.

## The one number

| on screen | value | source |
|---|---|---|
| `3 of 7` | the official Bittensor subnet template loses three of the seven adversaries | `docs/FINDINGS.md` §1 — `subnet_template.py` — `3 of 7 scenarios broke` |

It is attributed on screen, in the same shot, to `the official Bittensor subnet template`,
so the number cannot be read as a defect in assay's own example. No other quantity appears
anywhere in the film: no test count, no subnet count, no read count, no version, no price.
`node render.js check` fails the build if a second digit string appears in any sentence,
number, gloss, wordmark or command. Digits are allowed only inside file-name labels
(`sn34`, `sn22`, `sn44`), which are repository paths and not quantities.

## Sentences

| on screen | source |
|---|---|
| Who decides who gets paid? | framing; a Bittensor subnet pays miners by a rule its owner writes in code (`docs/STATUS.md` one-liner) |
| A scoring rule, written in code. | `README.md` — "Test the scoring rule before the miners do." |
| Who checks it? | framing |
| Nobody checks it before the miners do. | `README.md` tagline; `docs/STATUS.md` — no subnet has changed a rule because of a report from this tool |
| What if copying pays as much as creating? | `docs/FINDINGS.md` §1 `weight_copying` — copier weight / original weight measured `1.000` against a `0.25` limit |
| What if one account becomes eight? | `docs/FINDINGS.md` §1 `sybil_farm` — "an 8-hotkey Sybil farm keeps 59% of honest weight per UID" |
| What if yesterday's answer wins again? | `docs/FINDINGS.md` §1 `stale_replay` — "a replay of a winning answer never decays", measured `1.000` |
| Test the scoring rule before the miners do. | `README.md` H2, verbatim |

The film says *scoring rule* and nothing else for the object under test. `incentive
mechanism` is the older wording in the docs and is not used here.

## Labels

Every label is a file that exists in this repository; `node render.js check` asserts it.

| label | file | what the picture shows |
|---|---|---|
| `subnet_template.py` | `examples/real/subnet_template.py` | seven rings, three crack — 3 of 7 |
| `sn34_generator_pay.py` | `examples/real/sn34_generator_pay.py` | one ring becomes eight — `sybil_farm` 0.545 against a 0.40 limit |
| `sn22_paid_volume.py` | `examples/real/sn22_paid_volume.py` | one ring refuses (dashed), one cracks — "holds five of seven — one refused, one broke" |
| `sn44_score_vision.py` | `examples/real/sn44_score_vision.py` | one ring echoes and outshines, one cracks — 2 of 7 |
| `hardened.py` | `examples/hardened.py` | the same seven, every crack closing — `docs/STATUS.md` Evidence A, `hardened`: 0 of 7 broke |

The gloss `the official Bittensor subnet template` is `docs/FINDINGS.md` §1: the source
rule is `RaoFoundation/bittensor-subnet-template`, "the rule the Bittensor documentation
points a new subnet owner at".

`hardened.py` is this repository's own reference mechanism, not a subnet's. The label is a
file name; the film does not say that any subnet was changed.

## The closing command

```
uvx --from assay-bittensor assay run my_mechanism.py
```

Given verbatim by pi, who ran it on 2026-12-05 in a clean directory with no clone and no
node: `uvx --from assay-bittensor assay init my_mechanism.py` writes the file and prints
`next: assay run my_mechanism.py`, and `uvx --from assay-bittensor assay run my_mechanism.py`
then runs. `my_mechanism.py` is the placeholder `README.md` uses under "Use it".

## The mark

`assets/logo/assay-mark-512.png`, from this repository: a pixel furnace with a rising
wisp. The wordmark is `assay`. `docs/video/README.md` describes the brand mark as "a
charcoal A with an orange thread through it"; the asset in the repository is the furnace,
and that is what the README, the site and the favicons all use, so that is what the film
uses.

## What the film deliberately does not say

- Not that any subnet was made safer. `docs/STATUS.md`: "What is not proven: that any
  subnet has been made safer by it."
- Not that anything was adopted, has a customer, or runs in production. There are no real
  users yet.
- No price, no token, no version, no roadmap.
- No product interface: no terminal, no command output, no code on screen. The only
  monospace strings are file-name labels and the single closing command.
