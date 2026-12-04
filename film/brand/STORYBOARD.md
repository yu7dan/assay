# STORYBOARD — assay brand film

**中文摘要**：品牌宣传片，不是讲解片。50–60 秒，1920×1080，30 fps。全片一个形状贯穿——一枚金色的环（一次支付 / 一条评分规则）。每一刀环的位置和大小不变，环上的那颗珠子每小节转一圈，所以每一刀它都正好停在 12 点钟方向；变的是环所处的世界。开头七镜，一镜一句话，问大问题，字一个词一个词地出现；中段用小号等宽字的文件名标签配画面；结尾在象牙色底上一句话逐词出现，然后像素熔炉 logo 动画收尾。全片只有一个数字（3 of 7），没有终端、没有代码画面、没有表格清单、没有旁白、没有价格、没有版本号。

Style: brand film. Two references: the structure and temper of Anthropic's launch film (one
sentence per shot, words arriving one at a time, big questions; then small monospace
project labels against imagery; then one sentence on ivory and a logo animation), and the
match-cut relay of `Sac-Y/match-cut` (one shape carries through every cut, each cut changes
the world, cuts land on the beat, and the relay lands on the product hero shot and the logo).

No narration. Screen type and music carry it. Every frame is drawn in code.

## The relay

| element | rule |
|---|---|
| the ring | gold ring, centre `(960, 470)`, radius `140` at every cut |
| the bead | a small bead rides the ring, one revolution per bar (2.000 s) — at every cut it is exactly at 12 o'clock |
| the world | everything else changes at the cut: ground colour, what the ring is, what surrounds it |
| the landing | the ring becomes the mouth of the pixel furnace in `assets/logo/assay-mark-512.png` |

The only place the ring changes size is the breath shot (44–46 s), where it pulls back from
140 to 90 so that the logo's furnace mouth can take its place on the next cut.

## Grid

120 BPM, 4/4. Beat = 0.500 s = 15 frames. Bar = 2.000 s = 60 frames. Every cut is a bar
line. Word reveals land on the eighth-note grid (0.250 s). Film = 28 bars = 56.000 s.

## Act 1 — the questions (0:00–0:28, bars 1–14)

One sentence per shot. Words arrive one at a time. The ring is the subject; the sentence
sits in the lower third and never touches it.

| # | in | out | the ring is | sentence |
|---|---|---|---|---|
| 1 | 0.0 | 4.0 | a gold coin — a payout | Who decides who gets paid? |
| 2 | 4.0 | 8.0 | a dial of sixty ticks — the rule | A scoring rule, written in code. |
| 3 | 8.0 | 12.0 | an eye — the one who checks | Who checks it? |
| 4 | 12.0 | 16.0 | hollow, empty — nobody | Nobody checks it before the miners do. |
| 5 | 16.0 | 20.0 | two rings: the original and its copy | What if a copy earns as much as the original? |
| 6 | 20.0 | 24.0 | eight rings from one — a Sybil farm | What if one account becomes eight? |
| 7 | 24.0 | 28.0 | one ring, echoing outward — a replay | What if yesterday's answer wins again? |

## Act 2 — the labels (0:28–0:46, bars 15–23)

The same ring, now the centre of a system of seven. Small monospace labels, like file names,
top left. Nothing else on screen except the one number.

| # | in | out | label | the picture |
|---|---|---|---|---|
| 8 | 28.0 | 32.0 | `subnet_template.py` / the official Bittensor subnet template | seven rings; three crack on the beat. **3 of 7** |
| 9 | 32.0 | 34.0 | `sn34_generator_pay.py` | one ring becomes eight, all identical |
| 10 | 34.0 | 36.0 | `sn22_paid_volume.py` | one ring refuses — drawn as a dashed outline — one cracks |
| 11 | 36.0 | 38.0 | `sn44_score_vision.py` | one ring echoes and outshines the rest; one cracks |
| 12 | 38.0 | 44.0 | `hardened.py` | the same seven, every crack closing on the beat |
| 13 | 44.0 | 46.0 | — | the six satellites leave; the ring pulls back. Nothing on screen but the ring |

## Act 3 — ivory (0:46–0:56, bars 24–28)

| # | in | out | the ring is | on screen |
|---|---|---|---|---|
| 14 | 46.0 | 56.0 | the mouth of a crucible — and then of the pixel furnace | Test the scoring rule before the miners do. — word by word; then the furnace assembles around that same mouth, the wisp rises, the wordmark `assay`, and one command |

Shot 14 is one continuous take. The cut into it is at 46.0; the logo lands on the bar
line at 50.0 without a cut, because a cut between two ivory frames showing the same
ring in the same place would not be a cut at all.

The closing command, verbatim from pi:

```
uvx --from assay-bittensor assay run my_mechanism.py
```

## Hard rules this board obeys

- No terminal, no command output, no code on screen, no table, no list. The only monospace
  strings are file-name labels and the single closing command.
- One number in the whole film: **3 of 7**, attributed on screen to the official Bittensor
  subnet template. No version, no price, no test count, no subnet count.
- No claim that any subnet was made safer, adopted, or has a customer
  (`docs/STATUS.md` says none of that is proven).
- The object under test is always called the **scoring rule**.
- Music is synthesised in this repository (`music.py`). No sample library, no generated
  music service.
- Text never overlaps the ring or its satellites; asserted in `render.js check`.
- No black frames; asserted by `check.py` against the encoded file.

## Self-check, measured on the encoded file

1. Cut detection against the 120 BPM grid — every cut's distance to the nearest beat.
2. Relay — for every cut, the last frame before and the first frame after: the ring's
   bounding box and the bead's angle.
3. Rhythm — words per shot, reveal time, hold time.
4. Whitespace — how much of each frame is untouched ground.
5. Ending — the sentence and the logo hold.
6. Black frames, loudness, resolution, fps, codecs.
