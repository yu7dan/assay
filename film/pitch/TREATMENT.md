# TREATMENT — assay Short Pitch (~60 s)

Style: **Swiss Motion Graphics** (`styles/swiss-motion`, Lemo-Opuscar).
Language: English (voice + subtitles). 1920x1080, 24 fps. No music, no stock
footage, no people. Paper ground. One logo, in the last shot only.

## 1. Three candidate structures

**A. Two-run comparison, then the business.** Open on the rule (one sentence),
run the official template (3 of 7), name the three winners in plain words, run
the hardened control (7 of 7), then turn the camera from the artifact to the
programme: who pays, when it breaks, what we sell, why it is cheap, where we are.
*Chosen.* The turn from product to market is the only thing a 60 s pitch has to
do, and A spends its first third earning the right to make a claim.

**B. GTM-only, product as one line.** Cleaner, but a judge watching 60 s never
sees the tool work, and every downstream claim (audit, hosted check) becomes an
assertion about a thing they have not seen. Rejected.

**C. Seven adversaries as a countdown.** Strong rhythm, but it needs the whole
minute and leaves no room for the business. The product detail belongs in the
re-cut demo film. Rejected.

## 2. Logline and arc

A subnet pays miners by a rule written in code; assay sends seven scripted
opponents at that rule and reports which ones won, so the people who own the
rule can find out before the miners do.

Setup (the rule exists, untested) -> turn (the official template loses to three)
-> resolution (a hardened rule holds seven, and that is what we sell).

## 3. Benchmark

- **Learn**: Swiss product-launch films. A grid that means something, one signal
  colour, giant numeral beside small notes, snap arrivals on the beat, wipes
  instead of fades.
- **Do not learn**: any specific poster composition, Helvetica/Akzidenz files,
  real institution names, glow, gradients, device renders.

## 4. The system

- **Paper** `#F2F0EA`, **ink** `#141414`, **signal** `#FF5A00` (the orange thread
  of the assay mark). One signal colour for the whole film: the thing under
  test. It marks a FAIL row, a broken cell, a struck rule.
- **Type**: Archivo (OFL) for everything; JetBrains Mono (OFL) for terminal rows.
- **Grid**: 12 columns, 96 px margins, 24 px gutters. Caption band is the bottom
  150 px (y 930-1080); no content line's bottom edge may enter y > 900.
- **The grid means something**: 7 columns = 7 scenarios. A run is drawn as seven
  cells; a broken scenario is a signal-coloured cell. This is the film's native
  move: the same seven-cell strip is read three times (template, hardened, the
  unit of work an audit is).

## 5. Shot list

| # | t | shot | framing | move | why |
|---|---|---|---|---|---|
| 1 | 0.0-4.4 | The rule | wide, one sentence | slow push | hook in 3 s: the subject is the rule, not us |
| 2 | 4.4-10.2 | What assay does | medium, seven cells appear | snap in | the product in one picture |
| 3 | 10.2-13.0 | Official template, 3 of 7 | wide, terminal rows | wipe in | real stdout, re-columned at fixed x |
| 4 | 13.0-18.0 | Who won | medium, three FAIL rows | knife cut per row | plain words for the three attacks |
| 5 | 18.0-20.6 | Hardened, 7 of 7 | wide, same table | hard pan | the control, same suite |
| 6 | 20.6-25.0 | A FAIL belongs to the rule | medium | hold | the misreading the film has to block |
| 7 | 25.0-31.0 | Who pays | wide | hard pan by one page | GTM opens; the camera leaves the artifact |
| 8 | 31.0-36.8 | When it breaks | medium | snap | the trigger moment |
| 9 | 36.8-44.2 | What we sell | wide, two lines | clip reveal | audit + hosted check |
| 10 | 44.2-49.0 | Why cheap | medium, smaller title | push | no number on screen |
| 11 | 49.0-54.6 | Where we are | wide | snap | zero customers, said out loud |
| 12 | 54.6-60.0 | Logo | centre | hold | the one logo, on paper |

## 6. Beat sheet

`timeline.js` is the single source of truth for cuts, captions and sound events.

## 7. Cue map

No music (repo rule). Rhythm is carried by dry print foley on a 120 bpm grid:
every snap arrival is a hit. Silence before shot 6 (the FAIL sentence) and before
shot 11 (zero customers).

## 8. Sound design

| section | bed | foley | music |
|---|---|---|---|
| rule | room tone | letterpress clack on type arrival | none |
| run | room tone | block snap per cell, guillotine snick per FAIL | none |
| FAIL sentence | silence | one felt thump | none |
| GTM | room tone | ruling-pen line per rule, paper slide on pan | none |
| zero customers | silence | one stamp | none |
| logo | room tone | none | none |

## 9. Captions

Full sentences, one per cue, bottom band, never overlapping content (asserted in
code). Exported as `subtitles_en.srt` and burned in.
