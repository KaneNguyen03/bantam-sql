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

from bantam_eval import stats, words
from bantam_eval.agreement import database
from bantam_eval.answer import read
from bantam_eval.clock import INSTANT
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
from bantam_eval.score import official_ex, score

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
SETS = tuple(sorted({p.set for p in evening.PARTS}))
HEADER_KEYS = ("device", "cuda", "versions", "load_seconds", "attention", "dtype")
Executor = Callable[[Path, str, Limits], Result]
AGAIN_WALL = 900.0
FIRST_TABLE = (
    "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name LIMIT 1"
)
ONE = "SELECT 1"
TRIVIAL = {
    "one": "the single value 1",
    "count": "the row count of the database's first table by name",
}
FAILURES = (
    "right",
    "other rows",
    "fails on the database",
    "does not parse",
    "not one statement",
    "refused",
    "timed out",
    "another limit",
    "reference did not finish",
)
WHERE = ("band", "shape", "evidence", "db")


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
    replied: Iterable[tuple[str, int]],
    rows: list[dict[str, Any]],
    parts: tuple[evening.Part, ...] = evening.PARTS,
) -> dict[str, Any]:
    answered = set(replied)
    out: dict[str, Any] = {}
    turns = evening.order(rows, parts)
    for part in parts:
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


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trivial_rows(
    known: dict[tuple[str, int], Question],
    gold: dict[tuple[str, int], Result],
    executor: Executor,
    limits: Limits,
) -> list[dict[str, Any]]:
    answers: dict[Path, dict[str, Result]] = {}
    out = []
    for (name, i), reference in sorted(gold.items()):
        path = known[(name, i)].database
        if path not in answers:
            table = executor(path, FIRST_TABLE, limits).rows[0][0]
            quoted = str(table).replace('"', '""')
            count = executor(path, f'SELECT COUNT(*) FROM "{quoted}"', limits)
            answers[path] = {
                "one": executor(path, ONE, limits),
                "count": count,
            }
        out.append(
            {
                "set": name,
                "id": i,
                **{
                    k: int(
                        reference.done
                        and r.done
                        and official_ex(r.rows, reference.rows)
                    )
                    for k, r in answers[path].items()
                },
            }
        )
    return out


def stored_replies(run_dir: Path) -> list[dict[str, Any]]:
    text = (run_dir / "replies.jsonl").read_text("utf-8")
    return [json.loads(line) for line in text.split("\n") if line]


def scoring(limits: Limits) -> dict[str, Any]:
    return {
        "step_limit": limits.steps,
        "row_limit": limits.rows,
        "heap_limit": limits.heap,
        "wall_limit": limits.wall,
        "byte_limit": limits.bytes,
        "temp_store": TEMP_STORE,
        "as_of": INSTANT,
        "sqlite_version": sqlite3.sqlite_version,
    }


def score_run(
    run_dir: Path,
    known: dict[tuple[str, int], Question],
    executor: Executor = execute,
    limits: Limits | None = None,
    workers: int = 4,
    sets: tuple[str, ...] | None = None,
    asked: tuple[evening.Part, ...] = evening.PARTS,
) -> dict[str, Any]:
    limits = limits or Limits()
    rows = manifest_rows()
    pinned = {(r["set"], r["id"]): r for r in rows}
    record = json.loads((run_dir / "run.json").read_text("utf-8"))
    replies = stored_replies(run_dir)
    held = [(r["part"], r["id"]) for r in replies]
    for part, i in sorted(k for k in set(held) if held.count(k) > 1)[:1]:
        raise ValueError(f"{part} {i}: stored twice in replies.jsonl")
    for part in sorted({part for part, _ in held} - {p.name for p in asked}):
        raise ValueError(f"{part}: no part of this page, its replies are scored apart")
    for r in replies:
        expected = pinned[(r["set"], r["id"])].get(evening.FORM_KEYS[r["form"]])
        if expected != r["hash"]:
            raise ValueError(
                f"{r['part']} {r['id']}: the prompt hash is not the manifest's"
            )
    parts = fair(((r["part"], r["id"]) for r in replies), rows, asked)
    counted = {(name, i) for name, p in parts.items() for i in p["counted"]}
    chosen = [
        r
        for r in replies
        if (r["part"], r["id"]) in counted and (sets is None or r["set"] in sets)
    ]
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
                "reference_steps": reference.steps,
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
    trivial = trivial_rows(known, gold, executor, limits)
    sessions = record.get("sessions", [])
    engine: dict[str, Any] = next((s["engine"] for s in sessions if "engine" in s), {})
    header = {
        "notice": NOTICE,
        "model": record["settings"]["model"],
        "revision": record["settings"]["revision"],
        "settings": {k: v for k, v in record["settings"].items() if k != "order"},
        "generated_commit": record.get("commit"),
        "replies_sha256": file_sha256(run_dir / "replies.jsonl"),
        "run_sha256": file_sha256(run_dir / "run.json"),
        "alone": {k: v for k, v in record.get("alone", {}).items() if k != "differing"},
        "started": sessions[0]["start"] if sessions else None,
        "ended": sessions[-1].get("end") if sessions else None,
        "sessions": [
            {k: s.get(k) for k in ("start", "end", "seconds", "stop")} for s in sessions
        ],
        "hardware": {k: engine.get(k) for k in HEADER_KEYS},
        "scoring": scoring(limits),
        "sets": sorted(sets or SETS),
        "parts": {
            name: {k: v for k, v in p.items() if k != "counted"}
            | {"counted": len(p["counted"])}
            for name, p in parts.items()
        },
    }
    return {
        **header,
        "trivial": {"rule": TRIVIAL, "rows": trivial},
        "rows": sorted(scored, key=lambda x: (x["part"], x["id"])),
    }


def joined(first: dict[str, Any], second: dict[str, Any]) -> dict[str, Any]:
    for key in ("replies_sha256", "run_sha256", "scoring"):
        if first[key] != second[key]:
            raise ValueError(f"the two halves differ in {key}")
    both = {(r["part"], r["id"]) for r in first["rows"]} & {
        (r["part"], r["id"]) for r in second["rows"]
    }
    if both:
        raise ValueError(f"both halves score {min(both)}")
    trivial = first["trivial"]["rows"] + second["trivial"]["rows"]
    return {
        **first,
        "sets": sorted({*first["sets"], *second["sets"]}),
        "trivial": {
            "rule": TRIVIAL,
            "rows": sorted(trivial, key=lambda x: (x["set"], x["id"])),
        },
        "rows": sorted(
            first["rows"] + second["rows"], key=lambda x: (x["part"], x["id"])
        ),
    }


def again(
    scores: dict[str, Any],
    run_dir: Path,
    known: dict[tuple[str, int], Question],
    executor: Executor = execute,
    limits: Limits | None = None,
    only: tuple[str, ...] | None = None,
    asked: tuple[evening.Part, ...] = evening.PARTS,
) -> dict[str, Any]:
    limits = limits or Limits(wall=AGAIN_WALL)
    sets = {p.name: p.set for p in asked}
    stopped = {
        (r["part"], r["id"])
        for r in scores["rows"]
        if walled(r) and (only is None or sets[r["part"]] in only)
    }
    before = scores.get("again") or {"wall_limit": limits.wall, "rows": 0, "moves": {}}
    if before["wall_limit"] != limits.wall:
        raise ValueError("the rows run again before had another wall")
    replies = stored_replies(run_dir)
    texts = {(r["part"], r["id"]): r for r in replies}
    gold: dict[tuple[str, int], Result] = {}
    moves: dict[str, int] = dict(before["moves"])
    rows = []
    for row in scores["rows"]:
        if (row["part"], row["id"]) not in stopped:
            rows.append(row)
            continue
        key = (sets[row["part"]], row["id"])
        q = known[key]
        if key not in gold:
            gold[key] = executor(q.database, q.sql, limits)
        reference = gold[key]
        answer = read(texts[(row["part"], row["id"])]["text"])
        mine = (
            executor(q.database, answer.sql, limits) if answer.kind == "sql" else None
        )
        found = score(answer, mine, reference, q.sql)
        move = (
            f"{row['status']}/{row['reference_status']} -> "
            f"{mine.status if mine else None}/{reference.status}, "
            f"official {row['official']} -> {found.official}"
        )
        moves[move] = moves.get(move, 0) + 1
        rows.append(
            {
                **row,
                "status": mine.status if mine else None,
                "steps": mine.steps if mine else None,
                "reference_status": reference.status,
                "reference_steps": reference.steps,
                "official": found.official,
                "strict": found.strict,
                "tolerant": found.tolerant,
                "soft_f1": round(found.soft_f1, 4),
                "valid": found.valid,
                "kinds": list(kinds(answer, mine, reference, q.sql, q.evidence))
                if found.official == 0
                else [],
            }
        )
    retried = trivial_rows(known, gold, executor, limits)
    fresh = {(r["set"], r["id"]): r for r in retried}
    return {
        **scores,
        "again": {
            "wall_limit": limits.wall,
            "rows": before["rows"] + len(stopped),
            "moves": dict(sorted(moves.items())),
        },
        "trivial": {
            **scores["trivial"],
            "rows": [
                fresh.get((r["set"], r["id"]), r) for r in scores["trivial"]["rows"]
            ],
        },
        "rows": rows,
    }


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


def failure(row: dict[str, Any]) -> str:
    if row["official"] == 1:
        return "right"
    if row["reading"] == "refusal":
        return "refused"
    if row["reading"] != "sql":
        return "not one statement"
    if row["status"] in ("step_limit", "wall_limit"):
        return "timed out"
    if row["status"] == "error":
        syntax = row["kinds"][:1] == ["syntax"]
        return "does not parse" if syntax else "fails on the database"
    if row["status"] not in ("ok", "empty"):
        return "another limit"
    if row["reference_status"] not in ("ok", "empty"):
        return "reference did not finish"
    return "other rows"


def walled(row: dict[str, Any]) -> bool:
    return any(row.get(k) in words.STOPPED for k in ("status", "reference_status"))


def _count(values: Iterable[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out


def paired_gain(
    left: dict[int, dict[str, Any]],
    right: dict[int, dict[str, Any]],
    ids: list[int],
    pinned: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    a = [float(left[i]["official"]) for i in ids]
    b = [float(right[i]["official"]) for i in ids]
    paired = stats.paired(a, b)
    by_database = stats.clustered(a, b, [pinned[i]["db"] for i in ids])
    return {
        "difference": paired.difference,
        "low": paired.low,
        "high": paired.high,
        "by_database": [by_database.low, by_database.high],
        "mcnemar": round(stats.mcnemar([int(x) for x in a], [int(y) for y in b]), 4),
        "n": paired.n,
    }


def references(scores: dict[str, Any], sets: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in sorted(set(sets.values())):
        seen = {
            r["id"]: (r["reference_status"], r["reference_steps"])
            for r in scores["rows"]
            if sets[r["part"]] == name
        }
        if seen:
            out[name] = {
                "questions": len(seen),
                "status": dict(sorted(_count(s for s, _ in seen.values()).items())),
                "over_100_million_steps": sum(n > 10**8 for _, n in seen.values()),
            }
    return out


def trivial(scores: dict[str, Any]) -> dict[str, Any]:
    rows = scores["trivial"]["rows"]
    out: dict[str, Any] = {}
    for name in sorted({r["set"] for r in rows}):
        mine = [r for r in rows if r["set"] == name]
        out[name] = {"questions": len(mine), "one": sum(r["one"] for r in mine)}
        out[name]["count"] = sum(r["count"] for r in mine)
    return out


def report_run(scores: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_part: dict[str, list[dict[str, Any]]] = {}
    for r in scores["rows"]:
        by_part.setdefault(r["part"], []).append(r)
    sets = {p.name: p.set for p in evening.PARTS}
    for name, p in scores["parts"].items():
        stored = len(by_part.get(name, []))
        counted = p["counted"] if sets[name] in scores["sets"] else 0
        if stored != counted:
            raise ValueError(f"{name}: {stored} rows are stored, {counted} counted")
    parts: dict[str, Any] = {}
    for part in evening.PARTS:
        mine = by_part.get(part.name, [])
        if not mine:
            continue
        pinned = {r["id"]: r for r in rows if r["set"] == sets[part.name]}
        entry = {
            **scores["parts"][part.name],
            "scores": summary(mine, pinned),
            "failures": {k: n for k, n in _count(failure(r) for r in mine).items()},
            "kinds": dict(sorted(_count(k for r in mine for k in r["kinds"]).items())),
            "empty_both": sum(
                r["official"] == 1 and r["reference_status"] == "empty" for r in mine
            ),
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
    where = []
    for version, base in GAINS:
        left = {r["id"]: r for r in by_part.get(version, [])}
        right = {r["id"]: r for r in by_part.get(base, [])}
        common = sorted(set(left) & set(right))
        if not common:
            continue
        pinned = {r["id"]: r for r in rows if r["set"] == sets[base]}
        gains.append(
            {
                "version": version,
                "over": base,
                "score": "official",
                **paired_gain(left, right, common, pinned),
            }
        )
        for key in WHERE:
            for value in sorted({str(pinned[i][key]) for i in common}):
                ids = [i for i in common if str(pinned[i][key]) == value]
                if len(ids) >= 20:
                    found = paired_gain(left, right, ids, pinned)
                    where.append(
                        {"version": version, "over": base, key: value, **found}
                    )
    head = {
        k: scores[k]
        for k in ("model", "revision", "started", "ended", "generated_commit")
    }
    return {
        **head,
        "hardware": scores["hardware"],
        "sessions": scores["sessions"],
        "as_of": scores["scoring"]["as_of"],
        "again": scores.get("again"),
        "alone": scores.get("alone"),
        "reached": {
            name: {
                "total": p["total"],
                "answered": p["answered"],
                "scored": sets[name] in scores["sets"],
                "counted": p["counted"] if sets[name] in scores["sets"] else 0,
            }
            for name, p in scores["parts"].items()
        },
        "references": references(scores, sets),
        "trivial": trivial(scores),
        "parts": parts,
        "gains": gains,
        "where": where,
    }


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


def reached_line(name: str, entry: dict[str, Any]) -> str:
    if not entry["answered"]:
        return f"| {name} | {entry['total']} | 0 | 0 | not reached |"
    if not entry["scored"]:
        return (
            f"| {name} | {entry['total']} | {entry['answered']} | 0 | "
            "answered, not scored |"
        )
    beyond = entry["answered"] - entry["counted"]
    note = "whole" if entry["counted"] == entry["total"] else "a drawn part"
    if beyond:
        note += f", {beyond} answered beyond the last whole block, not counted"
    return (
        f"| {name} | {entry['total']} | {entry['answered']} | {entry['counted']} | "
        f"{note} |"
    )


def of(right: int, total: int) -> str:
    return f"{right} ({100 * right / total:.1f}%)"


def signed(entry: dict[str, Any]) -> str:
    return f"{entry['difference']:+.1f} [{entry['low']:+.1f}, {entry['high']:+.1f}]"


def where_lines(run: dict[str, Any], worse: bool) -> list[str]:
    chosen = [w for w in run["where"] if (w["high"] < 0 if worse else w["low"] > 0)]
    lines = []
    for w in chosen:
        key = next(k for k in WHERE if k in w)
        lines.append(f"| {w['version']} | {key}: {w[key]} | {signed(w)} | {w['n']} |")
    return lines


def page(results: dict[str, Any]) -> str:
    lines = [
        "# Untuned Granite 4.1-3B on the public questions (plan entry 9)",
        "",
        "This is the model as its maker ships it, not tuned for anything here: the "
        "starting point the tuned versions are measured against. Nothing about the "
        "pilot is decided by this page (plan 4.1), so no verdict word is printed. "
        "Generated by `uv run python -m bantam_eval.baseline` from the stored scores "
        "beside this page; CI recomputes every number. Percentages are of the "
        "questions counted, with the 95% bootstrap interval (10,000 resamples, seed "
        "20261229).",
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
            "- Sessions: "
            + "; ".join(
                f"{k + 1}, {x['start']} to {x['end']}, ended by `{x['stop']}`"
                for k, x in enumerate(run["sessions"])
            )
            + ".",
            "",
            "| Part | Questions | Answered | Counted | |",
            "|---|---|---|---|---|",
        ]
        lines += [reached_line(k, v) for k, v in run["reached"].items()]
        lines += [
            "",
            "### The scores",
            "",
            "BIRD's official EX comes first: it decides later. It is BIRD's rule, "
            "that both queries return the same set of rows, with a limit counted in "
            "SQLite steps in place of BIRD's 30 s clock. A few right answers took "
            "longer than 30 s on the busy computer that scored them, a different few "
            "each time ([log](../../qa/entry-09-results.md), section 5), so BIRD's own "
            "script can give another figure.",
            "",
            "| Part | Questions counted | BIRD's official EX | Strict EX "
            "| Tolerant EX | Soft-F1 | Valid SQL | No answer | Cut at the limit |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        lines += [part_line(k, v) for k, v in run["parts"].items()]
        stopped = {k: v["scores"]["walled"] for k, v in run["parts"].items()}
        again = run["again"]
        lines += [
            "",
            "Rows still stopped by the wall, or whose process died: "
            + ", ".join(f"{k} {n}" for k, n in stopped.items())
            + ".",
        ]
        if again:
            lines += [
                "The rows the 120 s wall stopped at first, or whose process died "
                f"({again['rows']}), were run once more, alone, with a "
                f"{again['wall_limit']:g} s wall, since both depend on the computer: "
                + ("; ".join(f"{k}: {n}" for k, n in again["moves"].items()) or "none")
                + ".",
            ]
        lines += [
            "",
            f"Queries that ask for today's date count as asked at {run['as_of']}, on "
            "both sides, since an age or a year can be another on another day.",
        ]
        if run["gains"]:
            lines += [
                "",
                "### What the prompt changes",
                "",
                "Paired on the same questions, official EX, points. The worked "
                "examples are three questions of the same database with their "
                "queries, drawn by a hash. A question near in words, or with a query "
                "of the same shape, is never drawn. The schema and BIRD's "
                "instructions stand once, in the first turn, with the first example. "
                "The other two examples follow, each with its query, and the last turn "
                "holds only the question asked and its evidence. So the points "
                "below are those of three such examples, laid out this way, for this "
                "model. That is no rule about small models, and examples chosen for "
                "their likeness or laid out otherwise were not tried.",
                "",
                "| Version | Over | Points | 95% interval | By database | McNemar p "
                "| n |",
                "|---|---|---|---|---|---|---|",
            ]
            lines += [
                f"| {g['version']} | {g['over']} | {g['difference']:+.2f} | "
                f"[{g['low']:.2f}, {g['high']:.2f}] | "
                f"[{g['by_database'][0]:.2f}, {g['by_database'][1]:.2f}] | "
                f"{g['mcnemar'] or 'under 0.0001'} | {g['n']} |"
                for g in run["gains"]
            ]
            worse, better = where_lines(run, True), where_lines(run, False)
            header = ["| Version | Where | Points | n |", "|---|---|---|---|"]
            lines += [
                "",
                "Where the interval of a slice of 20 questions or more lies wholly "
                "below zero, the prompt makes the model worse there. "
                f"{len(run['where'])} slices were looked at and none is corrected for "
                "that: about one in twenty falls outside zero by chance alone.",
                "",
                *(header + worse if worse else ["Nowhere."]),
                "",
                "Where it lies wholly above zero, the prompt makes it better:",
                "",
                *(header + better if better else ["Nowhere."]),
            ]
        named = sorted({n for v in run["parts"].values() for n in v["kinds"]})
        lines += [
            "",
            "### How it fails",
            "",
            "| Part | " + " | ".join(FAILURES) + " |",
            "|" + "---|" * (len(FAILURES) + 1),
        ]
        lines += [
            f"| {k} | "
            + " | ".join(str(v["failures"].get(f, 0)) for f in FAILURES)
            + " |"
            for k, v in run["parts"].items()
        ]
        lines += [
            "",
            '"Right" is official EX 1. "Not one statement" is no code block, a '
            'block cut off, no statement or more than one. "Does not parse" is '
            "SQLite's syntax error, or a function it does not have; \"fails on the "
            'database" is any other error of the query. The names of the errors, '
            "for every answer that is not right (an answer can have more than one):",
            "",
            "| Part | " + " | ".join(named) + " |",
            "|" + "---|" * (len(named) + 1),
            *(
                f"| {k} | "
                + " | ".join(str(v["kinds"].get(n, 0)) for n in named)
                + " |"
                for k, v in run["parts"].items()
            ),
            "",
            "### The references",
            "",
            "| Set | Questions | Outcome of the reference query "
            "| Over 100 million steps |",
            "|---|---|---|---|",
        ]
        for k, v in run["references"].items():
            status = ", ".join(f"{a} {b}" for a, b in v["status"].items())
            lines.append(
                f"| {k} | {v['questions']} | {status} | {v['over_100_million_steps']} |"
            )
        both = {k: v["empty_both"] for k, v in run["parts"].items()}
        lines += [
            "",
            "A reference that fails or does not finish makes every answer to it wrong "
            "on official EX and leaves strict EX; an empty one counts right only for "
            "an empty answer (so counted: "
            + ", ".join(f"{k} {n}" for k, n in both.items())
            + ").",
            "",
            "### A trivial answerer beside it",
            "",
            "The same fixed statement for every question of a database, chosen before "
            "the scoring: `SELECT 1`, or the count of the database's first table by "
            "name. Official EX, questions right:",
            "",
            "| Set | Questions | `SELECT 1` | First table's count |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {k} | {v['questions']} | {of(v['one'], v['questions'])} | "
            f"{of(v['count'], v['questions'])} |"
            for k, v in run["trivial"].items()
        ]
        cut = sum(v["scores"]["finish"].get("length", 0) for v in run["parts"].values())
        alone = run["alone"] or {}
        lines += [
            "",
            "### What this page does not say",
            "",
            f"- **A single question is not certain.** Of {alone.get('compared', 0)} "
            "replies generated again one at a time, "
            f"{alone.get('differ', 0)} came out differently from the batched run: in "
            "this number format the numbers drift slightly with the batch. So one "
            "question's answer could change on another run. A total moves by the "
            "changed replies that turn right less those that turn wrong, so at most by "
            "the share that changes. By how much was not measured, and the "
            "intervals above do not include it.",
            f"- **The replies cut at the limit ({cut})** count as wrong, as any answer "
            "without a closed code block does.",
            "- **The model may have seen the questions.** The dev questions have been "
            "public since 2023, and this run cannot tell knowing from remembering. "
            "The October questions are newer, and also harder, so the distance "
            "between the two is no measure of it.",
            "- **Known and unknown are different databases.** The known questions are "
            "on the three databases the pilot tunes for, the unknown ones on the other "
            "eight. The distance between their rows measures nothing about having seen "
            "a question.",
            "- **No published number stands beside these.** One would need the same "
            "questions, the same prompt and the same measure, by its source's own "
            "words, and this page looked for none.",
            "",
        ]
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
    parser.add_argument("--sets", nargs="+", choices=SETS)
    parser.add_argument("--again", action="store_true")
    args = parser.parse_args()
    sets = tuple(args.sets) if args.sets else None
    if args.run_dir and args.again:
        out = RESULTS / (args.name or args.run_dir.name) / "scores.json"
        known = questions(data_root())
        stored = json.loads(out.read_text("utf-8"))
        out.write_text(dumps(again(stored, args.run_dir, known, only=sets)), "utf-8")
        print(out, "again")
    elif args.run_dir:
        root = data_root()
        fetch_small(root)
        limits = Limits(
            steps=STEP_LIMIT, rows=ROW_LIMIT, heap=HEAP_LIMIT, wall=WALL_LIMIT
        )
        scores = score_run(
            args.run_dir, questions(root), execute, limits, args.workers, sets
        )
        out = RESULTS / (args.name or args.run_dir.name) / "scores.json"
        if out.exists():
            scores = joined(json.loads(out.read_text("utf-8")), scores)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(dumps(scores), "utf-8")
        print(out, len(scores["rows"]))
    write_report()
    print(RESULTS / "README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
