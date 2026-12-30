import dataclasses
import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from bantam_data.fetch import data_root, fetch_small
from bantam_eval import frontier, vendors
from bantam_eval.answer import read
from bantam_eval.cost import (
    PRICES,
    Usage,
    at_most,
    cost,
    estimate,
    per_thousand,
    price_of,
)

FIXTURES = Path(__file__).parent / "fixtures" / "vendors"
ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "qa" / "entry-08-frontier-runner.md"
PILOT = Path(frontier.__file__).with_name("settings") / "haiku-5.5.json"
DAY = "2026-12-30"
SHAPES: dict[str, dict[str, Any]] = {
    name: json.loads((FIXTURES / f"{name}.json").read_text("utf-8"))
    for name in ("anthropic", "openai")
}
CASES = [(v, shape) for v, held in SHAPES.items() for shape in held["answers"]]


@pytest.mark.parametrize(("vendor", "shape"), CASES)
def test_a_recorded_answer_is_read_and_priced(vendor: str, shape: str) -> None:
    recorded = SHAPES[vendor]["answers"][shape]
    answer = vendors.VENDORS[vendor].read(recorded["line"])
    assert (answer.custom_id, answer.outcome, answer.reason) == (
        "ID",
        recorded["outcome"],
        recorded["reason"],
    )
    assert list(dataclasses.astuple(answer.usage)) == recorded["usage"]
    assert answer.thought is recorded["thought"]
    price = price_of(vendor, SHAPES[vendor]["model"], DAY)
    assert cost(answer.usage, price, "batch") == pytest.approx(recorded["usd"])


@pytest.mark.parametrize("vendor", SHAPES)
def test_an_answer_without_a_query_is_told_apart_from_a_cut_one(vendor: str) -> None:
    kinds = {
        shape: read(vendors.VENDORS[vendor].read(recorded["line"]).text).kind
        for shape, recorded in SHAPES[vendor]["answers"].items()
    }
    assert kinds["answered"] == kinds["thought"] == "sql"
    assert kinds["no query"] == kinds["cut"] == kinds["cut while thinking"] == "none"


def test_an_ending_nobody_published_stops_the_reader() -> None:
    line = json.loads(json.dumps(SHAPES["anthropic"]["answers"]["answered"]["line"]))
    line["result"]["message"]["stop_reason"] = "pause_turn"
    with pytest.raises(vendors.UnreadError, match="pause_turn"):
        vendors.VENDORS["anthropic"].read(line)
    line = json.loads(json.dumps(SHAPES["openai"]["answers"]["cut"]["line"]))
    line["response"]["body"]["incomplete_details"]["reason"] = "steered"
    with pytest.raises(vendors.UnreadError, match="steered"):
        vendors.VENDORS["openai"].read(line)


@pytest.mark.parametrize(
    ("answered", "same"),
    [
        ("claude-haiku-5-5", True),
        ("claude-haiku-5-5-20261001", True),
        ("claude-haiku-5-5-2026-10-01", True),
        ("claude-haiku-5-5-fast", False),
        ("claude-haiku-5", False),
        ("claude-haiku-4-5-20251001", False),
    ],
)
def test_only_the_asked_model_or_its_dated_name_counts(
    answered: str, same: bool
) -> None:
    assert vendors.is_model(answered, "claude-haiku-5-5") is same


def test_a_price_counts_only_on_the_day_it_was_read() -> None:
    assert price_of("anthropic", "claude-haiku-5-5", DAY)["read"] == DAY
    with pytest.raises(ValueError, match="2026-12-31"):
        price_of("anthropic", "claude-haiku-5-5", "2026-12-31")


def test_a_batch_costs_half_and_a_long_prompt_costs_more() -> None:
    for row in json.loads(PRICES.read_text("utf-8")):
        assert row["link"].startswith("https://")
        assert set(row["as_shipped"]) == {"thinking", "effort", "link"}
        for tier in row["tiers"]:
            for kind, usd in tier["standard"].items():
                assert tier["batch"][kind] == pytest.approx(usd / 2)
    price = price_of("anthropic", "claude-haiku-5-5", DAY)
    short, long = Usage(100_000, 0, 0, 0, 0), Usage(100_001, 0, 0, 0, 0)
    assert cost(short, price, "standard") == pytest.approx(0.01)
    assert cost(long, price, "standard") == pytest.approx(0.0500005)
    parted = Usage(1, 100_000, 0, 0, 0)
    assert cost(parted, price, "standard") == pytest.approx(0.0050005)


def test_the_reckoning_holds_what_was_used_between_its_ends() -> None:
    price = price_of("anthropic", "claude-haiku-5-5", DAY)
    sizes = [10_000, 9_000]
    reckoned = estimate(sizes, 16_000, price, "batch")
    used = [Usage(3_600, 0, 0, 700, 600), Usage(3_300, 0, 0, 60, 0)]
    paid = sum(cost(u, price, "batch") for u in used)
    assert reckoned.low < paid < reckoned.high < reckoned.most
    assert reckoned.most == pytest.approx(
        sum(at_most(s, 16_000, price, "batch") for s in sizes)
    )
    assert per_thousand(used, price, "batch") == pytest.approx(500 * paid)
    worst = Usage(0, 0, 10_000, 16_000, 16_000)
    assert cost(worst, price, "batch") < at_most(10_000, 16_000, price, "batch")


def test_the_one_paid_run_costs_at_most_what_the_log_says() -> None:
    settings = vendors.settings_of(PILOT)
    fetch_small(data_root())
    sizes = [q.size for q in frontier.questions(data_root(), settings)]
    price = price_of(settings.vendor, settings.request["model"], DAY)
    found = estimate(sizes, settings.request["max_tokens"], price, "batch")
    assert len(sizes) == 528
    said = f"${found.low:.2f} to ${found.high:.2f}, and at most ${found.most:.2f}"
    assert said in LOG.read_text("utf-8")


def test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name() -> None:
    def listed(
        rows: list[dict[str, Any]], limit: int, more: bool = False
    ) -> vendors.Http:
        def call(method: str, path: str, body: bytes | None, kind: str) -> bytes:
            assert (method, path.partition("?")[2]) == ("GET", f"limit={limit}")
            return json.dumps({"data": rows, "has_more": more}).encode()

        return call

    def row(name: str, minute: int, size: int) -> dict[str, Any]:
        return {
            "id": name,
            "created_at": f"2026-12-30T09:{minute:02}:00Z",
            "request_counts": {"processing": size - 1, "succeeded": 1},
        }

    since = vendors.moment("2026-12-30T09:10:00+00:00")
    rows = [row("old", 9, 8), row("mine", 10, 8), row("larger", 11, 9)]
    anthropic, openai = vendors.VENDORS["anthropic"], vendors.VENDORS["openai"]
    found = anthropic.find(listed(rows, 1_000), "run", 1, since, 8)
    assert found == (["mine"], True)
    assert anthropic.find(listed(rows, 1_000, True), "run", 1, since, 8)[1]
    newer = listed(rows[1:], 1_000, True)
    assert anthropic.find(newer, "run", 1, since, 8) == (["mine"], False)
    assert anthropic.find(listed([], 1_000), "run", 1, since, 8) == ([], True)
    named: list[dict[str, Any]] = [
        {"id": "none", "metadata": None, "created_at": int(since) + 2},
        {
            "id": "other",
            "metadata": {"run": "run", "batch": "2"},
            "created_at": int(since) + 1,
        },
        {
            "id": "mine",
            "metadata": {"run": "run", "batch": "1"},
            "created_at": int(since),
        },
    ]
    assert openai.find(listed(named, 100), "run", 1, since, 8) == (["mine"], True)
    assert openai.find(listed(named, 100, True), "run", 1, since, 8) == (
        ["mine"],
        False,
    )
    assert openai.find(listed(named, 100, True), "run", 1, since + 1, 8)[1]


@pytest.mark.parametrize("status", ["completed", "expired", "cancelled"])
def test_answers_and_errors_of_an_ended_batch_come_together(status: str) -> None:
    state = {"status": status, "output_file_id": "good", "error_file_id": "bad"}

    def call(method: str, path: str, body: bytes | None, kind: str) -> bytes:
        file = path.split("/")[3]
        return (
            json.dumps(state).encode()
            if path.startswith("/v1/batches")
            else f'{{"of": "{file}"}}\n'.encode()
        )

    raw = vendors.VENDORS["openai"].answers(call, "made")
    assert raw is not None
    assert vendors.lines(raw) == [{"of": "good"}, {"of": "bad"}]
    state["status"] = "finalizing"
    assert vendors.VENDORS["openai"].answers(call, "made") is None
    state["status"] = "failed"
    with pytest.raises(vendors.FailedError):
        vendors.VENDORS["openai"].answers(call, "made")


class Loopback(BaseHTTPRequestHandler):
    seen: list[tuple[str, str, dict[str, str], bytes]]
    status = 200

    def do_POST(self) -> None:
        size = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(size)
        self.seen.append((self.command, self.path, dict(self.headers.items()), body))
        self.send_response(self.status)
        self.send_header("Location", "/elsewhere")
        self.send_header("Content-Length", "20" if self.status == 206 else "2")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def server() -> Iterator[HTTPServer]:
    Loopback.seen, Loopback.status = [], 200
    held = HTTPServer(("127.0.0.1", 0), Loopback)
    thread = threading.Thread(target=held.serve_forever)
    thread.start()
    yield held
    held.shutdown()
    thread.join()
    held.server_close()


def test_the_transport_tells_a_rejection_from_a_lost_call(server: HTTPServer) -> None:
    vendor = vendors.Anthropic()
    vendor.base = f"http://127.0.0.1:{server.server_port}"
    call = vendors.https(vendor, "made-key", timeout=5.0)
    assert call("POST", "/v1/made", b'{"a": 1}', vendors.JSON) == b"{}"
    method, path, headers, body = Loopback.seen[0]
    assert (method, path, body) == ("POST", "/v1/made", b'{"a": 1}')
    said = {k.lower(): v for k, v in headers.items()}
    assert said["authorization"] == "Bearer made-key"
    assert said["anthropic-version"] == "2026-10-21"
    assert said["content-type"] == vendors.JSON
    for status in vendors.REJECTED:
        Loopback.status = status
        with pytest.raises(vendors.RejectedError) as rejected:
            call("POST", "/v1/made", b"{}", vendors.JSON)
        assert rejected.value.status == status
        assert str(rejected.value) == f"{status} at POST /v1/made: {{}}"
    for status in (206, 302, 408, 409, 500, 502, 503, 504, 529):
        Loopback.status = status
        with pytest.raises(vendors.LostError):
            call("POST", "/v1/made", b"{}", vendors.JSON)
    assert {path for _, path, _, _ in Loopback.seen} == {"/v1/made"}


def test_a_server_that_is_gone_is_a_lost_call(server: HTTPServer) -> None:
    vendor = vendors.OpenAI()
    vendor.base = "http://127.0.0.1:1"
    with pytest.raises(vendors.LostError):
        vendors.https(vendor, "made-key", timeout=2.0)("GET", "/", None, vendors.JSON)
