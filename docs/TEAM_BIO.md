# Team — the person behind assay

**Status: draft for the owner to approve.** Nothing here is published anywhere.
The placeholders `【】` are facts only the owner can supply, and they stay in the
text until he does.

The team page on the hackathon project is the owner's own account; he publishes it
himself. This file exists so the wording can be reviewed (and so `omp`, the
external reviewer, has a file to read instead of an email).

## The bio, as it would be pasted (English, first person, 110 words)

> Fu Bingjie【· city / time zone, optional】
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
> It found three real defects in shipped subnet code, including the template the
> Bittensor docs point new subnet owners at. That is the part I care about: the
> tool's first useful outputs were about other people's code, not my own.
>
> assay is on PyPI as `assay-bittensor`. The reading side is published as as2ay.

## What the owner still has to decide

| # | question | why it matters | placeholder |
|---|---|---|---|
| 1 | Display name: `Fu Bingjie` (as on the submission form) or `ting lan` (the captain name shown on HackQuest)? | two different names currently appear on two surfaces of the same entry | `Fu Bingjie` |
| 2 | City / time zone — include it or drop the line? | it is the only line here that is not about the tool | `【· city / time zone, optional】` |
| 3 | X / Twitter handle, if one exists | the project page has an empty Twitter field; a handle is the one field we cannot fill honestly without the owner | none — the field stays blank with `No X account yet.` |

## Why this wording, and not a résumé

- **It leads with the problem, not the person.** The first sentence a judge reads
  on a team page should explain why the project exists; credentials come after, or
  not at all. There are no credentials in this draft because none have been
  verified — inventing them is the one thing this project's rules do not allow.
- **The claim is checkable.** "It found three real defects in shipped subnet code"
  points at `docs/FINDINGS.md`, where each row carries the command that reproduces
  it and the sha256 of the adapter that was run.
- **It says what is not true yet.** The README and `docs/STATUS.md` both say no
  subnet has changed a rule because of a report from this tool. The bio does not
  claim otherwise, and a reviewer who reads both will find them agreeing.
