# Product direction — decided 2026-11-30

Owner decisions, recorded so later work does not re-litigate them.

## Naming

**Superseded 2026-12-04: `assay` is the one wordmark a judge sees.** The reasoning
below is kept because the amendment is a correction to it, not a deletion.

### Amended 2026-12-04 — `assay` is the wordmark, `as2ay` is the reading side

The original decision made `as2ay` the visual mark and `assay` the technical
identifier. It was recorded before anything was published, and the surfaces a judge
actually meets are the ones that decide: the HackQuest project is called `assay`,
the PyPI distribution is `assay-bittensor`, both films are titled `assay`, and the
repository and the command are `assay`. Two surfaces said `as2ay`: the README's
H1 and the site's wordmark. So it is two against two by count — and the count is not
what decides it.

What decides it is the order a judge meets the surfaces: the submission page and
the two film titles both say `assay`, and they come first. Making `as2ay` the
wordmark would mean re-rendering both films to match, and then the inconsistency
just moves to the submission page — unless the project name changes too, which is a
field on the owner's account and not worth it.

So: **`assay` everywhere a person reads.** `as2ay` survives as the name of the
reading-side product (the markets terminal and the dated reports) and as a
historical brand in documents, always with the same one-line explanation. The
pixel furnace mark is unchanged and belongs to both.

What this does **not** change: the DeFi separation in the next section. That
argument was never about the spelling of the mark — it was about not putting a
scoring tool and a fund under one name, and it holds whatever the wordmark says.

### The original decision, kept for the record (2026-11-30)

**`as2ay` is the brand, `assay` stays as the technical identifier.**

- The wordmark, the site, anything a person reads: `as2ay`
- The PyPI distribution, the CLI command, the GitHub repo: `assay`
- Same relationship as flickr/flicker, k8s/Kubernetes: the visual mark is a
  variant, the code identifier is the word.

The reason not to rename the command: `assay` is already on PyPI, already on the
hackathon submission, and every code block in every document says `assay run`.
Renaming it buys nothing a reader can see and costs a new distribution, a
migration note, and a broken submission link.

The reason the amendment above does not contradict this paragraph: nothing is being
renamed. The command, the distribution and the repository keep the names they had;
what changed is which of the two names a reader sees first.

## Portfolio: DeFi is a separate brand, not a feature

```
as2ay  (parent)
├── assay        diagnose a mechanism        now · open source · free
├── assay data   score and observe the network   next · subscription
└── <new brand>  position capital            later · separate entity
```

The separation is not cosmetic. A tool that scores subnets and a fund that bets
on those scores cannot credibly sit under one name: the moment the fund has
positions, every score it publishes is suspect. Keeping them apart lets assay's
credibility back the investment product without the investment product being able
to damage assay.

## Three directions the owner liked

All three are kept; they are ordered, not chosen between.

### 1. Mechanism insurance

Use assay's structural data to rate subnet risk, then price insurance against it.
Premium in, payout if the subnet's supply base collapses. This is the most
natural fit — insurance pricing *is* risk assessment, so the judgement is the
product rather than a lead-in to one.

**Precondition:** a track record. You cannot price risk from two observations.

### 2. Subnet basket / ETF

No picking individual subnets: hold a basket weighted by assay's structural
score. The bet is not "which subnet wins" but "does this scoring method work".

**Precondition:** the score has to be published and stable for long enough that
its weights are not chasing noise.

### 3. Defect bounty

Publish what assay finds. Subnet creators claim a defect, prove they fixed it,
get paid. The data stays public either way, so the value accrues to the network
even when nobody claims.

**Precondition:** findings sharp enough that a creator wants to act on one. This
is the only one of the three that can start before any capital exists.

## What this means for the next stretch

Nothing above changes the current build. The tool still has zero users and two
data points of history. The order is:

1. Make `assay check` produce a verdict on real subnet code without dying at
   import.
2. Accumulate history until a trend is reportable.
3. Publish the first rating and see whether anyone reacts.

DeFi work starts only after step 3 produces a signal. Building it earlier means
building a fund on a score nobody has yet seen be right.
