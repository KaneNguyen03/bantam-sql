import argparse
import ctypes
import datetime as dt
import hashlib
import importlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MANIFEST = ROOT / "testsets" / "manifest.json"
MODEL = "ibm-granite/granite-4.1-3b"
REVISION = "c0650403e44e78ec0262dab1c90914c65b196c4e"
ANSWER_LIMIT = 1024
MAX_ROWS = 16
ROOM = 256
MARGIN = 0.7
RESERVE_BYTES = 1 << 30
SLOW = 3.0
CALIBRATION_PROMPTS = 100
FORECAST_MINUTES = (40, 90, 180)
EXIT_DONE = 0
EXIT_BUSY = 20
EXIT_STOPPED = 21
EXIT_ABORTED = 22
EXIT_REFUSED = 23
MEM_FLOOR_GB = 2.0
MEM_LOW_SECONDS = 30.0
DRIVE_FLOOR_GB = 50.0
LOAD_DROP_GB = 16.6
JOB_TAG = "job=bantam-generate"
WINDOWS_DLL = "windll"
FORM_KEYS = {
    "no examples": "prompt",
    "worked examples": "prompt_examples",
    "full template": "prompt_full_template",
}
SETTINGS = ("model", "revision", "answer_limit", "max_rows", "prompts", "manifest")


@dataclass
class Prompt:
    part: str
    form: str
    set: str
    id: int
    block: int
    position: int
    hash: str
    text: str
    reference: str
    tokens: int = 0

    @property
    def key(self) -> tuple[str, str, int]:
        return (self.form, self.set, self.id)


@dataclass(frozen=True)
class Reply:
    text: str
    tokens_out: int
    finish: str


@dataclass(frozen=True)
class Health:
    memory_gb: float
    drive_gb: float


class Stopped(Exception):
    pass


class Engine(Protocol):
    out_of_memory: type[BaseException]

    def count(self, texts: Sequence[str]) -> list[int]: ...

    def generate(
        self,
        texts: Sequence[str],
        limit: int,
        stop: Callable[[], bool],
        force: bool = False,
    ) -> list[Reply]: ...

    def free_and_total(self) -> tuple[int, int]: ...

    def allocated(self) -> int: ...

    def peak(self) -> int: ...

    def reset(self) -> None: ...

    def describe(self) -> dict[str, Any]: ...


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def commit() -> str | None:
    git = ROOT / ".git"
    try:
        head = (git / "HEAD").read_text("utf-8").strip()
        if not head.startswith("ref: "):
            return head
        ref = head[5:]
        loose = git / ref
        if loose.exists():
            return loose.read_text("utf-8").strip()
        for line in (git / "packed-refs").read_text("utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split()[0]
    except OSError:
        return None
    return None


def load_prompts(path: Path) -> list[Prompt]:
    fields = Prompt.__dataclass_fields__
    prompts = []
    for line in path.read_text("utf-8").splitlines():
        record = json.loads(line)
        prompts.append(Prompt(**{k: v for k, v in record.items() if k in fields}))
    return prompts


def check_hashes(prompts: list[Prompt], rows: list[dict[str, Any]]) -> list[str]:
    pinned = {(r["set"], r["id"]): r for r in rows}
    problems = []
    seen = set()
    for p in prompts:
        row = pinned.get((p.set, p.id))
        expected = row.get(FORM_KEYS.get(p.form, "")) if row else None
        actual = hashlib.sha256(p.text.encode()).hexdigest()[:16]
        if expected is None or expected != p.hash or actual != p.hash:
            problems.append(f"{p.part} {p.id}: hash {actual} is not the manifest's")
        if p.key in seen:
            problems.append(f"{p.part} {p.id}: twice in the prompts file")
        seen.add(p.key)
    return problems


def blocks(prompts: list[Prompt]) -> Iterator[list[Prompt]]:
    current: list[Prompt] = []
    for p in prompts:
        if current and (p.part, p.block) != (current[0].part, current[0].block):
            yield current
            current = []
        current.append(p)
    if current:
        yield current


def batches(
    block: list[Prompt], budget: int, limit: int, rows: int = MAX_ROWS
) -> list[list[Prompt]]:
    room = min(limit, ROOM)
    out: list[list[Prompt]] = []
    current: list[Prompt] = []
    for p in sorted(block, key=lambda p: (p.tokens, p.position)):
        widest = max([q.tokens for q in current] + [p.tokens])
        if current and (
            len(current) + 1 > rows or (len(current) + 1) * (widest + room) > budget
        ):
            out.append(current)
            current = []
        current.append(p)
    if current:
        out.append(current)
    return out


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.records = self.repair()

    def repair(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        data = self.path.read_bytes()
        good = data[: data.rfind(b"\n") + 1]
        records = []
        for line in good.decode("utf-8").splitlines():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                break
        kept = b"".join(
            json.dumps(r, ensure_ascii=False).encode() + b"\n" for r in records
        )
        if kept != data:
            self.path.write_bytes(kept)
        return records

    def done(self) -> set[tuple[str, str, int]]:
        return {(r["form"], r["set"], r["id"]) for r in self.records}

    def write(self, records: list[dict[str, Any]]) -> None:
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            for r in records:
                handle.write(json.dumps(r, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self.records.extend(records)


class Slot:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.line: str | None = None

    def first_line(self) -> str | None:
        try:
            with self.path.open(encoding="utf-8") as handle:
                return handle.readline().rstrip("\r\n")
        except FileNotFoundError:
            return None
        except OSError:
            return ""

    def take(self) -> bool:
        line = f"{JOB_TAG} started={now()} pid={os.getpid()}"
        try:
            with self.path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")
        except FileExistsError:
            return False
        self.line = line
        return True

    def ours(self) -> bool:
        return self.line is not None and self.first_line() == self.line

    def release(self) -> bool:
        if not self.ours():
            return False
        self.path.unlink(missing_ok=True)
        self.line = None
        return True


class Guard:
    def __init__(
        self,
        stop_file: Path,
        slot: Slot,
        deadline: float | None,
        health: Callable[[], Health],
        poll: float = 2.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.stop_file = stop_file
        self.slot = slot
        self.deadline = deadline
        self.health = health
        self.poll = poll
        self.clock = clock
        self.reason: str | None = None
        self.low_since: float | None = None
        self.lowest = Health(1e9, 1e9)
        self.event = threading.Event()
        self.thread = threading.Thread(target=self.watch, daemon=True)

    def check(self) -> str | None:
        if self.reason:
            return self.reason
        state = self.health()
        self.lowest = Health(
            min(self.lowest.memory_gb, state.memory_gb),
            min(self.lowest.drive_gb, state.drive_gb),
        )
        moment = self.clock()
        if state.memory_gb < MEM_FLOOR_GB:
            self.low_since = self.low_since if self.low_since is not None else moment
        else:
            self.low_since = None
        if self.stop_file.exists():
            self.reason = "stop-file"
        elif not self.slot.ours():
            self.reason = "slot-lost"
        elif self.deadline is not None and moment >= self.deadline:
            self.reason = "deadline"
        elif state.drive_gb < DRIVE_FLOOR_GB:
            self.reason = "disk"
        elif self.low_since is not None and moment - self.low_since >= MEM_LOW_SECONDS:
            self.reason = "memory"
        if self.reason:
            self.event.set()
        return self.reason

    def watch(self) -> None:
        while not self.event.wait(self.poll):
            self.check()

    def start(self) -> "Guard":
        self.check()
        self.thread.start()
        return self

    def stopped(self) -> bool:
        return self.event.is_set()

    def close(self) -> None:
        self.event.set()


@dataclass
class Timing:
    observed: list[tuple[float, float, float]] = field(default_factory=list)

    def add(self, batch: list[Prompt], replies: list[Reply], seconds: float) -> None:
        prefill = len(batch) * max(p.tokens for p in batch)
        steps = max(r.tokens_out for r in replies)
        self.observed.append((float(prefill), float(steps), seconds))

    def fit(self) -> tuple[float, float, float] | None:
        if len(self.observed) < 3:
            return None
        xs = [(1.0, a, b) for a, b, _ in self.observed]
        ys = [s for *_, s in self.observed]
        normal = [[sum(x[i] * x[j] for x in xs) for j in range(3)] for i in range(3)]
        right = [sum(x[i] * y for x, y in zip(xs, ys, strict=True)) for i in range(3)]
        solved = solve(normal, right)
        if solved is None or solved[1] < 0 or solved[2] < 0:
            total = sum(a + 0.0 for a, _, _ in self.observed) or 1.0
            return (0.0, sum(ys) / total, 0.0)
        return solved

    def mean_steps(self) -> float:
        return sum(b for _, b, _ in self.observed) / max(len(self.observed), 1)

    def predict(self, batch: list[Prompt]) -> float | None:
        fitted = self.fit()
        if fitted is None:
            return None
        c, a, b = fitted
        return c + a * len(batch) * max(p.tokens for p in batch) + b * self.mean_steps()


def solve(
    matrix: list[list[float]], right: list[float]
) -> tuple[float, float, float] | None:
    m = [[*row, r] for row, r in zip(matrix, right, strict=True)]
    n = len(m)
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(n):
            if r != col:
                factor = m[r][col] / m[col][col]
                m[r] = [x - factor * y for x, y in zip(m[r], m[col], strict=True)]
    return (m[0][n] / m[0][0], m[1][n] / m[1][1], m[2][n] / m[2][2])


def forecast(
    prompts: list[Prompt],
    done: set[tuple[str, str, int]],
    timing: Timing,
    budget: int,
    limit: int,
    spent: float,
) -> dict[str, Any]:
    total: dict[str, int] = {}
    answered: dict[str, int] = {}
    for p in prompts:
        total[p.part] = total.get(p.part, 0) + 1
        answered[p.part] = answered.get(p.part, 0) + (p.key in done)
    clock = spent
    marks = [m * 60.0 for m in FORECAST_MINUTES]
    reached = []
    for block in blocks([p for p in prompts if p.key not in done]):
        for batch in batches(block, budget, limit):
            clock += timing.predict(batch) or 0.0
            while marks and clock > marks[0]:
                reached.append(
                    {"minutes": marks.pop(0) / 60, "answered": dict(answered)}
                )
            answered[batch[0].part] += len(batch)
    reached += [{"minutes": m / 60, "answered": dict(answered)} for m in marks]
    return {"marks": reached, "total": total, "all_by_minutes": round(clock / 60, 1)}


def readable(found: dict[str, Any]) -> str:
    lines = []
    for mark in found["marks"]:
        reached = "; ".join(
            f"{part} {n} of {found['total'][part]}"
            for part, n in mark["answered"].items()
            if n
        )
        lines.append(f"by {mark['minutes']:g} min: {reached or 'nothing'}")
    lines.append(f"all by {found['all_by_minutes']} min")
    return " | ".join(lines)


def attempt(
    engine: Engine, batch: list[Prompt], limit: int, stop: Callable[[], bool]
) -> tuple[list[tuple[Prompt, Reply, float, int]], int | None]:
    started = time.monotonic()
    try:
        replies = engine.generate([p.text for p in batch], limit, stop)
    except Stopped:
        raise
    except engine.out_of_memory:
        engine.reset()
        failed = len(batch) * (max(p.tokens for p in batch) + min(limit, ROOM))
        if len(batch) == 1:
            return [(batch[0], Reply("", 0, "out_of_memory"), 0.0, 1)], failed
        half = len(batch) // 2
        first, low = attempt(engine, batch[:half], limit, stop)
        second, other = attempt(engine, batch[half:], limit, stop)
        return first + second, min(x for x in (failed, low, other) if x is not None)
    if stop():
        raise Stopped
    seconds = time.monotonic() - started
    return [
        (p, r, seconds, len(batch)) for p, r in zip(batch, replies, strict=True)
    ], None


def calibrate(
    engine: Engine, probes: list[Prompt], limit: int, stop: Callable[[], bool]
) -> dict[str, Any]:
    engine.reset()
    weights = engine.allocated()
    free, total = engine.free_and_total()
    tried = []
    for probe in probes:
        started = time.monotonic()
        try:
            engine.generate([probe.text], limit, stop, force=True)
        except engine.out_of_memory:
            engine.reset()
            tried.append({"part": probe.part, "id": probe.id, "tokens": probe.tokens})
            continue
        if stop():
            raise Stopped
        extra = max(engine.peak() - weights, 1)
        per_token = extra / (probe.tokens + limit)
        budget = int(max(free - RESERVE_BYTES, 0) / per_token * MARGIN)
        engine.reset()
        return {
            "probe": {"part": probe.part, "id": probe.id, "tokens": probe.tokens},
            "out_of_memory_alone": tried,
            "probe_seconds": round(time.monotonic() - started, 2),
            "card_total_bytes": total,
            "free_after_load_bytes": free,
            "weights_bytes": weights,
            "probe_extra_bytes": extra,
            "bytes_per_token": round(per_token),
            "budget_tokens": budget,
        }
    raise Stopped


def gpu_query() -> dict[str, Any]:
    try:
        out = (
            subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.used,memory.total,driver_version",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
            .stdout.strip()
            .splitlines()[0]
        )
        name, used, total, driver = (x.strip() for x in out.split(","))
        return {
            "name": name,
            "used_mib": int(used),
            "total_mib": int(total),
            "driver": driver,
        }
    except (OSError, IndexError, ValueError, subprocess.SubprocessError) as error:
        return {"error": f"{type(error).__name__}: {error}"}


def system_health() -> Health:
    if sys.platform == "win32":
        fields = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)]
        names = (
            "total",
            "avail",
            "page",
            "avail_page",
            "virtual",
            "avail_virtual",
            "ext",
        )
        status = type(
            "MemoryStatus",
            (ctypes.Structure,),
            {"_fields_": fields + [(n, ctypes.c_ulonglong) for n in names]},
        )()
        status.dwLength = ctypes.sizeof(status)
        getattr(ctypes, WINDOWS_DLL).kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        memory = status.avail / 2**30
        drive = os.environ.get("SystemDrive", "C:") + "\\"
    else:
        memory = 1e9
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                memory = int(line.split()[1]) / 2**20
        drive = "/"
    return Health(memory, shutil.disk_usage(drive).free / 2**30)


def below_normal_priority() -> None:
    if sys.platform == "win32":
        kernel = getattr(ctypes, WINDOWS_DLL).kernel32
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000)


class Card:
    def __init__(self, model: str, revision: str) -> None:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("USE_HUB_KERNELS", "NO")
        self.torch = importlib.import_module("torch")
        self.transformers = importlib.import_module("transformers")
        started = time.monotonic()
        self.tokenizer = self.transformers.AutoTokenizer.from_pretrained(
            model, revision=revision
        )
        self.tokenizer.padding_side = "left"
        self.model = self.transformers.AutoModelForCausalLM.from_pretrained(
            model, revision=revision, dtype=self.torch.bfloat16, device_map="cuda"
        ).eval()
        self.load_seconds = round(time.monotonic() - started, 2)
        self.out_of_memory: type[BaseException] = self.torch.OutOfMemoryError
        self.eos = int(self.tokenizer.eos_token_id)
        pad = self.tokenizer.pad_token_id
        self.pad = self.eos if pad is None else int(pad)
        self.revision = getattr(self.model.config, "_commit_hash", None)

    def count(self, texts: Sequence[str]) -> list[int]:
        encoded = self.tokenizer(list(texts), add_special_tokens=False)["input_ids"]
        return [len(ids) for ids in encoded]

    def halt(self, stop: Callable[[], bool]) -> Any:
        torch = self.torch

        def call(_: Any, input_ids: Any, scores: Any, **kwargs: Any) -> Any:
            return torch.full(
                (input_ids.shape[0],), stop(), dtype=torch.bool, device=input_ids.device
            )

        kind = type("Halt", (self.transformers.StoppingCriteria,), {"__call__": call})
        return self.transformers.StoppingCriteriaList([kind()])

    def generate(
        self,
        texts: Sequence[str],
        limit: int,
        stop: Callable[[], bool],
        force: bool = False,
    ) -> list[Reply]:
        batch = self.tokenizer(
            list(texts), add_special_tokens=False, return_tensors="pt", padding=True
        ).to("cuda")
        with self.torch.inference_mode():
            out = self.model.generate(
                **batch,
                max_new_tokens=limit,
                min_new_tokens=limit if force else None,
                do_sample=False,
                num_beams=1,
                temperature=None,
                top_p=None,
                top_k=None,
                pad_token_id=self.pad,
                eos_token_id=self.eos,
                stopping_criteria=self.halt(stop),
            )
        if stop():
            raise Stopped
        replies = []
        for ids in out[:, batch["input_ids"].shape[1] :].tolist():
            if self.eos in ids:
                end = ids.index(self.eos)
                text = self.tokenizer.decode(ids[:end], skip_special_tokens=False)
                replies.append(Reply(text, end + 1, "eos"))
            else:
                text = self.tokenizer.decode(ids, skip_special_tokens=False)
                replies.append(Reply(text, len(ids), "length"))
        return replies

    def free_and_total(self) -> tuple[int, int]:
        free, total = self.torch.cuda.mem_get_info()
        return int(free), int(total)

    def allocated(self) -> int:
        return int(self.torch.cuda.memory_allocated())

    def peak(self) -> int:
        return int(self.torch.cuda.max_memory_allocated())

    def reset(self) -> None:
        self.torch.cuda.empty_cache()
        self.torch.cuda.reset_peak_memory_stats()

    def describe(self) -> dict[str, Any]:
        versions = {
            name: importlib.metadata.version(name)
            for name in ("torch", "transformers", "tokenizers", "safetensors")
        }
        return {
            "model_revision_loaded": self.revision,
            "tokenizer": type(self.tokenizer).__name__,
            "dtype": "bfloat16",
            "attention": getattr(self.model.config, "_attn_implementation", None),
            "device": self.torch.cuda.get_device_name(0),
            "cuda": self.torch.version.cuda,
            "load_seconds": self.load_seconds,
            "versions": versions,
        }


class Record:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.data: dict[str, Any] = (
            json.loads(path.read_text("utf-8")) if path.exists() else {}
        )

    def save(self) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.data, indent=1, ensure_ascii=False) + "\n", "utf-8"
        )
        temporary.replace(self.path)


def deadline_from(max_minutes: float, end_by: str | None, start: float) -> float:
    deadline = start + max_minutes * 60
    if end_by:
        hours, minutes = (int(x) for x in end_by.split(":"))
        moment = dt.datetime.fromtimestamp(start).replace(
            hour=hours, minute=minutes, second=0, microsecond=0
        )
        if moment.timestamp() <= start:
            moment += dt.timedelta(days=1)
        deadline = min(deadline, moment.timestamp())
    return deadline


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="generate")
    parser.add_argument("--prompts", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--slot-file", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--max-minutes", type=float, default=180.0)
    parser.add_argument("--end-by")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--limit", type=int, default=ANSWER_LIMIT)
    parser.add_argument("--check", action="store_true")
    return parser.parse_args(argv)


def say(message: str) -> None:
    print(f"{now()} {message}", flush=True)


def run(
    argv: Sequence[str] | None = None,
    engine_factory: Callable[[str, str], Engine] | None = None,
    health: Callable[[], Health] = system_health,
    poll: float = 2.0,
) -> int:
    args = parse(argv)
    prompts = load_prompts(args.prompts)
    manifest_rows = json.loads(MANIFEST.read_text("utf-8"))["rows"]
    problems = check_hashes(prompts, manifest_rows)
    if problems:
        for problem in problems[:20]:
            say(f"REFUSED {problem}")
        return EXIT_REFUSED
    settings = {
        "model": args.model,
        "revision": args.revision,
        "answer_limit": args.limit,
        "max_rows": MAX_ROWS,
        "prompts": sha256_file(args.prompts),
        "manifest": sha256_file(MANIFEST),
        "greedy": True,
        "order": "the prompts file's order: parts, then drawn blocks of questions",
    }
    run_dir: Path = args.run_dir.resolve()
    if run_dir.is_relative_to(ROOT):
        say("REFUSED the run folder is inside the repository; replies stay outside it")
        return EXIT_REFUSED
    run_dir.mkdir(parents=True, exist_ok=True)
    record = Record(run_dir / "run.json")
    before = record.data.get("settings")
    if before and any(before.get(k) != settings[k] for k in SETTINGS):
        say("REFUSED this run folder was started with other settings; use a new folder")
        return EXIT_REFUSED
    counts: dict[str, int] = {}
    for p in prompts:
        counts[p.part] = counts.get(p.part, 0) + 1
    say(f"CHECK {len(prompts)} prompts, every hash in the manifest: {counts}")
    if args.check:
        return EXIT_DONE
    stop_file: Path = args.stop_file or run_dir / "STOP"
    if stop_file.exists():
        say(f"STOP file present ({stop_file}): not starting")
        return EXIT_STOPPED
    slot = Slot(args.slot_file)
    if not slot.take():
        say(f"BUSY {args.slot_file} exists: not starting")
        return EXIT_BUSY
    start = time.time()
    deadline = deadline_from(args.max_minutes, args.end_by, start)
    session: dict[str, Any] = {
        "start": now(),
        "deadline": dt.datetime.fromtimestamp(deadline).isoformat(timespec="seconds"),
    }
    record.data.setdefault("settings", settings)
    record.data.setdefault("commit", commit())
    record.data.setdefault("sessions", []).append(session)
    record.save()
    guard = Guard(stop_file, slot, deadline - 60, health, poll)
    status = EXIT_DONE
    try:
        state = health()
        session["health_before_load"] = asdict(state)
        session["platform"] = platform.platform()
        session["card_before_load"] = gpu_query()
        if state.drive_gb < DRIVE_FLOOR_GB + LOAD_DROP_GB:
            session["stop"] = "disk-before-load"
            need = DRIVE_FLOOR_GB + LOAD_DROP_GB
            say(
                f"ABORT the system drive has {state.drive_gb:.1f} GB free, "
                f"{need} needed"
            )
            status = EXIT_ABORTED
            return status
        below_normal_priority()
        engine = (engine_factory or Card)(args.model, args.revision)
        session["engine"] = engine.describe()
        loaded = session["engine"].get("model_revision_loaded")
        if loaded not in (None, args.revision):
            session["stop"] = "wrong-revision"
            say(f"ABORT the loaded model is revision {loaded}, not {args.revision}")
            status = EXIT_REFUSED
            return status
        for p, n in zip(prompts, engine.count([p.text for p in prompts]), strict=True):
            p.tokens = n
        reference_tokens = sorted(
            engine.count([p.reference for p in prompts if p.form == "no examples"])
        )
        session["references"] = {
            "max_tokens": reference_tokens[-1],
            "over_limit": sum(n + 8 > args.limit for n in reference_tokens),
        }
        session["prompt_tokens"] = {
            part: sum(p.tokens for p in prompts if p.part == part) for part in counts
        }
        guard.start()
        by_length = sorted(prompts, key=lambda p: p.tokens)
        probes = [by_length[-1], by_length[len(by_length) // 2]]
        try:
            session["calibration"] = calibrate(
                engine, probes, args.limit, guard.stopped
            )
        except Stopped:
            if not guard.stopped():
                guard.reason = "out-of-memory-at-calibration"
            raise
        budget = int(session["calibration"]["budget_tokens"])
        say(f"CALIBRATED {json.dumps(session['calibration'])}")
        record.save()
        store = Store(run_dir / "replies.jsonl")
        done = store.done()
        remaining = [p for p in prompts if p.key not in done]
        timing = Timing()
        answered = 0
        forecast_at = None
        earlier = sum(float(x.get("seconds", 0)) for x in record.data["sessions"][:-1])
        for block in blocks(remaining):
            todo = list(block)
            while todo:
                batch = batches(todo, budget, args.limit)[0]
                todo = [p for p in todo if p not in batch]
                if guard.check():
                    raise Stopped
                predicted = timing.predict(batch)
                if predicted is not None and time.time() + predicted > deadline - 60:
                    guard.reason = "deadline"
                    raise Stopped
                pairs, failed = attempt(engine, batch, args.limit, guard.stopped)
                if failed is not None:
                    budget = min(budget, int(failed * 0.75))
                    say(f"OUT OF MEMORY at {failed} tokens: budget now {budget}")
                records = []
                for p, reply, seconds, rows in pairs:
                    records.append(
                        {
                            "part": p.part,
                            "form": p.form,
                            "set": p.set,
                            "id": p.id,
                            "hash": p.hash,
                            "text": reply.text,
                            "tokens_in": p.tokens,
                            "tokens_out": reply.tokens_out,
                            "finish": reply.finish,
                            "batch_rows": rows,
                            "batch_seconds": round(seconds, 3),
                            "session": len(record.data["sessions"]),
                            "time": now(),
                        }
                    )
                store.write(records)
                answered += len(records)
                done_pairs = [
                    (p, r) for p, r, s, _ in pairs if r.finish != "out_of_memory"
                ]
                if failed is None and done_pairs:
                    seconds = pairs[0][2]
                    if predicted and seconds > SLOW * predicted:
                        budget = max(int(budget * 0.5), 1)
                        say(
                            f"SLOW batch {seconds:.1f} s, {predicted:.1f} s expected: "
                            f"budget now {budget}"
                        )
                    timing.add(
                        [p for p, _ in done_pairs], [r for _, r in done_pairs], seconds
                    )
                if (forecast_at is None and answered >= CALIBRATION_PROMPTS) or (
                    forecast_at is not None and time.time() - forecast_at > 600
                ):
                    forecast_at = time.time()
                    spent = earlier + time.time() - start
                    session["forecast"] = forecast(
                        prompts, store.done(), timing, budget, args.limit, spent
                    )
                    session["speed"] = {
                        "batches": len(timing.observed),
                        "fit": timing.fit(),
                        "mean_steps": timing.mean_steps(),
                    }
                    say(f"FORECAST {readable(session['forecast'])}")
                    record.save()
            finished = store.done()
            part = block[0].part
            got = sum(p.key in finished for p in prompts if p.part == part)
            say(f"PROGRESS {part}: {got} of {counts[part]}, budget {budget} tokens")
        session["stop"] = "done"
    except Stopped:
        session["stop"] = guard.reason or "stopped"
        planned = guard.reason in ("stop-file", "deadline")
        status = EXIT_STOPPED if planned else EXIT_ABORTED
        say(f"STOP {session['stop']}: the running batch is not stored")
    except KeyboardInterrupt:
        session["stop"] = "interrupted"
        status = EXIT_STOPPED
    finally:
        guard.close()
        session["end"] = now()
        session["seconds"] = round(time.time() - start, 1)
        session["lowest"] = asdict(guard.lowest)
        session["slot_released"] = slot.release()
        record.save()
        say(f"END {session.get('stop')} status={status}")
    return status


if __name__ == "__main__":
    sys.exit(run())
