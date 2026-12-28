import re

import sqlglot
from sqlglot import exp

from bantam_eval.answer import Answer
from bantam_eval.execute import Result

KINDS = (
    "syntax",
    "unknown table or column",
    "join",
    "aggregation or GROUP BY",
    "filter value",
    "unused evidence",
    "extra or missing columns",
    "ordering or limit",
    "timeout",
)
UNKNOWN = ("no such table", "no such column", "ambiguous column")
SYNTAX = ("syntax error", "incomplete input", "unrecognized token", "no such function")
EVIDENCE_VALUE = re.compile(r"'([^']*)'|\b(\d+(?:\.\d+)?)\b")


def parse(sql: str) -> exp.Expr | None:
    try:
        return sqlglot.parse_one(sql, read="sqlite")
    except sqlglot.errors.SqlglotError:
        return None


def tables(tree: exp.Expr) -> set[str]:
    return {t.name.lower() for t in tree.find_all(exp.Table)}


def aggregates(tree: exp.Expr) -> set[str]:
    return {type(a).__name__ for a in tree.find_all(exp.AggFunc)}


def grouped(tree: exp.Expr) -> bool:
    return tree.find(exp.Group) is not None


def literals(tree: exp.Expr | None) -> set[str]:
    if tree is None:
        return set()
    return {str(lit.this) for lit in tree.find_all(exp.Literal)}


def filters(tree: exp.Expr) -> set[str]:
    found: set[str] = set()
    for clause in (*tree.find_all(exp.Where), *tree.find_all(exp.Having)):
        found |= literals(clause)
    return found


def ordering(tree: exp.Expr) -> tuple[str, str]:
    order = tree.args.get("order")
    limit = tree.args.get("limit")
    return (
        order.sql("sqlite").lower() if order else "",
        limit.sql("sqlite") if limit else "",
    )


def width(tree: exp.Expr) -> int:
    return len(tree.expressions) if isinstance(tree, exp.Select) else -1


def from_error(message: str) -> tuple[str, ...]:
    lowered = message.lower()
    if any(m in lowered for m in UNKNOWN):
        return ("unknown table or column",)
    if "aggregate" in lowered or "group by" in lowered:
        return ("aggregation or GROUP BY",)
    if any(m in lowered for m in SYNTAX):
        return ("syntax",)
    return ("other error",)


def kinds(
    answer: Answer,
    predicted: Result | None,
    reference: Result,
    reference_sql: str,
    evidence: str = "",
) -> tuple[str, ...]:
    if answer.kind != "sql":
        return (answer.kind,)
    if predicted is None or predicted.status in ("step_limit", "wall_limit"):
        return ("timeout",)
    if not predicted.done:
        return from_error(predicted.error)
    mine, theirs = parse(answer.sql), parse(reference_sql)
    if mine is None or theirs is None:
        return ("not parsed by sqlglot",)
    found = []
    if tables(mine) != tables(theirs):
        found.append("join")
    if aggregates(mine) != aggregates(theirs) or grouped(mine) != grouped(theirs):
        found.append("aggregation or GROUP BY")
    if filters(mine) != filters(theirs):
        found.append("filter value")
    stated = {a or b for a, b in EVIDENCE_VALUE.findall(evidence)}
    if (stated & literals(theirs)) - literals(mine):
        found.append("unused evidence")
    if width(mine) != width(theirs) or len(predicted.columns) != len(reference.columns):
        found.append("extra or missing columns")
    if ordering(mine) != ordering(theirs):
        found.append("ordering or limit")
    return tuple(found) or ("other",)
