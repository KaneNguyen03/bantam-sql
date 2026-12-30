import collections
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
from bantam_eval import audit, baseline, cost, frontier, vendors, words
from bantam_eval.execute import Limits, Result

FIXTURES = Path(__file__).parent / "fixtures" / "vendors"
PILOT = Path(frontier.__file__).with_name("settings") / "haiku-5.5.json"
ASTRA = FIXTURES / "astra.json"
EXAMPLES = FIXTURES / "haiku-examples.json"
SOURCE = Path(frontier.__file__).read_text("utf-8")
SMALL = 20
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

    def create(self, requests: list[dict[str, Any]], metadata: object) -> bytes:
        if self.reject:
            raise vendors.RejectedError(self.reject, "made")
        if self.lose_before:
            self.lose_before -= 1
            raise vendors.LostError("made")
        name = f"batch_{len(self.batches) + 1}"
        self.batches[name] = {
            "id": name,
            "created_at": self.clock.now().isoformat(),
            "metadata": metadata,
            "request_counts": {"processing": len(requests), "succeeded": 0},
            "looks": 0,
        }
        if self.fail_check:
            self.fail_check -= 1
            self.batches[name]["failed"] = True
            return json.dumps(self.batches[name]).encode()
        done = [self.line(r) for r in reversed(requests)]
        self.files[name] = b"\n".join(done) + b"\n"
        if self.lose_after:
            self.lose_after -= 1
            raise vendors.LostError("made")
        return json.dumps(self.batches[name]).encode()

    def __call__(self, method: str, path: str, body: bytes | None, kind: str) -> bytes:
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
            return json.dumps({"data": list(self.batches.values())}).encode()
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
        return json.dumps({**batch, **state}).encode()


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
MIXED = ("thought", "cut", "refused", "no query", "error", "expired")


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
    used = [SHAPES[name][s]["usd"] for s in ("thought", "cut", "refused", "no query")]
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
    pinned = [r for r in baseline.manifest_rows()]
    rows = [{"id": r["id"], "prompt": r["prompt_user"]} for r in pinned]
    run = {"set": settings.set, "request": record["settings"]["request"], "rows": rows}
    words.check_request(run, pinned)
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


def test_a_batch_that_never_arrived_waits_for_a_person(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_before=1)
    first = runner(tmp_path, vendor, vendor.clock, asked[PILOT])
    with pytest.raises(frontier.StoppedError, match="--not-created 1"):
        first.go()
    assert not vendor.billed
    second = runner(tmp_path, vendor, vendor.clock, asked[PILOT])
    second.not_created(1)
    second.go()
    second.finish()
    assert set(vendor.billed.values()) == {1}
    assert audit.findings(tmp_path, vendors.settings_of(PILOT)) == []
    with pytest.raises(frontier.StoppedError, match="not one whose sending was lost"):
        second.not_created(2)


def test_a_list_that_cannot_be_read_is_no_proof_that_nothing_arrived(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_after=1, hide_list=True)
    with pytest.raises(frontier.StoppedError, match="Start again later"):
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


def test_two_batches_that_could_be_the_lost_one_wait_for_a_person(
    asked: Asked, tmp_path: Path
) -> None:
    vendor = MadeVendor("anthropic", Clock(), lose_after=1)
    for number in ("a", "b"):
        vendor.batches[number] = {
            "id": number,
            "created_at": START.isoformat(),
            "request_counts": {"processing": frontier.FIRST_BATCH},
        }
    with pytest.raises(frontier.StoppedError, match="lists 3"):
        runner(tmp_path, vendor, vendor.clock, asked[PILOT]).go()


@dataclass
class Killer:
    vendor: MadeVendor
    left: int
    after: bool

    def __call__(self, method: str, path: str, body: bytes | None, kind: str) -> bytes:
        self.left -= 1
        if self.left == 0 and not self.after:
            raise KilledError
        found = self.vendor(method, path, body, kind)
        if self.left == 0:
            raise KilledError
        return found


@pytest.mark.parametrize("path", [PILOT, ASTRA], ids=["anthropic", "openai"])
@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
def test_a_run_killed_at_any_call_goes_on_and_pays_once(
    path: Path, after: bool, asked: Asked, tmp_path: Path
) -> None:
    settings = vendors.settings_of(path)
    killed = 0
    for step in range(1, 40):
        folder = tmp_path / str(step)
        folder.mkdir()
        vendor = MadeVendor(settings.vendor, Clock(), mixed(asked[path]))
        killer = Killer(vendor, step, after)
        try:
            runner(folder, killer, vendor.clock, asked[path], path).go()
        except KilledError:
            killed += 1
        else:
            assert killed == step - 1
            break
        going = runner(folder, vendor, vendor.clock, asked[path], path)
        try:
            going.go()
        except frontier.StoppedError as stopped:
            assert "--not-created" in str(stopped)
            going.not_created(len(going.batches()))
            going.go()
        going.finish()
        assert set(vendor.billed.values()) == {1}
        assert audit.findings(folder, settings) == []
    else:
        pytest.fail("the run never came to its end")
    assert killed >= 8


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
        b.spent for b in runner(tmp_path, vendor, vendor.clock, questions).batches()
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


def test_a_question_the_vendor_fails_three_times_leaves_the_run_unfinished(
    asked: Asked, tmp_path: Path
) -> None:
    questions = asked[PILOT]
    vendor = MadeVendor("anthropic", Clock(), {questions[0].id: ["error"] * 9})
    with pytest.raises(frontier.StoppedError, match="3 errors"):
        runner(tmp_path, vendor, vendor.clock, questions).go()
    assert vendor.asked[questions[0].id] == frontier.ATTEMPTS
    assert not (tmp_path / "replies.jsonl").exists()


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
    assert len(record["run_sha256"]) == 64
    assert "SELECT" not in told.out and "batch_" not in told.out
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


@dataclass(frozen=True)
class Bend:
    name: str
    old: str
    new: str
    caught: str
    shape: str = "answered"
    times: int = 1
    lose_after: int = 0
    path: Path = PILOT
    limit: float = 100.0
    honest_stops: str = ""


FAULTY = 2
BENDS = [
    Bend(
        "the answers are taken in the order the questions were asked",
        "[vendor.read(line) for line in lines(raw)]",
        """[
            type(a)(f"run-{i}", a.outcome, a.text, a.reason, a.model, a.usage)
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
        "sum(u.thinking > 0 for u in used)",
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
        'raise StoppedError(f"{q.id}: {ATTEMPTS} errors of the vendor")',
        """self.questions = [x for x in self.questions if x.id in answered]
                    return""",
        audit.LEFT_OUT,
        shape="error",
        times=9,
        honest_stops="3 errors of the vendor",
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
        vendor = MadeVendor("anthropic", Clock(), shapes, lose_after=bend.lose_after)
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
    assert {f.partition(":")[0] for f in found} == {audit.CHANGED, audit.OTHER}
