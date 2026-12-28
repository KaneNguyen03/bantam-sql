import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from bantam_data.text import jaccard, skeleton, word_set

ROLES = ("system", "user", "assistant")
EXAMPLES = 3
NEAR_COPY = 0.5
DRAW_SALT = "bantam-examples-v1"
STEP_SENTENCES = (
    "- Before generating the final SQL query, please think through the steps"
    " of how to write the query.\n",
    "\nTake a deep breath and think step by step to find the correct SQL query.\n",
)


@dataclass(frozen=True)
class Message:
    role: str
    content: str


@dataclass(frozen=True)
class Item:
    question_id: int
    db_id: str
    question: str
    evidence: str
    sql: str


def granite_chat(messages: Sequence[Message]) -> str:
    parts = []
    for position, message in enumerate(messages):
        if message.role not in ROLES:
            raise ValueError(f"role {message.role!r} is not rendered")
        if position == 0 and message.role == "system" and not message.content:
            continue
        start = f"<|start_of_role|>{message.role}<|end_of_role|>{message.content}"
        parts.append(start + "<|end_of_text|>\n")
    return "".join(parts) + "<|start_of_role|>assistant<|end_of_role|>"


def answer_form(template: str) -> str:
    for sentence in STEP_SENTENCES:
        if template.count(sentence) != 1:
            raise ValueError("BIRD's template no longer holds its two step sentences")
        template = template.replace(sentence, "")
    return template


def question_block(item: Item) -> str:
    return (item.evidence + "\n" if item.evidence else "") + item.question


def bird_prompt(template: str, schema: str, item: Item) -> str:
    return template.format(
        engine="SQLite", schema=schema, question_block=question_block(item)
    )


def answer(item: Item) -> str:
    return "```sql\n" + item.sql.strip() + "\n```"


def zero_shot(template: str, schemas: Mapping[str, str], item: Item) -> str:
    return granite_chat(
        [Message("user", bird_prompt(template, schemas[item.db_id], item))]
    )


def few_shot(
    template: str, schemas: Mapping[str, str], item: Item, examples: Sequence[Item]
) -> str:
    first, *rest = [*examples, item]
    turns = [Message("user", bird_prompt(template, schemas[item.db_id], first))]
    previous = first
    for current in rest:
        turns.append(Message("assistant", answer(previous)))
        turns.append(Message("user", "Question:\n" + question_block(current)))
        previous = current
    return granite_chat(turns)


def draw_examples(item: Item, pool: Sequence[Item]) -> list[Item]:
    words = word_set(item.question)
    shape = skeleton(item.sql)

    def rank(candidate: Item) -> str:
        key = f"{DRAW_SALT}:{item.question_id}:{candidate.question_id}"
        return hashlib.sha256(key.encode()).hexdigest()

    eligible = [
        c
        for c in pool
        if c.db_id == item.db_id
        and c.question_id != item.question_id
        and skeleton(c.sql) != shape
        and jaccard(word_set(c.question), words) < NEAR_COPY
    ]
    return sorted(eligible, key=rank)[:EXAMPLES]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]
