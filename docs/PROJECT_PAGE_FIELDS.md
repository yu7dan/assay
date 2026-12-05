# The project page's empty fields, and the honest value for each

**Status: drafts for the owner to approve.** The owner fills the form; nothing here
is auto-submitted. Written after opening the edit page and reading every control
(`hackquest.io/zh-cn/projects/setup/dd92b314-…`), because "the field is empty" and
"the field cannot be filled honestly" are different problems with different fixes.

The completion meter reads **90**. The missing 10 points are the fields below that
do not apply to an off-chain tool — not fields we forgot.

## Field by field

| # | control | what it wants | what we put | why |
|---|---|---|---|---|
| 1 | **Ecosystem deployed** (dropdown) | pick a chain | **left blank** | the list is 31 chains (Aptos … zkSync); **Bittensor is not in it**. Choosing Polkadot would tell a judge this is a Polkadot contract project. Blank plus an explanation is the only true answer. |
| 2 | **Testnet / mainnet** | one of two | **mainnet** | `assay scan` and `assay history` read Bittensor Finney mainnet, read-only. |
| 3 | **Contract address and deployment link** (text box) | an address | **left blank** | there is no contract. |
| 4 | **Explanation** (text area) | free text | **filled** — English first, Chinese after | it states the absence, the reason, and two commands a judge can run to verify the tool without a node or a clone. |
| 5 | **Twitter / X link** | a handle | **left blank** for now, with `No X account yet.` at the end of the explanation | no X account exists anywhere in the repository or the site (searched). Filling in an unrelated handle would be worse than an empty field. |
| 6 | **Completion meter = 90** | — | **a sentence added to the explanation** | see below: the fields that are blank do not apply (or do not exist), and the page says so instead of leaving that to inference. |

## The text that is actually in the explanation box

Kept here so it can be reviewed and diffed rather than remembered:

```text
No on-chain contract and no deployed subnet: assay is an off-chain CLI and a
composite GitHub Action. It reads Bittensor Finney mainnet read-only (132 of 132
subnets per pass) and never holds a key, never submits an extrinsic. The ecosystem
dropdown has no Bittensor option, so it is left blank rather than filled with a
chain this project does not use.

Verify in one command, no node and no clone, about one second:
curl -O https://raw.githubusercontent.com/yu7dan/assay/main/examples/real/subnet_template.py
uvx --from assay-bittensor assay run subnet_template.py
-> 3 of 7 scenarios break the official Bittensor subnet template
   (weight_copying 1.000, sybil_farm 0.590, stale_replay 1.000), exit 1.

Control group, same binary:
curl -O https://raw.githubusercontent.com/yu7dan/assay/main/examples/hardened.py
uvx --from assay-bittensor assay run hardened.py
-> all seven scenarios HELD

Completion stops at 90: the ecosystem and contract-address fields do not apply to
an off-chain tool, and no X account exists. Nothing on this page is blank by
oversight.

Site https://assay-bittensor.vercel.app · Repo https://github.com/yu7dan/assay
No X account yet.
```

Two rules this text follows, both from `docs/LOOP-PROMPT.md`:

- **no command that does not exist yet** — `assay run --example …` is planned, so the
  box quotes the `curl` + `uvx` pair that works today;
- **no number without a file behind it** — `132 of 132` is the scan's own `count`, and
  the three ratios are the rows `docs/FINDINGS.md` prints for that adapter.

## On the 90

Two readings are possible and only one is honest:

1. *"The form is incomplete."* Then the fix is to fill two fields that do not apply,
   which means writing a contract address that does not exist.
2. *"Two fields do not apply to an off-chain tool, and the page says so."* Then 90 is
   the correct score, and the explanation above is the evidence.

This file proposes the second, and **the coordinator decided it under the owner's delegation** — the sentence is
in the explanation box, above the site and repository links.

It deliberately does **not** state how many fields the meter counts: that arithmetic
is the platform's, and a reviewer who counted three blanks against our "two" would be
right. The sentence names the three facts — two fields do not apply, one account does
not exist — and leaves the score alone.
