import re
from dataclasses import dataclass

REFUSAL = "CANNOT_ANSWER"
FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[^\n]*\n(.*?)```", re.S)
TOKEN = re.compile(
    r"'(?:[^']|'')*'?|\"(?:[^\"]|\"\")*\"?|`[^`]*`?|\[[^\]]*\]?|--[^\n]*|/\*.*?(?:\*/|$)",
    re.S,
)
QUERY = re.compile(r"(SELECT|WITH)\b", re.I)
SQL_TAGS = {"sql", "sqlite"}


@dataclass(frozen=True)
class Answer:
    kind: str
    sql: str
    reason: str


def mask(text: str) -> str:
    def blank(match: re.Match[str]) -> str:
        token = match.group(0)
        filler = " " if token.startswith(("--", "/*")) else "x"
        return filler * len(token)

    return TOKEN.sub(blank, text)


def statements(text: str) -> list[str]:
    masked = mask(text)
    parts, start = [], 0
    for position, character in enumerate(masked):
        if character == ";":
            parts.append((text[start:position], masked[start:position]))
            start = position + 1
    parts.append((text[start:], masked[start:]))
    return [raw.strip() for raw, blanked in parts if blanked.strip()]


def read(reply: str) -> Answer:
    if reply.count("```") % 2:
        return Answer("none", "", "unclosed fence")
    fences = FENCE.findall(reply)
    if fences:
        tagged = [body for tag, body in fences if tag.lower() in SQL_TAGS]
        candidate = (tagged or [body for _, body in fences])[-1]
    elif "```" in reply:
        return Answer("none", "", "fence on one line")
    else:
        candidate = reply
    bare = mask(candidate).strip()
    if REFUSAL in candidate and not QUERY.match(bare):
        return Answer("refusal", "", "names " + REFUSAL)
    found = statements(candidate)
    if not found:
        return Answer("none", "", "no statement")
    if len(found) > 1:
        return Answer("none", "", "more than one statement")
    if not QUERY.match(bare):
        return Answer("none", "", "not a query")
    return Answer("sql", found[0], "fenced" if fences else "whole reply")
