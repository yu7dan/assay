# Team — the person behind assay

**Status: reviewed by the external reviewer (omp) 2026-12-04; awaiting the
owner pasting it.**
The team page belongs to the owner's account, so this file only carries the text —
it exists so the wording can be reviewed (by `omp`, the external reviewer, among
others) instead of living in an email.

## The bio, as it would be pasted (English, first person)

> ting lan
>
> I build developer tooling for systems where the incentive design decides the outcome.
> assay started from one frustration: a subnet's scoring function looks reasonable
> right up until someone finds the cheapest exploit, and until now the only way to
> learn that was to launch the subnet and lose money finding out.
>
> So I wrote a harness instead. You describe the scoring rule as one Python adapter;
> assay runs seven scripted adversaries against it — lazy miners, weight copiers,
> collusion rings, Sybil farms, stale replays, noise floods, and an honest baseline —
> and reports which ones get through, with the measured ratio against the rule's own
> threshold.
>
> It has found four defects in shipped subnet code, including the template the
> Bittensor docs point new subnet owners at. That is the part I care about: the
> tool's first useful outputs were about other people's code, not my own.
>
> I work alone on it. `assay` is the tool, on PyPI as `assay-bittensor`; as2ay is
> the reading side — the markets terminal and the dated reports.

## What the owner still has to decide

| # | question | why it matters | placeholder |
|---|---|---|---|
| 1 | Display name | two names appeared on two surfaces of the same entry | **decided: `ting lan`**, the name the hackathon platform shows |
| 2 | City / time zone | it is the only line here that is not about the tool | **decided: dropped** — no city line |
| 3 | X / Twitter handle | the project page has an empty Twitter field; it is the one field we cannot fill honestly without an account | **decided: stays blank**, with `No X account yet.` |

## Why this wording, and not a résumé

- **It leads with the problem, not the person.** The first sentence a judge reads
  on a team page should explain why the project exists; credentials come after, or
  not at all. There are no credentials in this draft because none have been
  verified — inventing them is the one thing this project's rules do not allow.
- **The claim is checkable.** "It has found four defects in shipped subnet code"
  points at `docs/FINDINGS.md`, where each row carries the command that reproduces
  it and the sha256 of the adapter that was run.
- **There is no word count in this file.** Two earlier versions carried one (110,
  then 148) and both were wrong; a document whose argument is "every number has a
  source" should not open with a number somebody counted by hand.
- **It says what is not true yet.** The README and `docs/STATUS.md` both say no
  subnet has changed a rule because of a report from this tool. The bio does not
  claim otherwise, and a reviewer who reads both will find them agreeing.
