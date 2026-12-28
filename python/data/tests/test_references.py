import hashlib
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from bantam_data.references import check, run, task, tiebreak

NEVER_ENDS = (
    "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) "
    "SELECT COUNT(*) FROM c"
)


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "small.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        "CREATE TABLE t (name TEXT, score INTEGER, ratio REAL);"
        "INSERT INTO t VALUES ('a', 3, 0.5), ('b', 3, NULL), ('c', 1, 0.25);"
    )
    connection.commit()
    connection.close()
    return path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO t VALUES ('d', 0, 0)",
        "UPDATE t SET score = 0",
        "DELETE FROM t",
        "DROP TABLE t",
        "CREATE TABLE u (x)",
        "PRAGMA user_version = 7",
        "ATTACH DATABASE ':memory:' AS other",
        "SELECT 1; DELETE FROM t",
    ],
)
def test_a_query_that_writes_is_refused_and_the_file_is_unchanged(
    database: Path, sql: str
) -> None:
    before = digest(database)
    outcome = run(database, sql)
    assert outcome.status == "error"
    assert digest(database) == before


def test_a_query_that_never_ends_stops_at_the_limit(database: Path) -> None:
    probe = (
        "import sys; from pathlib import Path; from bantam_data.references import run; "
        "o = run(Path(sys.argv[1]), sys.argv[2], limit=0.3); print(o.status, o.seconds)"
    )
    child = subprocess.run(
        [sys.executable, "-c", probe, str(database), NEVER_ENDS],
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )
    status, seconds = child.stdout.split()
    assert status == "timeout"
    assert float(seconds) < 5


def test_an_empty_result_is_named(database: Path) -> None:
    assert check(database, "SELECT name FROM t WHERE score > 9")["status"] == "empty"


def test_a_tie_cut_by_limit_is_found(database: Path) -> None:
    result = check(database, "SELECT name FROM t ORDER BY score DESC LIMIT 1")
    assert result["status"] == "ok"
    assert result["tie_at_limit"] is True


def test_a_settled_order_has_no_tie_at_its_limit(database: Path) -> None:
    result = check(database, "SELECT name FROM t ORDER BY score DESC, name LIMIT 1")
    assert result["tie_at_limit"] is False
    assert result["order_set"] is False
    assert result["unstable"] is False


def test_a_limit_without_order_depends_on_the_scan_order(database: Path) -> None:
    result = check(database, "SELECT name FROM t LIMIT 1")
    assert result["order_set"] is True
    assert result["tie_at_limit"] is None


@pytest.mark.parametrize(
    ("sql", "probe"),
    [
        (
            "SELECT a FROM t ORDER BY b LIMIT 1",
            "SELECT a FROM t ORDER BY b, RANDOM() LIMIT 1",
        ),
        ("SELECT a FROM (SELECT a FROM t ORDER BY a LIMIT 2)", None),
        (
            "SELECT a FROM t WHERE b = 'x LIMIT 1' ORDER BY a LIMIT 3",
            "SELECT a FROM t WHERE b = 'x LIMIT 1' ORDER BY a, RANDOM() LIMIT 3",
        ),
        ("SELECT a FROM t ORDER BY a", None),
    ],
)
def test_the_tie_probe_adds_a_random_last_key_only_at_the_top(
    sql: str, probe: str | None
) -> None:
    assert tiebreak(sql) == probe


def test_a_result_that_changes_between_runs_is_unstable(database: Path) -> None:
    assert check(database, "SELECT random()")["unstable"] is True


def test_nulls_floats_and_repeated_column_names_are_flagged(database: Path) -> None:
    result = check(database, "SELECT ratio, ratio FROM t")
    assert result["nulls"] is True
    assert result["floats"] is True
    assert result["duplicate_columns"] is True
    assert result["rows"] == 3


def test_the_other_copy_is_compared_as_a_set(tmp_path: Path) -> None:
    here, there = tmp_path / "here.sqlite", tmp_path / "there.sqlite"
    for path, values in ((here, (1, 2, 2)), (there, (2, 1))):
        connection = sqlite3.connect(path)
        connection.execute("CREATE TABLE t (x INTEGER)")
        connection.executemany("INSERT INTO t VALUES (?)", [(v,) for v in values])
        connection.commit()
        connection.close()
    found = task(("dev", 1, str(here), "SELECT x FROM t", str(there), 5.0))
    assert found["same_on_other_db"] is True
