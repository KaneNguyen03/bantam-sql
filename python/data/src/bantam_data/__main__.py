import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from bantam_data import evening, fetch, manifest, overlap, references
from bantam_data.sources import DATABASES, REFERENCE_RUNS, TIME_LIMIT_SECONDS

MANIFEST = Path("testsets/manifest.json")
OVERLAP = Path("testsets/overlap.json")
REFERENCES = Path("testsets/reference-check.json")


def write_or_check(text: str, path: Path, write: bool) -> int:
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
        print(f"wrote {path} ({len(text.encode())} bytes)")
        return 0
    same = path.exists() and path.read_text("utf-8") == text
    print(f"{path}: {'matches' if same else 'DIFFERS from'} the rebuild")
    return 0 if same else 1


def table_digest(database: Path) -> dict[str, Any]:
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    out: dict[str, Any] = {}
    tables = connection.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'table' ORDER BY name"
    ).fetchall()
    for name, sql in tables:
        total, count = 0, 0
        for row in connection.execute(f'SELECT * FROM "{name}"'):
            total = (
                total + int(hashlib.sha256(repr(row).encode()).hexdigest()[:16], 16)
            ) % 2**64
            count += 1
        out[name] = {
            "rows": count,
            "digest": f"{total:016x}",
            "schema": hashlib.sha256(sql.encode()).hexdigest()[:16],
        }
    connection.close()
    return out


def jobs(
    root: Path, runs: list[list[str]], limit: float
) -> list[tuple[str, int, str, str, str, float]]:
    sets = manifest.load_sets(root)
    out = []
    for name, here, *rest in runs:
        other = rest[0] if rest else ""
        for record in sets[name]:
            db = f"{record['db_id']}.sqlite"
            elsewhere = str(root / "databases" / other / db) if other else ""
            out.append(
                (
                    f"{name}@{here}",
                    record["question_id"],
                    str(root / "databases" / here / db),
                    record["SQL"],
                    elsewhere,
                    limit,
                )
            )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(prog="bantam_data")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch")
    for name in ("manifest", "overlap"):
        command = commands.add_parser(name)
        command.add_argument("--write", action="store_true")
    databases = commands.add_parser("databases")
    databases.add_argument("--discover", action="store_true")
    databases.add_argument("--report", type=Path)
    diff = commands.add_parser("diff-databases")
    diff.add_argument("folders", nargs="+")
    diff.add_argument("--report", type=Path, required=True)
    prompts = commands.add_parser("prompts")
    prompts.add_argument("--out", type=Path)
    prompts.add_argument("--gate", action="store_true")
    check = commands.add_parser("references")
    check.add_argument("--out", type=Path, default=REFERENCES)
    check.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    check.add_argument("--limit", type=float, default=TIME_LIMIT_SECONDS)
    args = parser.parse_args()
    root = fetch.data_root()
    if args.command == "fetch":
        for name, path in fetch.fetch_small(root).items():
            print(name, path.stat().st_size)
        return 0
    if args.command == "manifest":
        fetch.fetch_small(root)
        return write_or_check(
            manifest.dumps(manifest.build(root)), MANIFEST, args.write
        )
    if args.command == "overlap":
        fetch.fetch_small(root)
        return write_or_check(overlap.dumps(overlap.build(root)), OVERLAP, args.write)
    if args.command == "prompts":
        fetch.fetch_small(root)
        rows = json.loads(MANIFEST.read_text("utf-8"))["rows"]
        name, parts = (
            ("gate-prompts.jsonl", evening.GATE)
            if args.gate
            else ("evening-prompts.jsonl", evening.PARTS)
        )
        out = args.out or root / name
        print(out, evening.write(root, rows, out, parts))
        return 0
    if args.command == "databases":
        report = fetch.fetch_databases(root, args.discover)
        text = json.dumps(report, indent=1)
        print(text)
        if args.report:
            args.report.write_text(text + "\n", "utf-8")
        return 0
    if args.command == "diff-databases":
        result = {
            folder: {
                db: table_digest(root / "databases" / folder / f"{db}.sqlite")
                for db in DATABASES
            }
            for folder in args.folders
        }
        args.report.write_text(json.dumps(result, indent=1) + "\n", "utf-8")
        return 0
    fetch.fetch_small(root)
    runs = [list(run) for run in REFERENCE_RUNS]
    folders = sorted({folder for run in REFERENCE_RUNS for folder in run[1:]})
    hashes = {
        folder: {
            db: fetch.sha256_file(root / "databases" / folder / f"{db}.sqlite")
            for db in DATABASES
        }
        for folder in folders
    }
    report = references.check_all(
        jobs(root, runs, args.limit), list(REFERENCE_RUNS), args.workers, hashes
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(references.dumps(report), "utf-8")
    for name, block in report["runs"].items():
        print(name, json.dumps(block["summary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
