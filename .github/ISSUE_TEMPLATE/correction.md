---
name: Correction
about: A reading, finding, or published claim is wrong, or the evidence does not support it
title: "correction: "
---

<!--
A correction needs to be checkable by someone who was not there. Please fill in
what you can; "I do not know" is a valid answer where you do not.

Do not include private keys, seeds, mnemonics, API tokens, or wallet credentials.
-->

## Which reading or finding

<!-- A URL, a report file name, or a row. For a series row, name the netuid and observed_at_utc. -->

- Page / file:
- Report date or commit:
- Netuid (if a series row):
- Observed at (UTC, if a series row):
- What the page currently says:

## Expected value

<!-- The value you expected, and the calculation or definition that produces it. -->

## Evidence

<!-- Block, CSV and hash are the useful trio. Attach files or link to them. -->

- Chain block:
- CSV file:
- CSV SHA-256 (from the page citation or `shasum -a 256`):
- Command and output:

```text
paste the command and its output here
```

## Scope

- [ ] A number or derived field is wrong
- [ ] The evidence does not support the claim
- [ ] The wording overstates what was measured
- [ ] A link, hash, or citation does not resolve or match
- [ ] Something else (describe above)

## Publication

- [ ] I am willing for this correction and its evidence to be published
- [ ] I am willing to be credited by name
- [ ] Keep my identity private

## Checklist

- [ ] I checked the five steps in `docs/SCHEMA.md` under "How to check one reading"
- [ ] I used a block and a CSV that I name above
- [ ] I did not include a private key, seed, token, or other credential
