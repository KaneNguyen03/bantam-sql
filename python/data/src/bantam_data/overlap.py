import json
import math
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from bantam_data.manifest import load_sets
from bantam_data.sources import MINIDEV_2025, TRAIN
from bantam_data.text import jaccard, normalise_question, normalise_sql, word_set

NEAR = 0.7
NOTICE = (
    "Question ids and row positions derived from BIRD-SQL Dev (2025-11-06), BIRD "
    "Mini-Dev (October 2026 and 2025-07-04) and BIRD train.json, by the BIRD team, "
    "CC BY-SA 4.0. No question or SQL text is included. See docs/testsets.md."
)


def near_pairs(
    tests: Sequence[frozenset[str]], pool: Sequence[frozenset[str]], threshold: float
) -> list[tuple[int, int, float]]:
    frequency = Counter(word for words in [*tests, *pool] for word in words)

    def prefix(words: frozenset[str]) -> list[str]:
        ordered = sorted(words, key=lambda w: (frequency[w], w))
        return ordered[: len(ordered) - math.ceil(threshold * len(ordered)) + 1]

    index: dict[str, list[int]] = defaultdict(list)
    for position, words in enumerate(pool):
        for word in prefix(words):
            index[word].append(position)
    found = []
    for position, words in enumerate(tests):
        if not words:
            continue
        candidates = {c for word in prefix(words) for c in index[word]}
        for candidate in sorted(candidates):
            score = jaccard(words, pool[candidate])
            if score >= threshold:
                found.append((position, candidate, round(score, 3)))
    return found


def exact(tests: list[str], pool: list[str]) -> list[tuple[int, list[int]]]:
    where: dict[str, list[int]] = defaultdict(list)
    for position, key in enumerate(pool):
        where[key].append(position)
    return [(i, where[key]) for i, key in enumerate(tests) if key in where]


def compare(
    tests: list[dict[str, Any]], pool: list[dict[str, Any]], pool_ids: list[Any]
) -> dict[str, Any]:
    questions = exact(
        [normalise_question(r["question"]) for r in tests],
        [normalise_question(r["question"]) for r in pool],
    )
    queries = exact(
        [normalise_sql(r["SQL"]) for r in tests],
        [normalise_sql(r["SQL"]) for r in pool],
    )
    near = near_pairs(
        [word_set(r["question"]) for r in tests],
        [word_set(r["question"]) for r in pool],
        NEAR,
    )
    shared = sorted({r["db_id"] for r in tests} & {r["db_id"] for r in pool})
    return {
        "databases": shared,
        "questions": [
            {"id": tests[i]["question_id"], "with": [pool_ids[j] for j in js]}
            for i, js in questions
        ],
        "queries": [
            {"id": tests[i]["question_id"], "with": [pool_ids[j] for j in js]}
            for i, js in queries
        ],
        "near": [
            {"id": tests[i]["question_id"], "with": pool_ids[j], "jaccard": s}
            for i, j, s in near
        ],
    }


def build(root: Path) -> dict[str, Any]:
    sets = load_sets(root)
    train = json.loads((root / TRAIN.name).read_text("utf-8"))
    archive = json.loads((root / MINIDEV_2025.name).read_text("utf-8"))
    report: dict[str, Any] = {
        "notice": NOTICE,
        "near_jaccard": NEAR,
        "train": {
            "file": TRAIN.member,
            "sha256": TRAIN.sha256,
            "questions": len(train),
            "databases": len({r["db_id"] for r in train}),
        },
        "against_train": {},
    }
    positions = list(range(len(train)))
    for name, records in sets.items():
        report["against_train"][name] = compare(records, train, positions)
    report["between_tests"] = {
        "minidev-2026 against dev-20251106": compare(
            sets["minidev-2026"],
            sets["dev-20251106"],
            [r["question_id"] for r in sets["dev-20251106"]],
        ),
        "minidev-2026 against minidev-2025": compare(
            sets["minidev-2026"], archive, [r["question_id"] for r in archive]
        ),
    }
    for block in [*report["against_train"].values(), *report["between_tests"].values()]:
        block["counts"] = {
            key: len(block[key])
            for key in ("databases", "questions", "queries", "near")
        }
    return report


def dumps(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=1, ensure_ascii=False) + "\n"
