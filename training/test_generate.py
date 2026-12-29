import hashlib
import importlib.util
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from bantam_data import evening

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
                    {"prompt_full_template": digest("full " + text)}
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


class StandIn:
    out_of_memory: type[BaseException] = MemoryError

    def __init__(
        self,
        capacity: int = 10**9,
        never_ends: frozenset[str] = frozenset(),
        on_call: Callable[[int], None] | None = None,
        step_seconds: float = 0.0,
    ) -> None:
        self.capacity = capacity
        self.never_ends = never_ends
        self.on_call = on_call
        self.step_seconds = step_seconds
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
        if len(texts) * (widest + limit) > self.capacity:
            raise MemoryError("CUDA out of memory (stand-in)")
        self.calls += 1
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
        return [
            g.Reply("x" * limit, limit, "length")
            if t in self.never_ends
            else g.Reply(f"```sql\nSELECT '{digest(t)}'\n```", 12, "eos")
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
        return {"model_revision_loaded": g.REVISION, "device": "stand-in"}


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
    assert max(r["batch_rows"] for r in stored[-100:]) <= 3


def test_a_prompt_too_long_for_the_card_alone_is_stored_as_out_of_memory(
    made: dict[str, Path],
) -> None:
    engine = StandIn(capacity=40 + 64)
    assert go(made, engine, "--limit", "64") == g.EXIT_DONE
    finishes = Counter(r["finish"] for r in replies(made))
    assert finishes["out_of_memory"] > 0 and finishes["eos"] > 0
    assert sum(finishes.values()) == 70 * 3 + 170 * 2 + 40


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
    assert data["settings"]["answer_limit"] == 1024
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
    code = g.run(args(made), counting(created), lambda: g.Health(64.0, 60.0))
    assert code == g.EXIT_ABORTED and created == []
    assert record(made)["sessions"][0]["stop"] == "disk-before-load"
    assert not made["slot"].exists()


def test_the_deadline_stops_before_a_batch_starts(made: dict[str, Path]) -> None:
    assert go(made, StandIn(), "--max-minutes", "0.5") == g.EXIT_STOPPED
    assert record(made)["sessions"][0]["stop"] == "deadline"
    assert replies(made) == []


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
    }
    assert f"`{g.REVISION}`" in text
