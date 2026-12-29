import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from bantam_eval.execute import (
    BYTE_LIMIT,
    HEAP_LIMIT,
    ROW_LIMIT,
    STEP_LIMIT,
    TEMP_STORE,
    WALL_LIMIT,
)

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "docs" / "results" / "entry-06-scorer-check.json"


@pytest.fixture(scope="module")
def report() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(REPORT.read_text("utf-8"))
    return loaded


def test_the_report_was_made_with_the_limit_and_sqlite_of_this_code(
    report: dict[str, Any],
) -> None:
    assert report["step_limit"] == STEP_LIMIT
    assert report["row_limit"] == ROW_LIMIT
    assert report["heap_limit"] == HEAP_LIMIT
    assert report["wall_limit"] == WALL_LIMIT
    assert report["byte_limit"] == BYTE_LIMIT
    assert report["temp_store"] == TEMP_STORE
    assert report["sqlite_version"] == sqlite3.sqlite_version


def test_the_step_limit_stops_only_the_references_known_to_be_slow(
    report: dict[str, Any],
) -> None:
    timed = {
        (name, int(i)): found
        for name, references in report["calibration"]["references"].items()
        for i, found in references.items()
    }
    stopped = {
        key
        for key, found in timed.items()
        if found["status"] != "ok" or found["steps"] >= STEP_LIMIT
    }
    assert stopped == {
        ("dev-20251106", 518),
        ("dev-20251106", 701),
        ("dev-20251106", 1131),
    }
    assert timed["minidev-2026", 40]["steps"] == 2_201_640_000
    assert timed["dev-20251106", 518]["steps"] == 3_029_999_000


def test_the_frontier_counts_add_up(report: dict[str, Any]) -> None:
    found = report["frontier"]
    differences = found["differences"]
    sides = {
        "ours_and_replayed": ("ours", "replayed"),
        "ours_and_published": ("ours", "published"),
        "replayed_and_published": ("replayed", "published"),
    }
    for key, (left, right) in sides.items():
        apart = sum(d[left] != d[right] for d in differences)
        assert found["agree"][key] + apart == found["verdicts"], key


def cause(difference: dict[str, Any]) -> str:
    if difference["ours"] != difference["replayed"]:
        if difference["replay_seconds"] >= 30:
            return "BIRD's 30 s stopped an answer the step limit lets finish"
        return "unexplained"
    if difference["replay_seconds"] >= 15:
        return "their computer passed 30 s where the runner did not"
    return "an older SQLite chose a slower plan on their computer"


def test_every_frontier_difference_has_its_cause(report: dict[str, Any]) -> None:
    found = report["frontier"]
    assert (found["pairs"], found["verdicts"]) == (1999, 5000)
    assert found["agree"] == {
        "ours_and_replayed": 4999,
        "ours_and_published": 4988,
        "replayed_and_published": 4989,
    }
    assert Counter(cause(d) for d in found["differences"]) == {
        "BIRD's 30 s stopped an answer the step limit lets finish": 1,
        "their computer passed 30 s where the runner did not": 2,
        "an older SQLite chose a slower plan on their computer": 9,
    }


def test_the_small_model_counts_add_up(report: dict[str, Any]) -> None:
    found = report["small_models"]
    assert found["agree"] + len(found["differences"]) == found["verdicts"]
    assert (found["verdicts"], found["agree"]) == (320, 320)


def test_the_ten_worst_are_the_ten_of_entry_4a(report: dict[str, Any]) -> None:
    listed = json.loads((ROOT / "testsets" / "worst-references.json").read_text())
    expected = {(w["set"], w["id"]) for w in listed["worst"]}
    scored = Counter(
        (w["set"], w["id"])
        for w in report["ten_worst"]
        if w["prediction"] == "the reference itself"
    )
    assert set(scored) == expected and set(scored.values()) == {1}
