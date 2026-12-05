"""Plain data classes shared by the parser, the engine and every renderer."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

# Direction of a target:
#   up    "increase X from 18% to 22%"     hit when the value reaches the target or more
#   down  "cut X from 94 s to 60 s"        hit when the value reaches the target or less
#   max   "keep X below 6" (a guardrail)   held while the value stays at or under the line
#   min   "keep X above 4.2"               held while the value stays at or over the line
DIRECTIONS = ("up", "down", "max", "min")


@dataclass
class Target:
    """One success metric extracted from the PRD."""

    name: str
    direction: str
    target: float
    baseline: float | None = None
    unit: str = ""
    deadline: date | None = None
    column: str = ""  # explicit metrics column (from `backticks` in the PRD)
    guardrail: bool = False
    line: int = 0  # 1-based line in the PRD
    text: str = ""  # the PRD line it came from


@dataclass
class Prd:
    title: str
    launch: date | None
    targets: list[Target]
    source: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class Metrics:
    """Daily metric series keyed by column name."""

    series: dict[str, dict[date, float]]
    source: str = ""
    warnings: list[str] = field(default_factory=list)

    @property
    def first(self) -> date | None:
        days = [d for s in self.series.values() for d in s]
        return min(days) if days else None

    @property
    def last(self) -> date | None:
        days = [d for s in self.series.values() for d in s]
        return max(days) if days else None


@dataclass
class Comment:
    day: date
    text: str
    rating: float | None = None
    score: float = 0.0  # lexicon sentiment, -1 to 1
    line: int = 0


@dataclass
class Feedback:
    comments: list[Comment]
    source: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class Window:
    """Summary statistics for one stretch of days."""

    start: date | None
    end: date | None
    n: int
    mean: float | None
    sd: float | None


@dataclass
class Result:
    """The evaluation of one target."""

    target: Target
    column: str  # matched metrics column, "" when none matched
    match: str  # how it was matched: explicit, name, none
    status: str  # hit, partial, miss, held, breached, no data
    baseline: float | None = None  # PRD baseline, else the pre-launch mean
    current: float | None = None  # mean of the last `window` days up to the evaluation day
    progress: float | None = None  # share of the baseline-to-target gap covered
    evaluated: date | None = None
    early: bool = False  # deadline is after the last data point
    pre: Window | None = None
    post: Window | None = None
    diff: float | None = None  # post mean - pre mean
    ci: tuple[float, float] | None = None  # 95% interval for diff (Welch, normal approx.)
    effect: float | None = None  # Cohen's d, pooled
    pre_slope: float | None = None  # per day, ordinary least squares
    post_slope: float | None = None
    counterfactual: float | None = None  # pre-trend projected to the post window
    lift: float | None = None  # post mean - counterfactual
    trend_explains: bool = False  # most of the change was already under way
    attributable: bool = False  # moved the right way, beyond the pre-launch trend
    note: str = ""
    trace: list[tuple[date, float]] = field(default_factory=list)


@dataclass
class Sentiment:
    before_n: int = 0
    after_n: int = 0
    before_net: float | None = None  # share positive - share negative, -1 to 1
    after_net: float | None = None
    shift: float | None = None  # after_net - before_net
    before_pos: int = 0
    before_neg: int = 0
    after_pos: int = 0
    after_neg: int = 0
    before_rating: float | None = None
    after_rating: float | None = None
    themes: list[tuple[str, int, int]] = field(default_factory=list)  # word, before, after
    praise: list[Comment] = field(default_factory=list)
    complaints: list[Comment] = field(default_factory=list)
    verdict: str = "no feedback"  # better, worse, flat, no feedback, too few


@dataclass
class Report:
    prd: Prd
    metrics: Metrics
    feedback: Feedback | None
    results: list[Result]
    sentiment: Sentiment
    launch: date | None
    as_of: date | None
    verdict: str  # keep, iterate, kill, undecided
    score: float  # 0-1: hit 1, partial 0.5, miss 0 over primary targets
    reasons: list[str]
    next_steps: list[str]
    title: str
    hero: str
    context: str
    settings: dict[str, object] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    llm_note: str = ""
    llm_commentary: str = ""

    @property
    def primary(self) -> list[Result]:
        return [r for r in self.results if not r.target.guardrail]

    @property
    def guardrails(self) -> list[Result]:
        return [r for r in self.results if r.target.guardrail]

    def count(self, status: str) -> int:
        return sum(1 for r in self.results if r.status == status)
