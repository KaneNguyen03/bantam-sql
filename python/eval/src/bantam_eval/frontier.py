import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from bantam_data import evening, manifest, prompt
from bantam_data.fetch import data_root, fetch_small
from bantam_data.sources import SCHEMAS, TEMPLATE

from bantam_eval import audit
from bantam_eval.cost import at_most, cost, estimate, per_thousand, price_of
from bantam_eval.vendors import (
    BAD_REQUEST,
    CANCELED,
    CUT,
    FINAL,
    REFUSED,
    SLOW_DOWN,
    VENDORS,
    Answer,
    FailedError,
    Http,
    LostError,
    RejectedError,
    Settings,
    UnreadError,
    Vendor,
    batch_file,
    https,
    is_model,
    lines,
    run_name,
    settings_of,
)

ROOT = Path(__file__).resolve().parents[4]
MANIFEST = ROOT / "testsets" / "manifest.json"
GATE = ROOT / "docs" / "results" / "entry-04b" / "result.json"
MODE = "batch"
FIRST_BATCH = 8
ATTEMPTS = 3
LOOKS = 5
POLL_SECONDS = 60.0
PAUSE_SECONDS = 900.0
CLOCK_MARGIN = 86_400.0
LATE_LIST = 3_600.0
FINISH = {CUT: "length", REFUSED: "refused"}
Now = Callable[[], dt.datetime]
Sleep = Callable[[float], None]


class StoppedError(Exception):
    pass


class AnewError(StoppedError):
    pass


@dataclass(frozen=True)
class Question:
    id: int
    hash: str
    messages: list[dict[str, str]]

    @property
    def alone(self) -> str | None:
        one = len(self.messages) == 1
        return prompt.digest(self.messages[0]["content"]) if one else None

    @property
    def size(self) -> int:
        return sum(len(m["content"].encode()) for m in self.messages)


@dataclass
class Batch:
    number: int
    ids: list[int]
    at: str
    price: dict[str, Any]
    most: float
    commit: str
    vendor_id: str | None = None
    searched: bool = False
    not_created_by: str | None = None
    answers: list[Answer] | None = None

    @property
    def paid(self) -> float:
        return sum(cost(a.usage, self.price, MODE) for a in self.answers or ())

    @property
    def unsure(self) -> float:
        return self.most if self.not_created_by == "person" else 0.0


@dataclass
class Ledger:
    path: Path
    events: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        raw = self.path.read_bytes() if self.path.exists() else b""
        whole = raw[: raw.rfind(b"\n") + 1]
        if whole != raw:
            store(self.path, whole)
        self.events = lines(whole)

    def add(self, event: str, **values: Any) -> None:
        line = json.dumps({"event": event, **values}, ensure_ascii=False)
        with self.path.open("ab") as file:
            file.write(line.encode() + b"\n")
            file.flush()
            os.fsync(file.fileno())
        self.events.append(json.loads(line))


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def store(path: Path, raw: bytes) -> None:
    half = path.with_name(path.name + ".half")
    with half.open("wb") as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    half.replace(path)


def questions(root: Path, settings: Settings) -> list[Question]:
    template = prompt.answer_form((root / TEMPLATE.name).read_text("utf-8"))
    schemas: dict[str, str] = json.loads((root / SCHEMAS.name).read_text("utf-8"))
    records = [manifest.item(r) for r in manifest.load_sets(root)[settings.set]]
    by_id = {r.question_id: r for r in records}
    rows = json.loads(MANIFEST.read_text("utf-8"))["rows"]
    out = []
    for turn in evening.order(rows, (settings.part,)):
        current = by_id[turn.id]
        shown = settings.form == "worked examples"
        examples = prompt.draw_examples(current, records) if shown else ()
        said = prompt.turns(template, schemas, current, examples)
        if prompt.digest(prompt.granite_chat(said)) != turn.hash:
            raise ValueError(f"{turn.id}: the prompt does not match the manifest")
        out.append(Question(turn.id, turn.hash, [asdict(m) for m in said]))
    return out


def requests(
    vendor: Vendor, settings: Settings, run: str, chosen: Sequence[Question]
) -> bytes:
    made = (
        vendor.request(
            f"{run}-{q.id}", {**settings.request, vendor.messages_key: q.messages}
        )
        for q in chosen
    )
    return b"".join(json.dumps(r, ensure_ascii=False).encode() + b"\n" for r in made)


def held(folder: Path, vendor: Vendor, events: list[dict[str, Any]]) -> list[Batch]:
    found: dict[int, Batch] = {}
    for e in events:
        if e["event"] == "sending":
            found[e["batch"]] = Batch(
                e["batch"], e["ids"], e["at"], e["price"], e["most_usd"], e["commit"]
            )
        elif e["event"] == "created":
            found[e["batch"]].vendor_id = e["id"]
            found[e["batch"]].searched = e["found"]
        elif e["event"] == "not ours":
            found[e["batch"]].vendor_id = None
            found[e["batch"]].searched = False
        elif e["event"] == "not created":
            found[e["batch"]].not_created_by = e["by"]
        elif e["event"] == "answers":
            raw = batch_file(folder, e["batch"], "answers").read_bytes()
            if sha256(raw) != e["sha256"]:
                raise UnreadError(f"batch {e['batch']}: not the answers that came")
            found[e["batch"]].answers = [vendor.read(line) for line in lines(raw)]
    return list(found.values())


def question_of(answer: Answer) -> int:
    return int(answer.custom_id.rpartition("-")[2])


def settled(batches: Sequence[Batch]) -> dict[int, tuple[Batch, Answer]]:
    out: dict[int, tuple[Batch, Answer]] = {}
    for batch in batches:
        for answer in batch.answers or ():
            if answer.outcome in FINAL:
                out.setdefault(question_of(answer), (batch, answer))
    return out


def check(batches: Sequence[Batch], settings: Settings) -> None:
    seen = [a for b in batches for a in b.answers or ()]
    refused = [a for a in seen if a.outcome == BAD_REQUEST]
    if refused and not settled(batches):
        a = refused[0]
        raise AnewError(
            f"{question_of(a)}: the vendor refuses it, {a.reason}. Nothing is answered "
            "yet: put it right and begin in a new folder"
        )
    priced = VENDORS[settings.vendor].priced
    places = {a.ran for a in seen if a.outcome in FINAL} - {priced}
    if places:
        ran = "; ".join(f"{place}, {tier}" for place, tier in places)
        told = (
            f"answers ran at {ran}, and the prices hold for {priced[0]}, {priced[1]} "
            "only. The place is a setting of the workspace: make its default inference "
            "geo global. The tier is none: ask the vendor before anything more is paid"
        )
        if len(settled(batches)) > FIRST_BATCH:
            raise StoppedError(told)
        raise AnewError(f"{told}. Then begin in a new folder: this run gets no record")
    models = {a.model for a in seen if a.model is not None}
    asked = settings.request["model"]
    if len(models) > 1 or not all(is_model(m, asked) for m in models):
        raise StoppedError(f"{sorted(models)} answered, {asked} was asked")
    if settings.thinking == "off" and any(a.thought for a in seen):
        raise StoppedError("the model thought, though the settings switch it off")


@dataclass
class Runner:
    folder: Path
    settings: Settings
    questions: Sequence[Question]
    call: Http
    limit_usd: float
    commit: str
    now: Now
    sleep: Sleep

    def __post_init__(self) -> None:
        self.vendor = VENDORS[self.settings.vendor]
        self.ledger = Ledger(self.folder / "ledger.jsonl")
        self.most = int(self.settings.request[self.vendor.limit_key])
        if not self.ledger.events:
            now = self.now()
            reckoned = estimate(
                [q.size for q in self.questions], self.most, self.price(now), MODE
            )
            self.ledger.add(
                "run",
                at=now.isoformat(),
                settings_sha256=self.settings.sha256,
                questions=len(self.questions),
                estimate_usd=asdict(reckoned),
            )
        if self.ledger.events[0]["settings_sha256"] != self.settings.sha256:
            raise StoppedError("this folder holds a run with other settings")
        self.name = run_name(self.ledger.events[0])
        self.earlier = {b.number for b in self.batches() if b.answers is not None}

    def price(self, now: dt.datetime) -> dict[str, Any]:
        day = now.astimezone(dt.UTC).date().isoformat()
        return price_of(self.settings.vendor, self.settings.request["model"], day)

    def batches(self) -> list[Batch]:
        return held(self.folder, self.vendor, self.ledger.events)

    def not_created(self, number: int) -> None:
        lost = [b for b in self.batches() if b.vendor_id is None]
        batch = next((b for b in lost if b.number == number), None)
        if batch is None or batch.not_created_by:
            raise StoppedError(f"batch {number} is not one whose sending was lost")
        sent = dt.datetime.fromisoformat(batch.at)
        if (self.now() - sent).total_seconds() < LATE_LIST:
            raise StoppedError(f"batch {number} was sent less than an hour ago: wait")
        try:
            fits = self.could_be(batch)
        except (LostError, RejectedError) as error:
            raise StoppedError(f"the vendor's list cannot be read: {error}") from error
        if fits:
            raise StoppedError(
                f"the vendor lists a batch that could be batch {number}: start again "
                "without --not-created"
            )
        self.ledger.add("not created", batch=number, by="person")

    def could_be(self, batch: Batch) -> list[str]:
        since = dt.datetime.fromisoformat(batch.at).timestamp() - CLOCK_MARGIN
        known = {e.get("id") for e in self.ledger.events}
        listed, whole = self.vendor.find(
            self.call, self.name, batch.number, since, len(batch.ids)
        )
        fits = [i for i in listed if i not in known]
        if not fits and not whole:
            raise LostError("it ends before it reaches back to the sending")
        return fits

    def tries(self, batches: Sequence[Batch], question: int) -> int:
        return sum(
            question in b.ids and b.answers is not None and b.number not in self.earlier
            for b in batches
        )

    def go(self) -> None:
        while True:
            batches = self.batches()
            check(batches, self.settings)
            waiting = [b for b in batches if not b.not_created_by and b.answers is None]
            if waiting:
                self.follow(waiting[0])
                continue
            answered = settled(batches)
            missing = [q for q in self.questions if q.id not in answered]
            if not missing:
                return
            tried = max(self.tries(batches, q.id) for q in missing)
            if tried >= ATTEMPTS:
                last = batches[-1].answers or ()
                reasons = {a.reason for a in last if a.outcome not in FINAL}
                raise StoppedError(
                    f"{ATTEMPTS} errors of the vendor to one question, last "
                    f"{', '.join(sorted(reasons))}. Start again when that is in order"
                )
            if tried:
                self.sleep(PAUSE_SECONDS * tried)
            self.send(missing if answered else missing[:FIRST_BATCH], batches)

    def send(self, missing: Sequence[Question], batches: Sequence[Batch]) -> None:
        now = self.now()
        price, unsure = self.price(now), sum(b.unsure for b in batches)
        spent = unsure + sum(b.paid for b in batches)
        chosen: list[Question] = []
        most = 0.0
        for q in missing:
            more = at_most(q.size, self.most, price, MODE)
            if spent + most + more > self.limit_usd:
                break
            chosen.append(q)
            most += more
        if not chosen:
            raise StoppedError(
                f"${spent:.4f} spent, ${unsure:.4f} of it for batches said to be not "
                f"created, and the next question may pass the limit of "
                f"${self.limit_usd}"
            )
        number = len(batches) + 1
        raw = requests(self.vendor, self.settings, self.name, chosen)
        store(batch_file(self.folder, number, "requests"), raw)
        self.ledger.add(
            "sending",
            batch=number,
            at=now.isoformat(),
            commit=self.commit,
            ids=[q.id for q in chosen],
            requests_sha256=sha256(raw),
            most_usd=most,
            limit_usd=self.limit_usd,
            price=price,
        )
        try:
            made = self.vendor.send(self.call, raw, self.name, number)
        except RejectedError as error:
            self.ledger.add(
                "not created", batch=number, by="vendor", status=error.status
            )
            raise StoppedError(f"batch {number} was rejected: {error}") from error
        except LostError:
            return
        self.ledger.add("created", batch=number, id=made, found=False)

    def follow(self, batch: Batch) -> None:
        if batch.vendor_id is None:
            self.look_for(batch)
            return
        try:
            raw = self.vendor.answers(self.call, batch.vendor_id)
        except LostError:
            raw = None
        except FailedError as error:
            self.ledger.add(
                "not created", batch=batch.number, by="vendor", status=error.status
            )
            raise StoppedError(f"batch {batch.number}: {error}") from error
        except RejectedError as error:
            if error.status != SLOW_DOWN:
                raise StoppedError(f"batch {batch.number}: {error}") from error
            raw = None
        if raw is None:
            self.sleep(POLL_SECONDS)
            return
        store(batch_file(self.folder, batch.number, "answers"), raw)
        came = sorted(str(line["custom_id"]) for line in lines(raw))
        if batch.searched and not any(i.startswith(f"{self.name}-") for i in came):
            self.ledger.add("not ours", batch=batch.number, id=batch.vendor_id)
            return
        if came != sorted(f"{self.name}-{i}" for i in batch.ids):
            raise StoppedError(f"batch {batch.number}: not one answer to each question")
        self.ledger.add(
            "answers",
            batch=batch.number,
            at=self.now().isoformat(),
            sha256=sha256(raw),
        )
        stopped = sum(self.vendor.read(x).reason == CANCELED for x in lines(raw))
        if stopped:
            raise StoppedError(
                f"batch {batch.number}: somebody cancelled it at the vendor's, and "
                f"{stopped} questions have no answer. Start again to ask them"
            )

    def look_for(self, batch: Batch) -> None:
        looks = 0
        for _ in range(LOOKS):
            self.sleep(POLL_SECONDS)
            with contextlib.suppress(LostError, RejectedError):
                fits = self.could_be(batch)
                looks += 1
                if fits:
                    self.ledger.add(
                        "created", batch=batch.number, id=fits[0], found=True
                    )
                    return
        raise StoppedError(
            f"batch {batch.number}: its sending was lost. {looks} of {LOOKS} looks at "
            "the vendor's list succeeded, and none shows a batch that could be it. "
            "Start again later: a batch that is there is found. If the vendor's own "
            "page does not show it an hour after the sending, start with "
            f"--not-created {batch.number}; the most it can cost then counts as spent"
        )

    def finish(self) -> dict[str, Any]:
        batches = self.batches()
        answers = settled(batches)
        part = self.settings.part
        rows = [
            {
                "part": part.name,
                "set": part.set,
                "id": q.id,
                "form": part.form,
                "hash": q.hash,
                "prompt_user": q.alone,
                "text": "" if answer.outcome == REFUSED else answer.text,
                "tokens_in": answer.usage.input
                + answer.usage.cached
                + answer.usage.written,
                "tokens_out": answer.usage.output,
                "finish": FINISH.get(answer.outcome, "eos"),
            }
            for q in self.questions
            for _, answer in [answers[q.id]]
        ]
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        store(self.folder / "replies.jsonl", text.encode())
        record = self.record(batches, answers)
        store(self.folder / "run.json", json.dumps(record, indent=1).encode() + b"\n")
        return record

    def record(
        self,
        batches: Sequence[Batch],
        answers: dict[int, tuple[Batch, Answer]],
    ) -> dict[str, Any]:
        first = self.ledger.events[0]
        models = {a.model for _, a in answers.values()}
        used = [a.usage for _, a in answers.values()]
        price = batches[-1].price
        outcomes = [a.outcome for b in batches for a in b.answers or ()]
        commits = list(dict.fromkeys(b.commit for b in batches))
        return {
            "settings": {
                "model": self.settings.request["model"],
                "revision": " ".join(sorted(str(m) for m in models)),
                "sha256": self.settings.sha256,
                "request": self.settings.request,
            },
            "commit": commits[-1],
            "commits": commits,
            "sessions": [
                {"start": first["at"], "end": self.ledger.events[-1].get("at")}
            ],
            "questions": len(answers),
            "outcomes": {o: outcomes.count(o) for o in sorted(set(outcomes))},
            "tokens": {
                key: sum(getattr(u, key) for u in used)
                for key in ("input", "cached", "written", "output", "thinking")
            },
            "thinking": {
                "setting": self.settings.thinking,
                "answers": sum(a.thought for _, a in answers.values()),
            },
            "cost_usd": {
                "estimate": first["estimate_usd"],
                "paid": sum(b.paid for b in batches),
                "said_not_created_at_most": sum(b.unsure for b in batches),
                "per_thousand_batch": per_thousand(used, price, "batch"),
                "per_thousand_standard": per_thousand(used, price, "standard"),
                "price": price,
            },
            "batches": [
                {
                    "batch": b.number,
                    "id": b.vendor_id,
                    "sent": b.at,
                    "questions": len(b.ids),
                    "commit": b.commit,
                    "found_by_search": b.searched,
                    "not_created_by": b.not_created_by,
                }
                for b in batches
            ],
            "ledger_sha256": sha256(self.ledger.path.read_bytes()),
            "replies_sha256": sha256((self.folder / "replies.jsonl").read_bytes()),
            "files_sha256": audit.files_sha256(self.folder),
        }


@contextlib.contextmanager
def alone(folder: Path) -> Iterator[None]:
    with contextlib.closing(
        sqlite3.connect(folder / "lock", timeout=0, isolation_level=None)
    ) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as error:
            raise StoppedError("another runner works in this folder") from error
        yield


def git(*words: str) -> str:
    done = subprocess.run(
        ["git", *words], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def settled_form() -> str:
    if not GATE.exists():
        raise StoppedError(
            "the gate of plan entry 4b is not read yet, and it settles the prompt of "
            "every row: no paid run before its result is stored"
        )
    adopted = json.loads(GATE.read_text("utf-8"))["found"]["adopted"]
    return "table lines" if adopted else "no examples"


def reckoning(settings: Settings, asked: Sequence[Question]) -> dict[str, Any]:
    day = dt.datetime.now(dt.UTC).date().isoformat()
    price = price_of(settings.vendor, settings.request["model"], day)
    limit = int(settings.request[VENDORS[settings.vendor].limit_key])
    sizes = [q.size for q in asked]
    return {
        "questions": len(asked),
        "prompt_bytes": sum(sizes),
        "price_read": price["read"],
        "usd": {
            m: asdict(estimate(sizes, limit, price, m)) for m in (MODE, "standard")
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m bantam_eval.frontier")
    parser.add_argument("job", choices=("estimate", "run", "record"))
    parser.add_argument("settings", type=Path)
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--limit-usd", type=float)
    parser.add_argument("--not-created", type=int)
    given = parser.parse_args()
    settings = settings_of(given.settings)
    fetch_small(data_root())
    asked = questions(data_root(), settings)
    if given.job == "estimate":
        print(json.dumps(reckoning(settings, asked), indent=1))
        return 0
    if given.folder is None or given.folder.resolve().is_relative_to(ROOT):
        parser.error("name a folder outside the repository: the answers stay there")
    if given.job == "record":
        found = audit.findings(given.folder, settings)
        for finding in found:
            print(finding, file=sys.stderr)
        if not found:
            print((given.folder / "run.json").read_text("utf-8"), end="")
        return 1 if found else 0
    vendor = VENDORS[settings.vendor]
    key = os.environ.get(vendor.key_name)
    if not key or given.limit_usd is None:
        parser.error(f"a run needs {vendor.key_name} and --limit-usd")
    if git("status", "--porcelain"):
        parser.error("commit first: a paid run names the commit it ran from")
    try:
        form = settled_form()
        if settings.form != form:
            raise StoppedError(f"the gate settled the form {form!r}, not this one")
        given.folder.mkdir(parents=True, exist_ok=True)
        with alone(given.folder):
            runner = Runner(
                given.folder,
                settings,
                asked,
                https(vendor, key),
                given.limit_usd,
                git("rev-parse", "HEAD"),
                lambda: dt.datetime.now(dt.UTC),
                time.sleep,
            )
            if given.not_created is not None:
                runner.not_created(given.not_created)
            runner.go()
            runner.finish()
    except (StoppedError, ValueError) as error:
        print(f"stopped: {error}", file=sys.stderr)
        ledger = given.folder / "ledger.jsonl"
        answered = ledger.exists() and b'{"event": "answers"' in ledger.read_bytes()
        if answered and not isinstance(error, AnewError):
            print(
                "Keep this folder: its answers are paid for. If the run can go on, it "
                "goes on in this folder; a --not-created that was taken is not given "
                "again",
                file=sys.stderr,
            )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
