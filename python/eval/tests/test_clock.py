import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from bantam_eval import clock
from bantam_eval import execute as execution
from bantam_eval.execute import Limits, execute

INSTANT = "'2026-12-29 12:00:00Z'"
ASKS = [
    ("date('now')", "date(T)"),
    ("date('NOW')", "date(T)"),
    ("time('Now')", "time(T)"),
    ("datetime('now', '-1 month', 'start of year')", None),
    ("date(lower('NOW'))", "date(T)"),
    ("date(x'6e6f77')", "date(T)"),
    ("date('now' || char(0) || 'x')", "date(T)"),
    ("date()", "date(T)"),
    ("time()", "time(T)"),
    ("datetime()", "datetime(T)"),
    ("julianday()", "julianday(T)"),
    ("unixepoch()", "unixepoch(T)"),
    ("strftime('%s')", "strftime('%s', T)"),
    ("strftime('%Y-%m-%d %H:%M:%f', 'now')", None),
    ("strftime('%s', 'now', '+1 day')", None),
    ("julianday('now')", "julianday(T)"),
    ("unixepoch('now')", "unixepoch(T)"),
    ("unixepoch('now', 'subsec')", "unixepoch(T, 'subsec')"),
    ("unixepoch('subsec')", "unixepoch(T, 'subsec')"),
    ("datetime('SUBSECOND', '+1 day')", "datetime(T, 'subsecond', '+1 day')"),
    ("strftime('%f', 'subsec')", "strftime('%f', T, 'subsec')"),
    ("timediff('now', '2000-01-01')", "timediff(T, '2000-01-01')"),
    ("timediff('2000-01-01', 'now')", "timediff('2000-01-01', T)"),
    ("timediff('subsec', '2000-01-01')", "timediff(T, '2000-01-01')"),
    ("CURRENT_DATE", "date(T)"),
    ("CURRENT_TIME", "time(T)"),
    ("current_timestamp", "datetime(T)"),
    ("strftime('%Y', CURRENT_TIMESTAMP) - 1980", "strftime('%Y', T) - 1980"),
]
ASKS_NOT = [
    "'now'",
    "upper('now')",
    "date('now ')",
    "date('tomorrow')",
    "date(NULL)",
    "strftime(NULL, 'now')",
    "strftime()",
    "strftime('now')",
    "date('2001-01-31', '+1 month')",
    "date('2001-01-31', 'now')",
    "time('12:34')",
    "julianday(2451545)",
    "julianday('2001-02-03 04:05:06.789')",
    "unixepoch('2001-02-03 04:05:06.789', 'subsec')",
    "datetime(1092941466, 'unixepoch', 'localtime')",
    "datetime(1092941466, 'auto', 'utc')",
    "strftime('%d.%m.%Y %J %w %W', '2001-02-03')",
    "timediff('2001-01-01', '2000-02-29')",
    "timediff('2001-01-01', NULL)",
]


def value(connection: sqlite3.Connection, call: str) -> Any:
    found = connection.execute(f"SELECT {call}").fetchone()[0]
    connection.close()
    return found


@pytest.mark.parametrize(("call", "written"), ASKS)
def test_every_way_to_ask_for_now_gets_the_pinned_instant(
    call: str, written: str | None
) -> None:
    said = (written or call.replace("'now'", "T")).replace("T)", f"{INSTANT})")
    said = said.replace("(T", f"({INSTANT}").replace(" T", f" {INSTANT}")
    expected = value(sqlite3.connect(":memory:"), said)
    assert expected is not None
    assert value(clock.connect(":memory:"), call) == expected


@pytest.mark.parametrize("call", ASKS_NOT)
def test_a_call_that_does_not_ask_for_now_is_answered_by_sqlite_as_ever(
    call: str,
) -> None:
    expected = value(sqlite3.connect(":memory:"), call)
    found = value(clock.connect(":memory:"), call)
    assert (type(found), found) == (type(expected), expected)


def test_no_other_function_of_this_sqlite_has_to_do_with_time() -> None:
    connection = sqlite3.connect(":memory:")
    names = {n for (n,) in connection.execute("SELECT name FROM pragma_function_list")}
    words = ("date", "time", "day", "epoch", "now", "current", "strf", "clock")
    family = {n for n in names if any(w in n for w in words)}
    assert family == {*clock.TIME_VALUES, *clock.KEYWORDS}


def test_the_clock_is_pinned_in_the_process_that_runs_the_query(
    database: Path,
) -> None:
    sql = "SELECT CURRENT_TIMESTAMP, count(*) FROM team WHERE date('now') > founded"
    with patch.object(execution, "child", clock.child):
        found = execute(database, sql, Limits())
    assert found.rows == (("2026-12-29 12:00:00", 5),)
    assert execute(database, sql, Limits()).rows != found.rows


def test_the_child_scores_in_utc_whatever_the_computers_zone(
    database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TZ", "ICT-7")
    sql = "SELECT datetime('now', 'localtime'), datetime('2001-02-03 04:05', 'utc')"
    assert execute(database, sql, Limits()).rows[0][1] == "2001-02-02 21:05:00"
    with patch.object(execution, "child", clock.child):
        found = execute(database, sql, Limits())
    assert found.rows == (("2026-12-29 12:00:00", "2001-02-03 04:05:00"),)
