import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PRICES = Path(__file__).with_name("prices.json")
MILLION = 1_000_000
HIDDEN_TOKENS = 1_000
BYTES_PER_TOKEN = (4.0, 2.5)
ANSWER_TOKENS = (50, 2_000)


@dataclass(frozen=True)
class Usage:
    input: int
    cached: int
    written: int
    output: int
    thinking: int


@dataclass(frozen=True)
class Estimate:
    low: float
    high: float
    most: float


def price_of(vendor: str, model: str, day: str) -> dict[str, Any]:
    rows: list[dict[str, Any]] = json.loads(PRICES.read_text("utf-8"))
    for row in rows:
        if (row["vendor"], row["model"], row["read"]) == (vendor, model, day):
            return row
    raise ValueError(f"no price of {model} was read on {day}: read the vendor's page")


def cost(usage: Usage, price: dict[str, Any], mode: str) -> float:
    prompt = usage.input + usage.cached + usage.written
    tier = next(
        t for t in price["tiers"] if t["up_to"] is None or prompt <= t["up_to"]
    )[mode]
    return (
        float(
            usage.input * tier["input"]
            + usage.cached * tier["cached"]
            + usage.written * tier["written"]
            + usage.output * tier["output"]
        )
        / MILLION
    )


def at_most(size: int, limit: int, price: dict[str, Any], mode: str) -> float:
    return cost(Usage(0, 0, size + HIDDEN_TOKENS, limit, 0), price, mode)


def estimate(
    sizes: Sequence[int], limit: int, price: dict[str, Any], mode: str
) -> Estimate:
    low, high = (
        sum(
            cost(Usage(round(size / each), 0, 0, answer, 0), price, mode)
            for size in sizes
        )
        for each, answer in zip(BYTES_PER_TOKEN, ANSWER_TOKENS, strict=True)
    )
    return Estimate(low, high, sum(at_most(s, limit, price, mode) for s in sizes))


def per_thousand(used: Sequence[Usage], price: dict[str, Any], mode: str) -> float:
    return 1_000 * sum(cost(u, price, mode) for u in used) / len(used)
