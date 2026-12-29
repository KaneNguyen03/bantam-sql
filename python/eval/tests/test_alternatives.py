import re
from pathlib import Path

from bantam_data.fetch import data_root, fetch_small
from bantam_data.manifest import load_sets
from bantam_eval import agreement

SOURCE = Path(agreement.__file__)
KEYWORDS = {
    "SELECT",
    "DISTINCT",
    "FROM",
    "WHERE",
    "AND",
    "IS",
    "NOT",
    "NULL",
    "ORDER",
    "BY",
    "ASC",
    "DESC",
    "LIMIT",
    "JOIN",
    "AS",
    "ON",
    "MIN",
    "GROUP",
}


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+|[^\w\s]", text)


def references() -> dict[tuple[str, int], str]:
    root = data_root()
    fetch_small(root)
    return {
        (name, r["question_id"]): r["SQL"]
        for name, rs in load_sets(root).items()
        for r in rs
    }


def test_each_alternative_is_an_edit_of_its_pinned_reference() -> None:
    known = references()
    for key in agreement.ALTERNATIVES:
        edited = agreement.alternative(key, known[key])
        assert agreement.sha256(edited) == agreement.ALTERNATIVES[key][1], key


def test_the_edits_hold_only_keywords() -> None:
    for edits, _ in agreement.ALTERNATIVES.values():
        for pattern, replacement in edits:
            words = set(re.findall(r"[A-Za-z_]{2,}", pattern + " " + replacement))
            assert {w.upper() for w in words} <= KEYWORDS, words


def test_no_eight_tokens_of_a_reference_stand_in_the_scorer_check() -> None:
    source = tokens(SOURCE.read_text("utf-8"))
    windows = {" ".join(source[i : i + 8]) for i in range(len(source) - 7)}
    found = []
    for key, sql in references().items():
        words = tokens(sql)
        for i in range(len(words) - 7):
            if " ".join(words[i : i + 8]) in windows:
                found.append(key)
                break
    assert found == []
