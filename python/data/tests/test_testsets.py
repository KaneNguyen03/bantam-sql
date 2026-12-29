import json
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bantam_data import manifest, overlap, references
from bantam_data.sources import (
    DATABASES,
    KNOWN_DATABASES,
    PACKAGES,
    REFERENCE_RUNS,
    SEEDS,
    SQLITE_VERSION,
    TIME_LIMIT_SECONDS,
    TRAIN,
)

ROOT = Path(__file__).resolve().parents[3]
TESTSETS = ROOT / "testsets"
PLAN = ROOT / "docs" / "plan.md"
LOG = ROOT / "docs" / "qa" / "entry-04-tests.md"


def committed(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((TESTSETS / name).read_text("utf-8"))
    return data


def rows(name: str) -> list[dict[str, Any]]:
    return [r for r in committed("manifest.json")["rows"] if r["set"] == name]


def flat(text: str) -> str:
    return " ".join(text.split())


def test_the_manifest_is_what_the_pinned_files_give(data: Path) -> None:
    rebuilt = manifest.dumps(manifest.build(data))
    assert rebuilt == (TESTSETS / "manifest.json").read_text("utf-8")


def test_the_overlap_report_is_what_the_pinned_files_give(data: Path) -> None:
    rebuilt = overlap.dumps(overlap.build(data))
    assert rebuilt == (TESTSETS / "overlap.json").read_text("utf-8")


def test_no_test_question_is_in_bird_training_data(data: Path) -> None:
    report = committed("overlap.json")
    train = json.loads((data / TRAIN.name).read_text("utf-8"))
    for name, block in report["against_train"].items():
        assert block["databases"] == block["questions"] == block["queries"] == []
        database = {r["id"]: r["db"] for r in rows(name)}
        for near in block["near"]:
            assert database[near["id"]] != train[near["with"]]["db_id"]


def test_the_manifest_counts_agree_with_its_rows() -> None:
    stored = committed("manifest.json")
    for name, counts in stored["counts"].items():
        assert manifest.counts(rows(name)) == counts
    assert {r["db"] for r in stored["rows"]} == set(DATABASES)
    assert {r["db"] for r in stored["rows"] if r.get("group") == "known"} == set(
        KNOWN_DATABASES
    )


def test_the_extra_rows_prompts_are_pinned_for_the_known_questions() -> None:
    pinned = [
        r for r in committed("manifest.json")["rows"] if "prompt_full_template" in r
    ]
    known = [r for r in rows("dev-20251106") if r["group"] == "known"]
    assert pinned == known and len(known) == 528
    assert all(r["prompt_full_template"] != r["prompt"] for r in known)


def test_the_reference_check_covers_every_question_as_pinned() -> None:
    report = committed("reference-check.json")
    assert report["sqlite_version"] == SQLITE_VERSION
    assert report["time_limit_seconds"] == TIME_LIMIT_SECONDS
    assert [(n, b["database"], b["other"]) for n, b in report["runs"].items()] == [
        tuple(run) for run in REFERENCE_RUNS
    ]
    pins = {package.name: package.databases for package in PACKAGES} | {
        "minidev-2026": {seed.database: seed.sha256 for seed in SEEDS}
    }
    assert report["databases"] == {name: pins[name] for name in report["databases"]}
    for name, block in report["runs"].items():
        expected = {(r["id"], r["sql"]) for r in rows(name)}
        assert {(r["id"], r["sql"]) for r in block["results"]} == expected
        assert block["summary"] == references.summary(block["results"])


def test_every_reported_fault_names_a_question_of_the_set() -> None:
    ids = {r["id"] for r in rows("dev-20251106")}
    for issue in committed("known-issues.json")["issues"]:
        assert set(issue["ids"]) <= ids


CHECKED: dict[str, Callable[[dict[str, Any], dict[str, Any]], bool]] = {
    "tie": lambda r, m: r.get("tie_at_limit") is True,
    "order": lambda r, m: r.get("order_set") is True,
    "timeout": lambda r, m: r["status"] == "timeout",
    "repeated-column": lambda r, m: r.get("duplicate_columns") is True,
    "duplicates": lambda r, m: r.get("duplicates") is True,
    "float-order": lambda r, m: r.get("floats") is True,
    "clock": lambda r, m: "T" in m["flags"],
}


def test_each_of_the_ten_worst_has_the_hazards_it_is_listed_for() -> None:
    worst = committed("worst-references.json")
    assert len(worst["worst"]) == 10
    runs = committed("reference-check.json")["runs"]
    for entry in worst["worst"]:
        result = next(
            r for r in runs[entry["set"]]["results"] if r["id"] == entry["id"]
        )
        row = next(r for r in rows(entry["set"]) if r["id"] == entry["id"])
        assert set(entry["hazards"]) <= set(worst["hazards"])
        for hazard in entry["hazards"]:
            if hazard in CHECKED:
                assert CHECKED[hazard](result, row), (entry["id"], hazard)


def plan_fragments() -> list[str]:
    dev, october = rows("dev-20251106"), rows("minidev-2026")
    known = [r for r in dev if r["group"] == "known"]
    unknown = [r for r in dev if r["group"] == "unknown"]
    per_db = Counter(r["db"] for r in known)
    shared = committed("overlap.json")["between_tests"][
        "minidev-2026 against minidev-2025"
    ]

    def nested(subset: list[dict[str, Any]]) -> str:
        share = sum(r["shape"] == "nested" for r in subset) / len(subset)
        return f"{100 * share:.1f}%"

    with_share = sum("W" in r["flags"] for r in october) / len(october)
    return [
        f"{len(dev):,} questions on {len({r['db'] for r in dev})} databases",
        f"with {len(known)} questions ({per_db['card_games']}, {per_db['formula_1']} "
        f"and {per_db['thrombosis_prediction']})",
        f'are "unknown", with {len(unknown):,}',
        f"{nested(unknown)} of the unknown group's reference queries are nested, "
        f"against {nested(known)} of the known group's",
        f"{shared['counts']['questions']} of its {len(october)} questions stand in the "
        f"2025 one, {sum(r['difficulty'] == 'challenging' for r in october)} are "
        f'"challenging", and {100 * with_share:.1f}% of its reference queries',
    ]


def test_the_plan_prints_the_counts_of_the_pinned_files() -> None:
    text = flat(PLAN.read_text("utf-8"))
    assert [f for f in plan_fragments() if flat(f) not in text] == []


def tally(counts: dict[str, Any]) -> str:
    return ", ".join(f"{key} {value:,}" for key, value in counts.items())


def ids(results: list[dict[str, Any]], test: Any) -> str:
    found = [str(r["id"]) for r in results if test(r)]
    return ", ".join(found) if found else "none"


def log_fragments() -> list[str]:
    stored = committed("manifest.json")["counts"]
    out = []
    for name, counts in stored.items():
        out.append(f"`{name}` by database: {tally(counts['db'])}.")
        for key in ("band", "shape", "difficulty", "evidence"):
            out.append(f"`{name}` by {key}: {tally(counts[key])}.")
        for group in ("known", "unknown"):
            if group in counts:
                for key in ("band", "shape", "difficulty"):
                    out.append(
                        f"`{name}`, {group}, by {key}: {tally(counts[group][key])}."
                    )
    clock = stored["dev-20251106"]["flags"]["T"]
    out.append(f"BIRD dev has {clock} references that read the clock")
    report = committed("overlap.json")
    blocks = {**report["against_train"], **report["between_tests"]}
    for name, block in blocks.items():
        out.append(f"`{name}`: {tally(block['counts'])}.")
    for name, block in committed("reference-check.json")["runs"].items():
        results, summary = block["results"], block["summary"]
        out.append(f"`{name}` status: {tally(summary['status'])}.")
        flags = {k: summary[k] for k in references.FLAGS}
        out.append(f"`{name}` flags: {tally(flags)}.")
        out.append(
            f"`{name}` against `{block['other']}`: "
            f"{summary['differs_on_other_db']:,} give another result."
        )
        for label, test in (
            ("time-outs", lambda r: r["status"] == "timeout"),
            ("empty", lambda r: r["status"] == "empty"),
            ("errors", lambda r: r["status"] == "error"),
            ("unstable", lambda r: r.get("unstable")),
            ("order-dependent sets", lambda r: r.get("order_set")),
            ("ties at a limit", lambda r: r.get("tie_at_limit")),
            ("repeated column names", lambda r: r.get("duplicate_columns")),
        ):
            out.append(f"`{name}` {label}: {ids(results, test)}.")
    issues = committed("known-issues.json")["issues"]
    reported = {i for issue in issues for i in issue["ids"]}
    database = {r["id"]: r["db"] for r in rows("dev-20251106")}
    known = Counter(database[i] for i in reported if database[i] in KNOWN_DATABASES)
    numbers = len({i["issue"] for i in issues})
    out.append(
        f"{len(reported)} dev questions are named in {numbers} issues; "
        f"{sum(known.values())} of them are on the known databases "
        f"({tally(dict(sorted(known.items())))})."
    )
    return out


def test_the_log_prints_the_counts_of_the_pinned_files() -> None:
    text = flat(LOG.read_text("utf-8"))
    assert [f for f in log_fragments() if flat(f) not in text] == []
