import math

import pytest
from bantam_eval import stats
from bantam_eval.stats import Interval


def scenario(
    n: int, both: int, only_a: int, only_b: int
) -> tuple[list[int], list[int]]:
    rest = n - both - only_a - only_b
    a = [1] * both + [1] * only_a + [0] * only_b + [0] * rest
    b = [1] * both + [0] * only_a + [1] * only_b + [0] * rest
    return a, b


SCENARIOS = {
    "a model against itself": (
        scenario(200, 100, 0, 0),
        Interval(0.0, 0.0, 0.0, 200),
        "matches",
    ),
    "ten more right": (
        scenario(200, 100, 10, 0),
        Interval(5.0, 2.0, 8.0, 200),
        "beats",
    ),
    "ten more wrong": (
        scenario(200, 100, 0, 10),
        Interval(-5.0, -8.0, -2.0, 200),
        "trails",
    ),
    "one each way of 400": (
        scenario(400, 200, 1, 1),
        Interval(0.0, -0.75, 0.75, 400),
        "matches",
    ),
    "many each way": (
        scenario(200, 60, 25, 20),
        Interval(2.5, -4.0, 9.0, 200),
        "inconclusive",
    ),
    "too few questions": (scenario(50, 20, 5, 0), Interval(10.0, 2.0, 20.0, 50), None),
}


@pytest.mark.parametrize("name", SCENARIOS)
def test_the_paired_interval_and_word(name: str) -> None:
    (a, b), expected, word = SCENARIOS[name]
    found = stats.paired(a, b)
    assert found == expected
    assert stats.word(found, stats.mcnemar(a, b)) == word


@pytest.mark.parametrize(
    "name", [k for k, v in SCENARIOS.items() if v[1].n >= stats.MINIMUM]
)
def test_the_bootstrap_is_near_the_normal_approximation(name: str) -> None:
    (a, b), _, _ = SCENARIOS[name]
    differences = [x - y for x, y in zip(a, b, strict=True)]
    n = len(differences)
    mean = sum(differences) / n
    spread = math.sqrt(sum((d - mean) ** 2 for d in differences) / (n - 1))
    half = 196 * spread / math.sqrt(n)
    found = stats.paired(a, b)
    assert abs(found.low - (100 * mean - half)) < 0.6
    assert abs(found.high - (100 * mean + half)) < 0.6


def test_the_same_seed_gives_the_same_interval_and_another_does_not() -> None:
    a, b = scenario(999, 300, 140, 120)
    assert stats.paired(a, b) == stats.paired(a, b)
    assert stats.paired(a, b, seed=1) != stats.paired(a, b)


def test_resampling_databases_widens_the_interval_when_one_holds_the_gain() -> None:
    a = [1 if j % 2 == 0 or (j < 20 and j % 2) else 0 for j in range(200)]
    b = [1 if j % 2 == 0 else 0 for j in range(200)]
    groups = [f"db{j // 20}" for j in range(200)]
    assert stats.paired(a, b) == Interval(5.0, 2.0, 8.0, 200)
    assert stats.clustered(a, b, groups) == Interval(5.0, 0.0, 15.0, 200)


def test_mcnemar_is_the_exact_binomial_test() -> None:
    (a, b), _, _ = SCENARIOS["ten more right"]
    assert stats.mcnemar(a, b) == pytest.approx(2 / 2**10)
    (a, b), _, _ = SCENARIOS["many each way"]
    expected = 2 * sum(math.comb(45, k) for k in range(21)) / 2**45
    assert stats.mcnemar(a, b) == pytest.approx(expected)
    assert stats.mcnemar([1, 0], [1, 0]) == 1.0


@pytest.mark.parametrize(
    ("low", "high", "p", "n", "word"),
    [
        (0.1, 5.0, 0.0499, 100, "beats"),
        (0.1, 5.0, 0.05, 100, "inconclusive"),
        (0.1, 2.9, 0.0625, 100, "matches"),
        (-5.0, -0.1, 0.0499, 100, "trails"),
        (-5.0, -0.1, 0.05, 100, "inconclusive"),
        (-2.9, -0.1, 0.0625, 100, "matches"),
        (0.0, 5.0, 0.01, 100, "inconclusive"),
        (-3.0, 3.0, 1.0, 100, "matches"),
        (0.0, 2.0, 1.0, 100, "matches"),
        (-2.0, 0.0, 1.0, 100, "matches"),
        (-3.01, 2.0, 1.0, 100, "inconclusive"),
        (-5.0, 1.0, 1.0, 100, "inconclusive"),
        (-1.0, 4.0, 1.0, 100, "inconclusive"),
        (-4.0, 2.0, 1.0, 100, "inconclusive"),
        (0.0, 0.0, 1.0, 74, None),
        (5.0, 9.0, 0.001, 74, None),
    ],
)
def test_the_four_words_follow_the_plans_rule(
    low: float, high: float, p: float, n: int, word: str | None
) -> None:
    assert stats.word(Interval((low + high) / 2, low, high, n), p) == word


@pytest.mark.parametrize(
    ("won", "lost", "sure"),
    [(5, 0, False), (6, 0, True), (0, 6, False), (150, 117, True), (7, 7, False)],
)
def test_a_sure_gain_is_more_won_than_lost_and_an_exact_p_not_yet_rounded(
    won: int, lost: int, sure: bool
) -> None:
    a, b = scenario(528, 100, won, lost)
    assert stats.sure_gain(won, lost, stats.mcnemar(a, b)) is sure


@pytest.mark.parametrize(
    ("gained", "large", "goes_on"),
    [
        (True, Interval(-4.0, -9.0, 1.0, 528), True),
        (True, Interval(-10.0, -14.0, -6.0, 528), True),
        (True, Interval(-10.01, -13.0, -7.0, 528), False),
        (False, Interval(0.0, -3.0, 3.0, 528), False),
        (False, Interval(5.0, 1.0, 9.0, 528), False),
    ],
)
def test_the_pilots_rule_holds_the_measured_gap_against_ten_points(
    gained: bool, large: Interval, goes_on: bool
) -> None:
    assert stats.pilot_goes_on(gained, large) is goes_on


def test_unequal_or_empty_scores_are_refused() -> None:
    with pytest.raises(ValueError, match="equal"):
        stats.paired([1, 0], [1])
    with pytest.raises(ValueError, match="equal"):
        stats.paired([], [])


def test_a_percentile_between_two_draws_is_interpolated() -> None:
    assert stats.percentile([0.0, 10.0], 0.25) == 2.5
    draws = [0.0] * 250 + [0.01] * 9_750
    found = stats.interval(draws, 0.01, 100)
    assert (found.low, found.high) == (0.98, 1.0)
