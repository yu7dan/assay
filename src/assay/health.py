"""One verdict per subnet, from facts that cannot be gamed.

Three things read this module: the public list, the per-subnet page, and the
entry guidance. They must never disagree, so the classification lives here once
and every consumer calls `classify()`.

What is *not* here: a score. A number invites its own optimisation — an owner
would tune their subnet until the number moves, and the number would stop
meaning anything. What an owner cannot tune is the underlying fact: how many
miners were actually paid in the last epoch, how many UID slots are free, how
much of the paid set the largest miner took. Those move only when the subnet's
real behaviour changes, so they are what gets reported, and the verdict is a
plain-language reading of them.

The reading is deterministic. `classify()` returns one of eight states, and the
same inputs always produce the same state, so two people looking at the same
chain agree. A prose summary can sit on top; it explains, it does not decide.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

try:  # Python 3.11+
    from enum import StrEnum
except ImportError:  # pragma: no cover - runs on 3.10, which the package supports

    class StrEnum(str, Enum):
        """`enum.StrEnum` for 3.10, the oldest version `requires-python` allows.

        `from enum import StrEnum` is an ImportError before 3.11, and it arrives
        as an import error at module load — so the whole `health` command
        vanished on 3.10 while every other command worked, and CI's
        `compat (3.10)` job is the only thing that noticed.

        Two properties are load-bearing and both are why a bare `str` mixin is
        not enough on its own: a member *is* a `str`, so it compares equal to the
        literal read back from the store and serialises to `"open"` rather than
        `"State.OPEN"`; and `str()`/`format()` of a member is its value, because
        the CLI prints these directly into tables.
        """

        __str__ = str.__str__
        __format__ = str.__format__


class State(StrEnum):
    """What a new entrant faces, in the order that matters to them.

    The order is the point. A perfect subnet with no free slots is useless to
    someone who wants in, and a subnet paying nobody is useless however many
    slots it has. So "can I get in" and "is anyone being paid" are decided
    before health is discussed at all.
    """

    #: The subnet's scoring code is not in a public repository, so its rule
    #: cannot be audited from outside.
    UNAUDITED = "unaudited"
    #: No usable payout sample — not a judgement about the subnet, a gap in
    #: what this tool could read.
    UNREAD = "unread"
    #: Slots are free, but not one miner earned anything in the epoch observed.
    #: A zero is a fact about that epoch: it is not proof the subnet is dead,
    #: but it is proof that entering today earns nothing.
    IDLE = "idle"
    #: Exactly one miner is paid. The slot is taken by whoever already holds it;
    #: a newcomer registers into a paid set of one and cannot displace them
    #: without out-scoring them, which the rule usually prevents.
    ONE_PAID = "one-paid"
    #: Two or more paid, and the largest takes over half of the paid set.
    CONCENTRATED = "concentrated"
    #: Full, and two or more are paid. Worth waiting for a slot — the subnet is
    #: paying and not held by one miner.
    FULL_PAYING = "full-paying"
    #: Full, and concentrated: worth waiting for a slot, but expect the largest
    #: miner to keep most of it.
    FULL_CONCENTRATED = "full-concentrated"
    #: Free slots, two or more paid, no single miner over half.
    OPEN = "open"


#: Above this share of the paid set, one miner is treated as dominant.
CONCENTRATION_LINE = 0.50

#: Below this many paid miners, the top-1 share is arithmetic rather than
#: measurement: 0 miners → 0.0, 1 miner → 1.0. Named here because a previous
#: release printed both as observations.
MIN_PAID_FOR_SHARE = 2

#: The chain's block time, in seconds. Age is reported in days rather than in
#: blocks because "registered 72,429 blocks ago" is a number nobody can feel.
BLOCK_SECONDS = 12.0
BLOCKS_PER_DAY = 86_400 / BLOCK_SECONDS  # 7,200

#: A subnet younger than this has not had time to attract miners, so "nobody is
#: paid yet" reads differently from the same fact on a three-year-old subnet.
#: Thirty days is a convention, not a measurement — stated so a reader can
#: disagree with the line rather than having to infer it.
NEW_DAYS = 30.0

#: "Nearly full" — free slots under this fraction of capacity.
#:
#: A fraction, not a count, because capacity varies fivefold across the network
#: (256 for most subnets, 1,024 for a few, 2,500 for one). Twelve free slots is
#: nearly full on a 256-slot subnet and wide open on a 2,500-slot one; the same
#: number means opposite things and only the ratio survives that.
NEARLY_FULL = 0.10

#: The smallest number of free slots that can still be called "room", whatever
#: the ratio says. One free slot out of 2,500 is 0.04% and technically "nearly
#: full"; it is also one seat, which is not room for a newcomer who needs to
#: expect a seat when they arrive.
MIN_FREE_TO_ENTER = 5


class Stage(StrEnum):
    """Where a subnet is in its life, in the order a newcomer cares about.

    This is not a quality ranking. A three-year-old subnet that pays nobody and
    a three-day-old one that pays nobody are both stuck, but only the second is
    worth watching — the first has had every chance to attract miners and has
    not. Reporting the stage keeps that distinction visible instead of folding
    it into one number.
    """

    #: Young and nobody paid yet: too early to judge.
    NEW = "new"
    #: Young, paying two or more, slots still free: a subnet that just started
    #: working. This is the state a newcomer most wants to find.
    LAUNCHED = "launched"
    #: Established, paying, and still has room. Less exciting than `launched`
    #: and often the better entry: the subnet has already survived whatever
    #: killed the 47 subnets that pay nobody.
    OPEN = "open"
    #: Paying, and fewer than 10% of slots are free.
    NEARLY_FULL = "nearly-full"
    #: No free slots, paying two or more.
    LISTED = "listed"
    #: Exactly one miner paid. Whether or not slots are free, the paid set is a
    #: set of one.
    HELD = "held"
    #: Nobody paid. On a subnet older than `NEW_DAYS` this is not an early
    #: stage, it is a state.
    VOID = "void"


def stage_of(
    *,
    free_slots: int | None,
    max_slots: int | None,
    paid_miners: int | None,
    age_days: float | None,
) -> Stage | None:
    """The lifecycle stage, from facts only.

    Returns None when the inputs cannot support a stage — no paid count, or no
    capacity — rather than guessing one.
    """
    if paid_miners is None:
        return None
    if paid_miners == 1:
        return Stage.HELD
    if paid_miners == 0:
        if age_days is not None and age_days < NEW_DAYS:
            return Stage.NEW
        return Stage.VOID

    # Two or more miners are paid, so capacity decides the rest.
    if free_slots is None or max_slots is None or max_slots <= 0:
        return None
    if free_slots <= 0:
        return Stage.LISTED
    # A handful of free seats is not room, however large the capacity is.
    if free_slots < MIN_FREE_TO_ENTER:
        return Stage.NEARLY_FULL
    if free_slots / max_slots < NEARLY_FULL:
        return Stage.NEARLY_FULL
    if age_days is not None and age_days < NEW_DAYS:
        return Stage.LAUNCHED
    return Stage.OPEN


def age_in_days(block: int | None, registered_at: int | None) -> float | None:
    """How long ago the subnet was created, from chain block heights."""
    if block is None or registered_at is None:
        return None
    delta = block - registered_at
    if delta < 0:
        return None
    return delta / BLOCKS_PER_DAY


@dataclass(frozen=True, slots=True)
class SubnetState:
    """The facts plus the verdict, for one subnet on one day."""

    netuid: int
    name: str
    state: State
    stage: Stage | None

    # — facts, all from chain reads —
    free_slots: int | None
    max_slots: int | None
    registered: int | None
    paid_miners: int | None
    top1_share: float | None
    emission: float | None
    burn_tao: float | None
    registration_open: bool | None
    age_days: float | None = None

    #: Where `paid_miners` and `top1_share` came from: the named date, or None
    #: when the read was not reliable enough to state.
    sampled: str | None = None

    #: Where the capacity columns — free slots, burn, age — came from. A second
    #: chain read, taken on its own day: `sampled` is a scan pass, this is a
    #: registry pass, and the two are separate files with separate dates. The
    #: join is honest only if both are nameable, because a row whose slots were
    #: read on Monday and whose payout was read on Thursday is neither day's
    #: board. None means the payload predates the field; it is not a date.
    capacity_sampled: str | None = None

    # — the subnet's own claim about itself, committed to the chain —
    #
    # `SubtensorModule.Identities` is written by the owner, not scraped. That is
    # why these sit beside the payout columns instead of in a separate "links"
    # file: a board whose premise is "every cell is a chain read" cannot put its
    # only off-chain data where a reader cannot see the seam.
    #
    # Empty is a finding. Eleven subnets on today's read have published no
    # repository at all, and that is a fact about what a depositor can inspect.
    github_repo: str = ""
    subnet_url: str = ""
    about: str = ""

    # — payout, in TAO, from the same read as `paid_miners` —
    #
    # `emission` above is denominated in the subnet's own alpha and is not
    # comparable across subnets; these two are TAO. Half a subnet's emission
    # goes to validator permits, so `miner_emission_tao` is already what reaches
    # miners, and `per_paid_miner_tao` divides it over UIDs with non-zero
    # incentive — not over `registered`, which would understate it.
    miner_emission_tao: float | None = None
    per_paid_miner_tao: float | None = None
    alpha_price_tao: float | None = None

    @property
    def has_source(self) -> bool:
        """Did the owner publish anything to read before you pay to enter?"""
        return bool(self.github_repo or self.subnet_url)

    @property
    def fill_ratio(self) -> float | None:
        if not self.max_slots:
            return None
        return 1.0 - (self.free_slots or 0) / self.max_slots

    @property
    def is_enterable(self) -> bool:
        """Can a new miner register and expect to be paid?"""
        return self.state in (State.OPEN, State.CONCENTRATED)


def classify(
    *,
    free_slots: int | None,
    paid_miners: int | None,
    top1_share: float | None,
    audited: bool = False,
) -> State:
    """The verdict, from facts only.

    Kept as a free function taking plain numbers so it can be tested against
    hand-written cases, and so a caller can ask "what would this subnet look like
    if two more miners were paid" without building a whole `SubnetState`.
    """
    if paid_miners is None:
        return State.UNREAD

    # Enterability and payout come first: they decide whether the rest matters.
    if paid_miners == 0:
        return State.IDLE
    if paid_miners == 1:
        return State.ONE_PAID

    full = free_slots is not None and free_slots <= 0
    concentrated = (
        top1_share is not None
        and paid_miners >= MIN_PAID_FOR_SHARE
        and top1_share > CONCENTRATION_LINE
    )

    if full:
        return State.FULL_CONCENTRATED if concentrated else State.FULL_PAYING
    return State.CONCENTRATED if concentrated else State.OPEN


def state_of(
    netuid: int,
    name: str,
    *,
    free_slots: int | None,
    max_slots: int | None = None,
    registered: int | None = None,
    paid_miners: int | None,
    top1_share: float | None,
    emission: float | None = None,
    burn_tao: float | None = None,
    registration_open: bool | None = None,
    audited: bool = False,
    sampled: str | None = None,
    capacity_sampled: str | None = None,
    age_days: float | None = None,
    github_repo: str = "",
    subnet_url: str = "",
    about: str = "",
    miner_emission_tao: float | None = None,
    per_paid_miner_tao: float | None = None,
    alpha_price_tao: float | None = None,
) -> SubnetState:
    """Build a `SubnetState`, deriving both the verdict and the stage."""
    return SubnetState(
        netuid=netuid,
        name=name,
        state=classify(
            free_slots=free_slots,
            paid_miners=paid_miners,
            top1_share=top1_share,
            audited=audited,
        ),
        stage=stage_of(
            free_slots=free_slots,
            max_slots=max_slots,
            paid_miners=paid_miners,
            age_days=age_days,
        ),
        free_slots=free_slots,
        max_slots=max_slots,
        registered=registered,
        paid_miners=paid_miners,
        top1_share=top1_share,
        emission=emission,
        burn_tao=burn_tao,
        registration_open=registration_open,
        age_days=age_days,
        sampled=sampled,
        capacity_sampled=capacity_sampled,
        github_repo=github_repo,
        subnet_url=subnet_url,
        about=about,
        miner_emission_tao=miner_emission_tao,
        per_paid_miner_tao=per_paid_miner_tao,
        alpha_price_tao=alpha_price_tao,
    )


#: Short label, for a table cell.
LABELS: dict[State, str] = {
    State.UNAUDITED: "unaudited",
    State.UNREAD: "unread",
    State.IDLE: "idle",
    State.ONE_PAID: "one paid",
    State.CONCENTRATED: "concentrated",
    State.FULL_PAYING: "full, paying",
    State.FULL_CONCENTRATED: "full, concentrated",
    State.OPEN: "open",
}

#: One sentence, for a page that has room to explain. Written as a statement
#: about what a newcomer would find, not about whether the subnet is "good".
EXPLANATIONS: dict[State, str] = {
    State.UNAUDITED: (
        "The scoring code is not in a public repository, so the rule cannot be "
        "audited from outside. Everything below is what the chain shows, not "
        "what the rule promises."
    ),
    State.UNREAD: (
        "No reliable payout sample in the reads available. This is a gap in "
        "what this tool could observe, not a claim about the subnet."
    ),
    State.IDLE: (
        "Slots are free and no miner was paid in the epoch observed. "
        "Registering today earns nothing."
    ),
    State.ONE_PAID: (
        "Exactly one miner is paid. The paid set is a set of one, so the "
        "largest miner's share is 100% by arithmetic rather than by capture."
    ),
    State.CONCENTRATED: (
        "Slots are free and miners are paid, but one miner takes over half of "
        "the paid set. Entering is possible; earning a large share is not."
    ),
    State.FULL_PAYING: (
        "No free slots, and two or more miners are paid without one holding "
        "the majority. Worth waiting for a slot to open."
    ),
    State.FULL_CONCENTRATED: (
        "No free slots, and one miner takes over half of the paid set. A slot "
        "would be worth having; expect the incumbent to keep most of it."
    ),
    State.OPEN: (
        "Free slots, two or more miners paid, and no single miner over half. "
        "This is what an enterable subnet looks like."
    ),
}


#: Short label for the lifecycle stage, for a tab or a table cell.
STAGE_LABELS: dict[Stage, str] = {
    Stage.NEW: "new",
    Stage.LAUNCHED: "just launched",
    Stage.OPEN: "open",
    Stage.NEARLY_FULL: "nearly full",
    Stage.LISTED: "listed",
    Stage.HELD: "one miner held",
    Stage.VOID: "void",
}

#: One sentence per stage. Written about the subnet's situation, not its merit:
#: "void" is a fact about the payout, not an insult.
STAGE_EXPLANATIONS: dict[Stage, str] = {
    Stage.NEW: (
        "Registered less than {new_days:.0f} days ago and nobody is paid yet. "
        "Too early to read anything into the zero."
    ),
    Stage.LAUNCHED: (
        "Young, paying two or more miners, and slots are still free. The "
        "window where entering costs little and the rule is still settling."
    ),
    Stage.OPEN: (
        "Established and paying, with room left. Less exciting than a new "
        "launch and usually the safer entry: it survived what killed the "
        "subnets that pay nobody."
    ),
    Stage.NEARLY_FULL: (
        "Paying, and fewer than {nearly_full:.0%} of slots are free."
    ),
    Stage.LISTED: "No free slots and paying two or more. Waiting is the only entry.",
    Stage.HELD: (
        "Exactly one miner is paid. The paid set is a set of one, so whoever "
        "holds it keeps the whole share until out-scored."
    ),
    Stage.VOID: (
        "Older than {new_days:.0f} days and nobody is paid. Not a slow start — "
        "a state it has been in long enough to be a finding."
    ),
}


def explain_stage(stage: Stage) -> str:
    """The sentence for a stage, with the thresholds that define it filled in."""
    return STAGE_EXPLANATIONS[stage].format(
        new_days=NEW_DAYS, nearly_full=NEARLY_FULL
    )
