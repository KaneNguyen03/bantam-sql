from pathlib import Path

import pytest
from bantam_eval.answer import read
from bantam_eval.errors import KINDS, kinds
from bantam_eval.execute import Limits, run_here

HANOI = "SELECT name FROM team WHERE city = 'Hanoi'"
TOP_TWO = "SELECT name FROM team ORDER BY score DESC LIMIT 2"
CASES = [
    ("syntax", HANOI, "SELECT name FROM team WHERE", "", ("syntax",)),
    ("unknown column", HANOI, "SELECT nme FROM team", "", ("unknown table or column",)),
    (
        "unknown table",
        HANOI,
        "SELECT name FROM teams",
        "",
        ("unknown table or column",),
    ),
    (
        "timeout",
        HANOI,
        "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) "
        "SELECT COUNT(*) FROM c",
        "",
        ("timeout",),
    ),
    (
        "aggregation",
        "SELECT COUNT(*) FROM team WHERE score > 5",
        "SELECT SUM(score) FROM team WHERE score > 5",
        "",
        ("aggregation or GROUP BY",),
    ),
    (
        "GROUP BY missing",
        "SELECT city, COUNT(*) FROM team GROUP BY city",
        "SELECT city, COUNT(*) FROM team",
        "",
        ("aggregation or GROUP BY",),
    ),
    (
        "filter value",
        HANOI,
        "SELECT name FROM team WHERE city = 'Hue'",
        "",
        ("filter value",),
    ),
    (
        "extra column",
        "SELECT name FROM team WHERE id = 1",
        "SELECT name, city FROM team WHERE id = 1",
        "",
        ("extra or missing columns",),
    ),
    (
        "ordering",
        TOP_TWO,
        "SELECT name FROM team ORDER BY score LIMIT 2",
        "",
        ("ordering or limit",),
    ),
    (
        "join and filter value at once",
        "SELECT p.name FROM player p JOIN team t ON p.team_id = t.id "
        "WHERE t.city = 'Hanoi'",
        "SELECT name FROM player WHERE team_id = 1",
        "",
        ("join", "filter value"),
    ),
    (
        "filter value and unused evidence at once",
        HANOI,
        "SELECT name FROM team WHERE score > 5",
        "the Hanoi team refers to city = 'Hanoi'",
        ("filter value", "unused evidence"),
    ),
    (
        "limit and unused evidence at once",
        TOP_TWO,
        "SELECT name FROM team ORDER BY score DESC LIMIT 3",
        "the top two refers to LIMIT 2",
        ("unused evidence", "ordering or limit"),
    ),
    (
        "wrong in a way no rule names",
        "SELECT name FROM team WHERE score > 5",
        "SELECT name FROM team WHERE score >= 5",
        "",
        ("other",),
    ),
    (
        "SQLite runs it, sqlglot cannot parse it",
        "SELECT name FROM player",
        'SELECT name FROM player WHERE name LIKE "A%" ESCAPE "!"',
        "",
        ("not parsed by sqlglot",),
    ),
]


@pytest.mark.parametrize(
    ("label", "reference", "prediction", "evidence", "expected"), CASES
)
def test_each_kind_of_error(
    database: Path,
    label: str,
    reference: str,
    prediction: str,
    evidence: str,
    expected: tuple[str, ...],
) -> None:
    limits = Limits(steps=2_000_000)
    answer = read(f"```sql\n{prediction}\n```")
    found = kinds(
        answer,
        run_here(database, answer.sql, limits),
        run_here(database, reference, limits),
        reference,
        evidence,
    )
    assert found == expected, label


def test_every_kind_of_the_plan_has_a_fixture() -> None:
    covered = {kind for *_, expected in CASES for kind in expected}
    assert set(KINDS) <= covered


def test_no_answer_and_refusal_are_their_own_kinds(database: Path) -> None:
    reference = run_here(database, HANOI, Limits())
    assert kinds(read("I do not know."), None, reference, HANOI) == ("none",)
    assert kinds(read("-- CANNOT_ANSWER"), None, reference, HANOI) == ("refusal",)
