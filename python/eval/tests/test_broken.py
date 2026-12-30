import itertools
import json
import random
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from bantam_eval import stats, words
from bantam_eval.answer import FENCE, Answer, read, statements
from bantam_eval.execute import Limits, Result, run_here
from bantam_eval.score import ordered, score, set_aside
from bantam_eval.stats import Interval

ROOT = Path(__file__).resolve().parents[3]
STORED = Path(__file__).parent / "fixtures" / "stored"
CASE_BENDS = (
    "sets where lists are due",
    "lists where sets are due",
    "order ignored",
    "order always asked",
    "NULL equal to an empty string",
    "floats rounded",
    "column order ignored",
    "an error counted as an empty result",
    "an empty reference counted right for an empty answer",
    "the first of two queries taken",
    "a fence not removed",
    "duplicates collapsed in the strict score",
    "a refusal counted right on a question with an answer",
    "no answer left out of n",
    "strings compared without case",
)
STATS_BENDS = (
    "beats given by the interval alone",
    "the interval of unpaired samples",
    "the seed changed at each call",
    "matches given when the interval only touches the band",
    "beats given when the lower end is zero",
    "a time-out left out of n",
)
Rows = tuple[tuple[Any, ...], ...]


def bent_rows(rows: Rows, bend: str) -> Rows:
    def cell(value: Any) -> Any:
        if bend == "NULL equal to an empty string" and value is None:
            return ""
        if bend == "floats rounded" and isinstance(value, float):
            return round(value, 2)
        if bend == "strings compared without case" and isinstance(value, str):
            return value.lower()
        return value

    out = tuple(tuple(cell(v) for v in row) for row in rows)
    if bend == "column order ignored":
        out = tuple(tuple(sorted(row, key=repr)) for row in out)
    return out


def bent_read(reply: str, bend: str) -> Answer:
    answer = read(reply)
    fences = FENCE.findall(reply)
    if (
        bend == "the first of two queries taken"
        and answer.reason == "more than one statement"
    ):
        body = fences[-1][1] if fences else reply
        return Answer("sql", statements(body)[0], "first")
    if bend == "a fence not removed" and answer.kind == "sql" and fences:
        return Answer("sql", "```sql\n" + answer.sql + "\n```", "kept")
    return answer


def bent_score(
    case: dict[str, Any], database: Path, limits: Limits, bend: str
) -> tuple[Any, ...]:
    answer = bent_read(case["reply"], bend)
    reference = run_here(database, case["reference"], limits)
    predicted = run_here(database, answer.sql, limits) if answer.kind == "sql" else None
    if (
        bend == "an error counted as an empty result"
        and predicted
        and predicted.status == "error"
    ):
        predicted = Result("empty", (), (), "", 0, 0.0)
    if not bend or bend not in CASE_BENDS:
        found = score(answer, predicted, reference, case["reference"])
        return answer.kind, found.official, found.strict, found.valid
    if (
        answer.kind == "refusal"
        and bend == "a refusal counted right on a question with an answer"
    ):
        return answer.kind, 1, 1, False
    if answer.kind != "sql" or predicted is None or not predicted.done:
        strict = None if set_aside(reference, case["reference"]) else 0
        if answer.kind == "none" and bend == "no answer left out of n":
            strict = None
        return answer.kind, 0, strict, False
    mine, theirs = bent_rows(predicted.rows, bend), bent_rows(reference.rows, bend)
    if bend == "lists where sets are due":
        official = int(list(mine) == list(theirs))
    else:
        official = int(set(mine) == set(theirs))
    in_order = ordered(case["reference"])
    if bend == "order ignored":
        in_order = False
    if bend == "order always asked":
        in_order = True
    if set_aside(reference, case["reference"]):
        empty_right = bend == "an empty reference counted right for an empty answer"
        strict = int(predicted.status == "empty") if empty_right else None
    elif bend == "sets where lists are due":
        strict = int(set(mine) == set(theirs))
    elif in_order:
        strict = int(list(mine) == list(theirs))
    elif bend == "duplicates collapsed in the strict score":
        strict = int(set(mine) == set(theirs))
    else:
        strict = int(Counter(mine) == Counter(theirs))
    return answer.kind, official, strict, True


@pytest.fixture(scope="module")
def outcomes(cases: dict[str, Any], database: Path, limits: Limits) -> dict[str, int]:
    failures = {}
    for bend in ("", *CASE_BENDS):
        failures[bend] = sum(
            1
            for case in cases["cases"]
            if bent_score(case, database, limits, bend)
            != (case["kind"], case["official"], case["strict"], case["valid"])
        )
    return failures


def test_the_true_scorer_agrees_with_every_written_expectation(
    outcomes: dict[str, int],
) -> None:
    assert outcomes[""] == 0


@pytest.mark.parametrize("bend", CASE_BENDS)
def test_each_broken_scorer_fails_at_least_three_cases(
    outcomes: dict[str, int], bend: str
) -> None:
    assert outcomes[bend] >= 3, outcomes[bend]


def unpaired(a: list[float], b: list[float]) -> Interval:
    generator = random.Random(stats.SEED)
    draws = []
    for _ in range(2_000):
        left = generator.choices(a, k=len(a))
        right = generator.choices(b, k=len(b))
        draws.append(sum(left) / len(a) - sum(right) / len(b))
    return stats.interval(draws, (sum(a) - sum(b)) / len(a), len(a))


def touching(found: Interval) -> str | None:
    if found.n < stats.MINIMUM:
        return None
    if found.low > 0:
        return "beats"
    if found.high < 0:
        return "trails"
    if found.low <= stats.MATCH_BAND and found.high >= -stats.MATCH_BAND:
        return "matches"
    return "inconclusive"


def zero_beats(found: Interval) -> str | None:
    return "beats" if found.n >= stats.MINIMUM and found.low >= 0 else by_word(found)


def by_word(found: Interval) -> str | None:
    return stats.word(found, 1.0)


def by_the_interval_alone(found: Interval, p: float) -> str | None:
    return stats.word(found, 0.0)


def scenario(
    n: int, both: int, only_a: int, only_b: int
) -> tuple[list[float], list[float]]:
    rest = n - both - only_a - only_b
    a = [1.0] * both + [1.0] * only_a + [0.0] * only_b + [0.0] * rest
    b = [1.0] * both + [0.0] * only_a + [1.0] * only_b + [0.0] * rest
    return a, b


def exact(a: list[float], b: list[float]) -> float:
    return stats.mcnemar([int(x) for x in a], [int(y) for y in b])


PAIRED = [
    (scenario(200, 100, 0, 0), "matches"),
    (scenario(200, 100, 10, 0), "beats"),
    (scenario(200, 100, 0, 10), "trails"),
    (scenario(400, 200, 1, 1), "matches"),
]
EDGES = [
    (scenario(528, 200, 4, 0), "matches"),
    (scenario(528, 200, 5, 0), "matches"),
    (scenario(528, 200, 0, 5), "matches"),
    (scenario(528, 200, 48, 30), "inconclusive"),
    (scenario(528, 200, 6, 0), "beats"),
    (scenario(528, 200, 0, 6), "trails"),
]
PINNED = [
    (scenario(200, 100, 10, 0), Interval(5.0, 2.0, 8.0, 200)),
    (scenario(1499, 600, 200, 170), Interval(2.0, -0.47, 4.6, 1499)),
    (scenario(1003, 500, 61, 59), Interval(0.2, -1.99, 2.39, 1003)),
    (scenario(999, 300, 140, 120), Interval(2.0, -1.1, 5.21, 999)),
    (scenario(1201, 400, 180, 150), Interval(2.5, -0.5, 5.41, 1201)),
    (scenario(997, 333, 97, 111), Interval(-1.4, -4.31, 1.4, 997)),
]
WORDS = [
    (Interval(0.0, -5.0, 1.0, 100), "inconclusive"),
    (Interval(0.0, -1.0, 4.0, 100), "inconclusive"),
    (Interval(0.0, -4.0, 2.0, 100), "inconclusive"),
    (Interval(1.0, 0.0, 2.0, 100), "matches"),
    (Interval(2.5, 0.0, 5.0, 100), "inconclusive"),
    (Interval(0.5, 0.0, 1.0, 200), "matches"),
    (Interval(0.0, -3.0, 3.0, 100), "matches"),
]


def stats_failures(bend: str, manifest: list[dict[str, Any]]) -> int:
    failures = 0
    if bend == "the interval of unpaired samples":
        failures += sum(stats.word(unpaired(a, b), 0.0) != w for (a, b), w in PAIRED)
    if bend == "beats given by the interval alone":
        failures += sum(
            by_the_interval_alone(stats.paired(a, b), exact(a, b)) != w
            for (a, b), w in EDGES
        )
    if bend == "the seed changed at each call":
        seeds = itertools.count(1)
        failures += sum(
            stats.paired(a, b, seed=next(seeds)) != pinned for (a, b), pinned in PINNED
        )
    rule: Callable[[Interval], str | None] = by_word
    if bend == "matches given when the interval only touches the band":
        rule = touching
    if bend == "beats given when the lower end is zero":
        rule = zero_beats
    failures += sum(rule(found) != w for found, w in WORDS)
    if bend == "a time-out left out of n":
        small, large = (
            words.load(STORED / f"made-{size}.json") for size in ("small", "large")
        )
        timed = {r["id"] for r in small["rows"] if r["status"] == "step_limit"}
        trimmed = [
            {**run, "rows": [r for r in run["rows"] if r["id"] not in timed]}
            for run in (small, large)
        ]
        kept = [r for r in manifest if r["id"] not in timed]
        left, right = trimmed
        for where in (
            None,
            {"band": "26 to 60 words"},
            {"band": "over 60 words"},
            {"evidence": True},
        ):
            failures += (
                words.verdict(left, right, kept, where).n
                != words.verdict(small, large, manifest, where).n
            )
    return failures


@pytest.fixture(scope="module")
def manifest() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads(
        (ROOT / "testsets" / "manifest.json").read_text()
    )["rows"]
    return rows


def test_the_true_statistics_agree_with_every_written_expectation(
    manifest: list[dict[str, Any]],
) -> None:
    for (a, b), w in PAIRED + EDGES:
        assert stats.word(stats.paired(a, b), exact(a, b)) == w
    assert sum(stats.paired(a, b) != pinned for (a, b), pinned in PINNED) == 0
    assert sum(by_word(found) != w for found, w in WORDS) == 0


@pytest.mark.parametrize("bend", STATS_BENDS)
def test_each_broken_statistic_fails_at_least_three_fixtures(
    manifest: list[dict[str, Any]], bend: str
) -> None:
    assert stats_failures(bend, manifest) >= 3
