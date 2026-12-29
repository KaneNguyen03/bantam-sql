import hashlib
import json
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from bantam_data import manifest, prompt
from bantam_data.sources import SCHEMAS, TEMPLATE

ORDER_SALT = "bantam-evening-v1"
BLOCK = 64
DEV = "dev-20251106"
OCTOBER = "minidev-2026"
FORM_KEYS = {
    "no examples": "prompt",
    "worked examples": "prompt_examples",
    "full template": "prompt_full_template",
    "table lines": "prompt_table_lines",
}


@dataclass(frozen=True)
class Part:
    name: str
    form: str
    set: str
    group: str | None


PARTS = (
    Part("known, no examples", "no examples", DEV, "known"),
    Part("unknown, no examples", "no examples", DEV, "unknown"),
    Part("October, no examples", "no examples", OCTOBER, None),
    Part("known, worked examples", "worked examples", DEV, "known"),
    Part("unknown, worked examples", "worked examples", DEV, "unknown"),
    Part("known, BIRD's full template", "full template", DEV, "known"),
)
GATE = (Part("known, table lines", "table lines", DEV, "known"),)


@dataclass(frozen=True)
class Turn:
    part: str
    form: str
    set: str
    id: int
    block: int
    position: int
    hash: str


def rank(name: str, question: int) -> str:
    return hashlib.sha256(f"{ORDER_SALT}:{name}:{question}".encode()).hexdigest()


def members(part: Part, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        r
        for r in rows
        if r["set"] == part.set and (part.group is None or r.get("group") == part.group)
    ]


def order(rows: list[dict[str, Any]], parts: tuple[Part, ...] = PARTS) -> list[Turn]:
    turns = []
    for part in parts:
        drawn = sorted(members(part, rows), key=lambda r: rank(part.set, r["id"]))
        for position, r in enumerate(drawn):
            turns.append(
                Turn(
                    part.name,
                    part.form,
                    part.set,
                    r["id"],
                    position // BLOCK,
                    position,
                    r[FORM_KEYS[part.form]],
                )
            )
    return turns


def render(
    root: Path, rows: list[dict[str, Any]], parts: tuple[Part, ...] = PARTS
) -> Iterator[dict[str, Any]]:
    full = (root / TEMPLATE.name).read_text("utf-8")
    template = prompt.answer_form(full)
    schemas: dict[str, str] = json.loads((root / SCHEMAS.name).read_text("utf-8"))
    records = {
        (name, r["question_id"]): r
        for name, rs in manifest.load_sets(root).items()
        for r in rs
    }
    pool = [manifest.item(r) for (name, _), r in records.items() if name == DEV]
    for turn in order(rows, parts):
        record = records[(turn.set, turn.id)]
        current = manifest.item(record)
        if turn.form == "worked examples":
            examples = prompt.draw_examples(current, pool)
            text = prompt.few_shot(template, schemas, current, examples)
        elif turn.form == "full template":
            text = prompt.zero_shot(full, schemas, current)
        elif turn.form == "table lines":
            text = prompt.table_lines_prompt(template, schemas, current)
        else:
            text = prompt.zero_shot(template, schemas, current)
        if prompt.digest(text) != turn.hash:
            raise ValueError(
                f"{turn.part} {turn.id}: the prompt does not match the manifest"
            )
        yield {**asdict(turn), "text": text, "reference": record["SQL"]}


def write(
    root: Path,
    rows: list[dict[str, Any]],
    out: Path,
    parts: tuple[Part, ...] = PARTS,
) -> int:
    count = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for line in render(root, rows, parts):
            handle.write(json.dumps(line, ensure_ascii=False) + "\n")
            count += 1
    return count
