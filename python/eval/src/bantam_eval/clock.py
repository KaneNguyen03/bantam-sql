import os
import sqlite3
import time
from collections.abc import Callable, Sequence
from multiprocessing.connection import Connection
from typing import Any
from unittest.mock import patch

from bantam_eval import execute as execution
from bantam_eval.execute import Limits

INSTANT = "2026-12-29 12:00:00Z"
TIME_VALUES = {
    "date": (0,),
    "time": (0,),
    "datetime": (0,),
    "julianday": (0,),
    "unixepoch": (0,),
    "strftime": (1,),
    "timediff": (0, 1),
}
KEYWORDS = {
    "current_date": "date",
    "current_time": "time",
    "current_timestamp": "datetime",
}
FRACTIONS = ("subsec", "subsecond")
CONNECT = sqlite3.connect


def word(value: Any) -> str:
    text = value.decode("utf-8", "replace") if isinstance(value, bytes) else value
    return text.split("\0")[0].lower() if isinstance(text, str) else ""


def as_of(instant: str, name: str, given: Sequence[Any]) -> list[Any]:
    arguments = list(given)
    for place in TIME_VALUES[name]:
        if len(arguments) == place:
            arguments.append(instant)
        elif len(arguments) > place:
            asked = word(arguments[place])
            if asked in FRACTIONS and name != "timediff":
                arguments.insert(place, instant)
            elif asked in ("now", *FRACTIONS):
                arguments[place] = instant
    return arguments


def pin(connection: sqlite3.Connection, instant: str) -> None:
    sqlite = CONNECT(":memory:")

    def pinned(name: str) -> Callable[..., Any]:
        def call(*given: Any) -> Any:
            arguments = as_of(instant, name, given)
            marks = ", ".join("?" * len(arguments))
            return sqlite.execute(f"SELECT {name}({marks})", arguments).fetchone()[0]

        return call

    for name, places in TIME_VALUES.items():
        count = len(places) if name == "timediff" else -1
        connection.create_function(name, count, pinned(name), deterministic=True)
    for keyword, name in KEYWORDS.items():
        connection.create_function(keyword, 0, pinned(name), deterministic=True)


def connect(*given: Any, **named: Any) -> sqlite3.Connection:
    connection: sqlite3.Connection = CONNECT(*given, **named)
    pin(connection, INSTANT)
    return connection


def child(pipe: Connection, database: str, sql: str, limits: Limits) -> None:
    os.environ["TZ"] = "UTC"
    time.tzset()
    with patch.object(sqlite3, "connect", connect):
        execution.child(pipe, database, sql, limits)
