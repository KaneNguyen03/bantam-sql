import pytest
from bantam_data.text import (
    BANDS,
    SHAPES,
    band,
    flags,
    jaccard,
    mask_sql,
    normalise_question,
    normalise_sql,
    shape,
    skeleton,
    word_set,
)


@pytest.mark.parametrize(
    ("words", "expected"),
    [(1, BANDS[0]), (25, BANDS[0]), (26, BANDS[1]), (60, BANDS[1]), (61, BANDS[2])],
)
def test_bands_split_at_25_and_60_words(words: int, expected: str) -> None:
    assert band(" ".join(["w"] * words)) == expected


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT a FROM t", SHAPES[0]),
        ("SELECT a FROM t JOIN u ON t.id = u.id", SHAPES[0]),
        ("SELECT a FROM t, u WHERE t.id = u.id", SHAPES[0]),
        ("SELECT a FROM t JOIN u ON 1 JOIN v ON 1", SHAPES[1]),
        ("SELECT a FROM t, u, v", SHAPES[1]),
        ("SELECT a FROM t WHERE b IN (SELECT b FROM u)", SHAPES[2]),
        ("WITH x AS (SELECT 1) SELECT * FROM x", SHAPES[2]),
        ("SELECT a FROM t UNION SELECT a FROM u", SHAPES[2]),
        ("SELECT 'select from join' FROM t", SHAPES[0]),
        ('SELECT "JOIN" FROM `select` -- SELECT\n', SHAPES[0]),
    ],
)
def test_shape_reads_keywords_outside_strings_and_names(
    sql: str, expected: str
) -> None:
    assert shape(sql) == expected


def test_mask_keeps_keywords_and_hides_literals_names_and_comments() -> None:
    masked = mask_sql("SELECT 'it''s' , [a b] FROM \"t\" /* JOIN */ WHERE x = 1")
    assert masked == "SELECT '' , Q FROM Q   WHERE X = 1"


def test_flags_name_each_construct() -> None:
    sql = (
        "WITH x AS (SELECT a, ROW_NUMBER() OVER (ORDER BY a) r FROM t) "
        "SELECT DISTINCT CASE WHEN r > 1 THEN a END FROM x GROUP BY a "
        "UNION SELECT a FROM u ORDER BY 1 LIMIT 3"
    )
    assert flags(sql) == "WVSGOLDCN"
    assert flags("SELECT julianday('now') - julianday(born) FROM t") == "T"
    assert flags("SELECT CURRENT_DATE") == "T"


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT DATETIME() - birthday FROM t",
        "SELECT date() FROM t",
        "SELECT TIME ( ) FROM t",
        "SELECT julianday() - julianday(born) FROM t",
        "SELECT unixepoch() FROM t",
        "SELECT strftime('%Y') - strftime('%Y', born) FROM t",
    ],
)
def test_every_spelling_of_the_clock_is_flagged(sql: str) -> None:
    assert "T" in flags(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT date(born) FROM t",
        "SELECT strftime('%Y', born) FROM t",
        "SELECT 'date()' FROM t",
        "SELECT `datetime()` FROM t",
    ],
)
def test_a_clock_function_given_a_time_does_not_read_the_clock(sql: str) -> None:
    assert "T" not in flags(sql)


def test_the_skeleton_masks_literals_and_drops_aliases() -> None:
    left = (
        "SELECT T2.name AS who FROM hero AS T1 JOIN pub AS T2 ON T1.p = T2.id "
        "WHERE T1.n = 'Ant' AND T1.k > 3"
    )
    right = (
        "select t.name from hero as h join pub as t on h.p = t.id "
        "where h.n = 'Bee' and h.k > 40"
    )
    assert skeleton(left) == skeleton(right)
    assert skeleton(left) != skeleton(left.replace("T1.n", "T1.m"))


def test_normalisers_fold_case_spacing_quotes_and_punctuation() -> None:
    assert normalise_question("  What's  the TOTAL?\n") == "what s the total"
    assert normalise_sql('SELECT  `A` FROM "T" -- x\n;') == "select a from t"
    assert word_set("the the cat") == frozenset({"the", "cat"})
    assert jaccard(frozenset({"a", "b"}), frozenset({"b", "c"})) == pytest.approx(1 / 3)
