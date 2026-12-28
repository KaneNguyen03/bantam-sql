import hashlib
import sqlite3
import time
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path
from typing import Any

from bantam_data.sources import SQLITE_VERSION, TIME_LIMIT_SECONDS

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


def summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in sorted({r["set"] for r in results}):
        subset = [r for r in results if r["set"] == name]
        flags = (
            "unstable",
            "order_set",
            "order_list",
            "duplicates",
            "duplicate_columns",
            "nulls",
            "floats",
        )
        out[name] = {
            "questions": len(subset),
            "status": dict(sorted(Counter(r["status"] for r in subset).items())),
            **{flag: sum(1 for r in subset if r.get(flag)) for flag in flags},
            "differs_on_other_db": sum(
                1 for r in subset if r.get("same_on_other_db") is False
            ),
            "other_db_status": dict(
                sorted(Counter(r.get("other_db", "-") for r in subset).items())
            ),
        }
    return out


def check_all(
    jobs: list[tuple[str, int, str, str, str, float]], workers: int
) -> dict[str, Any]:
    if sqlite3.sqlite_version != SQLITE_VERSION:
        raise RuntimeError(f"SQLite {sqlite3.sqlite_version}, pinned {SQLITE_VERSION}")
    with Pool(workers) as pool:
        results = sorted(
            pool.map(task, jobs, chunksize=1), key=lambda r: (r["set"], r["id"])
        )
    return {
        "sqlite_version": sqlite3.sqlite_version,
        "summary": summary(results),
        "results": results,
    }
