import contextlib
import hashlib
import importlib.util
import json
import re
import sys
import time
import weakref
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from bantam_data import evening, fetch

ROOT = Path(__file__).resolve().parent.parent


def load_generate() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "generate", ROOT / "training" / "generate.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["generate"] = module
    spec.loader.exec_module(module)
    return module


g = load_generate()
GIB = 1 << 30
FIRST_RUN_PROMPTS = "7246f2ad05e458879aa2d92f7d6d0b369790962360c2616ba49341b72322851e"
FIRST_RUN_BUDGET = 17461
FIRST_RUN_ASKED = "1820bfa95dd1630d"
FIRST_RUN_STORED = "9c0ee8f4818a56b1"
FIRST_RUN_FIELDS = [
    "part",
    "form",
    "set",
    "id",
    "hash",
    "text",
    "tokens_in",
    "tokens_out",
    "finish",
    "batch_rows",
    "batch_seconds",
    "session",
    "time",
]


def digest(text: str) -> str:
    return str(hashlib.sha256(text.encode()).hexdigest()[:16])


def made_rows() -> list[dict[str, Any]]:
    rows = []
    for i in range(240):
        group = "known" if i < 70 else "unknown"
        text = f"question {i} " + "word " * (i % 37)
        rows.append(
            {
                "set": "dev-20251106",
                "id": i,
                "db": f"db{i % 5}",
                "group": group,
                "prompt": digest(text),
                "prompt_examples": digest("examples " + text),
                **(
                    {
                        "prompt_full_template": digest("full " + text),
                        "prompt_table_lines": digest("lines " + text),
                    }
                    if group == "known"
                    else {}
                ),
            }
        )
    for i in range(40):
        rows.append(
            {
                "set": "minidev-2026",
                "id": i,
                "db": "o",
                "prompt": digest(f"october {i}"),
            }
        )
    return rows


def text_for(turn: Any) -> str:
    base = f"question {turn.id} " + "word " * (turn.id % 37)
    if turn.set == "minidev-2026":
        return f"october {turn.id}"
    forms: dict[str, str] = {
        "no examples": base,
        "worked examples": "examples " + base,
        "full template": "full " + base,
        "table lines": "lines " + base,
    }
    return forms[turn.form]


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    rows = made_rows()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"rows": rows}))
    monkeypatch.setattr(g, "MANIFEST", manifest)
    prompts = tmp_path / "prompts.jsonl"
    with prompts.open("w") as handle:
        for turn in evening.order(rows):
            line = {**turn.__dict__, "text": text_for(turn), "reference": "SELECT 1"}
            handle.write(json.dumps(line) + "\n")
    return {
        "prompts": prompts,
        "run": tmp_path / "run",
        "slot": tmp_path / "busy",
        "manifest": manifest,
    }


class Block:
    def __init__(self, size: int) -> None:
        self.size = size


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now


class StandIn:
    out_of_memory: type[BaseException] = MemoryError

    def __init__(
        self,
        capacity: int = 10**9,
        never_ends: frozenset[str] = frozenset(),
        on_call: Callable[[int], None] | None = None,
        step_seconds: float = 0.0,
        fail_at: int | None = None,
        transient: frozenset[str] = frozenset(),
        drift: bool = False,
        alone_fails: bool = False,
        starve_after: int | None = None,
        clock: "Clock | None" = None,
        revision: str | None = g.REVISION,
    ) -> None:
        self.fail_at = fail_at
        self.transient = set(transient)
        self.drift = drift
        self.alone_fails = alone_fails
        self.starve_after = starve_after
        self.clock = clock
        self.revision = revision
        self.capacity = capacity
        self.never_ends = never_ends
        self.on_call = on_call
        self.step_seconds = step_seconds
        self.blocks: weakref.WeakSet[Block] = weakref.WeakSet()
        self.calls = 0
        self.steps_after_stop = 0
        self.extra = 0

    def count(self, texts: Sequence[str]) -> list[int]:
        return [max(1, len(t) // 4) for t in texts]

    def generate(
        self,
        texts: Sequence[str],
        limit: int,
        stop: Callable[[], bool],
        force: bool = False,
    ) -> list[Any]:
        widest = max(self.count(texts))
        held = Block(len(texts) * (widest + limit))
        self.blocks.add(held)
        if sum(b.size for b in self.blocks) > self.capacity:
            raise MemoryError("CUDA out of memory (stand-in)")
        if self.starve_after is not None and self.calls >= self.starve_after:
            raise MemoryError("CUDA out of memory, the card taken (stand-in)")
        if self.alone_fails and len(texts) == 1 and not force:
            raise MemoryError("CUDA out of memory, alone (stand-in)")
        if len(texts) == 1 and texts[0] in self.transient:
            self.transient.discard(texts[0])
            raise MemoryError("CUDA out of memory, once (stand-in)")
        self.calls += 1
        if self.calls == self.fail_at:
            raise RuntimeError("late failure (stand-in)")
        self.extra = len(texts) * (widest + limit) * 1000
        if self.on_call:
            self.on_call(self.calls)
        steps = limit if force or any(t in self.never_ends for t in texts) else 12
        for _ in range(steps):
            if stop():
                self.steps_after_stop += 1
                break
            if self.step_seconds:
                time.sleep(self.step_seconds)
        if stop():
            raise g.Stopped
        mark = " -- in a batch" if self.drift and len(texts) > 1 else ""
        if self.clock:
            self.clock.now += 0.03 * steps + 0.0003 * len(texts) * widest
        return [
            g.Reply("x" * limit, limit, "length")
            if t in self.never_ends
            else g.Reply(f"```sql\nSELECT '{digest(t)}'{mark}\n```", 12, "eos")
            for t in texts
        ]

    def free_and_total(self) -> tuple[int, int]:
        return 5 * GIB, 12 * GIB

    def allocated(self) -> int:
        return 6 * GIB

    def peak(self) -> int:
        return 6 * GIB + self.extra

    def reset(self) -> None:
        self.extra = 0

    def describe(self) -> dict[str, Any]:
        return {"model_revision_loaded": self.revision, "device": "stand-in"}


def counting(created: list[str]) -> Callable[[str, str], StandIn]:
    def factory(model: str, revision: str) -> StandIn:
        created.append(model)
        return StandIn()

    return factory


def healthy() -> Any:
    return g.Health(64.0, 500.0)


def args(made: dict[str, Path], *more: str) -> list[str]:
    return [
        "--prompts",
        str(made["prompts"]),
        "--run-dir",
        str(made["run"]),
        "--slot-file",
        str(made["slot"]),
        *more,
    ]


def go(
    made: dict[str, Path],
    engine: StandIn,
    *more: str,
    health: Callable[[], Any] = healthy,
) -> int:
    code: int = g.run(args(made, *more), lambda m, r: engine, health, poll=0.01)
    return code


def replies(made: dict[str, Path]) -> list[dict[str, Any]]:
    path = made["run"] / "replies.jsonl"
    return (
        [json.loads(line) for line in path.read_text().splitlines()]
        if path.exists()
        else []
    )


def record(made: dict[str, Path]) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((made["run"] / "run.json").read_text())
    return loaded


def test_the_order_puts_whole_parts_in_the_plans_order() -> None:
    rows = json.loads((ROOT / "testsets" / "manifest.json").read_text())["rows"]
    turns = evening.order(rows)
    parts = list(dict.fromkeys(t.part for t in turns))
    assert parts == [p.name for p in evening.PARTS]
    assert Counter(t.part for t in turns) == {
        "known, no examples": 528,
        "unknown, no examples": 1006,
        "October, no examples": 500,
        "known, worked examples": 528,
        "unknown, worked examples": 1006,
        "known, BIRD's full template": 528,
    }
    database = {(r["set"], r["id"]): r["db"] for r in rows}
    first = [t for t in turns if t.part == "known, no examples"][: evening.BLOCK]
    assert len({database[(t.set, t.id)] for t in first}) == 3
    by_part = {p.name: [t.id for t in turns if t.part == p.name] for p in evening.PARTS}
    assert by_part["known, worked examples"] == by_part["known, no examples"]
    assert by_part["known, BIRD's full template"] == by_part["known, no examples"]
    assert by_part["unknown, worked examples"] == by_part["unknown, no examples"]
    assert turns == evening.order(list(reversed(rows)))


def test_a_whole_run_answers_every_prompt_once(made: dict[str, Path]) -> None:
    engine = StandIn()
    assert go(made, engine) == g.EXIT_DONE
    stored = replies(made)
    keys = [(r["form"], r["set"], r["id"]) for r in stored]
    assert len(keys) == len(set(keys)) == 70 * 3 + 170 * 2 + 40
    assert {r["finish"] for r in stored} == {"eos"}
    assert [r["part"] for r in stored] == sorted(
        (r["part"] for r in stored), key=[p.name for p in evening.PARTS].index
    )
    assert not made["slot"].exists()


@pytest.mark.parametrize("cut", [1, 2, 5, 9, 17, 30])
def test_a_stop_at_any_point_resumes_where_it_stopped(
    made: dict[str, Path], cut: int
) -> None:
    stop_file = made["run"] / "STOP"

    def stop_at(call: int) -> None:
        if call == cut:
            stop_file.parent.mkdir(parents=True, exist_ok=True)
            stop_file.write_text("stop")

    assert (
        go(made, StandIn(on_call=stop_at), "--stop-file", str(stop_file))
        == g.EXIT_STOPPED
    )
    before = replies(made)
    assert record(made)["sessions"][-1]["stop"] == "stop-file"
    stop_file.unlink()
    assert go(made, StandIn(), "--stop-file", str(stop_file)) == g.EXIT_DONE
    after = replies(made)
    assert after[: len(before)] == before
    keys = [(r["form"], r["set"], r["id"]) for r in after]
    assert len(keys) == len(set(keys)) == 70 * 3 + 170 * 2 + 40
    assert [s["stop"] for s in record(made)["sessions"]] == ["stop-file", "done"]


def test_a_torn_last_line_is_dropped_and_answered_again(made: dict[str, Path]) -> None:
    stop_file = made["run"] / "STOP"

    def stop_at(call: int) -> None:
        if call == 3:
            stop_file.write_text("stop")

    go(made, StandIn(on_call=stop_at), "--stop-file", str(stop_file))
    path = made["run"] / "replies.jsonl"
    whole = path.read_text()
    path.write_text(whole + '{"part": "known, no exam')
    stop_file.unlink()
    assert go(made, StandIn(), "--stop-file", str(stop_file)) == g.EXIT_DONE
    keys = [(r["form"], r["set"], r["id"]) for r in replies(made)]
    assert len(keys) == len(set(keys)) == 70 * 3 + 170 * 2 + 40


def test_a_batch_out_of_memory_is_halved_and_the_budget_lowered(
    made: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    engine = StandIn(capacity=3 * (60 + 64))
    assert go(made, engine, "--limit", "64") == g.EXIT_DONE
    stored = replies(made)
    assert len(stored) == 70 * 3 + 170 * 2 + 40
    assert "OUT OF MEMORY" in capsys.readouterr().out
    assert max(r["batch_rows"] for r in stored) < g.MAX_ROWS


def test_a_prompt_too_long_for_the_card_alone_is_counted_and_not_stored(
    made: dict[str, Path],
) -> None:
    engine = StandIn(capacity=40 + 64)
    assert go(made, engine, "--limit", "64") == g.EXIT_DONE
    stored = replies(made)
    missed = record(made)["sessions"][0]["out_of_memory_rows"]
    assert missed > 0 and {r["finish"] for r in stored} == {"eos"}
    assert len(stored) + missed == 70 * 3 + 170 * 2 + 40


def test_a_reply_that_never_ends_stops_at_the_limit(made: dict[str, Path]) -> None:
    engine = StandIn(never_ends=frozenset({"october 7"}))
    assert go(made, engine, "--limit", "50") == g.EXIT_DONE
    endless = [r for r in replies(made) if r["set"] == "minidev-2026" and r["id"] == 7]
    assert [(r["finish"], r["tokens_out"]) for r in endless] == [("length", 50)]


def test_a_busy_slot_file_means_no_start(made: dict[str, Path]) -> None:
    made["slot"].write_text("another job\n")
    created: list[str] = []
    factory = counting(created)

    assert g.run(args(made), factory, healthy, poll=0.01) == g.EXIT_BUSY
    assert created == [] and made["slot"].read_text() == "another job\n"


def test_a_slot_lost_mid_run_stops_it_and_is_not_removed(made: dict[str, Path]) -> None:
    def take_over(call: int) -> None:
        if call == 4:
            made["slot"].write_text("another job took the computer\n")

    assert go(made, StandIn(on_call=take_over)) == g.EXIT_ABORTED
    assert record(made)["sessions"][-1]["stop"] == "slot-lost"
    assert record(made)["sessions"][-1]["slot_released"] is False
    assert made["slot"].read_text() == "another job took the computer\n"


def test_a_prompt_whose_hash_is_not_in_the_manifest_is_refused(
    made: dict[str, Path],
) -> None:
    lines = made["prompts"].read_text().splitlines()
    changed = json.loads(lines[5])
    changed["text"] += " "
    lines[5] = json.dumps(changed)
    made["prompts"].write_text("\n".join(lines) + "\n")
    created: list[str] = []
    factory = counting(created)
    code = g.run(args(made), factory, healthy)
    assert code == g.EXIT_REFUSED
    assert created == [] and not made["slot"].exists() and not made["run"].exists()


def test_a_folder_started_with_other_settings_is_refused(made: dict[str, Path]) -> None:
    stop_file = made["run"] / "STOP"

    def stop_at(call: int) -> None:
        if call == 2:
            stop_file.write_text("stop")

    go(made, StandIn(on_call=stop_at), "--stop-file", str(stop_file))
    stop_file.unlink()
    assert (
        go(made, StandIn(), "--stop-file", str(stop_file), "--limit", "512")
        == g.EXIT_REFUSED
    )


def test_the_run_record_holds_what_the_results_need(made: dict[str, Path]) -> None:
    assert go(made, StandIn()) == g.EXIT_DONE
    data = record(made)
    assert data["settings"]["model"] == "ibm-granite/granite-4.1-3b"
    assert data["settings"]["revision"] == g.REVISION
    assert data["settings"]["answer_limit"] == 1280
    assert data["settings"]["manifest"] == g.sha256_file(made["manifest"])
    assert data["commit"] is None or len(data["commit"]) == 40
    session = data["sessions"][0]
    for key in (
        "start",
        "end",
        "seconds",
        "engine",
        "calibration",
        "forecast",
        "references",
        "lowest",
    ):
        assert key in session, key
    assert [m["minutes"] for m in session["forecast"]["marks"]] == [40, 90, 180]
    assert session["slot_released"] is True


def test_the_budget_comes_from_the_probe_at_the_longest_prompt(
    made: dict[str, Path],
) -> None:
    assert go(made, StandIn(), "--limit", "100") == g.EXIT_DONE
    calibration = record(made)["sessions"][0]["calibration"]
    longest = max(len(text_for(t)) // 4 for t in evening.order(made_rows()))
    per_token = 1000.0
    assert calibration["probe"]["tokens"] == longest
    assert calibration["bytes_per_token"] == per_token
    assert calibration["budget_tokens"] == int((5 * GIB - (1 << 30)) / per_token * 0.7)


def test_a_drive_too_full_for_the_load_means_no_load(made: dict[str, Path]) -> None:
    created: list[str] = []
    code = g.run(args(made), counting(created), lambda: g.Health(64.0, 41.5))
    assert code == g.EXIT_ABORTED and created == []
    assert record(made)["sessions"][0]["stop"] == "disk-before-load"
    assert not made["slot"].exists()


def test_an_end_time_too_near_stops_before_the_load(made: dict[str, Path]) -> None:
    created: list[str] = []
    code = g.run([*args(made), "--max-minutes", "5"], counting(created), healthy)
    assert code == g.EXIT_STOPPED and created == []
    assert record(made)["sessions"][0]["stop"] == "deadline"
    assert replies(made) == [] and not made["slot"].exists()


def test_the_stop_lands_within_seconds(made: dict[str, Path]) -> None:
    stop_file = made["run"] / "STOP"
    marks: dict[str, float] = {}

    def stop_at(call: int) -> None:
        if call == 2:
            marks["written"] = time.monotonic()
            stop_file.write_text("stop")

    engine = StandIn(on_call=stop_at, step_seconds=0.05)
    code = go(made, engine, "--stop-file", str(stop_file), "--limit", "8")
    assert code == g.EXIT_STOPPED
    assert time.monotonic() - marks["written"] < 2.0
    assert engine.steps_after_stop == 1


def test_low_memory_for_thirty_seconds_stops_but_a_dip_does_not(tmp_path: Path) -> None:
    slot = g.Slot(tmp_path / "busy")
    assert slot.take()
    moment = [0.0]
    memory = [1.0]
    guard = g.Guard(
        tmp_path / "STOP",
        slot,
        None,
        lambda: g.Health(memory[0], 500.0),
        clock=lambda: moment[0],
    )
    assert guard.check() is None
    moment[0] = 20.0
    memory[0] = 8.0
    assert guard.check() is None
    memory[0] = 1.0
    moment[0] = 25.0
    assert guard.check() is None
    moment[0] = 56.0
    assert guard.check() == "memory"
    assert slot.release() and not (tmp_path / "busy").exists()


def test_the_forecast_says_how_far_each_mark_gets() -> None:
    prompts = [
        g.Prompt("a", "no examples", "s", i, i // 4, i, "h", "t", "r", tokens=10)
        for i in range(8)
    ] + [
        g.Prompt("b", "no examples", "s", i, 0, i, "h", "t", "r", tokens=10)
        for i in range(8, 12)
    ]
    timing = g.Timing(
        [(40.0, 10.0, 1800.0), (80.0, 10.0, 3600.0), (40.0, 20.0, 1800.0)]
    )
    found = g.forecast(prompts, set(), timing, budget=4 * (10 + 1), limit=1, spent=0.0)
    assert found["total"] == {"a": 8, "b": 4}
    assert [m["answered"] for m in found["marks"]] == [
        {"a": 4, "b": 0},
        {"a": 8, "b": 4},
        {"a": 8, "b": 4},
    ]
    assert found["all_by_minutes"] == 90.0


def test_a_block_is_packed_by_length_under_the_budget() -> None:
    sizes = [500, 100, 300, 100, 2000]
    block = [
        g.Prompt("a", "no examples", "s", i, 0, i, "h", "t", "r", tokens=n)
        for i, n in enumerate(sizes)
    ]
    packed = g.batches(block, budget=2 * (500 + g.ROOM), limit=1024)
    assert [[p.tokens for p in b] for b in packed] == [[100, 100], [300, 500], [2000]]
    many = [
        g.Prompt("a", "no examples", "s", i, 0, i, "h", "t", "r", tokens=1)
        for i in range(20)
    ]
    assert [len(b) for b in g.batches(many, budget=10**9, limit=1024)] == [
        g.MAX_ROWS,
        4,
    ]


def test_a_run_folder_inside_the_repository_is_refused(made: dict[str, Path]) -> None:
    inside = ["--run-dir", str(ROOT / "runs-made")]
    code = g.run([*args(made)[:2], *inside, *args(made)[4:]], counting([]), healthy)
    assert code == g.EXIT_REFUSED and not (ROOT / "runs-made").exists()


def test_the_runbook_names_only_flags_and_exit_codes_the_script_has() -> None:
    text = (ROOT / "docs" / "runbook-evening.md").read_text("utf-8")
    lines = [
        line for line in text.splitlines() if "generate.py" in line or "end-by" in line
    ]
    flags = set(re.findall(r"(--[a-z-]+)", "\n".join(lines)))
    parsed = g.parse(["--prompts", "p", "--run-dir", "r", "--slot-file", "s"])
    known = {"--" + name.replace("_", "-") for name in vars(parsed)}
    assert flags and flags <= known, flags - known
    codes = {int(c) for c in re.findall(r"^  - (\d+):", text, re.M)}
    assert codes == {
        g.EXIT_DONE,
        g.EXIT_BUSY,
        g.EXIT_STOPPED,
        g.EXIT_ABORTED,
        g.EXIT_REFUSED,
        1,
    }
    assert f"`{g.REVISION}`" in text
    assert f"`{g.sha256_file(ROOT / 'training' / 'generate.py')}`" in text


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    real = g.time
    monkeypatch.setattr(
        g,
        "time",
        SimpleNamespace(
            monotonic=fake.monotonic,
            time=real.time,
            time_ns=real.time_ns,
            sleep=real.sleep,
        ),
    )
    return fake


def budgets(text: str) -> list[int]:
    return [int(b) for b in re.findall(r"PROGRESS .*, budget (\d+)", text)]


def test_replies_that_run_to_the_limit_do_not_shrink_the_budget(
    made: dict[str, Path], clock: Clock, capsys: pytest.CaptureFixture[str]
) -> None:
    runaway = frozenset(
        text_for(t) for t in evening.order(made_rows()) if t.id % 33 == 5
    )
    engine = StandIn(never_ends=runaway, clock=clock)
    assert go(made, engine, "--limit", "200") == g.EXIT_DONE
    out = capsys.readouterr().out
    calibrated = record(made)["sessions"][0]["calibration"]["budget_tokens"]
    assert "SLOW" not in out and set(budgets(out)) == {calibrated}
    assert sum(r["finish"] == "length" for r in replies(made)) > 10


def test_a_slow_batch_halves_the_budget_and_it_grows_back(
    made: dict[str, Path], clock: Clock, capsys: pytest.CaptureFixture[str]
) -> None:
    def slow(call: int) -> None:
        if call == 36:
            clock.now += 60.0

    engine = StandIn(on_call=slow, clock=clock, capacity=10**12)
    assert go(made, engine, "--limit", "64") == g.EXIT_DONE
    out = capsys.readouterr().out
    calibrated = record(made)["sessions"][0]["calibration"]["budget_tokens"]
    assert out.count("SLOW batch") == 1
    assert min(budgets(out)) == calibrated // 2 and budgets(out)[-1] > calibrated // 2


def test_the_budget_never_falls_below_one_prompt_and_grows_back_after_calm() -> None:
    prompt = g.Prompt("a", "no examples", "s", 0, 0, 0, "h", "t", "r", tokens=5000)
    budget = g.Budget(18000, 18000)
    budget.shrink(10, [prompt])
    assert budget.tokens == 5000 + g.ROOM
    for _ in range(g.GROW_AFTER):
        budget.settle()
    assert budget.tokens == int((5000 + g.ROOM) * g.GROWTH)
    for _ in range(g.GROW_AFTER * 20):
        budget.settle()
    assert budget.tokens == 18000


def test_a_one_row_out_of_memory_is_tried_once_more(made: dict[str, Path]) -> None:
    once = frozenset({"october 7"})
    engine = StandIn(transient=once, capacity=40 + 64)
    assert go(made, engine, "--limit", "64") == g.EXIT_DONE
    seven = [r for r in replies(made) if r["set"] == "minidev-2026" and r["id"] == 7]
    assert [r["finish"] for r in seven] == ["eos"]


def test_a_late_error_ends_as_a_named_stop(made: dict[str, Path]) -> None:
    code = go(made, StandIn(fail_at=4))
    session = record(made)["sessions"][0]
    assert code == g.EXIT_ABORTED
    assert session["stop"] == "error: RuntimeError: late failure (stand-in)"
    assert session["slot_released"] is True and len(replies(made)) > 0


def test_a_load_error_ends_as_a_named_stop(made: dict[str, Path]) -> None:
    def broken(model: str, revision: str) -> StandIn:
        raise OSError("no cached files for the model")

    code = g.run(args(made), broken, healthy, poll=0.01)
    session = record(made)["sessions"][0]
    assert code == g.EXIT_ABORTED
    assert session["stop"] == "error: OSError: no cached files for the model"
    assert not made["slot"].exists()


@pytest.mark.parametrize("loaded", ["0" * 40, None])
def test_a_loaded_revision_that_is_not_the_pinned_one_is_refused(
    made: dict[str, Path], loaded: str | None
) -> None:
    assert go(made, StandIn(revision=loaded)) == g.EXIT_REFUSED
    assert record(made)["sessions"][0]["stop"] == "wrong-revision"


def test_one_unreadable_read_of_the_slot_is_not_a_loss(tmp_path: Path) -> None:
    slot = g.Slot(tmp_path / "busy")
    assert slot.take()
    reads = iter([None, slot.line, None, None])
    real = slot.first_line
    slot.first_line = lambda: next(reads, real())
    guard = g.Guard(tmp_path / "STOP", slot, None, healthy)
    assert guard.check() is None
    assert guard.check() is None
    assert guard.check() is None
    assert guard.check() == "slot-lost"


def test_the_slot_and_the_record_survive_a_file_held_open(
    made: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(g, "RETRY_SECONDS", 0.0)
    held = {"unlink": 2, "replace": 2}
    real_unlink, real_replace = Path.unlink, Path.replace

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self == made["slot"] and held["unlink"]:
            held["unlink"] -= 1
            raise PermissionError("held open (stand-in)")
        real_unlink(self, missing_ok=missing_ok)

    def replace(self: Path, target: Any) -> Path:
        if self.name == "run.tmp" and held["replace"]:
            held["replace"] -= 1
            raise PermissionError("held open (stand-in)")
        return real_replace(self, target)

    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(Path, "replace", replace)
    assert go(made, StandIn()) == g.EXIT_DONE
    assert record(made)["sessions"][0]["slot_released"] is True
    assert not made["slot"].exists()


def test_a_file_held_open_for_good_is_reported_and_nothing_is_lost(
    made: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(g, "RETRY_SECONDS", 0.0)
    real_unlink, real_replace = Path.unlink, Path.replace

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self == made["slot"]:
            raise PermissionError("held open (stand-in)")
        real_unlink(self, missing_ok=missing_ok)

    def replace(self: Path, target: Any) -> Path:
        if self.name == "run.tmp" and record_path_exists(made):
            raise PermissionError("held open (stand-in)")
        return real_replace(self, target)

    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(Path, "replace", replace)
    assert go(made, StandIn()) == g.EXIT_DONE
    out = capsys.readouterr().out
    assert "SLOT FILE NOT REMOVED" in out and "RUN RECORD NOT SAVED" in out
    aside = sorted(made["run"].glob("run-unsaved-*.json"))
    assert aside and json.loads(aside[-1].read_text())["sessions"][0]["stop"] == "done"
    assert len(replies(made)) == 70 * 3 + 170 * 2 + 40


def record_path_exists(made: dict[str, Path]) -> bool:
    return (made["run"] / "run.json").exists()


def test_repair_reads_a_bom_keeps_good_lines_and_a_copy(tmp_path: Path) -> None:
    lines = [json.dumps({"form": "f", "set": "s", "id": i}) for i in range(5)]
    lines[2] = '{"form": "f", "se'
    path = tmp_path / "replies.jsonl"
    path.write_bytes(b"\xef\xbb\xbf" + "\n".join(lines).encode() + b"\n")
    store = g.Store(path)
    assert [r["id"] for r in store.records] == [0, 1, 3, 4]
    assert store.repaired is not None and store.repaired["dropped"] == 1
    assert (tmp_path / store.repaired["copy"]).read_bytes().startswith(b"\xef\xbb\xbf")


def test_stop_txt_stops_the_run_as_stop_does(made: dict[str, Path]) -> None:
    stop_file = made["run"] / "STOP"

    def stop_at(call: int) -> None:
        if call == 3:
            stop_file.with_name("STOP.txt").write_text("")

    code = go(made, StandIn(on_call=stop_at), "--stop-file", str(stop_file))
    assert code == g.EXIT_STOPPED and record(made)["sessions"][0]["stop"] == "stop-file"


@pytest.mark.parametrize(("drift", "differ"), [(False, 0), (True, 20)])
def test_twenty_prompts_are_answered_alone_and_compared(
    made: dict[str, Path], drift: bool, differ: int
) -> None:
    assert go(made, StandIn(drift=drift)) == g.EXIT_DONE
    found = record(made)["alone"]
    assert (found["compared"], found["differ"]) == (20, differ)
    assert len((made["run"] / "alone.jsonl").read_text().splitlines()) == 20


def test_the_manifest_hash_is_the_same_from_either_line_ending(tmp_path: Path) -> None:
    (tmp_path / "lf").write_bytes(b'{"a": 1,\n "b": 2}\n')
    (tmp_path / "crlf").write_bytes(b'{"a": 1,\r\n "b": 2}\r\n')
    assert g.sha256_file(tmp_path / "lf") == g.sha256_file(tmp_path / "crlf")


def test_the_drive_floor_lets_a_load_start_at_forty_two_gigabytes(
    made: dict[str, Path],
) -> None:
    assert g.DRIVE_FLOOR_GB + g.LOAD_DROP_GB == 41.6
    assert go(made, StandIn(), health=lambda: g.Health(64.0, 41.7)) == g.EXIT_DONE


def test_an_out_of_memory_in_the_alone_check_does_not_end_the_run(
    made: dict[str, Path],
) -> None:
    assert go(made, StandIn(alone_fails=True)) == g.EXIT_DONE
    found = record(made)["alone"]
    assert found["compared"] == 0 and found["out_of_memory"] == 20


def test_the_halves_run_after_the_failed_batch_has_let_go_of_its_memory() -> None:
    prompts = [
        g.Prompt("a", "no examples", "s", i, 0, i, "h", f"t{i}" * 20, "r", tokens=10)
        for i in range(4)
    ]
    engine = StandIn(capacity=2 * (10 + 64) + 10)
    pairs, failed = g.attempt(engine, prompts, 64, lambda: False)
    assert [r.finish for _, r, _, _ in pairs] == ["eos"] * 4
    assert failed == 4 * (10 + 64)


def test_a_batch_with_no_row_answered_ends_the_run_as_out_of_memory(
    made: dict[str, Path],
) -> None:
    assert go(made, StandIn(starve_after=4)) == g.EXIT_ABORTED
    session = record(made)["sessions"][0]
    assert session["stop"] == "out-of-memory" and session["out_of_memory_rows"] > 0
    assert {r["finish"] for r in replies(made)} == {"eos"}


def test_a_drive_low_for_thirty_seconds_stops_but_a_dip_does_not(
    tmp_path: Path,
) -> None:
    slot = g.Slot(tmp_path / "busy")
    assert slot.take()
    moment = [0.0]
    drive = [20.0]
    guard = g.Guard(
        tmp_path / "STOP",
        slot,
        None,
        lambda: g.Health(64.0, drive[0]),
        clock=lambda: moment[0],
    )
    assert guard.check() is None
    moment[0] = 20.0
    drive[0] = 40.0
    assert guard.check() is None
    drive[0] = 20.0
    moment[0] = 25.0
    assert guard.check() is None
    moment[0] = 56.0
    assert guard.check() == "disk"


def test_the_append_waits_for_a_file_held_open(
    made: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(g, "RETRY_SECONDS", 0.0)
    held = [2]
    real_open = Path.open

    def opening(self: Path, mode: str = "r", *rest: Any, **named: Any) -> Any:
        if self.name == "replies.jsonl" and mode == "a" and held[0]:
            held[0] -= 1
            raise PermissionError("held open (stand-in)")
        return real_open(self, mode, *rest, **named)

    monkeypatch.setattr(Path, "open", opening)
    assert go(made, StandIn()) == g.EXIT_DONE
    assert len(replies(made)) == 70 * 3 + 170 * 2 + 40


def test_an_end_time_that_is_not_hh_mm_is_refused_before_the_slot(
    made: dict[str, Path],
) -> None:
    created: list[str] = []
    code = g.run([*args(made), "--end-by", "17h15"], counting(created), healthy)
    assert code == g.EXIT_REFUSED and created == [] and not made["slot"].exists()


class Ids:
    device = "cpu"

    def __init__(self, rows: list[list[int]]) -> None:
        self.rows = rows
        self.shape = (len(rows), len(rows[0]))

    def __getitem__(self, key: tuple[slice, slice]) -> "Ids":
        return Ids([row[key[1]] for row in self.rows])

    def tolist(self) -> list[list[int]]:
        return self.rows


class Encoded(dict[str, Any]):
    def to(self, device: str) -> "Encoded":
        return self


class FakeTokenizer:
    padding_side = "right"
    eos_token_id = 9
    pad_token_id = 0

    def __call__(self, texts: list[str], **named: Any) -> Any:
        rows = [[1] * len(t.split()) for t in texts]
        if named.get("return_tensors") is None:
            return {"input_ids": rows}
        width = max(len(r) for r in rows)
        padded = [
            [0] * (width - len(r)) + r
            if self.padding_side == "left"
            else r + [0] * (width - len(r))
            for r in rows
        ]
        return Encoded(input_ids=Ids(padded), attention_mask=None)

    def decode(self, ids: list[int], skip_special_tokens: bool) -> str:
        return " ".join(str(i) for i in ids)


class FakeModel:
    def __init__(self, outputs: list[list[int]]) -> None:
        self.outputs = outputs
        self.called: dict[str, Any] = {}

    def eval(self) -> "FakeModel":
        return self

    def generate(self, **named: Any) -> Ids:
        self.called = named
        given = named["input_ids"].rows
        return Ids([p + o for p, o in zip(given, self.outputs, strict=True)])


@pytest.fixture
def card(monkeypatch: pytest.MonkeyPatch) -> Any:
    model = FakeModel([[5, 6, 9, 0, 0], [5, 6, 7, 8, 8]])
    tokenizer = FakeTokenizer()
    cuda = SimpleNamespace(set_per_process_memory_fraction=lambda fraction: None)
    torch = SimpleNamespace(
        bfloat16="bf16",
        bool="bool",
        OutOfMemoryError=MemoryError,
        cuda=cuda,
        inference_mode=contextlib.nullcontext,
        full=lambda shape, value, **named: [value] * shape[0],
    )
    transformers = SimpleNamespace(
        AutoTokenizer=SimpleNamespace(from_pretrained=lambda *a, **k: tokenizer),
        AutoModelForCausalLM=SimpleNamespace(from_pretrained=lambda *a, **k: model),
        StoppingCriteria=object,
        StoppingCriteriaList=list,
    )
    path = f"/cache/snapshots/{g.REVISION}/config.json"
    hub = SimpleNamespace(try_to_load_from_cache=lambda *a, **k: path)
    for name, module in (
        ("torch", torch),
        ("transformers", transformers),
        ("huggingface_hub", hub),
    ):
        monkeypatch.setitem(sys.modules, name, module)
    return g.Card("model", g.REVISION)


def test_the_card_pads_left_decodes_greedily_and_labels_each_reply(card: Any) -> None:
    replies = card.generate(["a b c", "d"], 5, lambda: False)
    called = card.model.called
    assert card.tokenizer.padding_side == "left"
    assert called["input_ids"].rows == [[1, 1, 1], [0, 0, 1]]
    assert (called["do_sample"], called["num_beams"], called["temperature"]) == (
        False,
        1,
        None,
    )
    assert called["max_new_tokens"] == 5
    assert replies == [g.Reply("5 6", 3, "eos"), g.Reply("5 6 7 8 8", 5, "length")]
    assert card.revision == g.REVISION


def test_no_batch_crosses_a_block(made: dict[str, Path]) -> None:
    where = {text_for(t): (t.part, t.block) for t in evening.order(made_rows())}
    calls: list[set[tuple[str, int]]] = []

    class Watching(StandIn):
        def generate(self, texts: Sequence[str], *rest: Any, **named: Any) -> list[Any]:
            if not named.get("force"):
                calls.append({where[t] for t in texts})
            return super().generate(texts, *rest, **named)

    assert go(made, Watching()) == g.EXIT_DONE
    assert calls and all(len(c) == 1 for c in calls)


class Noting(StandIn):
    def __init__(self, clock: Clock) -> None:
        super().__init__(clock=clock, capacity=10**12)
        self.asked: list[Any] = []

    def count(self, texts: Sequence[str]) -> list[int]:
        self.asked.append(["count", [digest(t) for t in texts]])
        return super().count(texts)

    def generate(
        self,
        texts: Sequence[str],
        limit: int,
        stop: Callable[[], bool],
        force: bool = False,
    ) -> list[Any]:
        self.asked.append(["generate", [digest(t) for t in texts], limit, force])
        return super().generate(texts, limit, stop, force)

    def free_and_total(self) -> tuple[int, int]:
        return g.RESERVE_BYTES + 24_945_000, 12 * GIB


def test_the_first_runs_prompts_are_asked_and_stored_as_they_were(
    tmp_path: Path, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(g.os, "fsync", lambda handle: None)
    data = fetch.data_root()
    fetch.fetch_small(data)
    prompts = tmp_path / "prompts.jsonl"
    rows = json.loads(g.MANIFEST.read_text("utf-8"))["rows"]
    assert evening.write(data, rows, prompts) == 4096
    assert g.sha256_file(prompts) == FIRST_RUN_PROMPTS
    run = {"prompts": prompts, "run": tmp_path / "run", "slot": tmp_path / "busy"}
    engine = Noting(clock)
    assert go(run, engine) == g.EXIT_DONE
    calibrated = record(run)["sessions"][0]["calibration"]["budget_tokens"]
    assert calibrated == FIRST_RUN_BUDGET
    stored = replies(run)
    assert all(list(r) == FIRST_RUN_FIELDS for r in stored) and len(stored) == 4096
    timeless = [{k: v for k, v in r.items() if k != "time"} for r in stored]
    assert digest(json.dumps(engine.asked)) == FIRST_RUN_ASKED
    assert digest(json.dumps(timeless)) == FIRST_RUN_STORED


def test_the_model_gets_the_arguments_of_the_first_run(card: Any) -> None:
    card.generate(["a b c", "d"], 5, lambda: False)
    given = card.model.called
    given.pop("input_ids")
    given.pop("stopping_criteria")
    assert given == {
        "attention_mask": None,
        "max_new_tokens": 5,
        "min_new_tokens": None,
        "do_sample": False,
        "num_beams": 1,
        "temperature": None,
        "top_p": None,
        "top_k": None,
        "pad_token_id": 0,
        "eos_token_id": 9,
    }


def test_the_gates_prompts_run_alone_and_every_reference_is_counted_once(
    made: dict[str, Path],
) -> None:
    turns = evening.order(made_rows(), evening.GATE)
    with made["prompts"].open("w") as handle:
        for turn in turns:
            line = {
                **turn.__dict__,
                "text": text_for(turn),
                "reference": "SELECT " + "1" * (4 * turn.id + 1),
            }
            handle.write(json.dumps(line) + "\n")
    assert go(made, StandIn()) == g.EXIT_DONE
    assert [r["form"] for r in replies(made)] == ["table lines"] * 70
    assert {r["id"] for r in replies(made)} == set(range(70))
    longest = len("SELECT " + "1" * (4 * 69 + 1)) // 4
    session = record(made)["sessions"][0]
    assert session["references"] == {"max_tokens": longest, "over_limit": 0}


def test_an_empty_prompts_file_is_refused_before_the_slot_and_the_load(
    made: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    made["prompts"].write_text("")
    created: list[str] = []
    assert g.run(args(made), counting(created), healthy) == g.EXIT_REFUSED
    assert created == [] and not made["slot"].exists() and not made["run"].exists()
    assert "REFUSED the prompts file holds no prompt" in capsys.readouterr().out


def test_a_first_run_folder_refuses_the_gates_prompts(
    made: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    assert go(made, StandIn()) == g.EXIT_DONE
    before = replies(made)
    with made["prompts"].open("w") as handle:
        for turn in evening.order(made_rows(), evening.GATE):
            line = {**turn.__dict__, "text": text_for(turn), "reference": "SELECT 1"}
            handle.write(json.dumps(line) + "\n")
    created: list[str] = []
    assert g.run(args(made), counting(created), healthy) == g.EXIT_REFUSED
    assert "REFUSED this run folder was started with other settings" in (
        capsys.readouterr().out
    )
    assert created == [] and replies(made) == before


def test_a_batch_that_would_pass_the_end_time_is_not_started(
    made: dict[str, Path], clock: Clock
) -> None:
    def an_hour(call: int) -> None:
        clock.now += 3600.0

    engine = StandIn(on_call=an_hour, clock=clock)
    assert go(made, engine, "--max-minutes", "30") == g.EXIT_STOPPED
    assert record(made)["sessions"][0]["stop"] == "deadline"
    probe, batches = 1, 3
    assert engine.calls == probe + batches and 0 < len(replies(made)) < 590
