import math
import random
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

SEED = 20261229
RESAMPLES = 10_000
MATCH_BAND = 3.0
MINIMUM = 75
PILOT_LIMIT = 10.0
P_LIMIT = 0.05


@dataclass(frozen=True)
class Interval:
    difference: float
    low: float
    high: float
    n: int


def check(a: Sequence[float], b: Sequence[float]) -> None:
    if len(a) != len(b) or not a:
        raise ValueError("paired scores need two equal, non-empty lists")


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    position = share * (len(ordered) - 1)
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def interval(draws: list[float], difference: float, n: int) -> Interval:
    low = round(100 * percentile(draws, 0.025), 2)
    high = round(100 * percentile(draws, 0.975), 2)
    return Interval(round(100 * difference, 2), low, high, n)


def paired(a: Sequence[float], b: Sequence[float], seed: int = SEED) -> Interval:
    check(a, b)
    n = len(a)
    differences = [x - y for x, y in zip(a, b, strict=True)]
    counts = Counter(differences)
    values = sorted(counts)
    generator = random.Random(seed)
    draws = []
    for _ in range(RESAMPLES):
        left, total, share_left = n, 0.0, 1.0
        for value in values[:-1]:
            share = counts[value] / n
            taken = (
                generator.binomialvariate(left, min(1.0, share / share_left))
                if left
                else 0
            )
            total += value * taken
            left -= taken
            share_left -= share
        draws.append((total + values[-1] * left) / n)
    return interval(draws, sum(differences) / n, n)


def clustered(
    a: Sequence[float], b: Sequence[float], groups: Sequence[str], seed: int = SEED
) -> Interval:
    check(a, b)
    totals: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for x, y, group in zip(a, b, groups, strict=True):
        totals[group][0] += x - y
        totals[group][1] += 1
    clusters = list(totals.values())
    generator = random.Random(seed)
    draws = []
    for _ in range(RESAMPLES):
        picks = generator.choices(clusters, k=len(clusters))
        draws.append(sum(p[0] for p in picks) / sum(p[1] for p in picks))
    difference = sum(x - y for x, y in zip(a, b, strict=True)) / len(a)
    return interval(draws, difference, len(a))


def mcnemar(a: Sequence[int], b: Sequence[int]) -> float:
    check(a, b)
    only_a = sum(1 for x, y in zip(a, b, strict=True) if x and not y)
    only_b = sum(1 for x, y in zip(a, b, strict=True) if y and not x)
    discordant = only_a + only_b
    if discordant == 0:
        return 1.0
    tail = sum(math.comb(discordant, k) for k in range(min(only_a, only_b) + 1))
    return min(1.0, 2 * tail / 2**discordant)


def sure_gain(won: int, lost: int, p: float) -> bool:
    return won > lost and p < P_LIMIT


def word(found: Interval, p: float) -> str | None:
    if found.n < MINIMUM:
        return None
    if found.low > 0 and p < P_LIMIT:
        return "beats"
    if found.high < 0 and p < P_LIMIT:
        return "trails"
    if -MATCH_BAND <= found.low and found.high <= MATCH_BAND:
        return "matches"
    return "inconclusive"


def pilot_goes_on(gained_over_general: bool, narrow_over_large: Interval) -> bool:
    return gained_over_general and -narrow_over_large.difference <= PILOT_LIMIT
