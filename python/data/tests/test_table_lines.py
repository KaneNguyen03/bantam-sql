import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from bantam_data import evening, manifest, prompt
from bantam_data.sources import SCHEMAS, TEMPLATE

ROOT = Path(__file__).resolve().parents[3]
WIDE = ",\n".join(f"    `c{i}` REAL" for i in range(199))
HARBOUR = f"""CREATE TABLE `boat` (
    `boat id` INTEGER, -- number on the hull; example: [1, 2]
    `skipper``s name` TEXT, -- a quote; example: ['Ana', 'Bo, junior']
    `home "port"` INTEGER, -- summer berth; example: [7]
    `winter, (port)` INTEGER, -- winter berth, -- or none; example: [8]
    PRIMARY KEY (`boat id`),
    FOREIGN KEY (`home "port"`) REFERENCES `port` (`id`),
    FOREIGN KEY (`winter, (port)`) REFERENCES `port` (`id`)
);

CREATE TABLE `port` (
    `id` INTEGER, -- port; example: [7, 8]
    `{{name}}` TEXT, -- braces; example: ['Hoi An']
    PRIMARY KEY (`id`)
);

CREATE TABLE `note` (
    `text` TEXT -- no key at all; example: ['wet']
);

CREATE TABLE `trip` (
    `boat` INTEGER, -- names no column of boat; example: [1]
    `day` DATE, -- day; example: ['2026-12-29']
    PRIMARY KEY (`boat`, `day`),
    FOREIGN KEY (`boat`) REFERENCES `boat`
);

CREATE TABLE `gauge` (
{WIDE}
);
"""


@pytest.fixture(scope="module")
def template(data: Path) -> str:
    return prompt.answer_form((data / TEMPLATE.name).read_text("utf-8"))


@pytest.fixture(scope="module")
def schemas(data: Path) -> dict[str, str]:
    loaded: dict[str, str] = json.loads((data / SCHEMAS.name).read_text("utf-8"))
    return {**loaded, "harbour": HARBOUR}


@pytest.fixture(scope="module")
def rows() -> list[dict[str, Any]]:
    path = ROOT / "testsets" / "manifest.json"
    loaded: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["rows"]
    return loaded


def as_sqlite_reads(statements: str) -> dict[str, Any]:
    connection = sqlite3.connect(":memory:")
    connection.executescript(statements)
    names = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    out = {}
    for (name,) in names.fetchall():
        quoted = name.replace('"', '""')
        columns = connection.execute(f'PRAGMA table_info("{quoted}")').fetchall()
        keys = connection.execute(f'PRAGMA foreign_key_list("{quoted}")').fetchall()
        out[name] = ([(c[1], c[5]) for c in columns], [k[:5] for k in keys])
    connection.close()
    return out


def test_the_lines_hold_every_table_column_and_key_of_the_schema(
    schemas: dict[str, str],
) -> None:
    assert len(schemas) == 12
    for name, schema in schemas.items():
        lines = prompt.table_lines(schema).split("\n")
        tables = as_sqlite_reads(schema)
        assert as_sqlite_reads("".join(f"CREATE TABLE {x};" for x in lines)) == tables
        assert len(lines) == len(tables) == schema.count("CREATE TABLE "), name


def test_an_invented_schema_shows_its_odd_names_and_keys() -> None:
    boat, port, note, trip, gauge = prompt.table_lines(HARBOUR).split("\n")
    assert boat == (
        '`boat` (`boat id`, `skipper``s name`, `home "port"`, `winter, (port)`, '
        "PRIMARY KEY (`boat id`), "
        'FOREIGN KEY (`home "port"`) REFERENCES `port` (`id`), '
        "FOREIGN KEY (`winter, (port)`) REFERENCES `port` (`id`))"
    )
    assert port == "`port` (`id`, `{name}`, PRIMARY KEY (`id`))"
    assert note == "`note` (`text`)"
    assert trip.endswith("FOREIGN KEY (`boat`) REFERENCES `boat`)")
    assert gauge.count("`c") == 199


def test_the_lines_use_no_word_that_is_not_in_the_schema_text(
    schemas: dict[str, str], template: str
) -> None:
    keys = r"PRIMARY KEY|FOREIGN KEY|REFERENCES"
    for schema in schemas.values():
        lines = prompt.table_lines(schema)
        assert set(re.findall(prompt.NAME, lines)) <= set(
            re.findall(prompt.NAME, schema)
        )
        assert set(re.findall(keys, lines)) <= set(re.findall(keys, schema))
        assert re.sub(rf"{prompt.NAME}|{keys}|[ ,()\n]", "", lines) == ""
    assert template.count(prompt.SCHEMA_HEADING) == 1


def test_the_new_prompt_is_the_frozen_one_and_the_lines_before_the_question(
    data: Path, schemas: dict[str, str], template: str
) -> None:
    records = manifest.load_sets(data)["dev-20251106"]
    items = [manifest.item(r) for r in records]
    items.append(prompt.Item(0, "harbour", "How many boats?", "a {brace}", "SELECT 1"))
    for item in items:
        frozen = prompt.zero_shot(template, schemas, item)
        lined = prompt.table_lines_prompt(template, schemas, item)
        lines = prompt.table_lines(schemas[item.db_id])
        added = f"Database Schema:\n{lines}\n\n"
        question = f"Question:\n{prompt.question_block(item)}\n\nInstructions:"
        assert frozen.count(question) == 1
        assert lined == frozen.replace(question, added + question)


@pytest.mark.parametrize(
    ("schema", "words"),
    [
        ("-- a remark\n", "outside a table"),
        ("CREATE TABLE `a` (\n    `b` TEXT,", "ends inside"),
        ("CREATE TABLE `a` (\n    UNIQUE (`b`)\n);", "no column or key"),
        ("CREATE TABLE `a` (\n    `b` INTEGER PRIMARY KEY\n);", "no column or key"),
        ("CREATE TABLE `a` (\n    `b` INTEGER REFERENCES `c`\n);", "no column or key"),
        ("CREATE TABLE `a` (\n    b TEXT\n);", "no column or key"),
    ],
)
def test_a_line_the_form_would_lose_stops_it(schema: str, words: str) -> None:
    with pytest.raises(ValueError, match=words):
        prompt.table_lines(schema)


def test_a_template_without_its_headings_is_refused() -> None:
    with pytest.raises(ValueError, match="two headings"):
        prompt.with_table_lines("{engine}{schema}{question_block}", HARBOUR)


def test_the_gate_asks_the_known_questions_in_the_first_runs_order(
    rows: list[dict[str, Any]],
) -> None:
    known = [t for t in evening.order(rows) if t.part == "known, no examples"]
    gate = evening.order(rows, evening.GATE)
    assert len(gate) == 528
    assert [(t.set, t.id, t.block, t.position) for t in gate] == [
        (t.set, t.id, t.block, t.position) for t in known
    ]
    assert {t.hash for t in gate}.isdisjoint(t.hash for t in evening.order(rows))
    assert not {t.part for t in gate} & {t.part for t in evening.order(rows)}


def test_the_gates_prompts_render_to_their_pinned_hashes(
    data: Path, rows: list[dict[str, Any]], tmp_path: Path
) -> None:
    out = tmp_path / "gate.jsonl"
    assert evening.write(data, rows, out, evening.GATE) == 528
    pinned = {
        r["id"]: r["prompt_table_lines"] for r in evening.members(evening.GATE[0], rows)
    }
    lines = [json.loads(line) for line in out.read_text("utf-8").splitlines()]
    assert all(prompt.digest(x["text"]) == pinned[x["id"]] for x in lines)
