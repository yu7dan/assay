"""The film's script: every narration line, and which shot speaks it.

Single source of truth for voice.py (what to synthesise) and make_timeline.py
(how long each shot has to be). Narration and captions are the same sentences.

House rules for a line:
- one sentence, <= 18 words, so a caption is a sentence and not a fragment;
- no jargon from the banned list in docs/video/README.md (no "epoch", "PR",
  "extrinsic", "Herfindahl", "TVD", "gini", "btauth", "conformance");
- it says what is being done, why, or what the result means — never just that
  a thing happened.
"""

LINES = [
    ("n01", "This is assay. It tests the scoring rule of a subnet, before the miners do."),
    ("n02", "On Bittensor, a subnet pays its miners by a rule its owner writes in code."),
    ("n03", "Nobody tests that rule until the miners find a way around it."),
    ("n04", "First, here is what it attacks with: six scripted adversaries and one honest baseline."),
    ("n05", "One copies a neighbor's answer."),
    ("n06", "One runs eight accounts from a single desk."),
    ("n07", "One replays an old winning answer."),
    ("n08", "Now run it against the official Bittensor subnet template."),
    ("n09", "Three of the seven measured past the line."),
    ("n10", "A copier earns exactly what the miner it copied earns."),
    ("n11", "One operator with eight accounts keeps fifty-nine percent of honest weight."),
    ("n12", "And an old answer keeps paying, round after round."),
    ("n13", "A THROUGH belongs to the rule under test, not to the tool that measured it."),
    ("n14", "Same tests, same seeds, against a rule rewritten to resist them."),
    ("n15", "All seven hold. That is what a pass is worth."),
    ("n16", "A pass only means something if the tool can also refuse to answer."),
    ("n17", "A result that looks fine but proves nothing is worse than a refusal."),
    ("n18", "Next, give it a whole repository: subnet two's published code."),
    ("n19", "It reads the repo the subnet published on chain, and looks for the rule."),
    ("n20", "Here it found a candidate, and could not reproduce it."),
    ("n21", "So it refuses, and says plainly that nothing is wrong with the subnet."),
    ("n22", "Picking one and calling it a finding would be worse than no answer."),
    ("n23", "The validator side changes the payout."),
    ("n24", "A miner can only lie about its own work. A validator lies about everyone's."),
    ("n25", "On this side the rule holds, and two more numbers are measured but not gated."),
    ("n26", "Finally, the network itself. This is not a simulation."),
    ("n27", "It reads the chain and ranks subnets by how their reward is actually split."),
    ("n28", "That is assay. Test the scoring rule before the miners do."),
]

# What is sent to the speech engine, where the caption spelling is not the
# spelling the engine pronounces correctly. The words are the same; only the
# hyphen is added, because the engine reads "Bittensor" as "bit-ten-sor".
SAY = {
    "n02": "On Bit-tensor, a subnet pays its miners by a rule its owner writes in code.",
    "n08": "Now run it against the official Bit-tensor subnet template.",
}

# What the speech-to-text model hears, where that differs from the script only
# in spelling or in writing a number as digits. Whisper spells an unusual
# product name phonetically ("assay" -> "a say"), writes homophones as it likes
# ("miner" -> "minor") and turns "fifty-nine percent" into "59%". The audio is
# correct; these keep asr_check.py green without loosening its comparison. Keep
# them here, not in timeline.json: that file is generated.
ASR = {
    "n01": "This is a say. It tests the scoring rule of a subnet before the miners do.",
    "n10": "A copier earns exactly what the minor it copied earns.",
    "n11": "One operator with eight accounts keeps 59% of honest weight.",
    "n18": "Next, give it a whole repository, Subnet 2's published code.",
    "n24": "A minor can only lie about its own work. A validator lies about everyone's.",
    "n28": "That is a say. Test the scoring rule before the miners do.",
}

# shot id, the lines spoken inside it, minimum seconds on screen
#
# The minimums are for the screens that have to be read rather than heard: a
# seven-row table plus a numeral, and the refusal paragraphs.
SHOTS = [
    ("s01_title", ["n01"], 0.0),
    ("s02_rule", ["n02", "n03"], 0.0),
    ("s03_list", ["n04", "n05", "n06", "n07"], 5.0),
    ("s04_template", ["n08", "n09"], 10.0),
    ("s05_who", ["n10", "n11", "n12"], 5.0),
    ("s06_fail", ["n13"], 0.0),
    ("s07_hardened", ["n14", "n15"], 10.0),
    ("s08_gate", ["n16", "n17"], 5.0),
    ("s09_check", ["n18", "n19", "n20", "n21", "n22"], 6.0),
    ("s10_consensus", ["n23", "n24", "n25"], 7.0),
    ("s11_scan", ["n26", "n27"], 12.0),
    ("s12_close", ["n28"], 7.5),
]
