import argparse
import hashlib
import json
import sqlite3
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bantam_data import evening
from bantam_data.fetch import data_root, fetch_small
from bantam_data.manifest import load_sets

from bantam_eval import stats
from bantam_eval.agreement import database
from bantam_eval.answer import read
from bantam_eval.errors import kinds
from bantam_eval.execute import (
    HEAP_LIMIT,
    ROW_LIMIT,
    STEP_LIMIT,
    TEMP_STORE,
    WALL_LIMIT,
    Limits,
    Result,
    execute,
)
from bantam_eval.score import score

ROOT = Path(__file__).resolve().parents[4]
MANIFEST = ROOT / "testsets" / "manifest.json"
RESULTS = ROOT / "docs" / "results" / "entry-09"
NOTICE = (
    "Question ids, hashes, counts and scores only; no question, evidence, query or "
    "reply text. The questions are BIRD-SQL Dev (2025-11-06) and BIRD Mini-Dev "
    "(October 2026), by the BIRD team, CC BY-SA 4.0. See docs/testsets.md."
)
SCORES = ("official", "strict", "tolerant", "valid", "refusal")
SLICES = ("band", "shape", "evidence")
GAINS = (
    ("known, worked examples", "known, no examples"),
    ("unknown, worked examples", "unknown, no examples"),
    ("known, BIRD's full template", "known, no examples"),
)
HEADER_KEYS = ("device", "cuda", "versions", "load_seconds", "attention", "dtype")
Executor = Callable[[Path, str, Limits], Result]


@dataclass(frozen=True)
class Question:
    database: Path
    sql: str
    evidence: str


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def manifest_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads(MANIFEST.read_text("utf-8"))["rows"]
    return rows


def fair(
    replied: Iterable[tuple[str, int]], rows: list[dict[str, Any]]
) -> dict[str, Any]:
    answered = set(replied)
    out: dict[str, Any] = {}
    turns = evening.order(rows)
    for part in evening.PARTS:
        mine = [t for t in turns if t.part == part.name]
        counted: list[int] = []
        for block in sorted({t.block for t in mine}):
            ids = [t.id for t in mine if t.block == block]
            if not all((part.name, i) in answered for i in ids):
                break
            counted += ids
        got = sum((part.name, t.id) in answered for t in mine)
        out[part.name] = {"total": len(mine), "answered": got, "counted": counted}
    return out


def questions(root: Path) -> dict[tuple[str, int], Question]:
    return {
        (name, r["question_id"]): Question(
            database(root, name, r["db_id"]), r["SQL"], r.get("evidence") or ""
        )
        for name, records in load_sets(root).items()
        for r in records
    }


def score_run(
    run_dir: Path,
    known: dict[tuple[str, int], Question],
    executor: Executor = execute,
    limits: Limits | None = None,
    workers: int = 4,
) -> dict[str, Any]:
    limits = limits or Limits()
    rows = manifest_rows()
    pinned = {(r["set"], r["id"]): r for r in rows}
    record = json.loads((run_dir / "run.json").read_text("utf-8"))
    replies = [
        json.loads(line)
        for line in (run_dir / "replies.jsonl").read_text("utf-8").splitlines()
    ]
    for r in replies:
        expected = pinned[(r["set"], r["id"])].get(evening.FORM_KEYS[r["form"]])
        if expected != r["hash"]:
            raise ValueError(
                f"{r['part']} {r['id']}: the prompt hash is not the manifest's"
            )
    parts = fair(((r["part"], r["id"]) for r in replies), rows)
    counted = {(name, i) for name, p in parts.items() for i in p["counted"]}
    chosen = [r for r in replies if (r["part"], r["id"]) in counted]
    needed = sorted({(r["set"], r["id"]) for r in chosen})
    with ThreadPoolExecutor(workers) as pool:
        gold = dict(
            zip(
                needed,
                pool.map(
                    lambda key: executor(known[key].database, known[key].sql, limits),
                    needed,
                ),
                strict=True,
            )
        )

        def one(r: dict[str, Any]) -> dict[str, Any]:
            q = known[(r["set"], r["id"])]
            answer = read(r["text"])
            mine = (
                executor(q.database, answer.sql, limits)
                if answer.kind == "sql"
                else None
            )
            reference = gold[(r["set"], r["id"])]
            found = score(answer, mine, reference, q.sql)
            wrong = found.official == 0
            return {
                "part": r["part"],
                "id": r["id"],
                "hash": r["hash"],
                "reply_sha256": sha256(r["text"]),
                "tokens_in": r["tokens_in"],
                "tokens_out": r["tokens_out"],
                "finish": r["finish"],
                "reading": answer.kind,
                "reason": answer.reason,
                "status": mine.status if mine else None,
                "steps": mine.steps if mine else None,
                "reference_status": reference.status,
                "official": found.official,
                "strict": found.strict,
                "tolerant": found.tolerant,
                "soft_f1": round(found.soft_f1, 4),
                "valid": found.valid,
                "refusal": found.refusal,
                "kinds": list(kinds(answer, mine, reference, q.sql, q.evidence))
                if wrong
                else [],
            }

        scored = list(pool.map(one, chosen))
    sessions = record.get("sessions", [])
    engine: dict[str, Any] = next((s["engine"] for s in sessions if "engine" in s), {})
    header = {
        "notice": NOTICE,
        "model": record["settings"]["model"],
        "revision": record["settings"]["revision"],
        "settings": {k: v for k, v in record["settings"].items() if k != "order"},
        "generated_commit": record.get("commit"),
        "started": sessions[0]["start"] if sessions else None,
        "ended": sessions[-1].get("end") if sessions else None,
        "sessions": [
            {k: s.get(k) for k in ("start", "end", "seconds", "stop")} for s in sessions
        ],
        "hardware": {k: engine.get(k) for k in HEADER_KEYS},
        "scoring": {
            "step_limit": limits.steps,
            "row_limit": limits.rows,
            "heap_limit": limits.heap,
            "wall_limit": limits.wall,
            "byte_limit": limits.bytes,
            "temp_store": TEMP_STORE,
            "sqlite_version": sqlite3.sqlite_version,
        },
        "parts": {
            name: {k: v for k, v in p.items() if k != "counted"}
            | {"counted": len(p["counted"])}
            for name, p in parts.items()
        },
    }
    return {**header, "rows": sorted(scored, key=lambda x: (x["part"], x["id"]))}


def dumps(scores: dict[str, Any]) -> str:
    head = {k: v for k, v in scores.items() if k != "rows"}
    text = json.dumps(head, indent=1, ensure_ascii=False)[:-2] + ',\n "rows": [\n'
    body = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in scores["rows"])
    return text + body + "\n ]\n}\n"


def share(values: list[float], groups: list[str]) -> dict[str, Any]:
    zeros = [0.0] * len(values)
    found = stats.paired(values, zeros)
    by_database = stats.clustered(values, zeros, groups)
    return {
        "percent": found.difference,
        "low": found.low,
        "high": found.high,
        "by_database": [by_database.low, by_database.high],
        "n": found.n,
    }


def summary(
    rows: list[dict[str, Any]],
    pinned: dict[int, dict[str, Any]],
    keys: tuple[str, ...] = SCORES,
) -> dict[str, Any]:
    out: dict[str, Any] = {"n": len(rows)}
    for key in keys:
        kept = [r for r in rows if r[key] is not None]
        if kept:
            values = [float(r[key]) for r in kept]
            out[key] = share(values, [pinned[r["id"]]["db"] for r in kept])
    out["soft_f1"] = round(100 * sum(r["soft_f1"] for r in rows) / len(rows), 2)
    out["no_answer"] = sum(r["reading"] == "none" for r in rows)
    out["finish"] = dict(sorted(_count(r["finish"] for r in rows).items()))
    out["walled"] = sum(walled(r) for r in rows)
    return out


def walled(row: dict[str, Any]) -> bool:
    return "wall_limit" in (row.get("status"), row.get("reference_status"))


def _count(values: Iterable[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out


def report_run(scores: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_part: dict[str, list[dict[str, Any]]] = {}
    for r in scores["rows"]:
        by_part.setdefault(r["part"], []).append(r)
    sets = {p.name: p.set for p in evening.PARTS}
    parts: dict[str, Any] = {}
    for part in evening.PARTS:
        mine = by_part.get(part.name, [])
        if not mine:
            continue
        pinned = {r["id"]: r for r in rows if r["set"] == sets[part.name]}
        entry = {
            **scores["parts"][part.name],
            "scores": summary(mine, pinned),
            "slices": {},
        }
        for key in SLICES:
            values = sorted({str(pinned[r["id"]][key]) for r in mine})
            entry["slices"][key] = {
                v: summary(
                    [r for r in mine if str(pinned[r["id"]][key]) == v],
                    pinned,
                    ("official",),
                )
                for v in values
            }
        parts[part.name] = entry
    gains = []
    for version, base in GAINS:
        left = {r["id"]: r for r in by_part.get(version, [])}
        right = {r["id"]: r for r in by_part.get(base, [])}
        common = sorted(set(left) & set(right))
        if not common:
            continue
        pinned = {r["id"]: r for r in rows if r["set"] == sets[base]}
        a = [float(left[i]["official"]) for i in common]
        b = [float(right[i]["official"]) for i in common]
        groups = [pinned[i]["db"] for i in common]
        paired = stats.paired(a, b)
        by_database = stats.clustered(a, b, groups)
        gains.append(
            {
                "version": version,
                "over": base,
                "score": "official",
                "difference": paired.difference,
                "low": paired.low,
                "high": paired.high,
                "by_database": [by_database.low, by_database.high],
                "mcnemar": round(
                    stats.mcnemar([int(x) for x in a], [int(y) for y in b]), 4
                ),
                "n": paired.n,
            }
        )
    head = {
        k: scores[k]
        for k in ("model", "revision", "started", "ended", "generated_commit")
    }
    return {**head, "hardware": scores["hardware"], "parts": parts, "gains": gains}


def cell(entry: dict[str, Any] | None) -> str:
    if not entry:
        return "none"
    return f"{entry['percent']:.1f} [{entry['low']:.1f}, {entry['high']:.1f}]"


def part_line(name: str, entry: dict[str, Any]) -> str:
    s = entry["scores"]
    counted, total = entry["counted"], entry["total"]
    size = f"{counted} of {total}" + ("" if counted == total else ", a drawn part")
    return (
        f"| {name} | {size} | {cell(s.get('official'))} | {cell(s.get('strict'))} | "
        f"{cell(s.get('tolerant'))} | {s['soft_f1']:.1f} | {cell(s.get('valid'))} | "
        f"{s['no_answer']} | {s['finish'].get('length', 0)} |"
    )


def page(results: dict[str, Any]) -> str:
    lines = [
        "# Untuned Granite 4.1-3B on the public questions (plan entry 9)",
        "",
        "Generated by `uv run python -m bantam_eval.baseline` from the stored scores "
        "beside this page; CI recomputes every number. Pilot rows: no verdict word "
        "(plan 4.1). Percentages are of the questions counted, with the 95% bootstrap "
        "interval (10,000 resamples, seed 20261229).",
        "",
    ]
    for name, run in results["runs"].items():
        hardware = run["hardware"]
        lines += [
            f"## {name}",
            "",
            f"- Model: `{run['model']}` at `{run['revision']}`, greedy.",
            f"- Generated from {run['started']} to {run['ended']}, commit "
            f"`{run['generated_commit']}`, on {hardware.get('device')} "
            f"(CUDA {hardware.get('cuda')}).",
            "",
            "| Part | Questions counted | Official EX | Strict EX | Tolerant EX | "
            "Soft-F1 | Valid SQL | No answer | Cut at the limit |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        lines += [part_line(k, v) for k, v in run["parts"].items()]
        stopped = {k: v["scores"]["walled"] for k, v in run["parts"].items()}
        lines += [
            "",
            "Rows stopped by the 120 s wall: "
            + ", ".join(f"{k} {n}" for k, n in stopped.items())
            + ". The wall depends on the computer, so these rows are run again on a "
            "second machine before the figures are final.",
        ]
        if run["gains"]:
            lines += [
                "",
                "Gains, official EX, on the questions counted in both parts:",
                "",
                "| Version | Over | Points | 95% interval | By database | McNemar p "
                "| n |",
                "|---|---|---|---|---|---|---|",
            ]
            lines += [
                f"| {g['version']} | {g['over']} | {g['difference']:+.2f} | "
                f"[{g['low']:.2f}, {g['high']:.2f}] | "
                f"[{g['by_database'][0]:.2f}, {g['by_database'][1]:.2f}] | "
                f"{g['mcnemar']} | {g['n']} |"
                for g in run["gains"]
            ]
        lines.append("")
    return "\n".join(lines)


def report(results_dir: Path = RESULTS) -> tuple[dict[str, Any], str]:
    rows = manifest_rows()
    runs = {}
    for path in sorted(results_dir.glob("*/scores.json")):
        runs[path.parent.name] = report_run(json.loads(path.read_text("utf-8")), rows)
    results = {"notice": NOTICE, "runs": runs}
    return results, page(results)


def write_report(results_dir: Path = RESULTS) -> None:
    results, text = report(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "results.json").write_text(
        json.dumps(results, indent=1, ensure_ascii=False) + "\n", "utf-8"
    )
    (results_dir / "README.md").write_text(text, "utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(prog="bantam_eval.baseline")
    parser.add_argument("run_dir", type=Path, nargs="?")
    parser.add_argument("--name")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.run_dir:
        root = data_root()
        fetch_small(root)
        limits = Limits(
            steps=STEP_LIMIT, rows=ROW_LIMIT, heap=HEAP_LIMIT, wall=WALL_LIMIT
        )
        scores = score_run(args.run_dir, questions(root), execute, limits, args.workers)
        out = RESULTS / (args.name or args.run_dir.name) / "scores.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(dumps(scores), "utf-8")
        print(out, len(scores["rows"]))
    write_report()
    print(RESULTS / "README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
