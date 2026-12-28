import hashlib
import json
import re
import sqlite3
import time
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path
from typing import Any

from bantam_data.sources import SQLITE_VERSION, TIME_LIMIT_SECONDS
from bantam_data.text import mask_sql

TIE_RUNS = 16
TIE_PROBE_SECONDS = 2.0
ALLOWED = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}
PROGRESS_STEPS = 10_000


@dataclass(frozen=True)
class Outcome:
    status: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Any, ...], ...]
    error: str
    seconds: float


def authorise(action: int, *_: object) -> int:
    return sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY


def run(
    database: Path, sql: str, limit: float = TIME_LIMIT_SECONDS, reverse: bool = False
) -> Outcome:
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    started = time.monotonic()
    deadline = started + limit
    try:
        connection.execute("PRAGMA query_only = ON")
        connection.execute(f"PRAGMA reverse_unordered_selects = {int(reverse)}")
        connection.set_authorizer(authorise)
        connection.set_progress_handler(
            lambda: int(time.monotonic() > deadline), PROGRESS_STEPS
        )
        cursor = connection.execute(sql)
        rows = tuple(tuple(r) for r in cursor.fetchall())
        columns = tuple(d[0] for d in cursor.description or ())
    except sqlite3.Error as error:
        elapsed = time.monotonic() - started
        timed_out = "interrupted" in str(error) and time.monotonic() > deadline
        status = "timeout" if timed_out else "error"
        return Outcome(status, (), (), str(error), round(elapsed, 3))
    finally:
        connection.close()
    status = "ok" if rows else "empty"
    return Outcome(status, columns, rows, "", round(time.monotonic() - started, 3))


def canonical(rows: Iterable[tuple[Any, ...]]) -> list[str]:
    return [repr(r) for r in rows]


def fingerprint(lines: Iterable[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]


def top_level(masked: str, pattern: str) -> list[int]:
    depth, levels = 0, []
    for character in masked:
        depth += {"(": 1, ")": -1}.get(character, 0)
        levels.append(depth)
    return [m.start() for m in re.finditer(pattern, masked) if levels[m.start()] == 0]


def tiebreak(sql: str) -> str | None:
    masked = mask_sql(sql, keep_length=True)
    orders = top_level(masked, r"\bORDER\s+BY\b")
    limits = top_level(masked, r"\bLIMIT\b")
    if not orders or not limits or limits[-1] < orders[-1]:
        return None
    if top_level(masked[orders[-1] :], r"\bSELECT\b"):
        return None
    cut = limits[-1]
    return sql[:cut].rstrip() + ", RANDOM() " + sql[cut:]


def tie_at_limit(database: Path, sql: str, limit: float) -> bool | None:
    probe = tiebreak(sql)
    if probe is None:
        return None
    seen = set()
    for _ in range(TIE_RUNS):
        outcome = run(database, probe, limit)
        if outcome.status not in ("ok", "empty"):
            return None
        seen.add(fingerprint(sorted(set(canonical(outcome.rows)))))
    return len(seen) > 1


def check(
    database: Path, sql: str, limit: float = TIME_LIMIT_SECONDS
) -> dict[str, Any]:
    first = run(database, sql, limit)
    out: dict[str, Any] = {"status": first.status, "seconds": first.seconds}
    if first.status in ("error", "timeout"):
        out["error"] = first.error
        return out
    second = run(database, sql, limit)
    reverse = run(database, sql, limit, reverse=True)
    rows = canonical(first.rows)
    out.update(
        {
            "rows": len(first.rows),
            "columns": len(first.columns),
            "set_hash": fingerprint(sorted(set(rows))),
            "list_hash": fingerprint(rows),
            "unstable": canonical(second.rows) != rows or second.status != first.status,
            "order_set": sorted(set(canonical(reverse.rows))) != sorted(set(rows)),
            "order_list": canonical(reverse.rows) != rows,
            "duplicates": len(rows) != len(set(rows)),
            "duplicate_columns": len(set(first.columns)) != len(first.columns),
            "nulls": any(v is None for r in first.rows for v in r),
            "floats": any(isinstance(v, float) for r in first.rows for v in r),
        }
    )
    if first.seconds < TIE_PROBE_SECONDS:
        out["tie_at_limit"] = tie_at_limit(database, sql, limit)
    return out


def task(job: tuple[str, int, str, str, str, float]) -> dict[str, Any]:
    name, question_id, database, sql, other, limit = job
    result = check(Path(database), sql, limit)
    result.update(
        {
            "set": name,
            "id": question_id,
            "sql": hashlib.sha256(sql.encode()).hexdigest()[:16],
        }
    )
    if other:
        elsewhere = run(Path(other), sql, limit)
        here = (
            run(Path(database), sql, limit)
            if result["status"] in ("ok", "empty")
            else None
        )
        result["other_db"] = elsewhere.status
        if here is not None and elsewhere.status in ("ok", "empty"):
            same = sorted(set(canonical(here.rows))) == sorted(
                set(canonical(elsewhere.rows))
            )
            result["same_on_other_db"] = same
    return result


FLAGS = (
    "unstable",
    "order_set",
    "order_list",
    "tie_at_limit",
    "duplicates",
    "duplicate_columns",
    "nulls",
    "floats",
)
NOTICE = (
    "Outcomes of the reference queries of BIRD-SQL Dev (2025-11-06) and BIRD Mini-Dev "
    "(October 2026), by the BIRD team, CC BY-SA 4.0, run on the pinned databases. "
    "Ids, counts and hashes only. See docs/testsets.md."
)


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "questions": len(rows),
        "status": dict(sorted(Counter(r["status"] for r in rows).items())),
        **{flag: sum(1 for r in rows if r.get(flag)) for flag in FLAGS},
        "differs_on_other_db": sum(
            1 for r in rows if r.get("same_on_other_db") is False
        ),
        "other_db_status": dict(
            sorted(Counter(r.get("other_db", "-") for r in rows).items())
        ),
    }


def check_all(
    jobs: list[tuple[str, int, str, str, str, float]],
    runs: list[tuple[str, str, str]],
    workers: int,
    databases: dict[str, dict[str, str]],
) -> dict[str, Any]:
    if sqlite3.sqlite_version != SQLITE_VERSION:
        raise RuntimeError(f"SQLite {sqlite3.sqlite_version}, pinned {SQLITE_VERSION}")
    with Pool(workers) as pool:
        results = pool.map(task, jobs, chunksize=1)
    report: dict[str, Any] = {
        "notice": NOTICE,
        "sqlite_version": sqlite3.sqlite_version,
        "time_limit_seconds": TIME_LIMIT_SECONDS,
        "tie_runs": TIE_RUNS,
        "databases": databases,
        "runs": {},
    }
    for name, here, other in runs:
        rows = sorted(
            (
                {
                    k: (round(v, 1) if k == "seconds" else v)
                    for k, v in r.items()
                    if k != "set"
                }
                for r in results
                if r["set"] == f"{name}@{here}"
            ),
            key=lambda r: int(r["id"]),
        )
        report["runs"][name] = {
            "database": here,
            "other": other,
            "summary": summary(rows),
            "results": rows,
        }
    return report


def dumps(report: dict[str, Any]) -> str:
    lines = ["{"]
    lines += [
        f"  {json.dumps(k)}: {json.dumps(v)}," for k, v in report.items() if k != "runs"
    ]
    lines.append('  "runs": {')
    names = list(report["runs"])
    for position, name in enumerate(names):
        block = report["runs"][name]
        lines.append(f"    {json.dumps(name)}: {{")
        lines += [
            f"      {json.dumps(k)}: {json.dumps(block[k])},"
            for k in ("database", "other", "summary")
        ]
        lines.append('      "results": [')
        rows = [f"        {json.dumps(r)}" for r in block["results"]]
        lines.append(",\n".join(rows))
        lines.append("      ]")
        lines.append("    }" + ("," if position < len(names) - 1 else ""))
    lines += ["  }", "}"]
    return "\n".join(lines) + "\n"
