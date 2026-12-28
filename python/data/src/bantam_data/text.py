import re
import unicodedata

BANDS = ("25 words or fewer", "26 to 60 words", "over 60 words")
SHAPES = ("one SELECT, at most 1 join", "one SELECT, 2 or more joins", "nested")
FLAGS = {
    "W": r"^\s*WITH\b",
    "V": r"\bOVER\s*\(",
    "S": r"\b(UNION|INTERSECT|EXCEPT)\b",
    "G": r"\bGROUP\s+BY\b",
    "O": r"\bORDER\s+BY\b",
    "L": r"\bLIMIT\b",
    "D": r"\bDISTINCT\b",
    "C": r"\b(CASE|IIF)\b",
}
CLOCK = r"'now'|\bCURRENT_(DATE|TIME|TIMESTAMP)\b|\bRANDOM\s*\("
CLOCK_CALL = (
    r"\b(DATE|TIME|DATETIME|JULIANDAY|UNIXEPOCH)\s*\(\s*\)"
    r"|\bSTRFTIME\s*\(\s*[^,()]*\)"
)
CLAUSE_END = r"\b(WHERE|GROUP|ORDER|LIMIT|HAVING|WINDOW)\b"
SQL_TOKEN = re.compile(
    r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[^\]]*\]",
    re.S,
)


def word_count(text: str) -> int:
    return len(text.split())


def band(text: str) -> str:
    words = word_count(text)
    if words <= 25:
        return BANDS[0]
    return BANDS[1] if words <= 60 else BANDS[2]


def mask_sql(sql: str, keep_length: bool = False) -> str:
    def replace(match: re.Match[str]) -> str:
        token = match.group(0)
        size = len(token) if keep_length else 1
        if token.startswith(("--", "/*")):
            return " " * size
        if token.startswith("'"):
            return "'" + " " * (len(token) - 2) + "'" if keep_length else "''"
        return "q" * size

    return SQL_TOKEN.sub(replace, sql).upper()


def from_tables(masked: str) -> int:
    found = re.search(r"\bFROM\b(.*?)(" + CLAUSE_END + r"|$)", masked, re.S)
    if not found:
        return 0
    clause = found.group(1)
    return 1 + len(re.findall(r"\bJOIN\b", clause)) + clause.count(",")


def shape(sql: str) -> str:
    masked = mask_sql(sql)
    selects = len(re.findall(r"\bSELECT\b", masked))
    if selects > 1 or re.search(FLAGS["W"], masked) or re.search(FLAGS["S"], masked):
        return SHAPES[2]
    return SHAPES[0] if from_tables(masked) <= 2 else SHAPES[1]


def flags(sql: str) -> str:
    masked = mask_sql(sql)
    found = [key for key, pattern in FLAGS.items() if re.search(pattern, masked, re.M)]
    if len(re.findall(r"\bSELECT\b", masked)) > 1:
        found.append("N")
    if re.search(CLOCK, sql, re.I) or re.search(CLOCK_CALL, masked):
        found.append("T")
    return "".join(found)


def normalise_question(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).lower()
    return " ".join(re.sub(r"[^0-9a-z]+", " ", folded).split())


def normalise_sql(sql: str) -> str:
    without_comments = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S)
    unquoted = re.sub(r"[`\"\[\]]", "", without_comments.lower())
    return " ".join(unquoted.split()).rstrip(";").strip()


def skeleton(sql: str) -> str:
    def literal(match: re.Match[str]) -> str:
        token = match.group(0)
        if token.startswith(("--", "/*")):
            return " "
        return "?" if token.startswith("'") else token

    text = SQL_TOKEN.sub(literal, sql)
    text = re.sub(r"\b\d+(\.\d+)?\b", "?", text)
    text = re.sub(r"\bAS\s+(\w+|\"[^\"]*\"|`[^`]*`)", " ", text, flags=re.I)
    text = re.sub(r"\b\w+\.(?=[\w`\"])", "", text)
    return " ".join(text.upper().split()).rstrip(";").strip()


def word_set(text: str) -> frozenset[str]:
    return frozenset(normalise_question(text).split())


def jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    if not left and not right:
        return 1.0
    return len(left & right) / len(left | right)
