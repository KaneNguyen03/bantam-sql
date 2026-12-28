import types
from pathlib import Path
from typing import Any

from bantam_eval.answer import read
from bantam_eval.execute import Limits, run_here
from bantam_eval.score import Scores, score, soft_f1


def scored(case: dict[str, Any], database: Path, limits: Limits) -> tuple[str, Scores]:
    answer = read(case["reply"])
    reference = run_here(database, case["reference"], limits)
    predicted = run_here(database, answer.sql, limits) if answer.kind == "sql" else None
    return answer.kind, score(answer, predicted, reference, case["reference"])


def test_every_case_scores_as_written(
    cases: dict[str, Any], database: Path, limits: Limits
) -> None:
    wrong = []
    for case in cases["cases"]:
        kind, scores = scored(case, database, limits)
        found = (kind, scores.official, scores.strict, scores.tolerant, scores.valid)
        expected = (
            case["kind"],
            case["official"],
            case["strict"],
            case.get("tolerant", case["strict"]),
            case["valid"],
        )
        if found != expected:
            wrong.append((case["name"], found, expected))
    assert wrong == []


def test_guardrail_refusals_are_read_as_written(cases: dict[str, Any]) -> None:
    for case in cases["guardrail"]:
        assert (read(case["reply"]).kind == "refusal") is case["refusal"], case["name"]


def test_official_ex_agrees_with_birds_own_code_on_every_case(
    cases: dict[str, Any],
    database: Path,
    bird: dict[str, types.ModuleType],
    limits: Limits,
) -> None:
    execute_model = bird["evaluation_ex"].execute_model
    for number, case in enumerate(cases["cases"]):
        if case["name"] == "a query that never ends":
            continue
        answer = read(case["reply"])
        theirs = execute_model(
            answer.sql or " ", case["reference"], str(database), number, 30.0, "SQLite"
        )
        assert scored(case, database, limits)[1].official == theirs["res"], case["name"]


def test_soft_f1_agrees_with_birds_own_code_on_every_case(
    cases: dict[str, Any],
    database: Path,
    bird: dict[str, types.ModuleType],
    limits: Limits,
) -> None:
    calculate = bird["evaluation_f1"].calculate_f1_score
    for case in cases["cases"]:
        answer = read(case["reply"])
        if answer.kind != "sql":
            continue
        reference = run_here(database, case["reference"], limits)
        predicted = run_here(database, answer.sql, limits)
        if predicted.done and reference.done:
            assert soft_f1(predicted.rows, reference.rows) == calculate(
                list(predicted.rows), list(reference.rows)
            ), case["name"]


def test_soft_f1_keeps_birds_known_faults() -> None:
    assert soft_f1([(7, 7)], [(7,)]) == 1.0
    assert soft_f1([("b",), ("a",)], [("a",), ("b",)]) == 0.0
    assert soft_f1([], []) == 1.0
