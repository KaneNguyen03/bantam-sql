import collections
import dataclasses
import datetime as dt
import json
import types
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from bantam_data import evening
from bantam_data.fetch import data_root, fetch_small
from bantam_eval import audit, baseline, cost, frontier, gate, vendors, words
from bantam_eval.execute import Limits, Result

FIXTURES = Path(__file__).parent / "fixtures" / "vendors"
PILOT = Path(frontier.__file__).with_name("settings") / "haiku-5.5.json"
ASTRA = FIXTURES / "astra.json"
EXAMPLES = FIXTURES / "haiku-examples.json"
SOURCE = Path(frontier.__file__).read_text("utf-8")
SMALL = 20
MANY_CALLS = 2_000
PAGE = {"anthropic": 1_000, "openai": 100}
START = dt.datetime(2026, 12, 30, 9, 0, tzinfo=dt.UTC)
SHAPES: dict[str, dict[str, Any]] = {
    name: json.loads((FIXTURES / f"{name}.json").read_text("utf-8"))["answers"]
    for name in ("anthropic", "openai")
}


class KilledError(BaseException):
    pass


@dataclass
class Clock:
    at: dt.datetime = START

    def now(self) -> dt.datetime:
        return self.at

    def sleep(self, seconds: float) -> None:
        self.at += dt.timedelta(seconds=seconds)


@dataclass
class MadeVendor:
    name: str
    clock: Clock
    shapes: dict[int, list[str]] = field(default_factory=dict)
    lose_after: int = 0
    lose_before: int = 0
    reject: int = 0
    fail_check: int = 0
    hide_list: bool = False
    list_after: float = 0.0
    slow_clock: float = 0.0
    leave_out: int = 0
    calls: int = 0
    asked: collections.Counter[int] = field(default_factory=collections.Counter)
    billed: collections.Counter[int] = field(default_factory=collections.Counter)
    files: dict[str, bytes] = field(default_factory=dict)
    batches: dict[str, dict[str, Any]] = field(default_factory=dict)

    def line(self, request: dict[str, Any]) -> bytes:
        custom_id = request["custom_id"]
        question = int(custom_id.rpartition("-")[2])
        turn = self.asked[question]
        self.asked[question] += 1
        planned = self.shapes.get(question, [])
        shape = planned[turn] if turn < len(planned) else "answered"
        recorded = SHAPES[self.name][shape]
        self.billed[question] += recorded["usage"][0] > 0
        text = json.dumps(recorded["line"]).replace('"ID"', json.dumps(custom_id))
        return text.replace("NUMBER", f"{question}, {turn}").encode()

    def foreign(self, name: str, size: int, sent: dt.datetime) -> None:
        self.batches[name] = {
            "id": name,
            "made": sent,
            "seen_from": min(sent, START),
            "metadata": None,
            "request_counts": {"processing": size, "succeeded": 0},
            "looks": 0,
        }
        line = json.dumps(SHAPES[self.name]["answered"]["line"])
        ids = (json.dumps(f"another-run-{i}") for i in range(size))
        self.files[name] = "\n".join(line.replace('"ID"', i) for i in ids).encode()

    def create(self, requests: list[dict[str, Any]], metadata: object) -> bytes:
        if self.reject:
            raise vendors.RejectedError(self.reject, "made")
        if self.lose_before:
            self.lose_before -= 1
            raise vendors.LostError("made")
        name = f"batch_{len(self.batches) + 1}"
        self.batches[name] = {
            "id": name,
            "made": self.clock.now() - dt.timedelta(seconds=self.slow_clock),
            "seen_from": self.clock.now() + dt.timedelta(seconds=self.list_after),
            "metadata": metadata,
            "request_counts": {"processing": len(requests), "succeeded": 0},
            "looks": 0,
        }
        if self.fail_check:
            self.fail_check -= 1
            self.batches[name]["failed"] = True
            return self.said(self.batches[name])
        done = [self.line(r) for r in reversed(requests)]
        self.files[name] = b"\n".join(done[self.leave_out :]) + b"\n"
        if self.lose_after:
            self.lose_after -= 1
            raise vendors.LostError("made")
        return self.said(self.batches[name])

    def said(self, batch: dict[str, Any]) -> bytes:
        told = {k: v for k, v in batch.items() if k not in ("made", "seen_from")}
        unix = self.name == "openai"
        made = int(batch["made"].timestamp()) if unix else batch["made"].isoformat()
        return json.dumps({**told, "created_at": made}).encode()

    def __call__(self, method: str, path: str, body: bytes | None, kind: str) -> bytes:
        self.calls += 1
        assert self.calls < MANY_CALLS, "the runner goes round and round"
        parts = path.partition("?")[0].strip("/").split("/")
        if method == "POST" and parts[-1] == "files":
            assert body is not None
            sent = body.split(b"application/jsonl\r\n\r\n")[1]
            self.files["sent"] = sent.rpartition(b"\r\n--")[0]
            return b'{"id": "sent"}'
        if method == "POST":
            asked = json.loads(body or b"")
            if self.name == "openai":
                requests = vendors.lines(self.files[asked["input_file_id"]])
                return self.create(requests, asked["metadata"])
            return self.create(asked["requests"], None)
        if parts[-1] == "batches" and self.hide_list:
            raise vendors.LostError("made")
        if parts[-1] == "batches":
            seen = [
                b for b in self.batches.values() if b["seen_from"] <= self.clock.now()
            ]
            seen.sort(key=lambda b: b["made"], reverse=True)
            asked_for = int(path.partition("limit=")[2])
            assert asked_for <= PAGE[self.name]
            page = [json.loads(self.said(b)) for b in seen[:asked_for]]
            more = len(seen) > asked_for
            return json.dumps({"data": page, "has_more": more}).encode()
        if parts[-1] in ("results", "content"):
            return self.files[parts[-2]]
        batch = self.batches[parts[-1]]
        batch["looks"] += 1
        ended = batch["looks"] > 1
        state = {
            "processing_status": "ended" if ended else "in_progress",
            "status": "completed" if ended else "in_progress",
            "output_file_id": parts[-1] if ended else None,
            "error_file_id": None,
        }
        if batch.get("failed"):
            state["status"] = "failed"
        return self.said({**batch, **state})


@pytest.fixture(scope="module", autouse=True)
def small(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    fetch_small(data_root())
    whole = json.loads(frontier.MANIFEST.read_text("utf-8"))["rows"]
    part = vendors.settings_of(PILOT).part
    first = {t.id for t in evening.order(whole, (part,))[:SMALL]}
    rows = [r for r in whole if r["set"] == part.set and r["id"] in first]
    path = tmp_path_factory.mktemp("small") / "manifest.json"
    path.write_text(json.dumps({"rows": rows}), "utf-8")
    with pytest.MonkeyPatch.context() as patch:
        for module in (frontier, audit, baseline):
            patch.setattr(module, "MANIFEST", path)
        yield


@pytest.fixture(scope="module")
def asked(small: None) -> dict[Path, list[frontier.Question]]:
    return {
        path: frontier.questions(data_root(), vendors.settings_of(path))
        for path in (PILOT, ASTRA, EXAMPLES)
    }


def runner(
    folder: Path,
    vendor: Callable[..., bytes],
    clock: Clock,
    questions: list[frontier.Question],
    path: Path = PILOT,
    limit: float = 100.0,
    module: Any = frontier,
) -> Any:
    settings = vendors.settings_of(path)
    return module.Runner(
        folder, settings, questions, vendor, limit, "made", clock.now, clock.sleep
    )


def finished(
    folder: Path,
    vendor: MadeVendor,
    questions: list[frontier.Question],
    path: Path = PILOT,
    module: Any = frontier,
    limit: float = 100.0,
) -> dict[str, Any]:
    made = runner(folder, vendor, vendor.clock, questions, path, limit, module)
    made.go()
    record: dict[str, Any] = made.finish()
    return record


Asked = dict[Path, list[frontier.Question]]
MIXED = ("thought", "cut", "refused half way", "no query", "error", "expired")


def mixed(questions: list[frontier.Question]) -> dict[int, list[str]]:
    return {q.id: [shape] for q, shape in zip(questions, MIXED, strict=False)}


@pytest.mark.parametrize("path", [PILOT, ASTRA], ids=["anthropic", "openai"])
def test_a_run_asks_each_question_until_one_answer_and_no_more(
    path: Path, asked: Asked, tmp_path: Path
) -> None:
    questions = asked[path]
    name = vendors.settings_of(path).vendor
    vendor = MadeVendor(name, Clock(), mixed(questions))
    record = finished(tmp_path, vendor, questions, path)
    assert audit.findings(tmp_path, vendors.settings_of(path)) == []
    assert vendor.billed == collections.Counter(q.id for q in questions)
    again = {
        q.id for q, shape in zip(questions, MIXED, strict=False) if shape[0] == "e"
    }
    assert {i for i, n in vendor.asked.items() if n == 2} == again
    assert record["outcomes"] == {
        "answered": 18,
        "cut": 1,
        "refused": 1,
        "vendor error": 2,
    }
    assert record["thinking"] == {"setting": "as shipped", "answers": 2}
    replies = {r["id"]: r for r in baseline.stored_replies(tmp_path)}
    texts = [replies[q.id]["text"] for q in questions]
    assert texts[2] == ""
    assert [replies[q.id]["finish"] for q in questions[:4]] == [
        "eos",
        "length",
        "refused",
        "eos",
    ]
    assert texts[4] == f"```sql\nSELECT {questions[4].id}, 1\n```"
    assert texts[6] == f"```sql\nSELECT {questions[6].id}, 0\n```"
    used = [SHAPES[name][s]["usd"] for s in MIXED[:4]]
    paid = sum(used) + 16 * SHAPES[name]["answered"]["usd"]
    assert record["cost_usd"]["paid"] == pytest.approx(paid)
    assert record["cost_usd"]["per_thousand_batch"] == pytest.approx(50 * paid)
    assert record["cost_usd"]["per_thousand_standard"] == pytest.approx(100 * paid)
    most = record["cost_usd"]["estimate"]["most"]
    assert paid < most


def test_the_pilots_settings_are_the_plans(asked: Asked, tmp_path: Path) -> None:
    settings = vendors.settings_of(PILOT)
    assert settings.sha256 == (
        "5a78be1866e191ff253c332b15bb08b4829490dd36e17a0a8a1a5fc04d580f0f"
    )
    vendor = MadeVendor("anthropic", Clock())
    record = finished(tmp_path, vendor, asked[PILOT])
    replies = baseline.stored_replies(tmp_path)
    rows = [{"id": r["id"], "prompt": r["prompt_user"]} for r in replies]
    run = {"set": settings.set, "request": record["settings"]["request"], "rows": rows}
    assert len(rows) == SMALL
    words.check_request(run, baseline.manifest_rows())
    sent = vendors.lines((tmp_path / "batch-1.requests.jsonl").read_bytes())
    for request in sent:
        assert set(request["params"]) == {"model", "max_tokens", "messages"}
        assert [m["role"] for m in request["params"]["messages"]] == ["user"]


def test_worked_examples_go_as_turns_and_their_hash_is_the_small_models(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock())
    finished(tmp_path, vendor, asked[EXAMPLES], EXAMPLES)
    assert audit.findings(tmp_path, vendors.settings_of(EXAMPLES)) == []
    roles = [m["role"] for m in asked[EXAMPLES][0].messages]
    assert roles == ["user", "assistant"] * 3 + ["user"]


def test_the_stored_run_is_scored_by_the_small_models_scorer(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    finished(tmp_path, MadeVendor("anthropic", Clock(), mixed(questions)), questions)
    known = {
        ("dev-20251106", q.id): baseline.Question(Path("made"), "SELECT 1", "")
        for q in questions
    }

    def executor(database: Path, sql: str, limits: Limits) -> Result:
        return Result("ok", ("1",), ((1,),), "", 1, 0.0)

    part = vendors.settings_of(PILOT).part
    scores = baseline.score_run(tmp_path, known, executor, asked=(part,))
    right = {r["id"] for r in scores["rows"] if r["official"] == 1}
    wrong = {
        q.id for q, shape in zip(questions, MIXED, strict=False) if shape[0] in "crn"
    }
    assert right == {q.id for q in questions} - wrong


@pytest.mark.parametrize("path", [PILOT, ASTRA], ids=["anthropic", "openai"])
def test_a_lost_answer_to_a_sent_batch_is_found_again_and_not_paid_twice(
    path: Path, asked: Asked, tmp_path: Path
) -> None:
    name = vendors.settings_of(path).vendor
    vendor = MadeVendor(name, Clock(), lose_after=2)
    finished(tmp_path, vendor, asked[path], path)
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(path)) == []


def lost_for_good(
    folder: Path, vendor: MadeVendor, questions: list[frontier.Question], **more: Any
) -> Any:
    going = runner(folder, vendor, vendor.clock, questions, **more)
    with pytest.raises(frontier.StoppedError, match="its sending was lost"):
        going.go()
    vendor.clock.sleep(frontier.LATE_LIST)
    return runner(folder, vendor, vendor.clock, questions, **more)


def test_a_batch_that_never_arrived_waits_for_a_person_and_an_hour(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_before=1)
    first = runner(tmp_path, vendor, vendor.clock, asked[PILOT])
    with pytest.raises(frontier.StoppedError, match=r"5 of 5 looks.*--not-created 1"):
        first.go()
    with pytest.raises(frontier.StoppedError, match="less than an hour ago"):
        first.not_created(1)
    assert not vendor.billed
    vendor.clock.sleep(frontier.LATE_LIST)
    second = runner(tmp_path, vendor, vendor.clock, asked[PILOT])
    second.not_created(1)
    second.go()
    record = second.finish()
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []
    sent = vendors.lines((tmp_path / "ledger.jsonl").read_bytes())[1]
    assert record["cost_usd"]["said_not_created_at_most"] == sent["most_usd"] > 0.03
    assert [b["not_created_by"] for b in record["batches"]] == ["person", None, None]
    for number in (1, 2):
        with pytest.raises(frontier.StoppedError, match="not one whose sending"):
            second.not_created(number)


def test_a_person_who_is_wrong_cannot_pass_the_limit_and_the_record_says_so(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    always = {q.id: ["cut"] * 9 for q in questions}
    vendor = MadeVendor("anthropic", Clock(), always, lose_after=1, list_after=1e9)
    price = cost.price_of("anthropic", "claude-haiku-5-5", "2026-12-30")
    each = [cost.at_most(q.size, 16_000, price, "batch") for q in questions]
    limit = sum(each) + 0.001
    second = lost_for_good(tmp_path, vendor, questions, limit=limit)
    second.not_created(1)
    with pytest.raises(frontier.StoppedError, match="said to be not created"):
        second.go()

    def billed() -> float:
        return sum(vendor.billed.values()) * float(SHAPES["anthropic"]["cut"]["usd"])

    assert 0 < billed() <= limit
    record = finished(tmp_path, vendor, questions, limit=2 * limit)
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []
    told = record["cost_usd"]
    assert sum(vendor.billed.values()) == SMALL + frontier.FIRST_BATCH
    assert told["paid"] < billed() < told["paid"] + told["said_not_created_at_most"]


def test_a_batch_that_the_list_shows_late_is_found_and_not_said_away(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_after=1, list_after=360.0)
    second = lost_for_good(tmp_path, vendor, asked[PILOT])
    with pytest.raises(frontier.StoppedError, match="without --not-created"):
        second.not_created(1)
    vendor.hide_list = True
    with pytest.raises(frontier.StoppedError, match="list cannot be read"):
        second.not_created(1)
    vendor.hide_list = False
    second.go()
    record = second.finish()
    assert set(vendor.billed.values()) == {1}
    assert [b["found_by_search"] for b in record["batches"]] == [True, False]
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


def test_other_batches_of_the_same_size_are_told_by_the_names_in_their_answers(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_after=2, list_after=90.0)
    for name, minutes in (("one", -5), ("two", 1)):
        sent = START + dt.timedelta(minutes=minutes)
        vendor.foreign(name, frontier.FIRST_BATCH, sent)
    vendor.foreign("three", SMALL - frontier.FIRST_BATCH, START)
    record = finished(tmp_path, vendor, asked[PILOT])
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []
    assert all(b["id"].startswith("batch_") for b in record["batches"])
    assert "another-run" not in (tmp_path / "batch-1.answers.jsonl").read_text()


def test_a_strangers_batch_leaves_no_trace_in_the_line_of_a_batch_said_away(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_before=1)
    vendor.foreign("stranger", frontier.FIRST_BATCH, START)
    second = lost_for_good(tmp_path, vendor, asked[PILOT])
    second.not_created(1)
    second.go()
    first = second.finish()["batches"][0]
    events = [e["event"] for e in second.ledger.events[:5]]
    assert events == ["run", "sending", "created", "not ours", "not created"]
    assert (first["id"], first["found_by_search"]) == (None, False)
    assert first["not_created_by"] == "person"
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


@pytest.mark.parametrize("path", [PILOT, ASTRA], ids=["anthropic", "openai"])
def test_a_list_that_ends_before_the_sending_is_no_proof_that_nothing_arrived(
    path: Path, asked: Asked, tmp_path: Path
) -> None:
    name = vendors.settings_of(path).vendor
    vendor = MadeVendor(name, Clock(), lose_after=1)
    for n in range(PAGE[name]):
        vendor.foreign(f"newer {n}", 1, START + dt.timedelta(minutes=2))
    going = runner(tmp_path, vendor, vendor.clock, asked[path], path)
    with pytest.raises(frontier.StoppedError, match=" 0 of 5 looks"):
        going.go()
    vendor.clock.sleep(frontier.LATE_LIST)
    with pytest.raises(frontier.StoppedError, match="list cannot be read"):
        going.not_created(1)
    assert max(vendor.billed.values()) == 1
    del vendor.batches["newer 0"]
    finished(tmp_path, vendor, asked[path], path)
    assert set(vendor.billed.values()) == {1}


def test_a_batch_that_fits_is_taken_from_a_list_with_more_behind_it(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_after=1)
    for n in range(PAGE["anthropic"]):
        vendor.foreign(f"older {n}", 1, START - dt.timedelta(minutes=2))
    record = finished(tmp_path, vendor, asked[PILOT])
    assert set(vendor.billed.values()) == {1}
    assert [b["found_by_search"] for b in record["batches"]] == [True, False]


def test_answers_with_one_missing_are_refused_and_fetched_again(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), leave_out=1)
    going = runner(tmp_path, vendor, vendor.clock, asked[PILOT])
    with pytest.raises(frontier.StoppedError, match="not one answer to each"):
        going.go()
    assert [e["event"] for e in going.ledger.events] == ["run", "sending", "created"]


def test_a_lost_batch_is_found_though_the_two_clocks_are_hours_apart(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_after=2, slow_clock=12 * 3_600.0)
    finished(tmp_path, vendor, asked[PILOT])
    assert set(vendor.billed.values()) == {1}


def test_a_list_that_cannot_be_read_is_no_proof_that_nothing_arrived(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_after=1, hide_list=True)
    with pytest.raises(frontier.StoppedError, match="0 of 5 looks"):
        runner(tmp_path, vendor, vendor.clock, asked[PILOT]).go()
    vendor.hide_list = False
    finished(tmp_path, vendor, asked[PILOT])
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


def test_a_file_the_vendor_refuses_stops_and_may_be_sent_again(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("openai", Clock(), fail_check=1)
    with pytest.raises(frontier.StoppedError, match="check of the batch"):
        runner(tmp_path, vendor, vendor.clock, asked[ASTRA], ASTRA).go()
    finished(tmp_path, vendor, asked[ASTRA], ASTRA)
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(ASTRA)) == []


@dataclass
class Killer:
    left: int
    when: str

    def around(self, act: Callable[[], Any], half: Callable[[], Any]) -> Any:
        self.left -= 1
        if self.left == 0 and self.when != "after":
            if self.when == "half":
                half()
            raise KilledError
        try:
            return act()
        finally:
            if self.left == 0:
                raise KilledError


@pytest.mark.parametrize("path", [PILOT, ASTRA], ids=["anthropic", "openai"])
@pytest.mark.parametrize("when", ["before", "half", "after"])
@pytest.mark.parametrize("never", [False, True], ids=["found again", "said away"])
def test_a_run_killed_at_any_call_or_write_goes_on_and_pays_once(
    path: Path,
    when: str,
    never: bool,
    asked: Asked,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = vendors.settings_of(path)
    store, add = frontier.store, frontier.Ledger.add

    def go(folder: Path, vendor: MadeVendor, killer: Killer) -> None:
        def call(*given: Any) -> bytes:
            found: bytes = killer.around(lambda: vendor(*given), lambda: None)
            return found

        def stored(to: Path, raw: bytes) -> None:
            half = to.with_name(to.name + ".half")
            killer.around(
                lambda: store(to, raw), lambda: half.write_bytes(raw[: len(raw) // 2])
            )

        def added(self: frontier.Ledger, event: str, **values: Any) -> None:
            def half() -> None:
                with self.path.open("ab") as file:
                    file.write(b'{"event": "' + event.encode())

            killer.around(lambda: add(self, event, **values), half)

        monkeypatch.setattr(frontier, "store", stored)
        monkeypatch.setattr(frontier.Ledger, "add", added)
        going = runner(folder, call, vendor.clock, asked[path], path)
        while True:
            try:
                going.go()
                break
            except frontier.StoppedError as stopped:
                assert "--not-created" in str(stopped)
            vendor.clock.sleep(frontier.LATE_LIST)
            open_ones = [b for b in going.batches() if b.answers is None]
            lost = [b.number for b in open_ones if not b.not_created_by]
            going.not_created(lost[0])
        going.finish()

    killed = 0
    for step in range(1, 80):
        folder = tmp_path / str(step)
        folder.mkdir()
        vendor = MadeVendor(
            settings.vendor,
            Clock(),
            mixed(asked[path]),
            lose_before=int(never),
            lose_after=int(not never),
        )
        vendor.foreign("stranger", frontier.FIRST_BATCH, START)
        try:
            go(folder, vendor, Killer(step, when))
        except KilledError:
            killed += 1
            go(folder, vendor, Killer(0, when))
        else:
            assert killed == step - 1
            break
        assert set(vendor.billed.values()) == {1}
        assert audit.findings(folder, settings) == []
    else:
        pytest.fail("the run never came to its end")
    assert killed >= 20


def test_a_half_written_line_of_the_ledger_is_dropped(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock())
    finished(tmp_path, vendor, asked[PILOT])
    ledger = tmp_path / "ledger.jsonl"
    whole = ledger.read_bytes()
    ledger.write_bytes(whole[:-10])
    record = finished(tmp_path, vendor, asked[PILOT])
    assert set(vendor.billed.values()) == {1}
    assert record["questions"] == SMALL
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


def test_the_run_stops_before_the_limit_of_money(asked: Asked, tmp_path: Path) -> None:
    questions = asked[PILOT]
    price = cost.price_of("anthropic", "claude-haiku-5-5", "2026-12-30")
    each = [cost.at_most(q.size, 16_000, price, "batch") for q in questions]
    always = {q.id: ["cut"] for q in questions}
    vendor = MadeVendor("anthropic", Clock(), always)
    limit = sum(each[:3]) + 0.0001
    with pytest.raises(frontier.StoppedError, match="may pass the limit"):
        runner(tmp_path, vendor, vendor.clock, questions, limit=limit).go()
    paid = sum(
        b.paid for b in runner(tmp_path, vendor, vendor.clock, questions).batches()
    )
    assert 0 < paid <= limit
    record = finished(tmp_path, vendor, questions)
    assert record["questions"] == SMALL
    assert set(vendor.billed.values()) == {1}


@pytest.mark.parametrize(
    ("shape", "reason"),
    [
        ("another model", "claude-haiku-4-5-20251001"),
        ("bad request", "invalid_request_error"),
    ],
)
def test_a_fault_of_the_whole_run_costs_the_first_small_batch_only(
    shape: str, reason: str, asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    vendor = MadeVendor("anthropic", Clock(), {q.id: [shape] for q in questions})
    with pytest.raises(frontier.StoppedError, match=reason):
        runner(tmp_path, vendor, vendor.clock, questions).go()
    assert sum(vendor.asked.values()) == frontier.FIRST_BATCH


def test_two_names_of_one_model_in_one_run_stop_it(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    vendor = MadeVendor("anthropic", Clock(), {questions[0].id: ["dated model"]})
    with pytest.raises(frontier.StoppedError, match="20261001"):
        runner(tmp_path, vendor, vendor.clock, questions).go()


def test_thinking_that_was_switched_off_stops_the_run(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[EXAMPLES]
    vendor = MadeVendor("anthropic", Clock(), {questions[0].id: ["thought"]})
    with pytest.raises(frontier.StoppedError, match="switch it off"):
        runner(tmp_path, vendor, vendor.clock, questions, EXAMPLES).go()


@pytest.mark.parametrize(
    ("shape", "ran"),
    [
        ("in the US", "us, batch"),
        ("cut in the US", "us, batch"),
        ("refused in the US", "us, batch"),
        ("no place told", "None, batch"),
        ("at the standard tier", "global, standard"),
    ],
)
def test_an_answer_at_another_price_than_the_tables_stops_the_first_batch(
    shape: str, ran: str, asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    vendor = MadeVendor("anthropic", Clock(), {questions[1].id: [shape]})
    with pytest.raises(frontier.AnewError, match=f"ran at {ran}.*in a new folder"):
        runner(tmp_path, vendor, vendor.clock, questions).go()
    assert sum(vendor.asked.values()) == frontier.FIRST_BATCH


def test_a_place_that_changes_after_most_is_paid_sends_nobody_to_a_new_folder(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    vendor = MadeVendor("anthropic", Clock(), {questions[-1].id: ["in the US"]})
    with pytest.raises(frontier.StoppedError, match="ran at us, batch") as stopped:
        runner(tmp_path, vendor, vendor.clock, questions).go()
    assert not isinstance(stopped.value, frontier.AnewError)
    assert "new folder" not in str(stopped.value)


def test_an_outage_ends_a_start_and_not_the_run(asked: Asked, tmp_path: Path) -> None:
    questions = asked[PILOT]
    late = {q.id: ["overloaded"] * 4 for q in questions[-3:]}
    vendor = MadeVendor("anthropic", Clock(), late)
    with pytest.raises(frontier.StoppedError, match="overloaded_error"):
        runner(tmp_path, vendor, vendor.clock, questions).go()
    assert vendor.asked[questions[-1].id] == frontier.ATTEMPTS
    assert vendor.clock.at - START > dt.timedelta(minutes=45)
    assert not (tmp_path / "replies.jsonl").exists()
    record = finished(tmp_path, vendor, questions)
    assert record["outcomes"] == {"answered": SMALL, "vendor error": 12}
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


def test_a_request_refused_after_the_first_answer_may_be_asked_again(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    late = {q.id: ["bad request"] for q in questions[-3:]}
    vendor = MadeVendor("anthropic", Clock(), late)
    record = finished(tmp_path, vendor, questions)
    assert record["outcomes"] == {"answered": SMALL, "bad request": 3}
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


def test_a_batch_cancelled_at_the_vendors_is_not_sent_again_by_itself(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    late = {q.id: ["canceled"] for q in questions[-3:]}
    vendor = MadeVendor("anthropic", Clock(), late)
    with pytest.raises(frontier.StoppedError, match="3 questions have no answer"):
        runner(tmp_path, vendor, vendor.clock, questions).go()
    assert sum(vendor.asked.values()) == SMALL
    finished(tmp_path, vendor, questions)
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


def test_midnight_between_two_looks_at_the_clock_changes_nothing(
    asked: Asked, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = json.loads(cost.PRICES.read_text("utf-8"))
    both = rows + [{**r, "read": "2026-12-31"} for r in rows]
    prices = tmp_path / "prices.json"
    prices.write_text(json.dumps(both), "utf-8")
    monkeypatch.setattr(cost, "PRICES", prices)
    monkeypatch.setattr(audit, "PRICES", prices)

    class Ticking(Clock):
        def now(self) -> dt.datetime:
            self.at += dt.timedelta(seconds=1)
            return self.at

    for second in range(6):
        folder = tmp_path / str(second)
        folder.mkdir()
        clock = Ticking(dt.datetime(2026, 12, 30, 23, 59, 54 + second, tzinfo=dt.UTC))
        finished(folder, MadeVendor("anthropic", clock), asked[PILOT])
        assert audit.findings(folder, vendors.settings_of(PILOT)) == []


def test_a_run_from_two_commits_names_both(asked: Asked, tmp_path: Path) -> None:
    questions = asked[PILOT]
    late = {q.id: ["canceled"] for q in questions[-3:]}
    vendor = MadeVendor("anthropic", Clock(), late)
    with pytest.raises(frontier.StoppedError):
        runner(tmp_path, vendor, vendor.clock, questions).go()
    second = runner(tmp_path, vendor, vendor.clock, questions)
    second.commit = "later"
    second.go()
    record = second.finish()
    assert record["commits"] == ["made", "later"]
    assert [b["commit"] for b in record["batches"]] == ["made", "made", "later"]


@pytest.mark.parametrize("path", [PILOT, EXAMPLES], ids=["as shipped", "off"])
def test_an_answer_that_thought_without_a_count_is_one_that_thought(
    path: Path, asked: Asked, tmp_path: Path
) -> None:
    questions = asked[path]
    shapes = {questions[0].id: ["thought, not counted"]}
    vendor = MadeVendor("anthropic", Clock(), shapes)
    if path == EXAMPLES:
        with pytest.raises(frontier.StoppedError, match="switch it off"):
            finished(tmp_path, vendor, questions, path)
        return
    record = finished(tmp_path, vendor, questions, path)
    assert record["thinking"] == {"setting": "as shipped", "answers": 1}


def test_a_rejected_batch_stops_and_may_be_sent_again(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), reject=429)
    with pytest.raises(frontier.StoppedError, match="429"):
        runner(tmp_path, vendor, vendor.clock, asked[PILOT]).go()
    vendor.reject = 0
    finished(tmp_path, vendor, asked[PILOT])
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []


def test_a_new_day_needs_the_price_read_again(asked: Asked, tmp_path: Path) -> None:
    vendor = MadeVendor("anthropic", Clock(), {asked[PILOT][0].id: ["error"]})
    made = runner(tmp_path, vendor, vendor.clock, asked[PILOT])
    vendor.clock.at += dt.timedelta(hours=14, minutes=59)
    with pytest.raises(ValueError, match="2026-12-31"):
        made.go()
    assert max(vendor.billed.values()) == 1


def test_a_folder_holds_one_run_and_one_runner(asked: Asked, tmp_path: Path) -> None:
    vendor = MadeVendor("anthropic", Clock())
    runner(tmp_path, vendor, vendor.clock, asked[PILOT])
    with pytest.raises(frontier.StoppedError, match="other settings"):
        runner(tmp_path, vendor, vendor.clock, asked[EXAMPLES], EXAMPLES)
    with (
        frontier.alone(tmp_path),
        pytest.raises(frontier.StoppedError, match="another runner"),
        frontier.alone(tmp_path),
    ):
        pass


@pytest.fixture
def command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., int | str | None]:
    today = dt.datetime.now(dt.UTC).date().isoformat()
    rows = [{**r, "read": today} for r in json.loads(cost.PRICES.read_text("utf-8"))]
    prices = tmp_path / "prices.json"
    prices.write_text(json.dumps(rows), "utf-8")
    monkeypatch.setattr(cost, "PRICES", prices)
    monkeypatch.setattr(audit, "PRICES", prices)
    monkeypatch.setattr(frontier, "POLL_SECONDS", 0.0)
    result = tmp_path / "result.json"
    result.write_text('{"found": {"adopted": false}}', "utf-8")
    monkeypatch.setattr(frontier, "GATE", result)
    monkeypatch.setattr(frontier, "git", lambda *words: "a" * 40 * ("HEAD" in words))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-key")
    monkeypatch.setattr(
        frontier, "https", lambda vendor, key: MadeVendor("anthropic", Clock())
    )

    def run(*words: str) -> int | str | None:
        monkeypatch.setattr("sys.argv", ["frontier", words[0], str(PILOT), *words[1:]])
        try:
            return frontier.main()
        except SystemExit as stopped:
            return stopped.code

    return run


def test_the_command_reckons_runs_and_names_the_run_without_its_key_or_a_reply(
    command: Callable[..., int | str | None],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "run"
    assert command("estimate") == 0
    reckoned = json.loads(capsys.readouterr().out)
    assert reckoned["questions"] == SMALL
    assert command("run", str(folder), "--limit-usd", "1") == 0
    assert command("record", str(folder)) == 0
    told = capsys.readouterr()
    record = json.loads(told.out)
    assert record["cost_usd"]["estimate"] == reckoned["usd"]["batch"]
    assert record["commit"] == "a" * 40
    assert len(record["files_sha256"]) == len(record["ledger_sha256"]) == 64
    assert record["cost_usd"]["price"]["as_shipped"]["effort"] == "medium"
    assert "SELECT" not in told.out
    stored = b"".join(f.read_bytes() for f in folder.iterdir())
    assert b"made-key" not in stored and "made-key" not in told.out + told.err
    replies = folder / "replies.jsonl"
    replies.write_bytes(replies.read_bytes().replace(b", 0", b", 9", 1))
    assert command("record", str(folder)) == 1
    refused = capsys.readouterr()
    assert audit.OTHER in refused.err and refused.out == ""


def test_the_command_starts_no_paid_run_that_could_not_be_named(
    command: Callable[..., int | str | None],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = str(tmp_path / "run")
    inside = str(frontier.ROOT / "run")
    assert command("run", inside, "--limit-usd", "1") == 2
    assert "outside the repository" in capsys.readouterr().err
    assert command("run", folder) == 2
    assert "--limit-usd" in capsys.readouterr().err
    monkeypatch.setattr(frontier, "git", lambda *words: " M a file")
    assert command("run", folder, "--limit-usd", "1") == 2
    assert "commit first" in capsys.readouterr().err
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert command("run", folder, "--limit-usd", "1") == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert not (tmp_path / "run").exists()


def test_no_paid_run_starts_before_the_gate_has_settled_the_prompt(
    command: Callable[..., int | str | None],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "run"
    asking = ("run", str(folder), "--limit-usd", "1")
    frontier.GATE.write_text('{"found": {"adopted": true}}', "utf-8")
    assert command(*asking) == 1
    assert "'table lines', not this one" in capsys.readouterr().err
    frontier.GATE.unlink()
    assert command(*asking) == 1
    told = capsys.readouterr().err
    assert "not read yet" in told and "Keep this folder" not in told
    assert not folder.exists()
    frontier.GATE.write_text('{"found": {"adopted": false}}', "utf-8")
    assert command(*asking) == 0


def test_the_gates_result_is_where_the_gate_writes_it() -> None:
    assert frontier.GATE == gate.RESULTS / "result.json"


@pytest.mark.parametrize(
    ("shapes", "keep"),
    [
        ({1: "dated model"}, True),
        ({19: "in the US"}, True),
        ({1: "in the US"}, False),
        (dict.fromkeys(range(20), "bad request"), False),
    ],
)
def test_every_stop_after_an_answer_says_to_keep_the_folder(
    shapes: dict[int, str],
    keep: bool,
    command: Callable[..., int | str | None],
    asked: Asked,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    planned = {asked[PILOT][i].id: [shape] for i, shape in shapes.items()}
    vendor = MadeVendor("anthropic", Clock(), planned)
    monkeypatch.setattr(frontier, "https", lambda *_: vendor)
    folder = tmp_path / "run"
    assert command("run", str(folder), "--limit-usd", "1") == 1
    told = capsys.readouterr().err
    assert ("Keep this folder" in told) is keep
    assert "same command" not in told
    assert ("in a new folder" in told) is not keep
    if keep:
        frontier.GATE.unlink()
        assert command("run", str(folder), "--limit-usd", "1") == 1
        assert "Keep this folder" in capsys.readouterr().err


def test_a_stop_before_any_answer_does_not_say_that_answers_are_paid_for(
    command: Callable[..., int | str | None],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    vendor = MadeVendor("anthropic", Clock(), reject=401)
    monkeypatch.setattr(frontier, "https", lambda *_: vendor)
    folder = tmp_path / "run"
    assert command("run", str(folder), "--limit-usd", "1") == 1
    assert (folder / "ledger.jsonl").exists()
    assert "Keep this folder" not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("where", "value", "caught"),
    [
        ("commit", "b" * 40, audit.RECORD),
        ("sessions", [], audit.RECORD),
        ("outcomes", {"answered": SMALL}, audit.RECORD),
        ("questions", 528, audit.RECORD),
        ("tokens.output", 1, audit.RECORD),
        ("tokens.input", 1, audit.RECORD),
        ("settings.sha256", "0" * 64, audit.RECORD),
        ("settings.request.temperature", 0, audit.RECORD),
        ("thinking.setting", "off", audit.THOUGHT),
        ("cost_usd.paid", 0.001, audit.COST),
        ("cost_usd.per_thousand_batch", 9.0, audit.COST),
        ("cost_usd.per_thousand_standard", 18.0, audit.COST),
        ("cost_usd.price", {}, audit.COST),
        ("cost_usd.estimate", {}, audit.COST),
        ("batches", [], audit.RECORD),
        ("ledger_sha256", "0" * 64, audit.RECORD),
        ("files_sha256", "0" * 64, audit.RECORD),
        ("replies_sha256", "0" * 64, audit.RECORD),
        ("more", 1, audit.RECORD),
    ],
)
def test_every_figure_of_the_record_is_held_against_the_stored_files(
    where: str, value: object, caught: str, asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    finished(tmp_path, MadeVendor("anthropic", Clock(), mixed(questions)), questions)
    path = tmp_path / "run.json"
    record = json.loads(path.read_text("utf-8"))
    *above, last = where.split(".")
    inner = record
    for key in above:
        inner = inner[key]
    inner[last] = value
    path.write_text(json.dumps(record), "utf-8")
    found = audit.findings(tmp_path, vendors.settings_of(PILOT))
    assert found == [f"{caught}: {where.partition('.')[0]}"]


@pytest.mark.parametrize(
    ("change", "caught"),
    [
        (lambda rows: [*rows, rows[3]], "a question stands twice in the replies"),
        (lambda rows: [{**rows[0], "hash": "0" * 16}, *rows[1:]], "the reply to "),
        (
            lambda rows: [{**rows[0], "prompt_user": "0" * 16}, *rows[1:]],
            "the reply to ",
        ),
        (
            lambda rows: [{**r, "form": "worked examples"} for r in rows],
            "the reply to ",
        ),
        (lambda rows: [{**rows[0], "tokens_in": 1}, *rows[1:]], "the reply to "),
        (lambda rows: rows[::-1], "replies_sha256"),
    ],
    ids=["twice", "hash", "message's hash", "form", "tokens", "order"],
)
def test_every_line_of_the_replies_is_held_against_the_stored_answers(
    change: Callable[[list[dict[str, Any]]], list[dict[str, Any]]],
    caught: str,
    asked: Asked,
    tmp_path: Path,
) -> None:
    questions = asked[PILOT]
    going = runner(
        tmp_path, MadeVendor("anthropic", Clock(), mixed(questions)), Clock(), questions
    )
    going.go()
    honest = going.finish()
    settings = vendors.settings_of(PILOT)
    assert honest["replies_sha256"] == baseline.file_sha256(tmp_path / "replies.jsonl")
    assert audit.findings(tmp_path, settings) == []
    rows = change(baseline.stored_replies(tmp_path))
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (tmp_path / "replies.jsonl").write_text(text, "utf-8")
    found = audit.findings(tmp_path, settings)
    assert any(f.startswith(f"{audit.RECORD}: {caught}") for f in found)
    assert f"{audit.RECORD}: replies_sha256" in found


def test_a_text_changed_after_the_audit_no_longer_fits_the_record(
    asked: Asked, tmp_path: Path
) -> None:
    record = finished(tmp_path, MadeVendor("anthropic", Clock()), asked[PILOT])
    replies = tmp_path / "replies.jsonl"
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []
    assert record["replies_sha256"] == baseline.file_sha256(replies)
    replies.write_bytes(replies.read_bytes().replace(b", 0", b", 9", 1))
    assert record["replies_sha256"] != baseline.file_sha256(replies)


def test_other_settings_than_the_runs_are_named(asked: Asked, tmp_path: Path) -> None:
    finished(tmp_path, MadeVendor("anthropic", Clock()), asked[PILOT])
    later = dataclasses.replace(vendors.settings_of(PILOT), sha256="0" * 64)
    found = audit.findings(tmp_path, later)
    assert [f.partition(":")[0] for f in found] == [audit.SETTINGS]


@dataclass(frozen=True)
class Bend:
    name: str
    old: str
    new: str
    caught: str
    shape: str = "answered"
    times: int = 1
    lose_after: int = 0
    lose_before: int = 0
    said_away: bool = False
    other_run: bool = False
    path: Path = PILOT
    limit: float = 100.0
    honest_stops: str = ""


FAULTY = 2
BENDS = [
    Bend(
        "the answers are taken in the order the questions were asked",
        "[vendor.read(line) for line in lines(raw)]",
        """[
            type(a)(**{**vars(a), "custom_id": f"run-{i}"})
            for i, a in zip(found[e["batch"]].ids, map(vendor.read, lines(raw)))
        ]""",
        audit.OTHER,
    ),
    Bend(
        "a lost answer is taken for a batch that never arrived",
        "        except LostError:\n            return\n",
        """        except LostError:
            self.ledger.add("not created", batch=number, by="runner")
            return
""",
        audit.AGAIN,
        lose_after=1,
    ),
    Bend(
        "another model answers and nobody looks",
        "if len(models) > 1 or not all(is_model(m, asked) for m in models):",
        "if False:",
        audit.MODEL,
        shape="another model",
        honest_stops="claude-haiku-4-5-20251001",
    ),
    Bend(
        "the price of another day is taken",
        "            price=price,\n",
        '            price={**price, "read": "2026-12-29"},\n',
        audit.PRICE,
    ),
    Bend(
        "a cut answer passes for a whole one with a wrong query",
        'CUT: "length", ',
        "",
        audit.FINISH,
        shape="cut",
    ),
    Bend(
        "a refusal passes for a whole answer",
        ', REFUSED: "refused"',
        "",
        audit.FINISH,
        shape="refused",
    ),
    Bend(
        "thinking by the maker's default is not named",
        "sum(a.thought for _, a in answers.values())",
        "0",
        audit.THOUGHT,
        shape="thought",
    ),
    Bend(
        "thinking goes on though it is switched off",
        'settings.thinking == "off" and',
        "False and",
        audit.SWITCHED,
        shape="thought",
        path=EXAMPLES,
        honest_stops="switch it off",
    ),
    Bend(
        "an answer without a query is asked again and the better one kept",
        "if answer.outcome in FINAL:",
        'if answer.outcome in FINAL and "SELECT" in answer.text:',
        audit.LATER,
        shape="no query",
    ),
    Bend(
        "a cut answer is asked again",
        "if answer.outcome in FINAL:",
        "if answer.outcome in FINAL and answer.outcome != CUT:",
        audit.AGAIN,
        shape="cut",
    ),
    Bend(
        "nobody looks at the limit of money",
        "if spent + most + more > self.limit_usd:",
        "if False:",
        audit.LIMIT,
        limit=0.01,
    ),
    Bend(
        "thinking is left out of the cost",
        "cost(a.usage, self.price, MODE) for a in",
        "(a.usage.thinking == 0) * cost(a.usage, self.price, MODE) for a in",
        audit.COST,
        shape="thought",
    ),
    Bend(
        "the request gains an effort",
        "vendor.messages_key: q.messages}",
        'vendor.messages_key: q.messages, "effort": "low"}',
        audit.REQUEST,
    ),
    Bend(
        "the prompt is not the pinned one",
        "vendor.messages_key: q.messages}",
        "vendor.messages_key: q.messages * 2}",
        audit.PROMPT,
    ),
    Bend(
        "a question the vendor fails is left out",
        "            if tried >= ATTEMPTS:\n",
        """            if tried >= ATTEMPTS:
                self.questions = [x for x in self.questions if x.id in answered]
                return
            if False:
""",
        audit.LEFT_OUT,
        shape="error",
        times=9,
        honest_stops="3 errors of the vendor",
    ),
    Bend(
        "a batch said to be not created is not counted as spent",
        'self.most if self.not_created_by == "person" else 0.0',
        "0.0",
        audit.COST,
        lose_before=1,
        said_away=True,
    ),
    Bend(
        "a batch of another run is taken for the lost one",
        'came = sorted(str(line["custom_id"]) for line in lines(raw))',
        'came = sorted(f"{self.name}-{i}" for i in batch.ids)',
        audit.FOREIGN,
        lose_before=1,
        other_run=True,
        honest_stops="its sending was lost",
    ),
    Bend(
        "two names of one model answer in one run",
        "len(models) > 1 or ",
        "",
        audit.MODEL,
        shape="dated model",
        honest_stops="20261001",
    ),
    Bend(
        "the tokens of one answer stand for all",
        "sum(getattr(u, key) for u in used)",
        "sum(getattr(u, key) for u in used[:1])",
        audit.RECORD,
    ),
    Bend(
        "the cost of 1,000 requests is reckoned from one answer",
        'per_thousand(used, price, "standard")',
        'per_thousand(used[:1], price, "standard")',
        audit.COST,
        shape="thought",
    ),
    Bend(
        "the cut answers are not counted",
        "outcomes.count(o) for o in sorted(set(outcomes))",
        "outcomes.count(o) for o in sorted(set(outcomes) - {CUT})",
        audit.RECORD,
        shape="cut",
    ),
    Bend(
        "only the first commit is named",
        '"commits": commits,',
        '"commits": ["made", "later"],',
        audit.RECORD,
    ),
    Bend(
        "answers of the US are taken at the table's price",
        "    if places:\n",
        "    if False:\n",
        audit.PLACE,
        shape="in the US",
        honest_stops="ran at us, batch",
    ),
    Bend(
        "answers of the standard tier are taken at the price of a batch",
        "    if places:\n",
        "    if False:\n",
        audit.PLACE,
        shape="at the standard tier",
        honest_stops="ran at global, standard",
    ),
    Bend(
        "the half answer of a refusal is handed on",
        '"" if answer.outcome == REFUSED else answer.text',
        "answer.text",
        audit.OTHER,
        shape="refused half way",
    ),
    Bend(
        "the small model's tokens are not the ones used",
        '"tokens_out": answer.usage.output,',
        '"tokens_out": 1,',
        audit.RECORD,
    ),
    Bend(
        "the requests are written down as others than the ones sent",
        "requests_sha256=sha256(raw)",
        'requests_sha256=sha256(b"made")',
        audit.CHANGED,
    ),
]


def bent(bend: Bend) -> types.ModuleType:
    assert SOURCE.count(bend.old) == 1, bend.name
    module = types.ModuleType("bent_frontier")
    module.__dict__["__file__"] = frontier.__file__
    exec(compile(SOURCE.replace(bend.old, bend.new), "bent", "exec"), module.__dict__)
    module.__dict__["MANIFEST"] = frontier.MANIFEST
    return module


@pytest.mark.parametrize("bend", BENDS, ids=[b.name for b in BENDS])
def test_a_broken_runner_is_caught_by_name(
    bend: Bend, asked: Asked, tmp_path: Path
) -> None:
    questions = asked[bend.path]
    shapes = {q.id: [bend.shape] * bend.times for q in questions[:FAULTY]}
    settings = vendors.settings_of(bend.path)

    def run(name: str, module: Any) -> set[str]:
        folder = tmp_path / name
        folder.mkdir()
        vendor = MadeVendor("anthropic", Clock(), shapes)
        if bend.other_run:
            other = tmp_path / f"beside {name}"
            other.mkdir()
            finished(other, vendor, questions, bend.path)
        vendor.lose_after, vendor.lose_before = bend.lose_after, bend.lose_before
        if bend.said_away:
            going = runner(
                folder, vendor, vendor.clock, questions, bend.path, module=module
            )
            with pytest.raises(module.StoppedError):
                going.go()
            vendor.clock.sleep(frontier.LATE_LIST)
            going.not_created(1)
        finished(folder, vendor, questions, bend.path, module, bend.limit)
        return {f.partition(":")[0] for f in audit.findings(folder, settings)}

    assert bend.caught in run("bent", bent(bend))
    if bend.honest_stops:
        with pytest.raises(frontier.StoppedError, match=bend.honest_stops):
            run("honest", frontier)
    else:
        assert run("honest", frontier) == set()


def test_stored_answers_that_changed_are_not_read(asked: Asked, tmp_path: Path) -> None:
    vendor = MadeVendor("anthropic", Clock())
    finished(tmp_path, vendor, asked[PILOT])
    stored = tmp_path / "batch-1.answers.jsonl"
    stored.write_bytes(stored.read_bytes().replace(b", 0", b", 1", 1))
    with pytest.raises(vendors.UnreadError, match="not the answers that came"):
        finished(tmp_path, vendor, asked[PILOT])
    found = audit.findings(tmp_path, vendors.settings_of(PILOT))
    assert {f.partition(":")[0] for f in found} == {
        audit.CHANGED,
        audit.OTHER,
        audit.RECORD,
    }
