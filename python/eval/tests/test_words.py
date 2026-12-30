import copy
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from bantam_eval import stats, words
from bantam_eval.stats import Interval

ROOT = Path(__file__).resolve().parents[3]
STORED = Path(__file__).parent / "fixtures" / "stored"
EXPECTED = [
    (
        None,
        "trails",
        Interval(-11.6, -14.6, -8.8, 500),
        Interval(-11.6, -14.02, -8.89, 500),
    ),
    (
        {"band": "25 words or fewer"},
        "trails",
        Interval(-12.2, -19.51, -6.1, 82),
        Interval(-12.2, -19.75, -5.56, 82),
    ),
    (
        {"band": "26 to 60 words"},
        "trails",
        Interval(-13.14, -18.29, -8.57, 175),
        Interval(-13.14, -18.03, -7.34, 175),
    ),
    (
        {"evidence": False},
        "trails",
        Interval(-11.11, -17.04, -5.93, 135),
        Interval(-11.11, -16.8, -5.95, 135),
    ),
    (
        {"shape": "one SELECT, 2 or more joins"},
        None,
        Interval(-4.35, -10.87, 0.0, 46),
        Interval(-4.35, -8.51, 0.0, 46),
    ),
]


@pytest.fixture(scope="module")
def manifest() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads(
        (ROOT / "testsets" / "manifest.json").read_text()
    )["rows"]
    return rows


@pytest.fixture(scope="module")
def runs() -> tuple[dict[str, Any], dict[str, Any]]:
    return words.load(STORED / "made-small.json"), words.load(
        STORED / "made-large.json"
    )


@pytest.mark.parametrize(("where", "word", "paired", "by_database"), EXPECTED)
def test_the_word_comes_from_the_stored_predictions(
    manifest: list[dict[str, Any]],
    runs: tuple[dict[str, Any], dict[str, Any]],
    where: dict[str, Any] | None,
    word: str | None,
    paired: Interval,
    by_database: Interval,
) -> None:
    found = words.verdict(*runs, manifest, where)
    assert (found.word, found.paired, found.by_database, found.n) == (
        word,
        paired,
        by_database,
        paired.n,
    )
    assert found.dates == ("2026-12-29", "2026-12-30")
    assert found.commits == ("0" * 40, "1" * 40)
    assert found.score == "strict"


def test_a_missing_answer_counts_as_wrong_and_stays_in_n(
    manifest: list[dict[str, Any]], runs: tuple[dict[str, Any], dict[str, Any]]
) -> None:
    small = copy.deepcopy(runs[0])
    small["rows"] = [r for r in small["rows"] if r["id"] not in (7, 8)]
    assert words.verdict(small, runs[1], manifest).n == 500
    assert words.verdict(small, runs[1], manifest) == words.verdict(*runs, manifest)


def partial(name: str, right: range) -> dict[str, Any]:
    rows = [
        {"id": i, "db": "d", "official": int(i in right), "strict": int(i in right)}
        for i in range(100)
    ]
    return {
        "model": name,
        "set": "minidev-2026",
        "date": "2026-12-29",
        "commit": "0" * 40,
        "rows": rows,
    }


def test_a_question_neither_run_holds_stops_the_comparison(
    manifest: list[dict[str, Any]],
) -> None:
    a = partial("a", range(56))
    b = partial("b", range(60))
    b["rows"] = [
        {**r, "official": int(r["id"] < 50 or 56 <= r["id"] < 60)} for r in b["rows"]
    ]
    b["rows"] = [{**r, "strict": r["official"]} for r in b["rows"]]
    found = stats.paired(
        [float(r["strict"]) for r in a["rows"]], [float(r["strict"]) for r in b["rows"]]
    )
    assert (found.low, found.high, stats.word(found, 0.75)) == (
        -4.0,
        8.0,
        "inconclusive",
    )
    with pytest.raises(ValueError, match="question 100: neither run holds it"):
        words.verdict(a, b, manifest)


def test_a_stored_run_must_hold_the_whole_set_it_names(tmp_path: Path) -> None:
    stored = json.loads((STORED / "made-small.json").read_text())
    stored["rows"] = stored["rows"][:100]
    (tmp_path / "run.json").write_text(json.dumps(stored))
    with pytest.raises(
        ValueError, match="holds 100 of the 500 questions of minidev-2026"
    ):
        words.load(tmp_path / "run.json")
    stored["set"] = "dev-20251106"
    (tmp_path / "run.json").write_text(json.dumps(stored))
    with pytest.raises(
        ValueError, match="holds 100 of the 1534 questions of dev-20251106"
    ):
        words.load(tmp_path / "run.json")


def test_a_model_against_itself_matches(
    manifest: list[dict[str, Any]], runs: tuple[dict[str, Any], dict[str, Any]]
) -> None:
    found = words.verdict(runs[0], runs[0], manifest)
    assert (found.word, found.paired) == ("matches", Interval(0.0, 0.0, 0.0, 500))
    assert found.mcnemar == 1.0


@pytest.mark.parametrize(
    ("won", "lost", "word"),
    [
        (4, 0, "matches"),
        (5, 0, "matches"),
        (6, 0, "beats"),
        (0, 5, "matches"),
        (0, 6, "trails"),
        (48, 30, "inconclusive"),
        (49, 30, "beats"),
        (29, 15, "beats"),
        (15, 29, "trails"),
        (30, 48, "inconclusive"),
        (30, 49, "trails"),
    ],
)
def test_beats_and_trails_need_the_interval_and_the_exact_test(
    manifest: list[dict[str, Any]],
    runs: tuple[dict[str, Any], dict[str, Any]],
    won: int,
    lost: int,
    word: str,
) -> None:
    first, second = copy.deepcopy(runs[0]), copy.deepcopy(runs[0])
    for k, (left, right) in enumerate(zip(first["rows"], second["rows"], strict=True)):
        left["strict"] = int(k < won or k >= 300)
        right["strict"] = int(won <= k < won + lost or k >= 300)
    found = words.verdict(first, second, manifest)
    assert found.paired.low > 0 or found.paired.high < 0
    assert found.word == word


def test_a_question_left_out_by_one_run_only_is_refused(
    manifest: list[dict[str, Any]], runs: tuple[dict[str, Any], dict[str, Any]]
) -> None:
    small = copy.deepcopy(runs[0])
    small["rows"][0]["strict"] = None
    with pytest.raises(ValueError, match="one run excludes it"):
        words.verdict(small, runs[1], manifest)


def test_a_question_left_out_by_both_runs_leaves_n(
    manifest: list[dict[str, Any]], runs: tuple[dict[str, Any], dict[str, Any]]
) -> None:
    small, large = copy.deepcopy(runs[0]), copy.deepcopy(runs[1])
    for run in (small, large):
        next(r for r in run["rows"] if r["id"] == 0)["strict"] = None
    assert words.verdict(small, large, manifest).n == 499


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"where": {"difficulty": "simple"}}, "not a slice fixed"),
        ({"score": "soft_f1"}, "right-or-wrong"),
    ],
)
def test_what_the_words_refuse(
    manifest: list[dict[str, Any]],
    runs: tuple[dict[str, Any], dict[str, Any]],
    change: dict[str, Any],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        words.verdict(*runs, manifest, **change)


def test_two_runs_on_different_sets_are_refused(
    manifest: list[dict[str, Any]], runs: tuple[dict[str, Any], dict[str, Any]]
) -> None:
    other = {**runs[1], "set": "dev-20251106"}
    with pytest.raises(ValueError, match="different sets"):
        words.verdict(runs[0], other, manifest)


@pytest.mark.parametrize(
    "key", ["step_limit", "byte_limit", "temp_store", "as_of", "sqlite_version"]
)
def test_two_runs_scored_under_other_limits_are_refused(
    manifest: list[dict[str, Any]],
    runs: tuple[dict[str, Any], dict[str, Any]],
    key: str,
) -> None:
    other = {**runs[1], key: "other"}
    with pytest.raises(ValueError, match=f"another {key}"):
        words.verdict(runs[0], other, manifest)


@pytest.mark.parametrize("key", ["step_limit", "as_of"])
def test_a_stored_run_without_its_limits_or_its_instant_is_refused(
    tmp_path: Path, key: str
) -> None:
    stored = json.loads((STORED / "made-small.json").read_text())
    del stored[key]
    (tmp_path / "run.json").write_text(json.dumps(stored))
    with pytest.raises(ValueError, match=key):
        words.load(tmp_path / "run.json")


def test_no_verdict_word_is_printed_outside_the_generator() -> None:
    named = "|".join(words.WORDS)
    quoted = re.compile(rf'"({named})"')
    bare = re.compile(rf"\b({named})\b", re.I)
    pages = [
        ROOT / "README.md",
        *(ROOT / "site").rglob("*.ts"),
        *(ROOT / "site").rglob("*.html"),
    ]
    found = [
        (path.name, word)
        for path in pages
        if "dist" not in path.parts
        for word in bare.findall(quoted.sub("", path.read_text("utf-8")))
    ]
    assert found == []


PILOT_RIGHT: dict[str, Callable[[dict[str, Any]], bool]] = {
    "untuned": lambda r: r["id"] % 5 == 0,
    "three examples": lambda r: r["id"] % 5 == 0 or r["id"] % 11 == 1,
    "general adapter": lambda r: r["id"] % 5 in (0, 1),
    "narrow adapter": lambda r: (
        r["id"] % 5 in (0, 1) or (r["group"] == "known" and r["id"] % 5 == 2)
    ),
    "cheap large model": lambda r: r["id"] % 5 in (0, 1, 2) or r["id"] % 13 == 3,
}


REQUEST: dict[str, Any] = {
    "model": "claude-haiku-5-5",
    "max_tokens": 16_000,
    "messages": [{"role": "user", "content": "prompt_user"}],
}


def made_run(
    manifest: list[dict[str, Any]], name: str, right: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    rows = [
        {
            "id": r["id"],
            "db": r["db"],
            "official": int(right(r)),
            "strict": int(right(r)),
            "valid": True,
            **({"prompt": r["prompt_user"]} if name == words.LARGE else {}),
        }
        for r in manifest
        if r["set"] == "dev-20251106"
    ]
    run: dict[str, Any] = {
        "model": name,
        "set": "dev-20251106",
        "date": "2026-12-29",
        "rows": rows,
    }
    if name == words.LARGE:
        run["request"] = dict(REQUEST)
    return run


@pytest.fixture(scope="module")
def pilot_runs(manifest: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {name: made_run(manifest, name, r) for name, r in PILOT_RIGHT.items()}


def test_the_pilot_gives_gains_inside_each_group_and_no_word(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    found = words.pilot(pilot_runs, manifest)
    table = {(g.version, g.over, g.group): g.paired for g in found.gains}
    assert len(table) == 8
    assert {g.group for g in found.gains if g.over == "untuned"} == {"known", "unknown"}
    assert table["narrow adapter", "untuned", "known"] == Interval(
        39.96, 35.8, 44.13, 528
    )
    assert table["narrow adapter", "untuned", "unknown"] == Interval(
        19.98, 17.5, 22.47, 1006
    )
    assert table["narrow adapter", "general adapter", "known"] == Interval(
        19.89, 16.48, 23.3, 528
    )
    assert table["narrow adapter", "cheap large model", "known"] == Interval(
        -3.22, -4.73, -1.7, 528
    )
    assert found.goes_on is True
    assert not any(hasattr(g, "word") for g in found.gains)


def test_the_pilot_is_decided_by_the_official_score(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    strict_only = {
        name: {**run, "rows": [{**r, "official": 0} for r in run["rows"]]}
        for name, run in pilot_runs.items()
    }
    assert words.pilot(strict_only, manifest).goes_on is False
    assert words.pilot(strict_only, manifest, score="strict").goes_on is True


def ahead_by(k: int) -> Callable[[dict[str, Any]], bool]:
    narrow = PILOT_RIGHT["narrow adapter"]
    return lambda r: narrow(r) or (r["id"] % 5 == 3 and r["id"] % 9 < k)


def test_the_pilot_goes_on_at_a_gap_under_ten_whatever_the_bad_end(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    ahead = made_run(manifest, "cheap large model", ahead_by(4))
    found = words.pilot({**pilot_runs, "cheap large model": ahead}, manifest)
    assert found.gains[-1].paired == Interval(-9.09, -11.74, -6.63, 528)
    assert found.goes_on is True


def test_the_pilot_stops_when_the_gap_passes_ten_points(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    ahead = made_run(manifest, "cheap large model", ahead_by(5))
    found = words.pilot({**pilot_runs, "cheap large model": ahead}, manifest)
    assert found.gains[-1].paired == Interval(-11.17, -14.02, -8.52, 528)
    assert found.goes_on is False


def test_the_pilot_stops_when_the_narrow_gain_touches_zero(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    same = {**pilot_runs, "narrow adapter": pilot_runs["general adapter"]}
    found = words.pilot(same, manifest)
    assert found.gains[-2].paired == Interval(0.0, 0.0, 0.0, 528)
    assert found.goes_on is False


@pytest.mark.parametrize(
    ("won", "lost", "goes_on"),
    [
        (4, 0, False),
        (5, 0, False),
        (6, 0, True),
        (0, 6, False),
        (48, 30, False),
        (49, 30, True),
        (30, 49, False),
        (150, 117, True),
    ],
)
def test_the_pilot_goes_on_only_by_more_won_than_lost_and_the_exact_test(
    manifest: list[dict[str, Any]],
    pilot_runs: dict[str, dict[str, Any]],
    won: int,
    lost: int,
    goes_on: bool,
) -> None:
    known = [r["id"] for r in manifest if r.get("group") == "known"]
    narrow, general = set(known[:won]), set(known[won : won + lost])
    made = {
        **pilot_runs,
        "narrow adapter": made_run(manifest, "n", lambda r: r["id"] in narrow),
        "general adapter": made_run(manifest, "g", lambda r: r["id"] in general),
        words.LARGE: made_run(manifest, words.LARGE, lambda r: False),
    }
    found = words.pilot(made, manifest)
    gain = next(g for g in found.gains if g.over == "general adapter")
    assert (gain.won, gain.lost) == (won, lost)
    assert found.goes_on is goes_on


def test_the_pilot_without_its_large_model_gives_no_decision(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    some = {k: v for k, v in pilot_runs.items() if k != "cheap large model"}
    found = words.pilot(some, manifest)
    assert found.goes_on is None
    assert len(found.gains) == 6


def test_the_pilot_refuses_a_version_it_does_not_name(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    with pytest.raises(ValueError, match="the pilot compares"):
        words.pilot({**pilot_runs, "frontier": pilot_runs["untuned"]}, manifest)


def test_the_queue_of_suspected_references(manifest: list[dict[str, Any]]) -> None:
    known = json.loads((ROOT / "testsets" / "known-issues.json").read_text())
    rows: dict[int, list[tuple[bool, int | None]]] = {
        0: [(True, 0), (True, 0)],
        1: [(True, None), (False, None)],
        2: [(True, 1), (True, 0)],
        3: [(False, 0), (True, 0)],
    }
    runs: list[dict[str, Any]] = [
        {
            "set": "dev-20251106",
            "rows": [
                {"id": q, "valid": v[side][0], "strict": v[side][1]}
                for q, v in rows.items()
            ],
        }
        for side in (0, 1)
    ]
    worst = json.loads((ROOT / "testsets" / "worst-references.json").read_text())
    queue = words.suspects(runs, manifest, known, worst)
    assert queue[0] == ["every model answered and none matched the reference"]
    assert queue[1] == ["the reference returns nothing or does not finish"]
    assert 2 not in queue and 3 not in queue
    assert any(r.startswith("reported to BIRD") for r in queue[518])
    assert "one of the ten worst references: tie" in queue[392]
    clock = [
        r["id"] for r in manifest if r["set"] == "dev-20251106" and "T" in r["flags"]
    ]
    assert clock and all("the reference reads the clock" in queue[q] for q in clock)


@pytest.mark.parametrize(
    ("request_", "message"),
    [
        (None, "holds no stored request"),
        ({**REQUEST, "max_tokens": 4096}, "max_tokens of 16000"),
        ({**REQUEST, "max_tokens": 32_000}, "max_tokens of 16000"),
        ({**REQUEST, "temperature": 0}, "sent temperature"),
        ({**REQUEST, "thinking": {}}, "sent thinking"),
        ({**REQUEST, "output_config": {"effort": "low"}}, "sent output_config"),
        ({**REQUEST, "stop_sequences": ["```sql"]}, "sent stop_sequences"),
        ({**REQUEST, "system": "Be brief."}, "sent system"),
        ({**REQUEST, "model": "claude-haiku-4-5"}, "names claude-haiku-4-5"),
        ({k: v for k, v in REQUEST.items() if k != "model"}, "names None"),
        (
            {
                **REQUEST,
                "messages": [
                    *REQUEST["messages"],
                    {"role": "assistant", "content": "x"},
                ],
            },
            "one user message",
        ),
    ],
)
def test_the_pilot_asks_for_the_large_models_request_as_fixed(
    manifest: list[dict[str, Any]],
    pilot_runs: dict[str, dict[str, Any]],
    request_: dict[str, Any] | None,
    message: str,
) -> None:
    large = {k: v for k, v in pilot_runs[words.LARGE].items() if k != "request"}
    if request_ is not None:
        large["request"] = request_
    with pytest.raises(ValueError, match=message):
        words.pilot({**pilot_runs, words.LARGE: large}, manifest)


def test_the_verdict_counts_the_rows_that_were_stopped(
    manifest: list[dict[str, Any]], runs: tuple[dict[str, Any], dict[str, Any]]
) -> None:
    small, large = copy.deepcopy(runs[0]), copy.deepcopy(runs[1])
    assert words.verdict(small, large, manifest).walled == 0
    small["rows"][3]["status"] = "wall_limit"
    large["rows"][9]["reference_status"] = "wall_limit"
    large["rows"][3]["status"] = "wall_limit"
    large["rows"][12]["status"] = "crash"
    assert words.verdict(small, large, manifest).walled == 3


def test_a_stop_sequence_cannot_turn_a_stop_into_go_on(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    every = made_run(manifest, words.LARGE, lambda r: True)
    assert words.pilot({**pilot_runs, words.LARGE: every}, manifest).goes_on is False
    cut = made_run(manifest, words.LARGE, lambda r: r["group"] != "known")
    cut["request"] = {**REQUEST, "stop_sequences": ["```sql"]}
    with pytest.raises(ValueError, match="sent stop_sequences"):
        words.pilot({**pilot_runs, words.LARGE: cut}, manifest)


def test_the_large_model_must_have_been_sent_the_pinned_prompt(
    manifest: list[dict[str, Any]], pilot_runs: dict[str, dict[str, Any]]
) -> None:
    large = copy.deepcopy(pilot_runs[words.LARGE])
    large["rows"][5]["prompt"] = "0" * 16
    with pytest.raises(ValueError, match="was not sent the pinned prompt"):
        words.pilot({**pilot_runs, words.LARGE: large}, manifest)


def test_a_stored_run_with_two_rows_for_one_question_is_refused(tmp_path: Path) -> None:
    stored = json.loads((STORED / "made-small.json").read_text())
    stored["rows"].append(dict(stored["rows"][0]))
    (tmp_path / "run.json").write_text(json.dumps(stored))
    with pytest.raises(ValueError, match="two rows for question 0"):
        words.load(tmp_path / "run.json")
