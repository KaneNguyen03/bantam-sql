import argparse
import json
import multiprocessing
import platform
import sqlite3
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from bantam_data.fetch import data_root, fetch_file
from bantam_data.manifest import load_sets
from bantam_data.sources import File

from bantam_eval import official
from bantam_eval.answer import read
from bantam_eval.execute import (
    HEAP_LIMIT,
    ROW_LIMIT,
    STEP_LIMIT,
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
ALTERNATIVES = {
    (
        "dev-20251106",
        392,
    ): "SELECT DISTINCT T1.name FROM cards AS T1 INNER JOIN rulings AS T2 ON T1.uuid = T2.uuid WHERE T1.rarity = 'uncommon' ORDER BY T2.date ASC, T1.name DESC LIMIT 3",
    (
        "dev-20251106",
        81,
    ): "SELECT T2.City, T1.`Low Grade`, T1.`School Name` FROM frpm AS T1 INNER JOIN schools AS T2 ON T1.CDSCode = T2.CDSCode WHERE T2.State = 'CA' AND T2.Latitude IS NOT NULL ORDER BY T2.Latitude ASC LIMIT 1",
    (
        "dev-20251106",
        751,
    ): "SELECT DISTINCT T3.power_name FROM superhero AS T1 INNER JOIN hero_power AS T2 ON T1.id = T2.hero_id INNER JOIN superpower AS T3 ON T3.id = T2.power_id INNER JOIN gender AS T4 ON T4.id = T1.gender_id WHERE T4.gender = 'Male'",
    (
        "dev-20251106",
        1004,
    ): "SELECT SUM(T1.wins), T2.forename, T2.surname FROM driverStandings AS T1 INNER JOIN drivers AS T2 ON T1.driverId = T2.driverId WHERE T2.dob = (SELECT MIN(dob) FROM drivers) GROUP BY T2.driverId",
    (
        "dev-20251106",
        1144,
    ): "SELECT finishing, curve FROM Player_Attributes WHERE player_api_id = (SELECT player_api_id FROM Player ORDER BY weight DESC LIMIT 1)",
    (
        "minidev-2026",
        6,
    ): "SELECT T2.School, T1.`FRPM Count (Ages 5-17)` / T1.`Enrollment (Ages 5-17)` * 100 FROM frpm AS T1 INNER JOIN schools AS T2 ON T1.CDSCode = T2.CDSCode WHERE T2.County = 'Los Angeles' AND T2.GSserved = 'K-9'",
    (
        "minidev-2026",
        315,
    ): "WITH water AS (SELECT b.link_to_event AS event_id, SUM(e.cost) AS total_cost FROM expense e JOIN budget b ON e.link_to_budget = b.budget_id WHERE e.expense_description LIKE '%water%' GROUP BY b.link_to_event), att AS (SELECT link_to_event AS event_id, COUNT(*) AS attendees FROM attendance GROUP BY link_to_event) SELECT DISTINCT ev.event_name, ROUND(COALESCE(w.total_cost, 0) / a.attendees, 2) AS water_cost_per_attendee FROM event ev JOIN att a ON a.event_id = ev.event_id LEFT JOIN water w ON w.event_id = ev.event_id GROUP BY ev.event_id, ev.event_name, a.attendees, w.total_cost ORDER BY ev.event_name",
}
NOTICE = (
    "Counts, question ids and outcomes only. The predictions compared are AlessandroTrimarco/bird-minidev-sql "
    "(code MIT, predictions CC BY-SA 4.0) and nankris/text-to-sql-model-size-bird-minidev (MIT); the questions "
    "and references are BIRD's, CC BY-SA 4.0. No query text is included."
)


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
            ("another reading", ALTERNATIVES.get(key)),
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
