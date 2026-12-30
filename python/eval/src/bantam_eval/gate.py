import argparse
import hashlib
import json
import re
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from unittest.mock import patch

from bantam_data import evening
from bantam_data.fetch import data_root, fetch_small

from bantam_eval import baseline, clock, stats
from bantam_eval import execute as execution
from bantam_eval.execute import Limits, execute

CARD_1 = baseline.RESULTS / "card-1" / "scores.json"
RESULTS = baseline.ROOT / "docs" / "results" / "entry-04b"
PRESENT = "known, no examples"
GATE = evening.GATE
NEW = GATE[0].name
QUESTIONS = 528
GENERATOR = "training/generate.py"
GENERATORS = (
    "d4adbbc2c07e948ac652aeb51a0c3f421924ad7f50facd5eb1426764b4521327",
    "568e68eaf36230f2cd1a09a2bf49239b3262dbb8b815064cbbc781f6cd7cfb72",
)
SCORER = {
    "answer.py": "5d63361d1bb7054afde0124b768eec6ba52701de0708bb8a853bf2887d5be2e6",
    "execute.py": "809183763e96b560043417db2f7b9e4d1a5f024bb60dbccb79f03c0620ea94fb",
    "score.py": "35f80434824852bf6cf99bdd58a10011042b29233d3e2c2a2761d25867bc2349",
}
SETTINGS = ("model", "revision", "answer_limit", "max_rows")
ENGINE = ("model_revision_loaded", "cuda", "device", "attention", "dtype")
LIBRARIES = ("torch", "transformers", "tokenizers", "safetensors")


def generator_sha256(commit: str) -> str | None:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        return None
    shown = subprocess.run(
        ["git", "show", f"{commit}:{GENERATOR}"],
        cwd=baseline.ROOT,
        capture_output=True,
        check=False,
    )
    if shown.returncode:
        return None
    return hashlib.sha256(shown.stdout).hexdigest()


def made_with(record: dict[str, Any]) -> dict[str, list[Any]]:
    loads = [s for s in record["sessions"] if "engine" in s]
    engines = [s["engine"] for s in loads]
    return {
        **{k: [record["settings"].get(k)] for k in SETTINGS},
        **{k: [e.get(k) for e in engines] for k in ENGINE},
        **{k: [e.get("versions", {}).get(k) for e in engines] for k in LIBRARIES},
        "driver": [(s.get("card_before_load") or {}).get("driver") for s in loads],
    }


def check_runs(new: dict[str, Any], first: dict[str, Any]) -> None:
    here, there = made_with(new), made_with(first)
    for key, values in there.items():
        if not here[key] or any(v != values[0] or v is None for v in here[key]):
            raise ValueError(f"the two runs differ in {key}: {here[key]}, {values}")
    for record in (first, new):
        commit = str(record.get("commit"))
        if generator_sha256(commit) not in GENERATORS:
            raise ValueError(f"the generator of commit {commit} is not a pinned one")


def check_scorer(card: dict[str, Any]) -> None:
    here = baseline.scoring(Limits())
    for key, value in card["scoring"].items():
        if here.get(key) != value:
            raise ValueError(f"the scorer differs in {key}: {here.get(key)}, {value}")
    for name, pinned in SCORER.items():
        text = Path(__file__).with_name(name).read_text("utf-8")
        if baseline.sha256(text) != pinned:
            raise ValueError(f"the scorer differs in {name}: not the code of card-1")


def check_references(rows: list[dict[str, Any]], card: dict[str, Any]) -> None:
    keys = ("reference_status", "reference_steps")
    stored = {r["id"]: r for r in card["rows"] if r["part"] == PRESENT}
    for row in rows:
        if row["reference_status"] != "wall_limit" and any(
            row[k] != stored[row["id"]][k] for k in keys
        ):
            raise ValueError(f"{row['id']}: its reference ran otherwise for card-1")


def score_gate(
    run_dir: Path,
    first_dir: Path,
    card: dict[str, Any],
    known: dict[tuple[str, int], baseline.Question],
    executor: baseline.Executor = execute,
    workers: int = 4,
) -> dict[str, Any]:
    if baseline.file_sha256(first_dir / "run.json") != card["run_sha256"]:
        raise ValueError("the first run's record is not the one card-1 was scored from")
    new, first = (
        json.loads((folder / "run.json").read_text("utf-8"))
        for folder in (run_dir, first_dir)
    )
    check_runs(new, first)
    check_scorer(card)
    answered = len((run_dir / "replies.jsonl").read_text("utf-8").splitlines())
    if answered != QUESTIONS:
        raise ValueError(f"{answered} replies are stored, not {QUESTIONS}")
    asked = {(t.set, t.id) for t in evening.order(baseline.manifest_rows(), GATE)}
    for path in sorted({known[key].database for key in asked}):
        if not path.exists():
            raise ValueError(f"the database {path.name} is not there")
    with patch.object(execution, "child", clock.child):
        once = baseline.score_run(
            run_dir, known, executor, Limits(), workers, (GATE[0].set,), GATE
        )
        scores = baseline.again(once, run_dir, known, executor, asked=GATE)
    check_references(scores["rows"], card)
    kept = {k: v for k, v in scores.items() if k != "trivial"}
    return {"as_of": clock.INSTANT, **kept}


def adopted(low: float) -> bool:
    return float(f"{low:.2f}") > 0


def compare(scores: dict[str, Any], card: dict[str, Any]) -> dict[str, Any]:
    present = {r["id"]: r for r in card["rows"] if r["part"] == PRESENT}
    new = {r["id"]: r for r in scores["rows"] if r["part"] == NEW}
    if len(scores["rows"]) != QUESTIONS or not new.keys() == present.keys():
        raise ValueError(f"the rows are not the {QUESTIONS} questions, each once")
    ids = sorted(new)
    dev = GATE[0].set
    pinned = {r["id"]: r for r in baseline.manifest_rows() if r["set"] == dev}
    gain = baseline.paired_gain(new, present, ids, pinned)
    groups = [pinned[i]["db"] for i in ids]
    forms = {}
    for name, rows in (("present", present), ("new", new)):
        forms[name] = {
            **baseline.share([float(rows[i]["official"]) for i in ids], groups),
            "cut": sum(rows[i]["finish"] == "length" for i in ids),
        }
    moved = [new[i]["official"] - present[i]["official"] for i in ids]
    return {
        **forms,
        "gain": gain,
        "won": moved.count(1),
        "lost": moved.count(-1),
        "again": scores["again"]["rows"],
        "still_stopped": sum(baseline.walled(new[i]) for i in ids),
        "adopted": adopted(gain["low"]),
    }


def page(scores: dict[str, Any], found: dict[str, Any]) -> str:
    gain = found["gain"]
    verdict = (
        "**Adopted:** the lower end is above 0.00, so the new form becomes the prompt "
        "of every row, and all base rows are measured again with it."
        if found["adopted"]
        else "**Not adopted:** the lower end is not above 0.00, so the present form "
        "stays."
    )
    lines = [
        "# The gate of plan entry 4b: the other form of the prompt",
        "",
        "The untuned model on the 528 known questions, with each table's names and "
        "keys once more on one line right before the question, against its stored "
        "answers to the present prompt ([entry 9](../entry-09/README.md)). BIRD's "
        "official EX, in points out of 100. Generated by `uv run python -m "
        "bantam_eval.gate` from the stored result beside this page; CI recomputes "
        "every number.",
        "",
        verdict,
        "",
        "| Form | Official EX | 95% interval | Replies cut at the limit |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {name} | {found[name]['percent']:.2f} | [{found[name]['low']:.2f}, "
        f"{found[name]['high']:.2f}] | {found[name]['cut']} |"
        for name in ("present", "new")
    ]
    lines += [
        "",
        f"- **New less present,** paired by question: {gain['difference']:+.2f} "
        f"points, 95% interval [{gain['low']:.2f}, {gain['high']:.2f}], {gain['n']} "
        f"questions ({stats.RESAMPLES:,} resamples, seed {stats.SEED}).",
        f"- **Questions won:** {found['won']}. **Questions lost:** {found['lost']}.",
        "- **Rows the 120 s wall stopped,** run once more, alone, with "
        f"{scores['again']['wall_limit']:g} s: {found['again']}. Still stopped, and so "
        f"wrong: {found['still_stopped']}.",
        "- **Queries that ask for today's date** were answered as of "
        f"{scores['as_of']}, because the stored answers were scored that day, and an "
        "age or a year can be another on another day.",
        f"- **The run:** `{scores['model']}` at `{scores['revision']}`, greedy, from "
        f"{scores['started']} to {scores['ended']}, commit "
        f"`{scores['generated_commit']}`, on {scores['hardware']['device']}.",
        "- **What this does not say** is in the "
        "[log](../../qa/entry-04b-prompt-form.md), section 4.",
        "",
    ]
    return "\n".join(lines)


def report(scores: dict[str, Any], card: dict[str, Any]) -> tuple[str, str]:
    found = compare(scores, card)
    rows = {"rows": scores["rows"]}
    head = {k: v for k, v in scores.items() if k not in ("rows", "found")}
    return baseline.dumps({**head, "found": found, **rows}), page(scores, found)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bantam_eval.gate")
    parser.add_argument("run_dir", type=Path, nargs="?")
    parser.add_argument("--first-run", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    if bool(args.run_dir) != bool(args.first_run):
        parser.error("a run folder and --first-run go together")
    card = json.loads(CARD_1.read_text("utf-8"))
    stored = RESULTS / "result.json"
    try:
        if args.run_dir:
            root = data_root()
            fetch_small(root)
            known = baseline.questions(root)
            scores = score_gate(
                args.run_dir, args.first_run, card, known, execute, args.workers
            )
        else:
            scores = json.loads(stored.read_text("utf-8"))
        result, text = report(scores, card)
    except ValueError as error:
        print(f"REFUSED {error}")
        return 1
    RESULTS.mkdir(parents=True, exist_ok=True)
    stored.write_text(result, "utf-8")
    (RESULTS / "README.md").write_text(text, "utf-8")
    print(RESULTS / "README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
