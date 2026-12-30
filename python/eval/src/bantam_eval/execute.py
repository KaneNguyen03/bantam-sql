import multiprocessing
import os
import sqlite3
import sys
import time
from dataclasses import dataclass
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

from bantam_eval.clock import connect

STEP_GRAIN = 1_000
STEP_LIMIT = 2_500_000_000
ROW_LIMIT = 1_000_000
HEAP_LIMIT = 1 << 30
BYTE_LIMIT = 64 << 20
TEMP_STORE = "MEMORY"
WALL_LIMIT = 120.0
ALLOWED = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}
DONE = ("ok", "empty")


@dataclass(frozen=True)
class Limits:
    steps: int = STEP_LIMIT
    rows: int = ROW_LIMIT
    heap: int = HEAP_LIMIT
    bytes: int = BYTE_LIMIT
    wall: float = WALL_LIMIT


@dataclass(frozen=True)
class Result:
    status: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Any, ...], ...]
    error: str
    steps: int
    seconds: float

    @property
    def done(self) -> bool:
        return self.status in DONE


def authorise(action: int, *_: object) -> int:
    return sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY


def run_here(database: Path, sql: str, limits: Limits) -> Result:
    counted = [0]

    def progress() -> int:
        counted[0] += STEP_GRAIN
        return int(counted[0] > limits.steps)

    started = time.monotonic()

    def result(
        status: str, error: str = "", rows: Any = (), columns: Any = ()
    ) -> Result:
        seconds = round(time.monotonic() - started, 3)
        return Result(status, tuple(columns), tuple(rows), error, counted[0], seconds)

    connection = connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only = ON")
        connection.execute(f"PRAGMA hard_heap_limit = {limits.heap}")
        connection.execute(f"PRAGMA temp_store = {TEMP_STORE}")
        connection.set_authorizer(authorise)
        connection.set_progress_handler(progress, STEP_GRAIN)
        cursor = connection.execute(sql)
        columns = [d[0] for d in cursor.description or ()]
        rows: list[tuple[Any, ...]] = []
        size = 0
        while batch := cursor.fetchmany(10_000):
            rows.extend(tuple(r) for r in batch)
            size += sum(
                len(v) if isinstance(v, str | bytes) else 8 for r in batch for v in r
            )
            if len(rows) > limits.rows:
                return result("row_limit", f"more than {limits.rows} rows")
            if size > limits.bytes:
                return result("byte_limit", f"more than {limits.bytes} bytes")
        return result("ok" if rows else "empty", rows=rows, columns=columns)
    except MemoryError:
        return result("memory", "heap limit")
    except sqlite3.Error as error:
        if counted[0] > limits.steps:
            return result("step_limit", f"more than {limits.steps} steps")
        if "out of memory" in str(error):
            return result("memory", str(error))
        return result("error", str(error))
    finally:
        connection.close()


def child(pipe: Connection, database: str, sql: str, limits: Limits) -> None:
    os.environ["TZ"] = "UTC"
    if sys.platform != "win32":
        time.tzset()
    pipe.send(run_here(Path(database), sql, limits))
    pipe.close()


def execute(database: Path, sql: str, limits: Limits = Limits()) -> Result:
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=child, args=(sender, str(database), sql, limits))
    started = time.monotonic()
    process.start()
    sender.close()
    try:
        if receiver.poll(limits.wall):
            received: Result = receiver.recv()
            return received
        status, error = "wall_limit", f"no answer within {limits.wall} s"
    except EOFError:
        process.join(limits.wall)
        status, error = (
            "crash",
            f"the query's process ended with code {process.exitcode}",
        )
    finally:
        if process.is_alive():
            process.kill()
        process.join()
        receiver.close()
    return Result(status, (), (), error, -1, round(time.monotonic() - started, 3))
