import argparse
import hashlib
import json
import re
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from bantam_data import evening
from bantam_data.fetch import data_root, fetch_small

from bantam_eval import baseline, clock, stats, words
from bantam_eval.execute import DONE, Limits, execute

CARD_1 = baseline.RESULTS / "card-1" / "scores.json"
RESULTS = baseline.ROOT / "docs" / "results" / "entry-04b"
PRESENT = "known, no examples"
GATE = evening.GATE
NEW = GATE[0].name
QUESTIONS = 528
GENERATOR = "training/generate.py"
GENERATORS = (
    "d4adbbc2c07e948ac652aeb51a0c3f421924ad7f50facd5eb1426764b4521327",
    "568e68eaf36230f2cd1a09a2bf49239b3262dbb8b815064cbbc781f6cd7cfb72",
)
SCORER = {
    "answer.py": "5d63361d1bb7054afde0124b768eec6ba52701de0708bb8a853bf2887d5be2e6",
    "clock.py": "7f4f92b30b6e32213f10e1caf3294d9a8549239dd30a6a70d1e73ea749d24474",
    "execute.py": "292f9338b17e9d2c311fef672383fa4676030c8bc1394a4b4de229f5b0f18243",
    "score.py": "35f80434824852bf6cf99bdd58a10011042b29233d3e2c2a2761d25867bc2349",
}
SETTINGS = ("model", "revision", "answer_limit", "max_rows")
ENGINE = ("model_revision_loaded", "cuda", "device", "attention", "dtype")
LIBRARIES = ("torch", "transformers", "tokenizers", "safetensors")


class RefusedReadingError(ValueError):
    pass


def generator_sha256(commit: str) -> str | None:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        return None
    shown = subprocess.run(
        ["git", "show", f"{commit}:{GENERATOR}"],
        cwd=baseline.ROOT,
        capture_output=True,
        check=False,
    )
    if shown.returncode:
        return None
    return hashlib.sha256(shown.stdout).hexdigest()


def made_with(record: dict[str, Any]) -> dict[str, list[Any]]:
    loads = [s for s in record["sessions"] if "engine" in s]
    engines = [s["engine"] for s in loads]
    return {
        **{k: [record["settings"].get(k)] for k in SETTINGS},
        **{k: [e.get(k) for e in engines] for k in ENGINE},
        **{k: [e.get("versions", {}).get(k) for e in engines] for k in LIBRARIES},
        "driver": [(s.get("card_before_load") or {}).get("driver") for s in loads],
    }


def check_runs(new: dict[str, Any], first: dict[str, Any]) -> None:
    here, there = made_with(new), made_with(first)
    for key, values in there.items():
        found = here[key]
        if key == "driver":
            found = [v for v in found if v is not None]
        if not found or any(v != values[0] or v is None for v in found):
            raise ValueError(f"the two runs differ in {key}: {here[key]}, {values}")
    for record in (first, new):
        commit = record.get("commit")
        if not commit:
            raise ValueError("run.json names no commit: it was not run from a clone")
        generator = generator_sha256(commit)
        if generator is None:
            raise ValueError(f"commit {commit} is not in this clone: git fetch")
        if generator not in GENERATORS:
            raise ValueError(f"the generator of commit {commit} is not a pinned one")


def check_scorer(card: dict[str, Any]) -> None:
    here = baseline.scoring(Limits())
    for key, value in card["scoring"].items():
        if here.get(key) != value:
            raise ValueError(f"the scorer differs in {key}: {here.get(key)}, {value}")
    for name, pinned in SCORER.items():
        text = Path(__file__).with_name(name).read_text("utf-8")
        if baseline.sha256(text) != pinned:
            raise ValueError(f"the scorer differs in {name}: not the code of card-1")


def check_references(rows: list[dict[str, Any]], card: dict[str, Any]) -> None:
    keys = ("reference_status", "reference_steps")
    stored = {r["id"]: r for r in card["rows"] if r["part"] == PRESENT}
    for row in rows:
        before = stored[row["id"]]
        if row["reference_status"] in words.STOPPED:
            if before["reference_status"] in DONE:
                raise RefusedReadingError(
                    f"{row['id']}: its reference was stopped twice, last by "
                    f"{row['reference_status']}, and it finished for card-1: read "
                    "again on a quiet computer"
                )
        elif any(row[k] != before[k] for k in keys):
            raise RefusedReadingError(
                f"{row['id']}: its reference ran otherwise for card-1"
            )


def check_clock(executor: baseline.Executor, database: Path, limits: Limits) -> None:
    found = executor(database, "SELECT datetime('now')", limits)
    said = found.rows[0][0] if found.rows else found.status
    if f"{said}Z" != clock.INSTANT:
        raise RefusedReadingError(f"now was answered as {said}, not as {clock.INSTANT}")


def score_gate(
    run_dir: Path,
    first_dir: Path,
    card: dict[str, Any],
    known: dict[tuple[str, int], baseline.Question],
    executor: baseline.Executor = execute,
    workers: int = 4,
) -> dict[str, Any]:
    if baseline.file_sha256(first_dir / "run.json") != card["run_sha256"]:
        raise ValueError("the first run's record is not the one card-1 was scored from")
    new, first = (
        json.loads((folder / "run.json").read_text("utf-8"))
        for folder in (run_dir, first_dir)
    )
    check_runs(new, first)
    check_scorer(card)
    answered = len(baseline.stored_replies(run_dir))
    if answered != QUESTIONS:
        raise ValueError(f"{answered} replies are stored, not {QUESTIONS}")
    asked = {(t.set, t.id) for t in evening.order(baseline.manifest_rows(), GATE)}
    databases = sorted({known[key].database for key in asked})
    for path in databases:
        if not path.exists():
            raise ValueError(f"the database {path.name} is not there")
    check_clock(executor, databases[0], Limits())
    once = baseline.score_run(
        run_dir, known, executor, Limits(), workers, (GATE[0].set,), GATE
    )
    check_clock(executor, databases[0], Limits(wall=baseline.AGAIN_WALL))
    scores = baseline.again(once, run_dir, known, executor, asked=GATE)
    check_references(scores["rows"], card)
    kept = {k: v for k, v in scores.items() if k != "trivial"}
    return {
        "drivers": made_with(new)["driver"],
        "refused_readings": [],
        **kept,
    }


def compare(scores: dict[str, Any], card: dict[str, Any]) -> dict[str, Any]:
    present = {r["id"]: r for r in card["rows"] if r["part"] == PRESENT}
    new = {r["id"]: r for r in scores["rows"] if r["part"] == NEW}
    if len(scores["rows"]) != QUESTIONS or not new.keys() == present.keys():
        raise ValueError(f"the rows are not the {QUESTIONS} questions, each once")
    ids = sorted(new)
    dev = GATE[0].set
    pinned = {r["id"]: r for r in baseline.manifest_rows() if r["set"] == dev}
    gain = baseline.paired_gain(new, present, ids, pinned)
    groups = [pinned[i]["db"] for i in ids]
    forms = {}
    for name, rows in (("present", present), ("new", new)):
        forms[name] = {
            **baseline.share([float(rows[i]["official"]) for i in ids], groups),
            "cut": sum(rows[i]["finish"] == "length" for i in ids),
        }
    officials = [[int(rows[i]["official"]) for i in ids] for rows in (new, present)]
    moved = [here - there for here, there in zip(*officials, strict=True)]
    won, lost, p = moved.count(1), moved.count(-1), stats.mcnemar(*officials)
    return {
        **forms,
        "gain": {k: v for k, v in gain.items() if k != "mcnemar"},
        "won": won,
        "lost": lost,
        "p": p,
        "again": scores["again"]["rows"],
        "still_stopped": sum(baseline.walled(new[i]) for i in ids),
        "adopted": stats.sure_gain(won, lost, p),
    }


def where(scores: dict[str, Any], card: dict[str, Any]) -> list[str]:
    present = {r["id"]: r for r in card["rows"] if r["part"] == PRESENT}
    pairs = [(present[r["id"]], r) for r in scores["rows"]]
    dev = GATE[0].set
    database = {r["id"]: r["db"] for r in baseline.manifest_rows() if r["set"] == dev}
    won = [(a, b) for a, b in pairs if a["official"] < b["official"]]
    lost = [(a, b) for a, b in pairs if a["official"] > b["official"]]
    lines = [
        "",
        "## Where the two forms differ",
        "",
        "| Database | Questions | Present, right | New, right | Won | Lost |",
        "|---|---|---|---|---|---|",
    ]
    for name in sorted({database[b["id"]] for _, b in pairs}):
        mine = [(a, b) for a, b in pairs if database[b["id"]] == name]
        lines.append(
            f"| `{name}` | {len(mine)} | {sum(a['official'] for a, _ in mine)} "
            f"| {sum(b['official'] for _, b in mine)} "
            f"| {sum(database[b['id']] == name for _, b in won)} "
            f"| {sum(database[b['id']] == name for _, b in lost)} |"
        )
    lines += [
        "",
        "| What the reply does | Present | New | Won: did so before "
        "| Lost: does so now |",
        "|---|---|---|---|---|",
    ]
    fates = [(baseline.failure(a), baseline.failure(b)) for a, b in pairs]
    for kind in baseline.FAILURES:
        counts = (
            sum(a == kind for a, _ in fates),
            sum(b == kind for _, b in fates),
            sum(baseline.failure(a) == kind for a, _ in won),
            sum(baseline.failure(b) == kind for _, b in lost),
        )
        if any(counts):
            lines.append(f"| {kind} | {' | '.join(map(str, counts))} |")
    texts = sum(a["reply_sha256"] != b["reply_sha256"] for a, b in pairs)
    strict = [(a["strict"], b["strict"]) for a, b in pairs if a["strict"] is not None]
    return [
        *lines,
        "",
        f"- **Replies whose text is another one:** {texts} of {len(pairs)}.",
        f"- **The strict score,** which decides nothing: present "
        f"{sum(a for a, _ in strict)}, new {sum(b for _, b in strict)} of "
        f"{len(strict)}; {sum(a < b for a, b in strict)} won and "
        f"{sum(a > b for a, b in strict)} lost.",
    ]


def least_won(turned: int) -> int | None:
    for won in range(turned // 2, turned + 1):
        lost = turned - won
        new, present = [1] * won + [0] * lost, [0] * won + [1] * lost
        if turned and stats.sure_gain(won, lost, stats.mcnemar(new, present)):
            return won
    return None


def left_open(found: dict[str, Any]) -> str:
    low, high = (
        f"{abs(found['gain'][end]):.1f} points "
        f"{'worse' if found['gain'][end] < 0 else 'better'}"
        for end in ("low", "high")
    )
    turned = found["won"] + found["lost"]
    won = least_won(turned)
    asked = "nothing would have been enough"
    if won is not None:
        lost = turned - won
        points = 100 * (won - lost) / found["gain"]["n"]
        asked = (
            f"the rule asks for {won} won and {lost} lost, {points:.1f} points better"
        )
    return (
        f"**What this leaves open:** anything between {low} and {high} stays possible "
        f"(95% interval), and with {turned} questions turning, as here, {asked}, so a "
        "gain of about that size or less can be there and not be seen."
    )


def page(scores: dict[str, Any], found: dict[str, Any], card: dict[str, Any]) -> str:
    gain = found["gain"]
    p = "under 0.000001" if found["p"] < 1e-6 else f"{found['p']:.6f}"
    verdict = (
        f"**{'Adopted' if found['adopted'] else 'Not adopted'}:** {found['won']} "
        f"questions won and {found['lost']} lost, exact two-sided McNemar p {p}. "
    ) + (
        "So the new form becomes the prompt of every later row, Haiku 5.5's and the "
        "narrow adapter's too, and all base rows are measured again with it."
        if found["adopted"]
        else "So the present form stays the prompt of every later row, Haiku 5.5's and "
        "the narrow adapter's too, and no base row is measured again."
    )
    drivers = ", ".join(d or "not recorded" for d in scores["drivers"])
    refused = scores["refused_readings"]
    read = (
        f"{len(refused) + 1} times. Refused, with no verdict shown: "
        + "; ".join(refused)
        if refused
        else "once"
    )
    lines = [
        "# The gate of plan entry 4b: the other form of the prompt",
        "",
        verdict,
        "",
        *([] if found["adopted"] else [left_open(found), ""]),
        "The rule, fixed before the run: adopted only if more questions are won than "
        "lost and p is below 0.05 before it is rounded.",
        "",
        "The untuned model on the 528 known questions, with each table's names and "
        "keys once more on one line right before the question, against its stored "
        "answers to the present prompt ([entry 9](../entry-09/README.md)). BIRD's "
        "official EX, in points out of 100. Generated by `uv run python -m "
        "bantam_eval.gate` from the stored result beside this page; CI recomputes "
        "every number.",
        "",
        "| Form | Official EX | 95% interval | Replies cut at the limit |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {name} | {found[name]['percent']:.2f} | [{found[name]['low']:.2f}, "
        f"{found[name]['high']:.2f}] | {found[name]['cut']} |"
        for name in ("present", "new")
    ]
    lines += [
        "",
        f"- **New less present,** paired by question: {gain['difference']:+.2f} "
        f"points, 95% interval [{gain['low']:.2f}, {gain['high']:.2f}], {gain['n']} "
        f"questions ({stats.RESAMPLES:,} resamples, seed {stats.SEED}). The interval "
        "decides nothing.",
        "- **Rows the 120 s wall stopped, or whose process died,** run once more, "
        f"alone, with {scores['again']['wall_limit']:g} s: {found['again']}. Still "
        "stopped, and so "
        f"wrong: {found['still_stopped']}.",
        "- **Queries that ask for today's date** were answered as of "
        f"{scores['scoring']['as_of']}, because the stored "
        "answers were scored that day, and an age or a year can be another on another "
        "day.",
        f"- **The run:** `{scores['model']}` at `{scores['revision']}`, greedy, from "
        f"{scores['started']} to {scores['ended']}, commit "
        f"`{scores['generated_commit']}`, on {scores['hardware']['device']}, driver by "
        f"start: {drivers}.",
        f"- **The run was read** {read}.",
        "- **Why they differ, and what this does not say,** is in the "
        "[log](../../qa/entry-04b-gate-result.md).",
        *where(scores, card),
        "",
    ]
    return "\n".join(lines)


def report(scores: dict[str, Any], card: dict[str, Any]) -> tuple[str, str]:
    found = compare(scores, card)
    rows = {"rows": scores["rows"]}
    head = {k: v for k, v in scores.items() if k not in ("rows", "found")}
    return baseline.dumps({**head, "found": found, **rows}), page(scores, found, card)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bantam_eval.gate")
    parser.add_argument("run_dir", type=Path, nargs="?")
    parser.add_argument("--first-run", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    if bool(args.run_dir) != bool(args.first_run):
        parser.error("a run folder and --first-run go together")
    card = json.loads(CARD_1.read_text("utf-8"))
    stored, refusals = RESULTS / "result.json", RESULTS / "refused-readings.json"
    refused = json.loads(refusals.read_text("utf-8")) if refusals.exists() else []
    if args.run_dir and stored.exists():
        print(
            f"REFUSED {stored.name} stands, and the first finished reading counts. "
            "Without a folder the page is drawn again from it"
        )
        return 1
    try:
        if args.run_dir:
            root = data_root()
            fetch_small(root)
            known = baseline.questions(root)
            scores = score_gate(
                args.run_dir, args.first_run, card, known, execute, args.workers
            ) | {"refused_readings": refused}
        else:
            scores = json.loads(stored.read_text("utf-8"))
        result, text = report(scores, card)
    except ValueError as error:
        print(f"REFUSED {error}")
        if isinstance(error, RefusedReadingError):
            RESULTS.mkdir(parents=True, exist_ok=True)
            told = json.dumps([*refused, str(error)], indent=1)
            refusals.write_text(told + "\n", "utf-8")
        return 1
    RESULTS.mkdir(parents=True, exist_ok=True)
    stored.write_text(result, "utf-8")
    (RESULTS / "README.md").write_text(text, "utf-8")
    print(RESULTS / "README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
