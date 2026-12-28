from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any

import sqlglot
from bantam_data.text import flags
from sqlglot import exp

from bantam_eval.answer import Answer
from bantam_eval.execute import Result

Rows = Sequence[tuple[Any, ...]]


@dataclass(frozen=True)
class Scores:
    official: int
    strict: int | None
    tolerant: int | None
    soft_f1: float
    valid: bool
    refusal: bool


def ordered(reference: str) -> bool:
    try:
        tree = sqlglot.parse_one(reference, read="sqlite")
    except sqlglot.errors.ParseError:
        return False
    if isinstance(tree, exp.Subquery | exp.Paren):
        tree = tree.unnest()
    return tree.args.get("order") is not None


def set_aside(reference: Result, reference_sql: str) -> bool:
    return reference.status != "ok" or "T" in flags(reference_sql)


def official_ex(predicted: Rows, reference: Rows) -> int:
    return int(set(predicted) == set(reference))


def strict_ex(predicted: Rows, reference: Rows, in_order: bool) -> int:
    if in_order:
        return int(list(predicted) == list(reference))
    return int(Counter(predicted) == Counter(reference))


def picks(
    counts: list[Counter[Any]], wanted: list[Counter[Any]], start: int = 0
) -> Iterator[tuple[int, ...]]:
    if not wanted:
        yield ()
        return
    for column in range(start, len(counts)):
        if counts[column] == wanted[0]:
            for rest in picks(counts, wanted[1:], column + 1):
                yield (column, *rest)


def tolerant_ex(predicted: Rows, reference: Rows, in_order: bool) -> int:
    if not predicted or not reference:
        return strict_ex(predicted, reference, in_order)
    counts = [Counter(column) for column in zip(*predicted, strict=True)]
    wanted = [Counter(column) for column in zip(*reference, strict=True)]
    return int(
        any(
            strict_ex(
                [tuple(row[k] for k in pick) for row in predicted], reference, in_order
            )
            for pick in picks(counts, wanted)
        )
    )


def row_match(
    predicted: tuple[Any, ...], reference: tuple[Any, ...]
) -> tuple[float, float, float]:
    width = len(reference)
    matches = sum(1 for value in predicted if value in reference)
    predicted_only = len(predicted) - matches
    reference_only = sum(1 for value in reference if value not in predicted)
    return matches / width, predicted_only / width, reference_only / width


def soft_f1(predicted: Rows, reference: Rows) -> float:
    if not predicted and not reference:
        return 1.0
    predicted_rows = list(dict.fromkeys(predicted))
    reference_rows = list(dict.fromkeys(reference))
    true_positive = false_positive = false_negative = 0.0
    for position, reference_row in enumerate(reference_rows):
        if position >= len(predicted_rows):
            false_negative += 1
            continue
        match, extra, missing = row_match(predicted_rows[position], reference_row)
        true_positive += match
        false_positive += extra
        false_negative += missing
    false_positive += max(0, len(predicted_rows) - len(reference_rows))
    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 0.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 0.0
    )
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def score(
    answer: Answer, predicted: Result | None, reference: Result, reference_sql: str
) -> Scores:
    refusal = answer.kind == "refusal"
    if answer.kind != "sql" or predicted is None or not predicted.done:
        strict = None if set_aside(reference, reference_sql) else 0
        return Scores(0, strict, strict, 0.0, False, refusal)
    if not reference.done:
        return Scores(0, None, None, 0.0, True, refusal)
    in_order = ordered(reference_sql)
    kept = not set_aside(reference, reference_sql)
    return Scores(
        official_ex(predicted.rows, reference.rows),
        strict_ex(predicted.rows, reference.rows, in_order) if kept else None,
        tolerant_ex(predicted.rows, reference.rows, in_order) if kept else None,
        soft_f1(predicted.rows, reference.rows),
        True,
        refusal,
    )
