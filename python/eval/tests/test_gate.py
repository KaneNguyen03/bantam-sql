import functools
import json
import random
import shutil
import sqlite3
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from bantam_data import evening
from bantam_eval import baseline, gate
from bantam_eval.execute import Limits, Result, execute, run_here

REFERENCE = "SELECT name FROM team WHERE city = 'Hanoi'"
WRONG = "SELECT name FROM team WHERE city = 'Hue'"
SLOW = REFERENCE + " AND 'slow' = 'slow'"
STUCK = REFERENCE + " AND 'stuck' = 'stuck'"
DATED = REFERENCE + " AND date('now') = '2026-12-29'"
LOG = baseline.ROOT / "docs" / "qa" / "entry-04b-gate-result.md"
GATE_SET = evening.GATE[0].set
LINE_ENDS_TO_PYTHON = "\u2028 \u2029 \x85"
FIRST_COMMIT = "1" * 40
GATE_COMMIT = "2" * 40
OTHER_COMMIT = "3" * 40
Known = dict[tuple[str, int], baseline.Question]
Answers = dict[int, str]
Change = Callable[[dict[str, Any]], None]


def here(database: Path, sql: str, limits: Limits) -> Result:
    return run_here(database, sql, limits)


def write_run(
    folder: Path, part: evening.Part, answers: Answers, commit: str, asked: Path
) -> Path:
    folder.mkdir(parents=True)
    turns = evening.order(baseline.manifest_rows(), (part,))
    lines = [
        {
            "part": t.part,
            "form": t.form,
            "set": t.set,
            "id": t.id,
            "hash": t.hash,
            "text": f"```sql\n{answers[t.id]}\n```",
            "tokens_in": 100,
            "tokens_out": 20,
            "finish": "eos",
        }
        for t in turns
    ]
    write_replies(folder, lines)
    session = {
        "start": "2026-12-30T20:00:00+07:00",
        "end": "2026-12-30T20:13:00+07:00",
        "seconds": 780.0,
        "stop": "done",
        "card_before_load": {"name": "made", "driver": "1.0"},
        "engine": {
            "model_revision_loaded": "r",
            "cuda": "13",
            "device": "made card",
            "attention": "sdpa",
            "dtype": "bfloat16",
            "versions": dict.fromkeys(gate.LIBRARIES, "1"),
        },
    }
    record = {
        "settings": {
            "model": "made",
            "revision": "r",
            "answer_limit": 1280,
            "max_rows": 16,
            "prompts": asked.name,
        },
        "commit": commit,
        "sessions": [session],
    }
    (folder / "run.json").write_text(json.dumps(record))
    return folder


def write_replies(folder: Path, lines: list[dict[str, Any]]) -> None:
    text = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines)
    (folder / "replies.jsonl").write_text(text, "utf-8")


def read_replies(folder: Path) -> list[dict[str, Any]]:
    text = (folder / "replies.jsonl").read_text()
    return [json.loads(line) for line in text.splitlines()]


@pytest.fixture(scope="module")
def present() -> Answers:
    rows = baseline.manifest_rows()
    ids = [r["id"] for r in evening.members(evening.GATE[0], rows)]
    return {i: REFERENCE if k % 2 == 0 else WRONG for k, i in enumerate(ids)}


@pytest.fixture(scope="module")
def known(database: Path) -> Known:
    dev = evening.GATE[0].set
    return {
        (dev, r["id"]): baseline.Question(database, REFERENCE, "")
        for r in baseline.manifest_rows()
        if r["set"] == dev
    }


@pytest.fixture(scope="module")
def first(tmp_path_factory: pytest.TempPathFactory, present: Answers) -> Path:
    folder = tmp_path_factory.mktemp("first") / "run"
    return write_run(folder, evening.PARTS[0], present, FIRST_COMMIT, Path("first"))


@pytest.fixture(scope="module")
def card(first: Path, known: Known) -> dict[str, Any]:
    dev = evening.GATE[0].set
    return baseline.score_run(first, known, here, Limits(), 2, (dev,))


@pytest.fixture(autouse=True)
def commits(monkeypatch: pytest.MonkeyPatch) -> None:
    pinned = dict(zip((FIRST_COMMIT, GATE_COMMIT), gate.GENERATORS, strict=True))
    pinned[OTHER_COMMIT] = "0" * 64
    monkeypatch.setattr(gate, "generator_sha256", pinned.get)


def changed(present: Answers, won: int, lost: int) -> Answers:
    wrong = [i for i, sql in present.items() if sql == WRONG]
    right = [i for i, sql in present.items() if sql == REFERENCE]
    return {
        **present,
        **dict.fromkeys(wrong[:won], REFERENCE),
        **dict.fromkeys(right[:lost], WRONG),
    }


@pytest.fixture
def ask(tmp_path: Path) -> Callable[[Answers], Path]:
    def write(answers: Answers) -> Path:
        folder = tmp_path / "run"
        return write_run(folder, evening.GATE[0], answers, GATE_COMMIT, Path("gate"))

    return write


def found_in(
    run: Path,
    first: Path,
    card: dict[str, Any],
    known: Known,
    executor: baseline.Executor = here,
) -> dict[str, Any]:
    scores = gate.score_gate(run, first, card, known, executor, 2)
    result, _ = gate.report(scores, card)
    found: dict[str, Any] = json.loads(result)["found"]
    return found


@pytest.mark.parametrize(
    ("won", "lost", "difference", "adopted"),
    [
        pytest.param(0, 0, 0.0, False, id="no question changes"),
        pytest.param(1, 0, 0.19, False, id="one question won"),
        pytest.param(40, 5, 6.63, True, id="a clear gain"),
        pytest.param(5, 40, -6.63, False, id="a clear loss"),
    ],
)
def test_the_rule_adopts_only_a_gain_that_is_sure(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    won: int,
    lost: int,
    difference: float,
    adopted: bool,
) -> None:
    found = found_in(ask(changed(present, won, lost)), first, card, known)
    assert (found["won"], found["lost"]) == (won, lost)
    assert found["gain"]["difference"] == difference and found["gain"]["n"] == 528
    assert found["adopted"] is adopted
    assert found["present"]["percent"] == 50.0
    assert found["new"]["percent"] == round(50.0 + 100 * (won - lost) / 528, 2)


@pytest.mark.parametrize(
    ("won", "lost", "p", "adopted"),
    [
        (4, 0, 0.125, False),
        (5, 0, 0.0625, False),
        (6, 0, 0.03125, True),
        (0, 6, 0.03125, False),
        (48, 30, 0.053544, False),
        (49, 30, 0.042165, True),
        (30, 49, 0.042165, False),
        (150, 117, 0.049983, True),
    ],
)
def test_more_won_than_lost_and_an_exact_p_below_five_hundredths_adopts(
    card: dict[str, Any], won: int, lost: int, p: float, adopted: bool
) -> None:
    scores = as_the_gates(card)
    wrong = [r for r in scores["rows"] if r["official"] == 0][:won]
    right = [r for r in scores["rows"] if r["official"] == 1][:lost]
    for r in wrong + right:
        r["official"] = 1 - r["official"]
    found = gate.compare(scores, card)
    text = gate.page(scores, found, card)
    assert (found["won"], found["lost"]) == (won, lost)
    assert found["adopted"] is adopted
    assert round(found["p"], 6) == p
    assert ("**Adopted:**" in text, "**Not adopted:**" in text) == (
        adopted,
        not adopted,
    )
    assert f"exact two-sided McNemar p {p:.6f}" in text
    assert "The interval decides nothing" in text
    assert ("**What this leaves open:**" in text) is not adopted


def as_the_gates(card: dict[str, Any]) -> dict[str, Any]:
    rows = [{**r, "part": gate.NEW} for r in card["rows"] if r["part"] == gate.PRESENT]
    return {
        **card,
        "rows": rows,
        "again": {"wall_limit": 900.0, "rows": 0},
        "drivers": ["1.0"],
        "refused_readings": [],
    }


def test_the_stored_rows_of_card_1_against_themselves_change_nothing() -> None:
    card = json.loads(gate.CARD_1.read_text("utf-8"))
    gate.check_scorer(card)
    found = gate.compare(as_the_gates(card), card)
    page = baseline.report()[0]["runs"]["card-1"]["parts"][gate.PRESENT]
    official = page["scores"]["official"]
    assert {k: found["present"][k] for k in official} == official
    assert found["present"] == found["new"]
    assert (found["won"], found["lost"], found["adopted"]) == (0, 0, False)


def set_setting(key: str, value: Any) -> Change:
    return lambda record: record["settings"].update({key: value})


def set_engine(key: str, value: Any) -> Change:
    return lambda record: record["sessions"][0]["engine"].update({key: value})


def set_version(key: str) -> Change:
    return lambda record: record["sessions"][0]["engine"]["versions"].update({key: "2"})


def set_driver(driver: str | None) -> Change:
    return lambda record: record["sessions"][0]["card_before_load"].update(
        driver=driver
    )


def add_session(driver: str | None, first: str | None = "1.0") -> Change:
    def add(record: dict[str, Any]) -> None:
        again = json.loads(json.dumps(record["sessions"][0]))
        again["card_before_load"]["driver"] = driver
        record["sessions"][0]["card_before_load"]["driver"] = first
        record["sessions"].append(again)

    return add


def first_start_with_another_torch(record: dict[str, Any]) -> None:
    add_session("1.0")(record)
    record["sessions"][0]["engine"]["versions"]["torch"] = "2"


def second_start_without_a_torch(record: dict[str, Any]) -> None:
    add_session("1.0")(record)
    record["sessions"][1]["engine"]["versions"]["torch"] = None


def forget_sessions(record: dict[str, Any]) -> None:
    record["sessions"] = [{"start": "x", "stop": "deadline"}]


def rewrite(folder: Path, change: Change) -> None:
    record = json.loads((folder / "run.json").read_text())
    change(record)
    (folder / "run.json").write_text(json.dumps(record))


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (set_setting("model", "x"), "differ in model:"),
        (set_setting("revision", "x"), "differ in revision:"),
        (set_setting("answer_limit", 1024), "differ in answer_limit:"),
        (set_setting("max_rows", 8), "differ in max_rows:"),
        (set_engine("model_revision_loaded", "x"), "model_revision_loaded:"),
        (set_engine("cuda", "14"), "differ in cuda:"),
        (set_engine("dtype", "float32"), "differ in dtype:"),
        *[(set_version(name), f"differ in {name}:") for name in gate.LIBRARIES],
        (set_driver("2.0"), "differ in driver:"),
        (set_driver(None), "differ in driver:"),
        (add_session("2.0"), "differ in driver:"),
        (add_session("1.0", first="2.0"), "differ in driver:"),
        (add_session("2.0", first=None), "differ in driver:"),
        (add_session(None, first=None), "differ in driver:"),
        (first_start_with_another_torch, "differ in torch:"),
        (second_start_without_a_torch, "differ in torch:"),
        (forget_sessions, "differ in model_revision_loaded:"),
        (lambda record: record.update(commit=OTHER_COMMIT), "not a pinned one"),
        (lambda record: record.update(commit=None), "names no commit"),
        (lambda record: record.update(commit="4" * 40), "not in this clone: git fetch"),
    ],
)
def test_two_runs_made_differently_are_refused_before_a_reply_is_read(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    change: Change,
    words: str,
) -> None:
    run = ask(present)
    rewrite(run, change)
    (run / "replies.jsonl").unlink()
    with pytest.raises(ValueError, match=words):
        gate.score_gate(run, first, card, known, here, 2)


def test_either_pinned_generator_and_a_run_in_two_starts_are_taken(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    run = ask(present)
    rewrite(run, add_session("1.0"))
    rewrite(run, lambda record: record.update(commit=FIRST_COMMIT))
    assert found_in(run, first, card, known)["won"] == 0


def test_a_start_whose_driver_was_not_recorded_is_named_on_the_page(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    run = ask(present)
    rewrite(run, add_session("1.0", first=None))
    scores = gate.score_gate(run, first, card, known, here, 2)
    _, text = gate.report(scores, card)
    assert "driver by start: not recorded, 1.0" in text


def test_another_first_record_than_the_one_card_1_was_scored_from_is_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    card: dict[str, Any],
    known: Known,
) -> None:
    run = ask(present)
    with pytest.raises(ValueError, match="not the one card-1 was scored from"):
        gate.score_gate(run, run, card, known, here, 2)


@pytest.mark.parametrize("key", ["step_limit", "wall_limit", "sqlite_version", "as_of"])
def test_a_scorer_with_other_limits_or_another_sqlite_is_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    key: str,
) -> None:
    other = {**card, "scoring": {**card["scoring"], key: "another"}}
    with pytest.raises(ValueError, match=f"the scorer differs in {key}"):
        gate.score_gate(ask(present), first, other, known, here, 2)


@pytest.mark.parametrize("name", ["answer.py", "clock.py", "execute.py", "score.py"])
def test_a_scorer_with_other_code_is_refused(
    monkeypatch: pytest.MonkeyPatch, card: dict[str, Any], name: str
) -> None:
    gate.check_scorer(card)
    monkeypatch.setitem(gate.SCORER, name, "0" * 64)
    with pytest.raises(ValueError, match=f"differs in {name}"):
        gate.check_scorer(card)


def test_another_database_or_none_is_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    database: Path,
    tmp_path: Path,
) -> None:
    run = ask(present)
    other = tmp_path / "other.sqlite"
    moved = {k: baseline.Question(other, REFERENCE, "") for k in known}
    with pytest.raises(ValueError, match=r"the database other\.sqlite is not there"):
        gate.score_gate(run, first, card, moved, here, 2)
    shutil.copy(database, other)
    with sqlite3.connect(other) as connection:
        connection.execute("DELETE FROM team")
    with pytest.raises(ValueError, match="its reference ran otherwise for card-1"):
        gate.score_gate(run, first, card, moved, here, 2)


def test_a_reference_with_another_count_of_steps_is_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    rows = [dict(r) for r in card["rows"]]
    rows[7]["reference_steps"] += 1000
    with pytest.raises(ValueError, match="its reference ran otherwise for card-1"):
        gate.score_gate(ask(present), first, {**card, "rows": rows}, known, here, 2)


def test_replies_with_every_line_separator_python_knows_are_still_528(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    slow = next(i for i, sql in present.items() if sql == REFERENCE)
    run = ask({**present, slow: SLOW})
    lines = read_replies(run)
    write_replies(
        run, [{**r, "text": LINE_ENDS_TO_PYTHON + "\n" + r["text"]} for r in lines]
    )
    raw = (run / "replies.jsonl").read_text("utf-8")
    assert len(raw.splitlines()) == 528 * 4 and raw.count("\n") == 528

    def slow_once(database: Path, sql: str, limits: Limits) -> Result:
        if sql == SLOW and limits.wall < baseline.AGAIN_WALL:
            return Result("wall_limit", (), (), "", -1, limits.wall)
        return here(database, sql, limits)

    found = found_in(run, first, card, known, slow_once)
    assert (found["won"], found["lost"], found["again"]) == (0, 0, 1)


@pytest.mark.parametrize("said", ["2027-01-05 08:00:00", "2026-12-29 12:00:01"])
@pytest.mark.parametrize("wall", [120.0, 900.0])
def test_a_clock_that_is_not_pinned_in_one_of_the_goes_is_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    wall: float,
    said: str,
) -> None:
    def real_clock_in_one_go(database: Path, sql: str, limits: Limits) -> Result:
        if "'now'" in sql and limits.wall == wall:
            return Result("ok", ("d",), ((said,),), "", 0, 0.0)
        return here(database, sql, limits)

    with pytest.raises(ValueError, match=f"now was answered as {said}"):
        gate.score_gate(ask(present), first, card, known, real_clock_in_one_go, 2)


def test_a_reference_that_finished_for_card_1_and_is_stopped_twice_is_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    stuck = set(sorted(present)[:2])
    slower = {
        k: baseline.Question(q.database, STUCK if k[1] in stuck else q.sql, "")
        for k, q in known.items()
    }

    def busy(database: Path, sql: str, limits: Limits) -> Result:
        if sql == STUCK:
            return Result("wall_limit", (), (), "", -1, limits.wall)
        return here(database, sql, limits)

    run = ask(present)
    with pytest.raises(ValueError, match="read again on a quiet computer"):
        gate.score_gate(run, first, card, slower, busy, 2)
    never = [
        {**r, "reference_status": "step_limit"} if r["id"] in stuck else r
        for r in card["rows"]
    ]
    scores = gate.score_gate(run, first, {**card, "rows": never}, slower, busy, 2)
    assert sum(baseline.walled(r) for r in scores["rows"]) == 2


def drop_one(lines: list[dict[str, Any]]) -> None:
    lines.pop()


def add_one(lines: list[dict[str, Any]]) -> None:
    lines.append({**lines[0], "id": 0})


def ask_one_twice(lines: list[dict[str, Any]]) -> None:
    lines[-1] = lines[0]


def give_one_present_prompt(lines: list[dict[str, Any]]) -> None:
    rows = evening.order(baseline.manifest_rows(), evening.PARTS[:1])
    lines[3]["hash"] = {t.id: t.hash for t in rows}[lines[3]["id"]]


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (drop_one, "527 replies are stored, not 528"),
        (add_one, "529 replies are stored, not 528"),
        (ask_one_twice, "stored twice"),
        (give_one_present_prompt, "the prompt hash is not the manifest's"),
    ],
)
def test_replies_that_are_not_the_gates_528_are_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    change: Callable[[list[dict[str, Any]]], None],
    words: str,
) -> None:
    run = ask(present)
    lines = read_replies(run)
    change(lines)
    write_replies(run, lines)
    with pytest.raises(ValueError, match=words):
        gate.score_gate(run, first, card, known, here, 2)


def test_the_first_runs_replies_are_refused_as_the_new_ones(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    run = ask(present)
    old = read_replies(first)
    write_replies(run, old)
    with pytest.raises(ValueError, match="known, no examples: no part of this page"):
        gate.score_gate(run, first, card, known, here, 2)
    part = evening.GATE[0]
    write_replies(run, [{**r, "part": part.name, "form": part.form} for r in old])
    with pytest.raises(ValueError, match="the prompt hash is not the manifest's"):
        gate.score_gate(run, first, card, known, here, 2)


def test_rows_that_are_not_each_question_once_are_not_compared(
    card: dict[str, Any],
) -> None:
    scores = as_the_gates(card)
    doubled = {**scores, "rows": [*scores["rows"][:-1], scores["rows"][0]]}
    for rows in (doubled, {**scores, "rows": scores["rows"][1:]}):
        with pytest.raises(ValueError, match="each once"):
            gate.compare(rows, card)


def test_a_walled_row_runs_again_once_and_what_is_still_stopped_is_wrong(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    right = [i for i, sql in present.items() if sql == REFERENCE]
    walls: dict[str, list[float]] = {SLOW: [], STUCK: []}

    def walled(database: Path, sql: str, limits: Limits) -> Result:
        if sql in walls:
            walls[sql].append(limits.wall)
        if sql == STUCK or (sql == SLOW and limits.wall < baseline.AGAIN_WALL):
            return Result("wall_limit", (), (), "", -1, limits.wall)
        return here(database, sql, limits)

    run = ask({**present, right[0]: SLOW, right[1]: STUCK})
    found = found_in(run, first, card, known, walled)
    assert walls == {SLOW: [120.0, 900.0], STUCK: [120.0, 900.0]}
    assert (found["again"], found["still_stopped"]) == (2, 1)
    assert (found["won"], found["lost"]) == (0, 1)


@pytest.mark.parametrize(("deaths", "won", "stopped"), [(1, 8, 0), (2, 7, 1)])
def test_a_reply_whose_process_dies_runs_once_more_alone(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    deaths: int,
    won: int,
    stopped: int,
) -> None:
    walls: list[float] = []

    def dying(database: Path, sql: str, limits: Limits) -> Result:
        if sql == SLOW:
            walls.append(limits.wall)
            if len(walls) <= deaths:
                return Result("crash", (), (), "", -1, 0.0)
        return here(database, sql, limits)

    answers = changed(present, 8, 1)
    dies = next(i for i in answers if answers[i] != present[i] == WRONG)
    run = ask({**answers, dies: SLOW})
    found = found_in(run, first, card, known, dying)
    assert walls == [120.0, 900.0]
    assert (found["won"], found["lost"], found["adopted"]) == (won, 1, won == 8)
    assert (found["again"], found["still_stopped"]) == (1, stopped)


def test_a_reference_whose_process_dies_twice_is_refused(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    dies = min(present)
    dying = {
        k: baseline.Question(q.database, STUCK if k[1] == dies else q.sql, "")
        for k, q in known.items()
    }

    def dead(database: Path, sql: str, limits: Limits) -> Result:
        if sql == STUCK:
            return Result("crash", (), (), "", -1, 0.0)
        return here(database, sql, limits)

    with pytest.raises(gate.RefusedReadingError, match="on a quiet computer"):
        gate.score_gate(ask(present), first, card, dying, dead, 2)


def test_a_reply_that_asks_for_today_is_answered_as_of_the_pinned_instant(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
) -> None:
    def in_a_process(database: Path, sql: str, limits: Limits) -> Result:
        run = execute if sql == DATED else here
        return run(database, sql, limits)

    asked = next(i for i, sql in present.items() if sql == REFERENCE)
    found = found_in(ask({**present, asked: DATED}), first, card, known, in_a_process)
    assert (found["won"], found["lost"]) == (0, 0)


def test_the_command_goes_from_the_files_to_the_page_and_repeats_its_bytes(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out, stored = tmp_path / "out", tmp_path / "scores.json"
    stored.write_text(baseline.dumps(card), "utf-8")
    monkeypatch.setattr(gate, "CARD_1", stored)
    monkeypatch.setattr(gate, "RESULTS", out)
    monkeypatch.setattr(gate, "fetch_small", lambda root: {})
    monkeypatch.setattr(baseline, "questions", lambda root: known)
    monkeypatch.setattr(gate, "execute", here)
    run = ask(changed(present, 40, 5))
    lines = read_replies(run)
    cut = next(x for x in lines if WRONG in x["text"])
    cut.update(finish="length", text=cut["text"].removesuffix("```"))
    write_replies(run, lines)
    command = [str(run), "--first-run", str(first), "--workers", "2"]

    def files() -> dict[str, bytes]:
        return {p.name: p.read_bytes() for p in out.iterdir()}

    assert gate.main(command) == 0
    made = files()
    assert set(made) == {"result.json", "README.md"}
    text = made["README.md"].decode()
    assert text.splitlines()[2].startswith(
        "**Adopted:** 40 questions won and 5 lost, exact two-sided McNemar p under "
        "0.000001. So the new form becomes the prompt of every later row"
    )
    assert "| present | 50.00 | [45.83, 54.36] | 0 |" in text
    assert "| new | 56.63 | [52.46, 60.80] | 1 |" in text
    assert "+6.63 points, 95% interval [4.17, 9.09], 528 questions" in text
    assert "| `card_games` | 191 | 96 | 131 | 40 | 5 |" in text
    assert "| other rows | 264 | 228 | 40 | 5 |" in text
    assert "| not one statement | 0 | 1 | 0 | 0 |" in text
    assert "answered as of 2026-12-29 12:00:00Z, because" in text
    assert "**The run was read** once." in text
    everything = (made["result.json"] + made["README.md"]).decode()
    assert "SELECT" not in everything and "Hanoi" not in everything
    assert gate.main([]) == 0 and files() == made
    capsys.readouterr()
    assert gate.main(command) == 1 and files() == made
    assert "REFUSED result.json stands" in capsys.readouterr().out
    (out / "result.json").unlink()
    (out / "README.md").unlink()
    write_replies(run, lines[1:])
    assert gate.main(command) == 1 and files() == {}
    assert capsys.readouterr().out == "REFUSED 527 replies are stored, not 528\n"


def test_a_reading_refused_after_the_scoring_began_is_told_on_the_page(
    ask: Callable[[Answers], Path],
    present: Answers,
    first: Path,
    card: dict[str, Any],
    known: Known,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    out, stored = tmp_path / "out", tmp_path / "scores.json"
    stored.write_text(baseline.dumps(card), "utf-8")
    monkeypatch.setattr(gate, "CARD_1", stored)
    monkeypatch.setattr(gate, "RESULTS", out)
    monkeypatch.setattr(gate, "fetch_small", lambda root: {})
    monkeypatch.setattr(baseline, "questions", lambda root: known)
    command = [str(ask(present)), "--first-run", str(first), "--workers", "2"]

    def busy(database: Path, sql: str, limits: Limits) -> Result:
        if sql == REFERENCE:
            return Result("wall_limit", (), (), "", -1, limits.wall)
        return here(database, sql, limits)

    def later(database: Path, sql: str, limits: Limits) -> Result:
        if "'now'" in sql:
            return Result("ok", ("d",), (("2027-01-05 08:00:00",),), "", 0, 0.0)
        return here(database, sql, limits)

    for refusing in (busy, later):
        monkeypatch.setattr(gate, "execute", refusing)
        assert gate.main(command) == 1
        assert [p.name for p in out.iterdir()] == ["refused-readings.json"]
    monkeypatch.setattr(gate, "execute", here)
    assert gate.main(command) == 0
    made = {p.name: p.read_bytes() for p in out.iterdir()}
    text = made["README.md"].decode()
    assert "**The run was read** 3 times. Refused, with no verdict shown:" in text
    assert text.index("read again on a quiet computer") < text.index("2027-01-05")
    monkeypatch.setattr(gate, "execute", busy)
    assert gate.main(command) == 1 and gate.main([]) == 0
    assert {p.name: p.read_bytes() for p in out.iterdir()} == made


def test_a_stored_result_is_recomputed_from_its_rows() -> None:
    for stored in gate.RESULTS.glob("result.json"):
        card = json.loads(gate.CARD_1.read_text("utf-8"))
        text = stored.read_text("utf-8")
        page = (gate.RESULTS / "README.md").read_text("utf-8")
        assert gate.report(json.loads(text), card) == (text, page)


def test_the_plan_and_the_log_tell_the_stored_verdict() -> None:
    found = json.loads((gate.RESULTS / "result.json").read_text("utf-8"))["found"]
    gain = found["gain"]
    size = f"{gain['difference']:+.2f}"
    interval = f"[{gain['low']:.2f}, {gain['high']:.2f}]"
    plan = (baseline.ROOT / "docs" / "plan.md").read_text("utf-8")
    assert (
        f"**The result, 31 December 2026: not adopted.** {found['won']} questions won, "
        f"{found['lost']} lost, exact two-sided McNemar p {found['p']:.2f}; {size} "
        f"points on the 528 known questions, 95% interval {interval}"
    ) in plan
    told = LOG.read_text("utf-8")
    figures = (found["won"], found["lost"], f"{size} {interval}", f"{found['p']:.2f}")
    for figure in figures:
        assert f"**{figure}**" in told
    assert found["adopted"] is False


def cells(text: str) -> list[list[str]]:
    rows = [line for line in text.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]


def test_the_logs_counts_are_the_stored_rows() -> None:
    card = json.loads(gate.CARD_1.read_text("utf-8"))
    result = json.loads((gate.RESULTS / "result.json").read_text("utf-8"))
    old = {r["id"]: r for r in card["rows"] if r["part"] == gate.PRESENT}
    new = {r["id"]: r for r in result["rows"]}
    won = {i for i in new if new[i]["official"] > old[i]["official"]}
    lost = {i for i in new if new[i]["official"] < old[i]["official"]}
    told = LOG.read_text("utf-8")
    table = cells(told.partition("## 5. ")[2].partition("## 6. ")[0])[2:-1]
    for column, stored in ((1, won), (2, lost)):
        named = []
        for row in table:
            count, _, listed = row[column].partition(": ")
            ids = [int(i) for i in listed.split(", ") if i]
            assert int(count) == len(ids), row[0]
            named += ids
        assert len(named) == len(stored) and set(named) == stored
    first = [
        [int(i) for i in cell.partition(": ")[2].split(", ")] for cell in table[0][1:]
    ]
    assert {baseline.failure(old[i]) for i in first[0]} == {"fails on the database"}
    assert {baseline.failure(new[i]) for i in first[1]} == {"fails on the database"}
    database = {
        r["id"]: r["db"] for r in baseline.manifest_rows() if r["set"] == GATE_SET
    }
    apart = [
        f"{sum(database[i] == name for i in won)} to "
        f"{sum(database[i] == name for i in lost)}"
        for name in sorted({database[i] for i in new})
    ]
    changed = {i for i in new if new[i]["reply_sha256"] != old[i]["reply_sha256"]}
    strict = [i for i in new if old[i]["strict"] is not None]
    loose = [
        sum(new[i]["strict"] == 0 for i in won),
        sum(old[i]["strict"] == 0 for i in lost),
    ]
    for words in (
        f"Only {len(changed)} of {len(new)} did.",
        f"{len(won | lost)} of {len(changed)} changed sides",
        f"{apart[0]}, {apart[1]} and {apart[2]}.",
        f"{sum(new[i]['strict'] > old[i]['strict'] for i in strict)} won and "
        f"{sum(new[i]['strict'] < old[i]['strict'] for i in strict)} lost, "
        f"{sum(new[i]['strict'] for i in strict)} right against "
        f"{sum(old[i]['strict'] for i in strict)}.",
        f"{loose[0]} of the {len(won)} won are right by BIRD's official score only",
        f"Of the {len(lost)} lost it was {loose[1]}.",
    ):
        assert words in told, words


least_won = functools.cache(gate.least_won)


def adoptions(turned: int, gain: float) -> int:
    draw = random.Random(20261231)
    questions, runs = gate.QUESTIONS, 20_000
    won = (turned / questions + gain / 100) / 2
    lost = (turned / questions - gain / 100) / 2
    adopted = 0
    for _ in range(runs):
        ours = draw.binomialvariate(questions, won)
        theirs = draw.binomialvariate(questions - ours, lost / (1 - won))
        least = least_won(ours + theirs)
        adopted += least is not None and ours >= least
    return round(100 * adopted / runs)


def test_how_often_a_true_gain_would_be_adopted_is_as_the_log_says() -> None:
    told = LOG.read_text("utf-8")
    rows = {row[0]: row[1:] for row in cells(told.partition("## 9. ")[2])}
    for turned, label in ((44, "as here"), (63, "as I expected")):
        row = next(v for k, v in rows.items() if f"about {turned} " in k and label in k)
        assert row == [f"{adoptions(turned, gain)}%" for gain in (1, 2, 3, 4, 5)]
        assert adoptions(turned, 0) == 2


@pytest.mark.parametrize(
    ("turned", "won"), [(0, None), (5, None), (6, 6), (44, 29), (63, 40), (267, 150)]
)
def test_the_least_won_of_the_questions_that_turned(
    turned: int, won: int | None
) -> None:
    assert gate.least_won(turned) == won


def test_the_page_says_what_not_adopted_leaves_open() -> None:
    text = (gate.RESULTS / "README.md").read_text("utf-8")
    assert text.splitlines()[4] == (
        "**What this leaves open:** anything between 1.7 points worse and 3.2 points "
        "better stays possible (95% interval), and with 44 questions turning, as here, "
        "the rule asks for 29 won and 15 lost, 2.7 points better, so a gain of about "
        "that size or less can be there and not be seen."
    )


def test_the_generators_hash_is_read_from_its_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()
    asked = ["git", "rev-parse", "HEAD"]
    head = subprocess.check_output(asked, cwd=baseline.ROOT, text=True).strip()
    assert gate.generator_sha256(head) in gate.GENERATORS
    assert gate.generator_sha256("HEAD") is None
    assert gate.generator_sha256("0" * 40) is None
