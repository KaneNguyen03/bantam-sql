import hashlib
import json
import math
import random
import shutil
import statistics
import subprocess
import tomllib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
TRAINING = ROOT / "training"
RESULTS = TRAINING / "results" / "spike"
LOG = ROOT / "docs" / "qa" / "entry-02-spike.md"
PLAN = ROOT / "docs" / "plan.md"
GRANITE = "ibm-granite/granite-4.1-3b"
GRANITE_REVISION = "c0650403e44e78ec0262dab1c90914c65b196c4e"
WARM_UP_STEPS = 5
EVENING_SECONDS = 3 * 3600
MIB = 2**20
MINUS = "\u2212"
TIMES = "\u00d7"
NAMED_PACKAGES = [
    "torch",
    "triton-windows",
    "transformers",
    "peft",
    "trl",
    "accelerate",
    "datasets",
    "tokenizers",
    "flash-linear-attention",
    "fla-core",
    "kernels",
]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def flat(text: str) -> str:
    return " ".join(text.split())


@dataclass(frozen=True)
class Run:
    name: str
    steps: list[dict[str, Any]]
    events: list[dict[str, Any]]

    def event(self, kind: str) -> dict[str, Any]:
        found = [e for e in self.events if e["event"] == kind]
        assert len(found) == 1, f"{self.name}: {len(found)} {kind} events"
        return found[0]

    @property
    def args(self) -> dict[str, Any]:
        args: dict[str, Any] = self.event("start")["args"]
        return args

    @property
    def length(self) -> int:
        length: int = self.args["seq_len"]
        return length

    @property
    def warm(self) -> list[dict[str, Any]]:
        return [s for s in self.steps if s["step"] > WARM_UP_STEPS]

    @property
    def mean_step_s(self) -> float:
        return statistics.mean(float(s["step_s"]) for s in self.warm)

    @property
    def tokens_per_s(self) -> float:
        return self.length / self.mean_step_s

    @property
    def mean_of_step_rates(self) -> float:
        return statistics.mean(float(s["tok_per_s"]) for s in self.warm)

    def peak(self, key: str) -> int:
        return max(int(s[key]) for s in self.steps)

    @property
    def peak_card(self) -> int:
        return max(int(s["gpu"]["used_mib"]) for s in self.steps)

    @property
    def card_before_load(self) -> int:
        used: int = self.event("preflight")["gpu"]["used_mib"]
        return used


def load_run(name: str) -> Run:
    folder = RESULTS / name
    return Run(
        name, read_jsonl(folder / "steps.jsonl"), read_jsonl(folder / "events.jsonl")
    )


def tokens() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((RESULTS / "prompt-tokens.json").read_text())
    return data


def lock_packages() -> dict[str, str]:
    lock = tomllib.loads((TRAINING / "uv.lock").read_text("utf-8"))
    return {p["name"]: p["version"] for p in lock["package"]}


@dataclass(frozen=True)
class Epoch:
    rows: int
    total: int
    t50: float
    t95: float
    l50: int
    l95: int

    @property
    def per_token(self) -> float:
        return (self.t95 - self.t50) / (self.l95 - self.l50)

    @property
    def line_head(self) -> float:
        return self.rows * self.t50

    @property
    def line_tail(self) -> float:
        return self.per_token * (self.total - self.rows * self.l50)

    @property
    def line(self) -> float:
        return self.line_head + self.line_tail

    @property
    def at_p50_rate(self) -> float:
        return self.total / (self.l50 / self.t50)

    @property
    def at_p95_rate(self) -> float:
        return self.total / (self.l95 / self.t95)


def epoch(p50: Run, p95: Run) -> Epoch:
    every = tokens()["all_rows"]
    return Epoch(
        every["rows"],
        every["total"],
        p50.mean_step_s,
        p95.mean_step_s,
        p50.length,
        p95.length,
    )


def hours(seconds: float, places: int = 2) -> str:
    return f"{seconds / 3600:.{places}f}"


def seconds(value: float) -> str:
    return f"{round(value, 5):g}"


def run_row(run: Run) -> str:
    warm = run.warm
    low = min(s["step_s"] for s in warm)
    high = max(s["step_s"] for s in warm)
    return (
        f"| {run.name} | {run.length:,} | {len(run.steps)} of {run.args['steps']} "
        f"| {run.event('loaded')['examples']} | {run.event('loaded')['load_s']} "
        f"| {run.steps[0]['step_s']} | {seconds(run.mean_step_s)} ({low} to {high}) "
        f"| {run.tokens_per_s:,.1f} | {run.peak('peak_alloc_mib'):,} "
        f"| {run.peak('peak_reserved_mib'):,} | {run.card_before_load:,} "
        f"| {run.peak_card:,} |"
    )


def loss_row(run: Run) -> str:
    losses = [s["loss"] for s in run.steps]
    blocks = [
        statistics.mean(losses[i : i + WARM_UP_STEPS])
        for i in range(0, len(losses), WARM_UP_STEPS)
    ]
    means = ", ".join(f"{b:.4f}" for b in blocks)
    return f"| {run.name} | {losses[0]:.4f} | {losses[-1]:.4f} | {means} |"


def epoch_block(e: Epoch, p50: Run, p95: Run) -> str:
    rate50 = e.l50 / e.t50
    rate95 = e.l95 / e.t95
    return "\n".join(
        [
            f"t50 = {seconds(e.t50)} s a step at L50 = {e.l50:,} tokens "
            f"(mean of steps {WARM_UP_STEPS + 1} to {len(p50.steps)})",
            f"t95 = {seconds(e.t95)} s a step at L95 = {e.l95:,} tokens "
            f"(mean of steps {WARM_UP_STEPS + 1} to {len(p95.steps)})",
            f"N = {e.rows:,} rows, T = {e.total:,} tokens",
            "",
            "Way 1, a straight line through the two measured step times:",
            f"b = (t95 {MINUS} t50) / (L95 {MINUS} L50) = {seconds(e.t95 - e.t50)} / "
            f"{e.l95 - e.l50:,} = {e.per_token:.8f} s a token",
            f"epoch = N {TIMES} t50 + b {TIMES} (T {MINUS} N {TIMES} L50)",
            f"      = {e.rows:,} {TIMES} {seconds(e.t50)} + {e.per_token:.8f} {TIMES} "
            f"({e.total:,} {MINUS} {e.rows * e.l50:,})",
            f"      = {e.line_head:,.0f} + {e.line_tail:,.0f} = {e.line:,.0f} s "
            f"= {hours(e.line)} h",
            "",
            "Way 2, every token at one measured rate:",
            f"r50 = L50 / t50 = {rate50:,.1f} tokens a second; "
            f"r95 = L95 / t95 = {rate95:,.1f} tokens a second",
            f"epoch = T / r50 = {e.at_p50_rate:,.0f} s = {hours(e.at_p50_rate)} h",
            f"epoch = T / r95 = {e.at_p95_rate:,.0f} s = {hours(e.at_p95_rate)} h",
        ]
    )


def gigabytes(mib: int) -> str:
    return f"{mib * MIB / 1e9:.2f} GB"


def log_fragments() -> list[str]:
    p50, p95 = load_run("granite-p50"), load_run("granite-p95-6615")
    t = tokens()
    sample, every = t["sample"], t["all_rows"]
    e = epoch(p50, p95)
    packages = lock_packages()
    p95_losses = [s["loss"] for s in p95.steps]
    examples = p95.event("loaded")["examples"]
    repeats = ", ".join(
        f"{p95_losses[i]:.4f} then {p95_losses[i + examples]:.4f}"
        for i in range(len(p95.steps) - examples)
    )
    total = {s["gpu"]["total_mib"] for r in (p50, p95) for s in r.steps}
    assert len(total) == 1
    card = total.pop()
    stop = p95.event("stop")
    end = p95.event("end")
    checkpoints = [x["step"] for x in p95.events if x["event"] == "checkpoint"]
    args = p50.args
    report_t50, report_t95 = round(e.t50, 3), round(e.t95, 3)
    report_b = round((report_t95 - report_t50) / (e.l95 - e.l50), 6)
    report_line = e.rows * (report_t50 - report_b * e.l50) + report_b * e.total
    sha = hashlib.sha256((TRAINING / "uv.lock").read_bytes()).hexdigest()
    named = ", ".join(f"{name} {packages[name]}" for name in NAMED_PACKAGES)
    dataset = t["dataset"]
    warm = p95.warm
    return [
        f"RTX 4070 with {card:,} MiB in total",
        f"{p50.event('loaded')['trainable_params']:,} trainable parameters",
        f"`lora_r` {args['lora_r']}, `lr` {args['lr']}, `seed` {args['seed']}, "
        f"`save_every` {args['save_every']}, "
        f"`keep_checkpoints` {args['keep_checkpoints']}, "
        f"`loss_chunk` {args['loss_chunk']}, `max_len` {args['max_len']}",
        f"`r` {args['lora_r']}, `lora_alpha` {2 * args['lora_r']} (twice `r`)",
        f"chunks of {args['loss_chunk']:,} (`loss_chunk`)",
        f"less than {args['min_free_mib']:,} MiB of the card free",
        f"`{dataset['repo']}` at revision `{dataset['revision']}`, "
        f"{dataset['rows']:,} rows, file `{dataset['file']}`",
        run_row(p50),
        run_row(p95),
        loss_row(p50),
        loss_row(p95),
        f"only {examples} examples, so steps {examples + 1} to {len(p95.steps)} "
        f"repeat the examples of steps 1 to {len(p95.steps) - examples}",
        repeats,
        f"the stop before step {stop['before_step']}, after the checkpoint at step "
        f"{checkpoints[-1]}, and the run ended with status {end['status']}",
        f"`random.Random({sample['seed']}).sample(range({every['rows']}), "
        f"{sample['size']})`",
        "| 200 sampled rows, prompt and answer "
        f"| {sample['prompt_plus_answer']['p50']:,} "
        f"| {sample['prompt_plus_answer']['p95']:,} "
        f"| {sample['prompt_plus_answer']['max']:,} "
        f"| {sample['prompt_plus_answer']['min']:,} "
        f"| {sample['prompt_plus_answer']['mean']:,} | not exported |",
        f"| 200 sampled rows, prompt only | {sample['prompt']['p50']:,} "
        f"| {sample['prompt']['p95']:,} | {sample['prompt']['max']:,} "
        "| not recorded | not recorded | not exported |",
        f"| all {every['rows']:,} rows, prompt and answer | {every['median']:,} "
        f"| {every['p95']:,} | {every['max']:,} | not exported "
        f"| {every['mean']:,} | {every['total']:,} |",
        f"{sample['over']['2048']} of the {sample['size']} exceed 2,048 tokens, "
        f"{sample['over']['4096']} exceed 4,096 and "
        f"{sample['over']['6615']} exceed 6,615",
        f"rounded up to {math.ceil(sample['prompt_plus_answer']['p50']):,} and "
        f"{math.ceil(sample['prompt_plus_answer']['p95']):,} tokens",
        f"The longest of the {every['rows']:,} rows has {every['max']:,} tokens, "
        f"{every['max'] - p95.length} more than the p95 run",
        epoch_block(e, p50, p95),
        f"Two epochs take {hours(2 * e.at_p50_rate)} to {hours(2 * e.at_p95_rate)} h "
        f"by way 2 and {hours(2 * e.line)} h by way 1",
        f"about {(EVENING_SECONDS - e.at_p95_rate) / 60:.0f} minutes to spare "
        "at the slower rate",
        f"means of the steps' own rates, {round(p50.mean_of_step_rates):,} and "
        f"{round(p95.mean_of_step_rates):,} tokens a second, which give "
        f"{e.total / round(p50.mean_of_step_rates):,.0f} s and "
        f"{e.total / round(p95.mean_of_step_rates):,.0f} s",
        f"rounds t50 to {report_t50} and b to {report_b:.6f} before multiplying, "
        f"which gives {report_line:,.0f} s",
        f"gives step 1's {p50.steps[0]['gpu']['used_mib']:,} MiB as the p50 run's",
        f"{p95.peak('peak_reserved_mib'):,} MiB "
        f"({gigabytes(p95.peak('peak_reserved_mib'))})",
        f"{p95.peak_card:,} MiB ({gigabytes(p95.peak_card)}, "
        f"{p95.peak_card / 1024:.2f} GiB), over 11.5 in either unit, of which "
        f"{p95.card_before_load:,} MiB was in use before the load",
        f"The step times after step {WARM_UP_STEPS} stayed between "
        f"{min(s['step_s'] for s in warm)} and {max(s['step_s'] for s in warm)} s, "
        f"and the card peaked {card - p95.peak_card} MiB short of the card's "
        f"{card:,} MiB",
        f"SHA-256 `{sha}`",
        f"{len(packages) - 1} packages",
        named,
    ]


def plan_fragments() -> list[str]:
    p50, p95 = load_run("granite-p50"), load_run("granite-p95-6615")
    e = epoch(p50, p95)
    return [
        f"At batch 1, Granite ran at {e.l95 / e.t95:,.0f} to {e.l50 / e.t50:,.0f} "
        f"tokens a second, measured at {e.l50:,} and {e.l95:,} tokens.",
        f"One epoch over all {e.rows:,} rows of the BIRD train set, as the trial "
        f"tokenised them, takes about {hours(e.at_p50_rate, 1)} to "
        f"{hours(e.at_p95_rate, 1)} hours; two take {hours(2 * e.at_p50_rate, 1)} "
        f"to {hours(2 * e.at_p95_rate, 1)} hours.",
        f"Rows shorter than {e.l50:,} tokens were not timed",
    ]


def missing(fragments: list[str], document: Path) -> list[str]:
    text = flat(document.read_text("utf-8"))
    return [fragment for fragment in fragments if flat(fragment) not in text]


def test_the_log_prints_what_the_results_give() -> None:
    assert missing(log_fragments(), LOG) == []


def test_the_plan_prints_what_the_results_give() -> None:
    assert missing(plan_fragments(), PLAN) == []


def test_the_p95_run_is_longer_than_the_p50_run() -> None:
    assert load_run("granite-p95-6615").length > load_run("granite-p50").length


@pytest.mark.parametrize(
    ("name", "percentile"), [("granite-p50", "p50"), ("granite-p95-6615", "p95")]
)
def test_each_log_is_one_whole_run_of_granite(name: str, percentile: str) -> None:
    run = load_run(name)
    length = math.ceil(tokens()["sample"]["prompt_plus_answer"][percentile])
    assert run.args["model"] == GRANITE
    assert run.args["revision"] == GRANITE_REVISION
    assert run.length == length
    assert name in (f"granite-{percentile}", f"granite-{percentile}-{length}")
    assert [s["step"] for s in run.steps] == list(range(1, len(run.steps) + 1))
    assert run.event("end")["step"] == len(run.steps)
    every = run.args["save_every"]
    checkpoints = [e["step"] for e in run.events if e["event"] == "checkpoint"]
    assert checkpoints == list(range(every, len(run.steps) + 1, every))
    loaded = datetime.fromisoformat(run.event("loaded")["time"])
    ended = datetime.fromisoformat(run.event("end")["time"])
    for step in run.steps:
        assert step["tokens"] == length
        assert step["gdn"] == {}
        assert loaded <= datetime.fromisoformat(step["time"]) <= ended
        fastest = length / (step["step_s"] - 0.0005)
        slowest = length / (step["step_s"] + 0.0005)
        assert slowest - 0.05 <= step["tok_per_s"] <= fastest + 0.05


def test_p50_ran_every_planned_step_and_p95_stopped_on_the_stop_file() -> None:
    p50, p95 = load_run("granite-p50"), load_run("granite-p95-6615")
    assert len(p50.steps) == p50.args["steps"]
    assert p50.event("end")["status"] == 0
    assert p95.event("stop")["reason"] == "stop-file"
    assert p95.event("stop")["before_step"] == len(p95.steps) + 1
    assert {k: v for k, v in p50.args.items() if k != "seq_len"} == {
        k: v for k, v in p95.args.items() if k != "seq_len"
    }


def test_the_sample_is_the_one_the_seed_draws() -> None:
    t = tokens()
    sample = t["sample"]
    drawn = random.Random(sample["seed"]).sample(
        range(t["dataset"]["rows"]), sample["size"]
    )
    assert sorted(drawn) == sample["row_indices"]


def test_the_total_tokens_agree_with_the_mean() -> None:
    every = tokens()["all_rows"]
    assert round(every["total"] / every["rows"], 1) == every["mean"]


def test_training_is_outside_the_root_workspace_and_ci() -> None:
    root = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
    members = root["tool"]["uv"]["workspace"]["members"]
    matched = {p.resolve() for glob in members for p in ROOT.glob(glob)}
    assert TRAINING.resolve() not in matched
    training = tomllib.loads((TRAINING / "pyproject.toml").read_text("utf-8"))
    names = {d.split("=")[0] for d in training["project"]["dependencies"]}
    names.add(training["project"]["name"])
    root_lock = tomllib.loads((ROOT / "uv.lock").read_text("utf-8"))
    assert names.isdisjoint(p["name"] for p in root_lock["package"])
    assert "training" not in (ROOT / ".github" / "workflows" / "ci.yml").read_text()


def test_the_training_lock_matches_its_pyproject() -> None:
    uv = shutil.which("uv")
    assert uv is not None
    checked = subprocess.run(
        [uv, "lock", "--check", "--offline", "--project", str(TRAINING)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert checked.returncode == 0, checked.stderr
