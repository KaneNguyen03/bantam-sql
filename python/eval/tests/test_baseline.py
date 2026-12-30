import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from bantam_data import evening
from bantam_eval import baseline
from bantam_eval.execute import Limits, Result, run_here

REFERENCE = "SELECT name FROM team WHERE city = 'Hanoi'"
WRONG = "SELECT name FROM team WHERE city = 'Hue'"
KNOWN = "known, no examples"
EXAMPLES = "known, worked examples"
OCTOBER = "October, no examples"


def here(database: Path, sql: str, limits: Limits) -> Result:
    return run_here(database, sql, limits)


@pytest.fixture(scope="module")
def rows() -> list[dict[str, Any]]:
    return baseline.manifest_rows()


@pytest.fixture
def known(
    rows: list[dict[str, Any]], database: Path
) -> dict[tuple[str, int], baseline.Question]:
    return {
        (r["set"], r["id"]): baseline.Question(database, REFERENCE, "")
        for r in rows
        if r["set"] == "dev-20251106"
    }


def made_run(
    folder: Path,
    rows: list[dict[str, Any]],
    answers: dict[str, Callable[[Any], str]],
    cut: int | None = None,
) -> Path:
    folder.mkdir(parents=True)
    lines = []
    for part, answer in answers.items():
        turns = [t for t in evening.order(rows) if t.part == part][:cut]
        for t in turns:
            lines.append(
                {
                    "part": t.part,
                    "form": t.form,
                    "set": t.set,
                    "id": t.id,
                    "hash": t.hash,
                    "text": answer(t),
                    "tokens_in": 100,
                    "tokens_out": 20,
                    "finish": "eos",
                }
            )
    (folder / "replies.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    session = {
        "start": "2026-12-29T20:00:00+07:00",
        "end": "2026-12-29T23:00:00+07:00",
        "seconds": 10800.0,
        "stop": "done",
        "engine": {"device": "made", "cuda": "none"},
    }
    record = {
        "settings": {"model": "made", "revision": "0" * 40, "answer_limit": 1024},
        "commit": "1" * 40,
        "sessions": [session],
    }
    (folder / "run.json").write_text(json.dumps(record))
    return folder


def fenced(sql: str) -> Callable[[Any], str]:
    return lambda t: f"```sql\n{sql}\n```"


def scored(
    folder: Path, known: dict[tuple[str, int], baseline.Question]
) -> dict[str, Any]:
    return baseline.score_run(folder, known, here, Limits(steps=2_000_000), workers=2)


def test_a_perfect_model_scores_one_hundred(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    scores = scored(
        made_run(tmp_path / "perfect", rows, {KNOWN: fenced(REFERENCE)}), known
    )
    assert len(scores["rows"]) == 528
    assert {(r["official"], r["strict"], r["valid"]) for r in scores["rows"]} == {
        (1, 1, True)
    }
    found = baseline.report_run(scores, rows)["parts"][KNOWN]
    assert found["counted"] == found["total"] == 528
    assert found["scores"]["official"] == {
        "percent": 100.0,
        "low": 100.0,
        "high": 100.0,
        "by_database": [100.0, 100.0],
        "n": 528,
    }
    assert set(found["slices"]) == {"band", "shape", "evidence"}


def test_an_all_wrong_model_scores_zero_and_its_errors_are_named(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    scores = scored(made_run(tmp_path / "wrong", rows, {KNOWN: fenced(WRONG)}), known)
    assert {r["official"] for r in scores["rows"]} == {0}
    assert {tuple(r["kinds"]) for r in scores["rows"]} == {("filter value",)}
    found = baseline.report_run(scores, rows)["parts"][KNOWN]["scores"]
    assert (found["official"]["percent"], found["official"]["high"]) == (0.0, 0.0)
    assert found["valid"]["percent"] == 100.0


def test_a_model_cut_off_halfway_counts_only_whole_blocks(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    cut = 4 * evening.BLOCK + 32
    run = made_run(tmp_path / "half", rows, {KNOWN: fenced(REFERENCE)}, cut=cut)
    scores = scored(run, known)
    assert scores["parts"][KNOWN] == {"total": 528, "answered": cut, "counted": 256}
    assert len(scores["rows"]) == 256
    results = {"notice": "", "runs": {"half": baseline.report_run(scores, rows)}}
    text = baseline.page(results)
    assert "| known, no examples | 256 of 528, a drawn part |" in text
    line = next(
        x
        for x in text.splitlines()
        if x.startswith("| known, no examples | 256 of 528")
    )
    assert "| No answer | Cut at the limit |" in text and line.endswith(" | 0 | 0 |")


def test_the_gain_of_worked_examples_is_paired_on_the_same_questions(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(
        tmp_path / "both",
        rows,
        {KNOWN: fenced(WRONG), EXAMPLES: fenced(REFERENCE)},
        cut=200,
    )
    gains = baseline.report_run(scored(run, known), rows)["gains"]
    assert [(g["version"], g["over"], g["n"]) for g in gains] == [
        (EXAMPLES, KNOWN, 192)
    ]
    assert (gains[0]["difference"], gains[0]["low"], gains[0]["high"]) == (
        100.0,
        100.0,
        100.0,
    )


def test_the_scores_hold_no_reply_or_query_text(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    text = baseline.dumps(
        scored(made_run(tmp_path / "w", rows, {KNOWN: fenced(WRONG)}), known)
    )
    assert "SELECT" not in text and "Hue" not in text and "Hanoi" not in text
    assert all("text" not in r for r in json.loads(text)["rows"])


def test_a_reply_to_a_prompt_not_in_the_manifest_is_refused(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "bad", rows, {KNOWN: fenced(REFERENCE)}, cut=3)
    lines = (run / "replies.jsonl").read_text().splitlines()
    changed = json.loads(lines[1])
    changed["hash"] = "0" * 16
    lines[1] = json.dumps(changed)
    (run / "replies.jsonl").write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="not the manifest's"):
        scored(run, known)


def test_every_committed_result_is_recomputed_from_its_scores() -> None:
    results, text = baseline.report(baseline.RESULTS)
    if not results["runs"]:
        assert not (baseline.RESULTS / "results.json").exists()
        return
    committed = json.loads((baseline.RESULTS / "results.json").read_text("utf-8"))
    assert results == committed
    assert text == (baseline.RESULTS / "README.md").read_text("utf-8")


def test_the_page_counts_the_rows_that_were_stopped(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    scores = scored(
        made_run(tmp_path / "w", rows, {KNOWN: fenced(REFERENCE)}, cut=64), known
    )
    scores["rows"][0]["status"] = "wall_limit"
    scores["rows"][1]["reference_status"] = "wall_limit"
    scores["rows"][2]["status"] = "crash"
    run = baseline.report_run(scores, rows)
    assert run["parts"][KNOWN]["scores"]["walled"] == 3
    text = baseline.page({"notice": "", "runs": {"w": run}})
    assert "| known, no examples | 64 of 528, a drawn part |" in text
    said = "Rows still stopped by the wall, or whose process died"
    assert f"{said}: known, no examples 3." in text


def test_a_hole_in_an_early_block_counts_no_block_after_it(
    rows: list[dict[str, Any]],
) -> None:
    turns = [t for t in evening.order(rows) if t.part == KNOWN]
    replied = [(t.part, t.id) for t in turns if t.position != 70]
    found = baseline.fair(replied, rows)[KNOWN]
    assert (found["answered"], len(found["counted"])) == (527, 64)


def test_gains_are_drawn_from_the_official_score_not_the_strict_one(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(
        tmp_path / "g",
        rows,
        {KNOWN: fenced(REFERENCE), EXAMPLES: fenced(REFERENCE)},
        cut=64,
    )
    scores = scored(run, known)
    for r in scores["rows"]:
        if r["part"] == EXAMPLES:
            r["strict"] = 0
    assert [g["difference"] for g in baseline.report_run(scores, rows)["gains"]] == [
        0.0
    ]


def test_a_reply_stored_twice_is_refused(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "twice", rows, {KNOWN: fenced(REFERENCE)}, cut=64)
    text = (run / "replies.jsonl").read_text()
    (run / "replies.jsonl").write_text(text + text.splitlines()[0] + "\n")
    with pytest.raises(ValueError, match="stored twice"):
        scored(run, known)


def test_the_page_lists_the_parts_not_reached_and_why_the_run_ended(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "p", rows, {KNOWN: fenced(REFERENCE)}, cut=70)
    record = json.loads((run / "run.json").read_text())
    record["sessions"][0]["stop"] = "deadline"
    (run / "run.json").write_text(json.dumps(record))
    results = {
        "notice": "",
        "runs": {"p": baseline.report_run(scored(run, known), rows)},
    }
    text = baseline.page(results)
    note = "a drawn part, 6 answered beyond the last whole block, not counted"
    assert f"| known, no examples | 528 | 70 | 64 | {note} |" in text
    assert text.count("| 0 | 0 | not reached |") == 5
    assert "ended by `deadline`" in text


def test_a_set_left_out_is_answered_and_not_scored(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(
        tmp_path / "o",
        rows,
        {KNOWN: fenced(REFERENCE), OCTOBER: fenced(REFERENCE)},
    )
    scores = baseline.score_run(
        run, known, here, Limits(steps=2_000_000), 2, ("dev-20251106",)
    )
    results = {"notice": "", "runs": {"o": baseline.report_run(scores, rows)}}
    text = baseline.page(results)
    assert "| known, no examples | 528 | 528 | 528 | whole |" in text
    assert "| October, no examples | 500 | 500 | 0 | answered, not scored |" in text
    assert text.count("October, no examples |") == 1


def test_a_stored_file_that_lost_its_rows_is_refused(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(
        tmp_path / "r", rows, {KNOWN: fenced(REFERENCE), OCTOBER: fenced(REFERENCE)}, 64
    )
    scores = baseline.score_run(
        run, known, here, Limits(steps=2_000_000), 2, ("dev-20251106",)
    )
    claimed = {**scores, "sets": list(baseline.SETS)}
    with pytest.raises(ValueError, match=r"October, no examples: 0 rows .* 64 counted"):
        baseline.report_run(claimed, rows)
    with pytest.raises(ValueError, match=r"known, no examples: 63 rows .* 64 counted"):
        baseline.report_run({**scores, "rows": scores["rows"][1:]}, rows)


def test_a_stored_file_with_a_row_too_many_is_refused(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "m", rows, {KNOWN: fenced(REFERENCE)}, cut=64)
    scores = scored(run, known)
    scores["rows"].append(scores["rows"][0])
    with pytest.raises(ValueError, match=r"known, no examples: 65 rows .* 64 counted"):
        baseline.report_run(scores, rows)


def test_the_gates_replies_are_not_dropped_without_a_word(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "g", rows, {KNOWN: fenced(REFERENCE)}, cut=64)
    replies = (run / "replies.jsonl").read_text()
    gate = evening.order(rows, evening.GATE)[0]
    line = json.loads(replies.splitlines()[0])
    line.update(part=gate.part, form=gate.form, id=gate.id, hash=gate.hash)
    (run / "replies.jsonl").write_text(replies + json.dumps(line) + "\n")
    with pytest.raises(ValueError, match="known, table lines: no part of this page"):
        scored(run, known)


def test_two_halves_scored_apart_join_into_one(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
    database: Path,
) -> None:
    both = {
        **known,
        **{
            (r["set"], r["id"]): baseline.Question(database, REFERENCE, "")
            for r in rows
        },
    }
    run = made_run(
        tmp_path / "h",
        rows,
        {KNOWN: fenced(REFERENCE), OCTOBER: fenced(WRONG)},
        cut=64,
    )
    halves = [
        baseline.score_run(run, both, here, Limits(steps=2_000_000), 2, (name,))
        for name in ("dev-20251106", "minidev-2026")
    ]
    joined = baseline.joined(*halves)
    whole = baseline.score_run(run, both, here, Limits(steps=2_000_000), 2)
    assert joined == whole
    with pytest.raises(ValueError, match="both halves score"):
        baseline.joined(halves[0], halves[0])


def test_the_rows_the_wall_stopped_run_again_alone(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "w", rows, {KNOWN: fenced(REFERENCE)}, cut=64)
    scores = scored(run, known)
    for k in (0, 1):
        scores["rows"][k].update(status="wall_limit", official=0, strict=0)
    scores["rows"][2].update(reference_status="wall_limit", official=0, strict=None)
    after = baseline.again(scores, run, known, here, Limits(steps=2_000_000))
    assert after["again"]["rows"] == 3 and sum(after["again"]["moves"].values()) == 3
    assert all(r["official"] == 1 for r in after["rows"])
    assert "official 0 -> 1" in next(iter(after["again"]["moves"]))


def test_a_second_set_run_again_adds_up_and_leaves_the_first_alone(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "s", rows, {KNOWN: fenced(REFERENCE)}, cut=64)
    scores = scored(run, known)
    scores["rows"][0].update(status="wall_limit", official=0, strict=0)
    question = scores["rows"][0]["id"]
    for r in scores["trivial"]["rows"]:
        r["one"] = 5 if r["id"] == question else r["one"]
    limits = Limits(steps=2_000_000)
    other = baseline.again(scores, run, known, here, limits, ("minidev-2026",))
    assert other["rows"] == scores["rows"] and other["again"]["rows"] == 0
    first = baseline.again(scores, run, known, here, limits, ("dev-20251106",))
    assert first["again"]["rows"] == 1 and first["rows"][0]["official"] == 1
    assert all(r["one"] in (0, 1) for r in first["trivial"]["rows"])
    first["rows"][1].update(status="wall_limit", official=0, strict=0)
    second = baseline.again(first, run, known, here, limits, ("dev-20251106",))
    assert second["again"]["rows"] == 2 == sum(second["again"]["moves"].values())
    with pytest.raises(ValueError, match="another wall"):
        baseline.again(second, run, known, here, Limits(wall=7.0))


def test_the_halves_of_two_different_runs_are_not_joined(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    halves = [
        baseline.score_run(
            made_run(
                tmp_path / name, rows, {KNOWN: fenced(sql), OCTOBER: fenced(sql)}, 64
            ),
            known,
            here,
            Limits(steps=2_000_000),
            2,
            ("dev-20251106",),
        )
        for name, sql in (("first", REFERENCE), ("second", WRONG))
    ]
    with pytest.raises(ValueError, match="differ in replies_sha256"):
        baseline.joined(*halves)
    for key in ("run_sha256", "scoring"):
        with pytest.raises(ValueError, match=f"differ in {key}"):
            baseline.joined(halves[0], {**halves[0], key: "another"})


def test_the_walled_rows_run_again_under_the_longer_wall(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(tmp_path / "l", rows, {KNOWN: fenced(REFERENCE)}, cut=64)
    scores = scored(run, known)
    scores["rows"][0].update(status="wall_limit", official=0, strict=0)
    walls: list[float] = []

    def noting(path: Path, sql: str, limits: Limits) -> Result:
        walls.append(limits.wall)
        return here(path, sql, limits)

    after = baseline.again(scores, run, known, noting)
    assert walls and set(walls) == {baseline.AGAIN_WALL}
    assert after["again"]["wall_limit"] == baseline.AGAIN_WALL > Limits().wall


def test_the_trivial_answerer_and_the_failures_are_counted(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    replies: list[Callable[[Any], str]] = [
        fenced(REFERENCE),
        fenced(WRONG),
        fenced("SELECT nme FROM team"),
        fenced("SELECT name FROM team WHERE"),
        lambda t: "I would join the tables.",
        lambda t: "-- CANNOT_ANSWER",
    ]
    turns = [t for t in evening.order(rows) if t.part == KNOWN]
    order = {t.id: k for k, t in enumerate(turns)}
    run = made_run(
        tmp_path / "f", rows, {KNOWN: lambda t: replies[order[t.id] % 6](t)}, cut=64
    )
    scores = scored(run, known)
    run_report = baseline.report_run(scores, rows)
    assert run_report["parts"][KNOWN]["failures"] == {
        "right": 11,
        "other rows": 11,
        "fails on the database": 11,
        "does not parse": 11,
        "not one statement": 10,
        "refused": 10,
    }
    assert run_report["trivial"] == {
        "dev-20251106": {"questions": 64, "one": 0, "count": 0}
    }
    assert run_report["parts"][KNOWN]["kinds"]["syntax"] == 11
    run_report["trivial"]["dev-20251106"]["one"] = 16
    run_report["parts"][KNOWN]["scores"]["finish"]["length"] = 7
    text = baseline.page({"notice": "", "runs": {"f": run_report}})
    assert "| dev-20251106 | 64 | 16 (25.0%) | 0 (0.0%) |" in text
    assert "cut at the limit (7)" in text


def test_a_slice_the_prompt_makes_worse_stands_on_the_page(
    tmp_path: Path,
    rows: list[dict[str, Any]],
    known: dict[tuple[str, int], baseline.Question],
) -> None:
    run = made_run(
        tmp_path / "s",
        rows,
        {KNOWN: fenced(REFERENCE), EXAMPLES: fenced(WRONG)},
        cut=128,
    )
    results = {
        "notice": "",
        "runs": {"s": baseline.report_run(scored(run, known), rows)},
    }
    text = baseline.page(results)
    worse = text.split("makes the model worse there.")[1].split(
        "Where it lies wholly above zero"
    )[0]
    assert "| known, worked examples | " in worse and "-100.0" in worse
    assert "Nowhere." in text.split("the prompt makes it better:")[1][:40]
