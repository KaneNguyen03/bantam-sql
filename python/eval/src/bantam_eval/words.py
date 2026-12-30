import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bantam_eval import stats

MANIFEST = Path(__file__).resolve().parents[4] / "testsets" / "manifest.json"
WORDS = ("beats", "matches", "trails", "inconclusive")
SCORE = "strict"
PILOT_SCORE = "official"
RIGHT_OR_WRONG = ("official", "strict", "tolerant")
SLICES = ("band", "shape", "evidence", "group")
BASE = "untuned"
VERSIONS = ("three examples", "general adapter", "narrow adapter")
LARGE = "cheap large model"
GROUPS = ("known", "unknown")
STOPPED = ("wall_limit", "crash")
LARGE_MAX_TOKENS = 16_000
LARGE_MODEL = "claude-haiku-5-5"
REQUEST_KEYS = ("model", "max_tokens", "messages")
USER_MESSAGE = [{"role": "user", "content": "prompt_user"}]


@dataclass(frozen=True)
class Verdict:
    word: str | None
    score: str
    paired: stats.Interval
    by_database: stats.Interval
    mcnemar: float
    n: int
    dates: tuple[str, str]
    commits: tuple[str, str]
    seed: int
    walled: int


@dataclass(frozen=True)
class Gain:
    version: str
    over: str
    group: str
    paired: stats.Interval
    by_database: stats.Interval
    won: int
    lost: int
    mcnemar: float


@dataclass(frozen=True)
class Pilot:
    gains: tuple[Gain, ...]
    goes_on: bool | None


def load(path: Path) -> dict[str, Any]:
    stored: dict[str, Any] = json.loads(path.read_text("utf-8"))
    for key in (
        "model",
        "set",
        "date",
        "commit",
        "sqlite_version",
        "step_limit",
        "byte_limit",
        "temp_store",
        "as_of",
        "rows",
    ):
        if key not in stored:
            raise ValueError(f"{path.name}: no {key!r}")
    pinned = {
        r["id"]
        for r in json.loads(MANIFEST.read_text("utf-8"))["rows"]
        if r["set"] == stored["set"]
    }
    ids = [r["id"] for r in stored["rows"]]
    for question in sorted(i for i in set(ids) if ids.count(i) > 1)[:1]:
        raise ValueError(f"{path.name} holds two rows for question {question}")
    held = set(ids)
    if held != pinned:
        raise ValueError(
            f"{path.name} holds {len(held & pinned)} of the {len(pinned)} questions "
            f"of {stored['set']}"
        )
    return stored


def chosen(
    manifest: list[dict[str, Any]], name: str, where: dict[str, Any]
) -> set[int]:
    for key in where:
        if key not in SLICES:
            raise ValueError(f"{key!r} is not a slice fixed before the runs")
    return {
        r["id"]
        for r in manifest
        if r["set"] == name and all(r.get(k) == v for k, v in where.items())
    }


def paired_scores(
    first: dict[str, Any],
    second: dict[str, Any],
    manifest: list[dict[str, Any]],
    where: dict[str, Any],
    score: str,
) -> tuple[list[float], list[float], list[str]]:
    if first["set"] != second["set"]:
        raise ValueError("the two runs answer different sets")
    for key in ("step_limit", "byte_limit", "temp_store", "as_of", "sqlite_version"):
        if first.get(key) != second.get(key):
            raise ValueError(f"the two runs were scored with another {key}")
    if score not in RIGHT_OR_WRONG:
        raise ValueError("a verdict is drawn from a right-or-wrong score")
    database = {r["id"]: r["db"] for r in manifest if r["set"] == first["set"]}
    rows = [{r["id"]: r for r in run["rows"]} for run in (first, second)]
    a: list[float] = []
    b: list[float] = []
    groups: list[str] = []
    for question in sorted(chosen(manifest, first["set"], where)):
        left, right = (side.get(question) for side in rows)
        if left is None and right is None:
            raise ValueError(f"question {question}: neither run holds it")
        values = [None if row is None else row[score] for row in (left, right)]
        excluded = [row is not None and row[score] is None for row in (left, right)]
        if any(excluded):
            if not all(row is None or row[score] is None for row in (left, right)):
                raise ValueError(
                    f"question {question}: one run excludes it, the other scores it"
                )
            continue
        a.append(float(values[0] or 0))
        b.append(float(values[1] or 0))
        groups.append(database[question])
    return a, b, groups


def walled(first: dict[str, Any], second: dict[str, Any], ids: set[int]) -> int:
    stopped = {
        r["id"]
        for run in (first, second)
        for r in run["rows"]
        if r["id"] in ids
        and any(r.get(k) in STOPPED for k in ("status", "reference_status"))
    }
    return len(stopped)


def verdict(
    first: dict[str, Any],
    second: dict[str, Any],
    manifest: list[dict[str, Any]],
    where: dict[str, Any] | None = None,
    score: str = SCORE,
) -> Verdict:
    a, b, groups = paired_scores(first, second, manifest, where or {}, score)
    found = stats.paired(a, b)
    p = stats.mcnemar([int(x) for x in a], [int(y) for y in b])
    return Verdict(
        stats.word(found, p),
        score,
        found,
        stats.clustered(a, b, groups),
        p,
        found.n,
        (first["date"], second["date"]),
        (first["commit"], second["commit"]),
        stats.SEED,
        walled(first, second, chosen(manifest, first["set"], where or {})),
    )


def gain(
    runs: dict[str, dict[str, Any]],
    version: str,
    over: str,
    group: str,
    manifest: list[dict[str, Any]],
    score: str,
) -> Gain:
    a, b, databases = paired_scores(
        runs[version], runs[over], manifest, {"group": group}, score
    )
    moved = [x - y for x, y in zip(a, b, strict=True)]
    return Gain(
        version,
        over,
        group,
        stats.paired(a, b),
        stats.clustered(a, b, databases),
        moved.count(1),
        moved.count(-1),
        stats.mcnemar([int(x) for x in a], [int(y) for y in b]),
    )


def check_request(run: dict[str, Any], manifest: list[dict[str, Any]]) -> None:
    request = run.get("request")
    if not isinstance(request, dict):
        raise ValueError(f"the {LARGE}'s run holds no stored request")
    for key in sorted(set(request) - set(REQUEST_KEYS)):
        raise ValueError(f"the {LARGE}'s request sent {key}")
    if request.get("model") != LARGE_MODEL:
        raise ValueError(f"the {LARGE}'s request names {request.get('model')}")
    if request.get("max_tokens") != LARGE_MAX_TOKENS:
        raise ValueError(
            f"the {LARGE}'s request needs a max_tokens of {LARGE_MAX_TOKENS}"
        )
    if request.get("messages") != USER_MESSAGE:
        raise ValueError(f"the {LARGE}'s request must hold one user message")
    pinned = {r["id"]: r.get("prompt_user") for r in manifest if r["set"] == run["set"]}
    for row in run["rows"]:
        if row.get("prompt") != pinned.get(row["id"]):
            raise ValueError(
                f"question {row['id']}: the {LARGE} was not sent the pinned prompt"
            )


def pilot(
    runs: dict[str, dict[str, Any]],
    manifest: list[dict[str, Any]],
    score: str = PILOT_SCORE,
) -> Pilot:
    unknown = set(runs) - {BASE, LARGE, *VERSIONS}
    if unknown or BASE not in runs:
        raise ValueError(f"the pilot compares {BASE!r}, {VERSIONS} and {LARGE!r}")
    if LARGE in runs:
        check_request(runs[LARGE], manifest)
    gains = [
        gain(runs, version, BASE, group, manifest, score)
        for version in VERSIONS
        if version in runs
        for group in GROUPS
    ]
    narrow, general = VERSIONS[2], VERSIONS[1]
    if not {narrow, general, LARGE} <= set(runs):
        return Pilot(tuple(gains), None)
    over_general = gain(runs, narrow, general, "known", manifest, score)
    over_large = gain(runs, narrow, LARGE, "known", manifest, score)
    return Pilot(
        (*gains, over_general, over_large),
        stats.pilot_goes_on(
            stats.sure_gain(over_general.won, over_general.lost, over_general.mcnemar),
            over_large.paired,
        ),
    )


def suspects(
    runs: list[dict[str, Any]],
    manifest: list[dict[str, Any]],
    known: dict[str, Any],
    worst: dict[str, Any],
) -> dict[int, list[str]]:
    name = runs[0]["set"]
    if any(run["set"] != name for run in runs):
        raise ValueError("the runs answer different sets")
    found: dict[int, list[str]] = {}
    for issue in known["issues"]:
        if issue["set"] == name:
            for question in issue["ids"]:
                found.setdefault(question, []).append(
                    f"reported to BIRD: {issue['kind']} (issue {issue['issue']})"
                )
    for entry in worst["worst"]:
        if entry["set"] == name:
            found.setdefault(entry["id"], []).append(
                "one of the ten worst references: " + ", ".join(entry["hazards"])
            )
    for r in manifest:
        if r["set"] == name and "T" in r["flags"]:
            found.setdefault(r["id"], []).append("the reference reads the clock")
    rows = [{r["id"]: r for r in run["rows"]} for run in runs]
    for question in sorted(set().union(*rows)):
        answers = [side[question] for side in rows if question in side]
        if any(a["strict"] is None for a in answers):
            found.setdefault(question, []).append(
                "the reference returns nothing or does not finish"
            )
        elif (
            len(runs) >= 2
            and len(answers) == len(runs)
            and all(a["valid"] and a["strict"] == 0 for a in answers)
        ):
            found.setdefault(question, []).append(
                "every model answered and none matched the reference"
            )
    return dict(sorted(found.items()))
