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


def test_normalisers_fold_case_spacing_quotes_and_punctuation() -> None:
    assert normalise_question("  What's  the TOTAL?\n") == "what s the total"
    assert normalise_sql('SELECT  `A` FROM "T" -- x\n;') == "select a from t"
    assert word_set("the the cat") == frozenset({"the", "cat"})
    assert jaccard(frozenset({"a", "b"}), frozenset({"b", "c"})) == pytest.approx(1 / 3)
