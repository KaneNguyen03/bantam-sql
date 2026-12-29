import json
from collections import Counter
from pathlib import Path
from typing import Any

from bantam_data import prompt
from bantam_data.sources import (
    DEV,
    KNOWN_DATABASES,
    MINIDEV,
    SCHEMAS,
    SEEDS,
    SQLITE_VERSION,
    TEMPLATE,
    TIME_LIMIT_SECONDS,
)
from bantam_data.text import band, flags, shape, word_count

NOTICE = (
    "Counts and hashes derived from BIRD-SQL Dev (2025-11-06) and BIRD Mini-Dev "
    "(October 2026), by the BIRD team, CC BY-SA 4.0. No question, evidence or SQL "
    "text is included. See docs/testsets.md."
)
USER_FORM = (
    "the user message alone, for a model reached through an API:"
    " BIRD's prompt_template.txt less its two step sentences, no chat tokens"
)
FULL_TEMPLATE_FORM = (
    "entry 9's extra row, on the known questions only: the same chat form"
    " holding BIRD's prompt_template.txt whole"
)
TABLE_LINES_FORM = (
    "the gate of plan entry 4b, on the known questions only: the same chat form"
    " and prompt, with each table's names and keys once more on one line, in the"
    " schema text's own words, right before the question"
)
PROMPT_FORM = (
    "Granite 4.1 chat, one user turn holding BIRD's prompt_template.txt"
    " less its two sentences that ask for steps"
)


def load_sets(root: Path) -> dict[str, list[dict[str, Any]]]:
    dev = json.loads((root / DEV.name).read_text("utf-8"))
    lines = (root / MINIDEV.name).read_text("utf-8").splitlines()
    return {"dev-20251106": dev, "minidev-2026": [json.loads(line) for line in lines]}


def item(record: dict[str, Any]) -> prompt.Item:
    return prompt.Item(
        record["question_id"],
        record["db_id"],
        record["question"],
        record["evidence"] or "",
        record["SQL"],
    )


def row(
    name: str,
    record: dict[str, Any],
    template: str,
    schemas: dict[str, str],
    pool: list[prompt.Item] | None,
    full_template: str = "",
) -> dict[str, Any]:
    current = item(record)
    out: dict[str, Any] = {
        "set": name,
        "id": record["question_id"],
        "db": record["db_id"],
        "difficulty": record["difficulty"],
        "evidence": bool(record["evidence"]),
        "words": word_count(record["question"]),
        "band": band(record["question"]),
        "shape": shape(record["SQL"]),
        "flags": flags(record["SQL"]),
        "sql": prompt.digest(record["SQL"]),
        "prompt": prompt.digest(prompt.zero_shot(template, schemas, current)),
        "prompt_user": prompt.digest(
            prompt.bird_prompt(template, schemas[current.db_id], current)
        ),
    }
    if pool is not None:
        examples = prompt.draw_examples(current, pool)
        out["group"] = "known" if record["db_id"] in KNOWN_DATABASES else "unknown"
        out["examples"] = [e.question_id for e in examples]
        few = prompt.few_shot(template, schemas, current, examples)
        out["prompt_examples"] = prompt.digest(few)
        if out["group"] == "known" and full_template:
            whole = prompt.zero_shot(full_template, schemas, current)
            out["prompt_full_template"] = prompt.digest(whole)
            lined = prompt.table_lines_prompt(template, schemas, current)
            out["prompt_table_lines"] = prompt.digest(lined)
    return out


def counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"questions": len(rows)}
    for key in ("db", "band", "shape", "difficulty", "evidence", "group"):
        if key in rows[0]:
            tally = Counter(str(r[key]) for r in rows)
            out[key] = dict(sorted(tally.items()))
    out["flags"] = dict(sorted(Counter(f for r in rows for f in r["flags"]).items()))
    if "group" in rows[0]:
        for group in ("known", "unknown"):
            subset = [r for r in rows if r["group"] == group]
            out[group] = {
                key: dict(sorted(Counter(str(r[key]) for r in subset).items()))
                for key in ("band", "shape", "difficulty")
            }
    return out


def build(root: Path) -> dict[str, Any]:
    full_template = (root / TEMPLATE.name).read_text("utf-8")
    template = prompt.answer_form(full_template)
    schemas: dict[str, str] = json.loads((root / SCHEMAS.name).read_text("utf-8"))
    sets = load_sets(root)
    rows: list[dict[str, Any]] = []
    for name, records in sets.items():
        pool = [item(r) for r in records] if name == "dev-20251106" else None
        rows.extend(
            row(name, r, template, schemas, pool, full_template) for r in records
        )
    return {
        "notice": NOTICE,
        "sources": {
            pin.name: {"url": pin.url, "sha256": pin.sha256}
            for pin in (DEV, MINIDEV, SCHEMAS, TEMPLATE)
        },
        "databases_2026": {seed.database: seed.tag for seed in SEEDS},
        "sqlite_version": SQLITE_VERSION,
        "time_limit_seconds": TIME_LIMIT_SECONDS,
        "prompt": {
            "form": PROMPT_FORM,
            "examples": f"{prompt.EXAMPLES} from the same database, {prompt.DRAW_SALT}",
            "full_template": FULL_TEMPLATE_FORM,
            "table_lines": TABLE_LINES_FORM,
            "user": USER_FORM,
        },
        "counts": {
            name: counts([r for r in rows if r["set"] == name]) for name in sets
        },
        "rows": rows,
    }


def dumps(manifest: dict[str, Any]) -> str:
    head = {k: v for k, v in manifest.items() if k != "rows"}
    lines = json.dumps(head, indent=2, ensure_ascii=False)[:-2] + ',\n  "rows": [\n'
    body = ",\n".join(
        "    " + json.dumps(r, ensure_ascii=False) for r in manifest["rows"]
    )
    return lines + body + "\n  ]\n}\n"
