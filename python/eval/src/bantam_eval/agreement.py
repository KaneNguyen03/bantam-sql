import argparse
import hashlib
import json
import multiprocessing
import platform
import re
import sqlite3
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest.mock import patch

from bantam_data.fetch import data_root, fetch_file
from bantam_data.manifest import load_sets
from bantam_data.sources import File

from bantam_eval import official
from bantam_eval.answer import read
from bantam_eval.clock import connect
from bantam_eval.execute import (
    BYTE_LIMIT,
    HEAP_LIMIT,
    ROW_LIMIT,
    STEP_LIMIT,
    TEMP_STORE,
    WALL_LIMIT,
    Limits,
    Result,
    execute,
)
from bantam_eval.score import score

REPORT = Path("docs/results/entry-06-scorer-check.json")
FOLDERS = {"dev-20251106": "dev-zip-2024", "minidev-2026": "minidev-2026"}
FRONTIER = "https://raw.githubusercontent.com/AlessandroTrimarco/bird-minidev-sql/5b384ee8929bd76abc616cf8cef5399bae5d36fd/results/"
SMALL = "https://raw.githubusercontent.com/nankris/text-to-sql-model-size-bird-minidev/761ef8d69604a7f76d60dc0e538b5bc424682b24/05-runs/"
PREDICTIONS = {
    ("haiku", "A"): (
        "e77bbc9f7ec7990594bb58a6dcf12946cdf886666df98f409c5dbb22e442d3af",
        215232,
    ),
    ("haiku", "B"): (
        "f1712c1e590907db911613f2da3ce8da06d82c2c8785a2676a39f0113fbe4f38",
        221981,
    ),
    ("haiku", "B_final"): (
        "77524ca9e2f0fc300840f609c89e216b526c7bb1f8b46a93b6cb20689db3c3ac",
        222270,
    ),
    ("haiku", "vote"): (
        "700707915b110cda4c8cde8ed839ef039f6284dd4dbdf58635feaca47df4f2f5",
        221967,
    ),
    ("haiku", "final"): (
        "1ab13eacd2ecc5db71970fed2a1ba90d77d32b791aa49920e90896ca3dee3d40",
        224005,
    ),
    ("sonnet", "A"): (
        "cc7d168104dc104aa42a039442c9c978d09f0bedc5da3d03e943d72155b21f83",
        193809,
    ),
    ("sonnet", "B"): (
        "777b325012c8a8902dbfafbcb3693565f9890e37ad6919b9dc8b8b098b63d125",
        186475,
    ),
    ("sonnet", "B_final"): (
        "aea4335527e1ab7d90c354c33504f6799c757c95aab39e2be23f2f4f28dd36ce",
        186695,
    ),
    ("sonnet", "vote"): (
        "aea4335527e1ab7d90c354c33504f6799c757c95aab39e2be23f2f4f28dd36ce",
        186695,
    ),
    ("sonnet", "final"): (
        "29dbc06f5a97508cd30633303c1c01d3b42b942368d1d24be23b918e98cd3f39",
        189295,
    ),
}
VERDICTS = {
    "haiku": (
        "66336167cf971a732e70efae298a6208a1528576d53dbb2c3402cf9695d2366a",
        32167,
    ),
    "sonnet": (
        "a861b2ef6949a57e7533580512b030391f07298b17675e28cdd8f08510e859cb",
        32166,
    ),
}
SMALL_SCORED = {
    "20261126-122031-pilot_scoring-s0-pilot": (
        "0da75421df1e5029a6205b51e32bfa3302395df3da3abec988dccf86e010bc82",
        39494,
    ),
    "20261201-005716-pilot_scoring-s0-pilot-colab-d-rerun-20261201": (
        "bf1e19932ee0422220c3a90ebb38efeed334809583ead1467722a156da616147",
        40043,
    ),
}
SMALL_REPLIES = {
    "colab-pilot-c/out/pilot_out/gen_g12b.jsonl": (
        "b6fa4ba9e1d56f760af083c1b160905a10a515354bfc48c269ccde294fe8c81b",
        89213,
    ),
    "colab-pilot-c/out/pilot_out/gen_q14b.jsonl": (
        "bb7885d1b01d4f9f34aa0f270944fea3787e8e9f37222fc386646d926dbd9a54",
        113922,
    ),
    "colab-pilot-c/out/pilot_out/gen_q7b.jsonl": (
        "3e52606c320863db5dc138301c146a83f68ad1633b25a41d339ad67d3513c81e",
        111218,
    ),
    "colab-pilot-d/20261126-114426-pilot-s1-d/gen_g12b.jsonl": (
        "929e6d12df5064594093bcdca286389a811d2e9187043b929ad45d025ff4b205",
        16076,
    ),
    "colab-pilot-d/20261126-114426-pilot-s1-d/gen_ge4b.jsonl": (
        "fe80686c5018d53e6278d1929d634bb7b8980d935850a32c967f4a94c3a8a49b",
        160174,
    ),
    "colab-pilot-d/e1-20261201/20261201-002947-pilot-s1-d/gen_g12b.jsonl": (
        "cd5737f18a558efdc6089d905a349ff4891bd1cb7ab8c462556eff33c87c901e",
        16506,
    ),
    "colab-pilot-d/e1-20261201/20261201-002947-pilot-s1-d/gen_ge4b.jsonl": (
        "fb174a462d39cfc92619665685e3e0ea85bc7eea27de0cfad886900348003d59",
        160151,
    ),
}
ALTERNATIVES: dict[tuple[str, int], tuple[tuple[tuple[str, str], ...], str]] = {
    ("dev-20251106", 392): (
        ((r"(SELECT DISTINCT (\S+) .* ORDER BY \S+ ASC)", r"\1, \2 DESC"),),
        "3131c1bd22ccf43c584d64e9ebdb512fdbbba290595fe9973b9bd12026cfcf07",
    ),
    ("dev-20251106", 81): (
        (
            (
                r"WHERE (.*) ORDER BY (\S+) ASC",
                r"WHERE \1 AND \2 IS NOT NULL ORDER BY \2 ASC",
            ),
        ),
        "c01ebfafa6f4ea7b3601c29e30bbc89956b11a000b3ed09a3528047b0997dada",
    ),
    ("dev-20251106", 751): (
        ((r"^SELECT ", "SELECT DISTINCT "), (r" LIMIT \d+;$", "")),
        "40982e229ffcc433086dd4e8b967439a906db48aa030610b2523ed9625221130",
    ),
    ("dev-20251106", 1004): (
        (
            (
                r"JOIN (\w+) AS (\w+) on (\S+) = ((\w+)\.(\w+)) ORDER BY \w+\.(\w+) ASC LIMIT 1$",
                r"JOIN \1 AS \2 ON \3 = \4 WHERE \2.\7 = (SELECT MIN(\7) FROM \1) GROUP BY \4",
            ),
        ),
        "21a86fa980889688a9524724b00444f6e0625a70b5eaac7b981eb92dffa28d94",
    ),
    ("dev-20251106", 1144): (
        ((r"^SELECT \w+, ", "SELECT "), (r"\) LIMIT 1$", ")")),
        "b864a8aab73d09fbb52a8799c0f0c87c50a14580d01f519f29ad9dd9ed26a9a1",
    ),
    ("minidev-2026", 6): (
        ((r"(\w+\.`[^`]+`) \* 100 / (\w+\.`[^`]+`)", r"\1 / \2 * 100"),),
        "1c7f33155dff094ea86e52b2f3c5b727ce57389dc511c02bf4e1edb639aa525a",
    ),
    ("minidev-2026", 315): (
        ((r"\) SELECT ", ") SELECT DISTINCT "),),
        "83827ee9b2e4a7a86340e079fafa1a5f95a823772e5c591467e7869dd8686e22",
    ),
}
NOTICE = (
    "Counts, question ids and outcomes only. The predictions compared are AlessandroTrimarco/bird-minidev-sql "
    "(code MIT, predictions CC BY-SA 4.0) and nankris/text-to-sql-model-size-bird-minidev (MIT); the questions "
    "and references are BIRD's, CC BY-SA 4.0. No query text is included."
)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def alternative(key: tuple[str, int], reference: str) -> str:
    edits, digest = ALTERNATIVES[key]
    sql = " ".join(reference.split())
    for pattern, replacement in edits:
        sql, count = re.subn(pattern, replacement, sql)
        if count != 1:
            raise ValueError(f"{key}: the pinned reference no longer takes its edit")
    if sha256(sql) != digest:
        raise ValueError(f"{key}: the edited reference is not the pinned one")
    return sql


def pinned(name: str, url: str, pin: tuple[str, int], root: Path) -> Path:
    return fetch_file(File(name, url, pin[0], pin[1]), root / "real-answers")


def database(root: Path, name: str, db: str) -> Path:
    return root / "databases" / FOLDERS[name] / f"{db}.sqlite"


def outcome(result: Result) -> dict[str, Any]:
    return {"status": result.status, "steps": result.steps, "seconds": result.seconds}


def calibrate(
    root: Path, sets: dict[str, list[dict[str, Any]]], workers: int
) -> dict[str, Any]:
    limits = Limits(steps=10**15, wall=120.0)
    jobs = [(name, r) for name, records in sets.items() for r in records]
    with ThreadPoolExecutor(workers) as pool:
        results = list(
            pool.map(
                lambda job: execute(
                    database(root, job[0], job[1]["db_id"]), job[1]["SQL"], limits
                ),
                jobs,
            )
        )
    out: dict[str, Any] = {}
    for (name, record), result in zip(jobs, results, strict=True):
        out.setdefault(name, {})[str(record["question_id"])] = outcome(result)
    timed = [(r.steps, r.seconds) for r in results if r.done and r.seconds >= 1.0]
    rate = statistics.median(steps / seconds for steps, seconds in timed)
    return {
        "references": out,
        "steps_per_second": round(rate),
        "timed_over_one_second": len(timed),
    }


def replay(job: tuple[str, str, str, float]) -> tuple[int, float]:
    modules = official.load(data_root())
    started = time.monotonic()
    with patch.object(sqlite3, "connect", connect):
        found = modules["evaluation_ex"].execute_model(
            job[0], job[1], job[2], 0, job[3], "SQLite"
        )
    return int(found["res"]), round(time.monotonic() - started, 2)


def references(
    root: Path, sets: dict[str, list[dict[str, Any]]], limits: Limits
) -> dict[tuple[str, int], Result]:
    jobs = [(name, r) for name, records in sets.items() for r in records]
    with ThreadPoolExecutor(4) as pool:
        results = pool.map(
            lambda job: execute(
                database(root, job[0], job[1]["db_id"]), job[1]["SQL"], limits
            ),
            jobs,
        )
        return {
            (name, r["question_id"]): result
            for (name, r), result in zip(jobs, results, strict=True)
        }


def frontier(
    root: Path,
    sets: dict[str, list[dict[str, Any]]],
    gold: dict[tuple[str, int], Result],
    limits: Limits,
    workers: int,
) -> dict[str, Any]:
    october = {r["question_id"]: r for r in sets["minidev-2026"]}
    published = {
        model: json.loads(
            pinned(
                f"frontier-{model}-verdicts.json",
                f"{FRONTIER}{model}_all_official_per_question.json",
                pin,
                root,
            ).read_text()
        )["per_question"]
        for model, pin in VERDICTS.items()
    }
    pairs: dict[tuple[int, str], list[tuple[str, str]]] = {}
    for (model, stage), pin in PREDICTIONS.items():
        stored = json.loads(
            pinned(
                f"frontier-{model}-{stage}.json",
                f"{FRONTIER}predictions/{model}_all_{stage}.json",
                pin,
                root,
            ).read_text()
        )
        for key, sql in stored.items():
            pairs.setdefault((int(key), (sql or " ").strip() or " "), []).append(
                (model, stage)
            )
    unique = sorted(pairs)
    answers = [read(sql) for _, sql in unique]
    with ThreadPoolExecutor(workers) as pool:
        ours = list(
            pool.map(
                lambda item: (
                    execute(
                        database(root, "minidev-2026", october[item[0][0]]["db_id"]),
                        item[1].sql,
                        limits,
                    )
                    if item[1].kind == "sql"
                    else None
                ),
                zip(unique, answers, strict=True),
            )
        )
    official.load(root)
    context = multiprocessing.get_context("fork")
    with context.Pool(workers, maxtasksperchild=1) as pool:
        replayed = pool.map(
            replay,
            [
                (
                    sql,
                    october[i]["SQL"],
                    str(database(root, "minidev-2026", october[i]["db_id"])),
                    30.0,
                )
                for i, sql in unique
            ],
            chunksize=1,
        )
    rows, differences = 0, []
    agree = {
        "ours_and_replayed": 0,
        "ours_and_published": 0,
        "replayed_and_published": 0,
    }
    for (i, sql), answer, mine, (theirs, seconds) in zip(
        unique, answers, ours, replayed, strict=True
    ):
        reference = gold[("minidev-2026", i)]
        found = score(answer, mine, reference, october[i]["SQL"]).official
        for model, stage in pairs[(i, sql)]:
            rows += 1
            said = published[model][stage][str(i)]
            agree["ours_and_replayed"] += found == theirs
            agree["ours_and_published"] += found == said
            agree["replayed_and_published"] += theirs == said
            if not found == theirs == said:
                differences.append(
                    {
                        "model": model,
                        "stage": stage,
                        "id": i,
                        "ours": found,
                        "replayed": theirs,
                        "published": said,
                        "reading": answer.reason,
                        "our_status": mine.status if mine else None,
                        "our_seconds": mine.seconds if mine else None,
                        "replay_seconds": seconds,
                        "reference_seconds": reference.seconds,
                    }
                )
    return {
        "pairs": len(unique),
        "verdicts": rows,
        "agree": agree,
        "differences": differences,
    }


def small(
    root: Path,
    sets: dict[str, list[dict[str, Any]]],
    gold: dict[tuple[str, int], Result],
    limits: Limits,
) -> dict[str, Any]:
    october = {r["question_id"]: r for r in sets["minidev-2026"]}
    replies: dict[str, dict[int, str]] = {}
    for path, pin in SMALL_REPLIES.items():
        for line in (
            pinned("nankris-" + path.replace("/", "-"), SMALL + path, pin, root)
            .read_text()
            .splitlines()
        ):
            row = json.loads(line)
            if "reply" in row:
                replies.setdefault(path, {})[int(row["question_id"])] = (
                    row["reply"] or ""
                )
    rows, agree, differences = 0, 0, []
    for run, pin in SMALL_SCORED.items():
        for line in (
            pinned(
                f"nankris-scored-{run}.jsonl", f"{SMALL}{run}/scored.jsonl", pin, root
            )
            .read_text()
            .splitlines()
        ):
            row = json.loads(line)
            source = next(p for p in SMALL_REPLIES if row["source"].endswith(p))
            reply = replies[source].get(int(row["question_id"]))
            if reply is None:
                continue
            i = int(row["question_id"])
            answer = read(reply)
            mine = (
                execute(
                    database(root, "minidev-2026", october[i]["db_id"]),
                    answer.sql,
                    limits,
                )
                if answer.kind == "sql"
                else None
            )
            found = score(
                answer, mine, gold[("minidev-2026", i)], october[i]["SQL"]
            ).official
            rows += 1
            agree += found == row["correct"]
            if found != row["correct"]:
                differences.append(
                    {
                        "run": run,
                        "model": row["model"],
                        "id": i,
                        "ours": found,
                        "theirs": row["correct"],
                        "their_status": row["exec_status"],
                        "reading": answer.reason,
                        "our_status": mine.status if mine else None,
                    }
                )
    return {"verdicts": rows, "agree": agree, "differences": differences}


def worst(
    root: Path,
    sets: dict[str, list[dict[str, Any]]],
    gold: dict[tuple[str, int], Result],
    limits: Limits,
) -> list[dict[str, Any]]:
    listed = json.loads(Path("testsets/worst-references.json").read_text())["worst"]
    records = {(name, r["question_id"]): r for name, rs in sets.items() for r in rs}
    out = []
    for entry in listed:
        key = (entry["set"], entry["id"])
        record = records[key]
        for label, sql in (
            ("the reference itself", record["SQL"]),
            (
                "another reading",
                alternative(key, record["SQL"]) if key in ALTERNATIVES else None,
            ),
        ):
            if sql is None:
                continue
            answer = read(sql)
            mine = execute(
                database(root, entry["set"], record["db_id"]), answer.sql, limits
            )
            found = score(answer, mine, gold[key], record["SQL"])
            out.append(
                {
                    "set": entry["set"],
                    "id": entry["id"],
                    "prediction": label,
                    "official": found.official,
                    "strict": found.strict,
                    "tolerant": found.tolerant,
                    "soft_f1": round(found.soft_f1, 3),
                    "valid": found.valid,
                    "status": mine.status,
                    "reference_status": gold[key].status,
                    "rows": len(mine.rows),
                    "reference_rows": len(gold[key].rows),
                    "repeated_column_names": len(set(gold[key].columns))
                    != len(gold[key].columns),
                }
            )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(prog="bantam_eval.agreement")
    parser.add_argument("--step-limit", type=int, default=STEP_LIMIT)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    root = data_root()
    sets = load_sets(root)
    limits = Limits(steps=args.step_limit)
    report: dict[str, Any] = {
        "notice": NOTICE,
        "sqlite_version": sqlite3.sqlite_version,
        "machine": f"{platform.system()} {platform.machine()}, {multiprocessing.cpu_count()} processors",
        "step_limit": args.step_limit,
        "row_limit": ROW_LIMIT,
        "heap_limit": HEAP_LIMIT,
        "wall_limit": WALL_LIMIT,
        "byte_limit": BYTE_LIMIT,
        "temp_store": TEMP_STORE,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    def keep(key: str, value: Any) -> None:
        report[key] = value
        REPORT.write_text(json.dumps(report, indent=1) + "\n", "utf-8")

    keep("calibration", calibrate(root, sets, args.workers))
    gold = references(root, sets, limits)
    keep(
        "references_at_the_step_limit",
        {
            name: {
                str(r["question_id"]): gold[(name, r["question_id"])].status
                for r in rs
                if gold[(name, r["question_id"])].status != "ok"
            }
            for name, rs in sets.items()
        },
    )
    keep("ten_worst", worst(root, sets, gold, limits))
    keep("small_models", small(root, sets, gold, limits))
    keep("frontier", frontier(root, sets, gold, limits, args.workers))
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in ("calibration", "ten_worst")},
            indent=1,
        )[:4000]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
