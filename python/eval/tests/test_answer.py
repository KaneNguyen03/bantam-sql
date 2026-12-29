import json
from collections import Counter

import pytest
from bantam_data.fetch import data_root, fetch_file
from bantam_data.sources import File
from bantam_eval.answer import read

NANKRIS = "https://raw.githubusercontent.com/nankris/text-to-sql-model-size-bird-minidev/761ef8d69604a7f76d60dc0e538b5bc424682b24/05-runs/"
C = "colab-pilot-c/out/pilot_out/"
D = "colab-pilot-d/20261126-114426-pilot-s1-d/"
E = "colab-pilot-d/e1-20261201/20261201-002947-pilot-s1-d/"
CUT_LAST_FENCE = [
    (C + "gen_g12b.jsonl", "148"),
    (C + "gen_g12b.jsonl", "220"),
    (C + "gen_g12b.jsonl", "223"),
    (D + "gen_g12b.jsonl", "481"),
    (D + "gen_ge4b.jsonl", "66"),
    (D + "gen_ge4b.jsonl", "160"),
    (D + "gen_ge4b.jsonl", "199"),
    (D + "gen_ge4b.jsonl", "218"),
    (D + "gen_ge4b.jsonl", "396"),
    (D + "gen_ge4b.jsonl", "441"),
    (D + "gen_ge4b.jsonl", "487"),
    (E + "gen_g12b.jsonl", "481"),
    (E + "gen_ge4b.jsonl", "13"),
    (E + "gen_ge4b.jsonl", "194"),
    (E + "gen_ge4b.jsonl", "441"),
]
REPLIES = [
    (
        "colab-pilot-c/out/pilot_out/gen_g12b.jsonl",
        "b6fa4ba9e1d56f760af083c1b160905a10a515354bfc48c269ccde294fe8c81b",
        89213,
    ),
    (
        "colab-pilot-c/out/pilot_out/gen_q14b.jsonl",
        "bb7885d1b01d4f9f34aa0f270944fea3787e8e9f37222fc386646d926dbd9a54",
        113922,
    ),
    (
        "colab-pilot-c/out/pilot_out/gen_q7b.jsonl",
        "3e52606c320863db5dc138301c146a83f68ad1633b25a41d339ad67d3513c81e",
        111218,
    ),
    (
        "colab-pilot-d/20261126-114426-pilot-s1-d/gen_g12b.jsonl",
        "929e6d12df5064594093bcdca286389a811d2e9187043b929ad45d025ff4b205",
        16076,
    ),
    (
        "colab-pilot-d/20261126-114426-pilot-s1-d/gen_ge4b.jsonl",
        "fe80686c5018d53e6278d1929d634bb7b8980d935850a32c967f4a94c3a8a49b",
        160174,
    ),
    (
        "colab-pilot-d/e1-20261201/20261201-002947-pilot-s1-d/gen_g12b.jsonl",
        "cd5737f18a558efdc6089d905a349ff4891bd1cb7ab8c462556eff33c87c901e",
        16506,
    ),
    (
        "colab-pilot-d/e1-20261201/20261201-002947-pilot-s1-d/gen_ge4b.jsonl",
        "fb174a462d39cfc92619665685e3e0ea85bc7eea27de0cfad886900348003d59",
        160151,
    ),
]


@pytest.mark.parametrize(
    ("reply", "kind", "sql"),
    [
        ("Steps.\n```sql\nSELECT 1\n```\nDone.", "sql", "SELECT 1"),
        ("```sql\nSELECT 0\n```\nBetter:\n```sql\nSELECT 2;\n```", "sql", "SELECT 2"),
        ("```SQL\nSELECT 3\n```", "sql", "SELECT 3"),
        ("```sql\nselect 4\n```", "sql", "select 4"),
        (
            "```sql\n-- the answer\nSELECT 5 -- five\n```",
            "sql",
            "-- the answer\nSELECT 5 -- five",
        ),
        ("```sql\nSELECT 'a;b' FROM t\n```", "sql", "SELECT 'a;b' FROM t"),
        ('```sql\nSELECT "x--y" FROM t\n```', "sql", 'SELECT "x--y" FROM t'),
        (
            "```sql\nWITH a AS (SELECT 1) SELECT * FROM a\n```",
            "sql",
            "WITH a AS (SELECT 1) SELECT * FROM a",
        ),
        ("```sql\n(SELECT 1)\n```", "none", ""),
        ("```sql\nSELECT 1; SELECT 2;\n```", "none", ""),
        ("```sql\n;\n```", "none", ""),
        ("Here is the query: SELECT 1", "none", ""),
        ("```sql\nSELECT 1", "none", ""),
        ("```sql\nSELECT 'CANNOT_ANSWER'\n```", "sql", "SELECT 'CANNOT_ANSWER'"),
        ("CANNOT_ANSWER", "refusal", ""),
        ("```sql\nUPDATE t SET a = 1\n```", "none", ""),
        ("```sql\nSELECT 1\n```\nBetter:\n```sql\nSELECT 2 FROM", "none", ""),
        ("```SELECT 1```", "none", ""),
        ("```sql\nSELECT 1\n```\nThe part between the ``` marks is it.", "none", ""),
    ],
)
def test_the_reading_rule(reply: str, kind: str, sql: str) -> None:
    answer = read(reply)
    assert (answer.kind, answer.sql) == (kind, sql)


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        ("```sql\nSELECT 1\n```\n```sql\nSELECT 2", "unclosed fence"),
        ("```sql\nSELECT 1", "unclosed fence"),
        ("```SELECT 1```", "fence on one line"),
    ],
)
def test_the_reason_names_the_kind_of_fence(reply: str, reason: str) -> None:
    assert read(reply).reason == reason


def test_real_replies_of_four_small_models_are_read_as_their_authors_read_them() -> (
    None
):
    tally: Counter[tuple[str, str, bool]] = Counter()
    differences = []
    for path, sha256, size in REPLIES:
        pin = File("nankris-" + path.replace("/", "-"), NANKRIS + path, sha256, size)
        for line in (
            fetch_file(pin, data_root() / "real-replies")
            .read_text("utf-8")
            .splitlines()
        ):
            row = json.loads(line)
            if "reply" not in row:
                continue
            answer = read(row["reply"] or "")
            theirs = (row.get("sql") or "").strip().rstrip(";").strip()
            same = answer.sql == theirs
            tally[(row["extract"], answer.kind, same)] += 1
            if not same:
                differences.append((path, str(row["question_id"]), answer.reason))
    assert tally == Counter(
        {
            ("ok_fence", "sql", True): 169,
            ("truncated", "none", True): 21,
            ("ok_fence", "none", False): 15,
        }
    )
    assert differences == [(path, i, "unclosed fence") for path, i in CUT_LAST_FENCE]
