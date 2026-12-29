import hashlib
from pathlib import Path

import pytest
from bantam_eval.execute import Limits, execute, run_here

COUNT = (
    "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c{}) SELECT {} FROM c"
)
FOREVER = COUNT.format("", "COUNT(*)")
TEN_MILLION = COUNT.format(" LIMIT 10000000", "x")
WIDE = COUNT.format(" LIMIT 2000000", "length(group_concat(printf('%050d', x)))")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_query_that_hangs_is_killed_by_the_wall(database: Path) -> None:
    result = execute(database, FOREVER, Limits(steps=10**15, wall=2.0))
    assert result.status == "wall_limit"
    assert result.seconds < 30


def test_a_query_that_never_ends_stops_at_the_same_step_each_time(
    database: Path,
) -> None:
    limits = Limits(steps=3_000_000)
    first, second = (execute(database, FOREVER, limits) for _ in range(2))
    assert first.status == second.status == "step_limit"
    assert first.steps == second.steps == 3_001_000


def test_a_finished_query_takes_the_same_steps_each_time(database: Path) -> None:
    sql = COUNT.format(" LIMIT 200000", "SUM(x)")
    runs = [run_here(database, sql, Limits()) for _ in range(3)]
    assert len({r.steps for r in runs}) == 1
    assert runs[0].rows == ((20000100000,),)


def test_ten_million_rows_stop_at_the_row_limit(database: Path) -> None:
    result = execute(database, TEN_MILLION)
    assert result.status == "row_limit"


def test_a_query_that_eats_memory_stops_at_the_heap_limit(database: Path) -> None:
    result = execute(database, WIDE, Limits(heap=16 << 20))
    assert result.status == "memory"


@pytest.mark.parametrize(
    "sql",
    [
        "ATTACH DATABASE 'other.sqlite' AS other",
        "DELETE FROM team",
        "UPDATE team SET score = 0",
        "DROP TABLE team",
        "PRAGMA user_version = 3",
        "CREATE TEMP TABLE x (a)",
    ],
)
def test_a_query_that_attaches_or_writes_is_refused(database: Path, sql: str) -> None:
    before = digest(database)
    assert execute(database, sql).status == "error"
    assert digest(database) == before
    assert not (database.parent / "other.sqlite").exists()


def test_the_child_process_gives_what_the_query_gives_here(database: Path) -> None:
    sql = "SELECT name, score FROM team ORDER BY id"
    here, there = run_here(database, sql, Limits()), execute(database, sql)
    assert (here.status, here.columns, here.rows, here.steps) == (
        there.status,
        there.columns,
        there.rows,
        there.steps,
    )


BLOBS = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < {n}) "


def test_a_sort_of_everything_ends_at_the_heap_limit_not_on_disk(
    database: Path,
) -> None:
    sql = BLOBS.format(n=600) + "SELECT count(DISTINCT randomblob(200000)) FROM c"
    result = execute(database, sql, Limits(heap=32 << 20))
    assert result.status == "memory", result


def test_a_result_too_big_for_the_parent_ends_at_the_byte_limit(database: Path) -> None:
    sql = BLOBS.format(n=100) + "SELECT zeroblob(100000) FROM c"
    result = execute(database, sql, Limits(bytes=1_000_000))
    assert (result.status, result.rows) == ("byte_limit", ())


def test_a_process_that_dies_names_its_exit_code(tmp_path: Path) -> None:
    result = execute(tmp_path / "missing.sqlite", "SELECT 1")
    assert result.status == "crash"
    assert result.error == "the query's process ended with code 1"


def test_a_text_result_too_big_for_the_parent_ends_at_the_byte_limit(
    database: Path,
) -> None:
    sql = BLOBS.format(n=100) + "SELECT printf('%100000s', 'x') FROM c"
    result = execute(database, sql, Limits(bytes=1_000_000))
    assert (result.status, result.rows) == ("byte_limit", ())
