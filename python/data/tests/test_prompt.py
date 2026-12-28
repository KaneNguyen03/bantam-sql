import json
from pathlib import Path

import pytest
from bantam_data import manifest, prompt
from bantam_data.prompt import Item, Message, draw_examples, few_shot, granite_chat
from bantam_data.sources import BASELINE_PROMPTS, MINIDEV, SCHEMAS, TEMPLATE

FIXTURE = Path(__file__).parent / "fixtures" / "granite_chat.json"
GRANITE_TEMPLATE_SHA256 = (
    "fed2756d2d24e127b951dcf139d0b03ab7db8ef23a456128ebc9c2db4901d476"
)


def test_the_renderer_matches_granites_own_template() -> None:
    fixture = json.loads(FIXTURE.read_text("utf-8"))
    assert fixture["template_sha256"] == GRANITE_TEMPLATE_SHA256
    for case in fixture["cases"]:
        messages = [Message(m["role"], m["content"]) for m in case["messages"]]
        assert granite_chat(messages) == case["rendered"]


def test_the_renderer_refuses_roles_it_does_not_render() -> None:
    with pytest.raises(ValueError, match="tool"):
        granite_chat([Message("tool", "{}")])


def test_the_bird_prompt_is_the_official_baseline_prompt(data: Path) -> None:
    template = (data / TEMPLATE.name).read_text("utf-8")
    schemas = json.loads((data / SCHEMAS.name).read_text("utf-8"))
    lines = (data / BASELINE_PROMPTS.name).read_text("utf-8").splitlines()
    official = {
        json.loads(line)["question_id"]: json.loads(line)["prompt"] for line in lines
    }
    records = [
        json.loads(line)
        for line in (data / MINIDEV.name).read_text("utf-8").splitlines()
    ]
    assert len(official) == len(records) == 500
    for record in records:
        current = manifest.item(record)
        assert (
            prompt.bird_prompt(template, schemas[current.db_id], current)
            == official[current.question_id]
        )


def test_the_frozen_prompt_is_the_official_prompt_less_two_sentences(
    data: Path,
) -> None:
    template = prompt.answer_form((data / TEMPLATE.name).read_text("utf-8"))
    schemas = json.loads((data / SCHEMAS.name).read_text("utf-8"))
    lines = (data / BASELINE_PROMPTS.name).read_text("utf-8").splitlines()
    official = {
        json.loads(line)["question_id"]: json.loads(line)["prompt"] for line in lines
    }
    records = [
        json.loads(line)
        for line in (data / MINIDEV.name).read_text("utf-8").splitlines()
    ]
    for record in records:
        current = manifest.item(record)
        expected = official[current.question_id]
        for sentence in prompt.STEP_SENTENCES:
            assert expected.count(sentence) == 1
            expected = expected.replace(sentence, "")
        assert prompt.bird_prompt(template, schemas[current.db_id], current) == expected
        assert "step" not in expected.lower()


def test_the_answer_form_refuses_a_template_that_changed() -> None:
    with pytest.raises(ValueError, match="two step sentences"):
        prompt.answer_form("{engine}{schema}{question_block}")


def item(question_id: int, question: str, sql: str = "SELECT 1", db: str = "d") -> Item:
    return Item(question_id, db, question, "", sql)


def test_few_shot_puts_the_schema_once_and_answers_each_example() -> None:
    examples = [item(1, "one"), item(2, "two", "SELECT 2")]
    rendered = few_shot(
        "{engine}|{schema}|{question_block}", {"d": "S"}, item(3, "three"), examples
    )
    assert rendered == granite_chat(
        [
            Message("user", "SQLite|S|one"),
            Message("assistant", "```sql\nSELECT 1\n```"),
            Message("user", "Question:\ntwo"),
            Message("assistant", "```sql\nSELECT 2\n```"),
            Message("user", "Question:\nthree"),
        ]
    )


def test_examples_come_from_the_same_database_and_never_copy_the_question() -> None:
    target = item(
        0, "how many red cars are there", "SELECT COUNT(*) FROM cars WHERE x = 1"
    )
    pool = [
        target,
        item(1, "how many red cars are there today"),
        item(2, "list owners", "select count(*) from cars where x = 1"),
        item(3, "list owners", db="other"),
        item(
            4, "which colour do most cars have", "SELECT COUNT(*) FROM cars WHERE x = 9"
        ),
        item(0, "a different question on the same id", "SELECT 0"),
        *[
            item(i, f"question number {i} about trucks", f"SELECT {i}")
            for i in range(10, 20)
        ],
    ]
    drawn = draw_examples(target, pool)
    assert len(drawn) == prompt.EXAMPLES
    assert {e.question_id for e in drawn} <= set(range(10, 20))
    assert draw_examples(target, list(reversed(pool))) == drawn


def test_the_draw_leaves_out_the_same_id_and_the_same_skeleton() -> None:
    target = item(0, "how many red cars", "SELECT COUNT(*) FROM cars WHERE x = 1")
    pool = [
        target,
        item(0, "another question on the same id", "SELECT name FROM owners"),
        item(4, "which colour sells", "SELECT COUNT(*) FROM cars AS c WHERE c.x = 9"),
        item(10, "list trucks", "SELECT name FROM trucks"),
        item(11, "list boats", "SELECT name FROM boats WHERE y = 2"),
    ]
    assert [e.question_id for e in draw_examples(target, pool)] in ([10, 11], [11, 10])
