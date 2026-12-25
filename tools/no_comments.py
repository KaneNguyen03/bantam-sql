import ast
import io
import json
import re
import subprocess
import sys
import tokenize
from pathlib import Path

MESSAGE = (
    "Remove this comment and let names, types and structure say it. "
    "AGENTS.md lists the comments that may stay."
)

NOTEBOOK_MESSAGE = (
    "Notebooks are refused in this repository. AGENTS.md rule 2 lists the checked "
    "file types."
)
checked_suffixes = (".py", ".pyi", ".html", ".css", ".ipynb")

kept_comments = json.loads(
    (Path(__file__).parent / "kept-comments.json").read_text(encoding="utf-8")
)
licence_patterns = [re.compile(pattern) for pattern in kept_comments["licencePatterns"]]
link_prefixes: list[str] = kept_comments["linkPrefixes"]
justified_suppression = re.compile(
    r"^#\s*(?:noqa:\s*[A-Z]+\d+(?:[\s,]+[A-Z]+\d+)*"
    r"|ruff:\s*(?:ignore|disable)\[[A-Z\d, ]+\]"
    r"|type:\s*ignore\[[\w, -]+\])"
    r"\s+#\s*\S"
)
range_suppression_end = re.compile(r"^#\s*ruff:\s*enable\[[A-Z\d, ]+\]\s*$")

html_comment = re.compile(r"<!--(?P<comment>.*?)-->", re.DOTALL)
css_string_or_comment = re.compile(
    r"""(?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|/\*(?P<comment>.*?)\*/""",
    re.DOTALL,
)

Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


def is_licence(text: str) -> bool:
    body = re.sub(r"^[\s#*!]+", "", text)
    return any(pattern.search(body) for pattern in licence_patterns)


def has_kept_link(text: str) -> bool:
    return any(
        token.startswith(prefix) and len(token) > len(prefix)
        for token in text.split()
        for prefix in link_prefixes
    )


def is_kept_comment(text: str, start: tuple[int, int], leading: bool) -> bool:
    is_shebang = start == (1, 0) and text.startswith("#!")
    is_suppression = justified_suppression.search(text) or range_suppression_end.search(
        text
    )
    return (
        is_shebang
        or (leading and is_licence(text))
        or has_kept_link(text)
        or is_suppression is not None
    )


def is_test_module(filename: str) -> bool:
    name = Path(filename).name
    return (
        name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"
    )


def docstring_of(node: Definition) -> ast.stmt | None:
    first = node.body[0]
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
        return first if isinstance(first.value.value, str) else None
    return None


def public_api_docstrings(tree: ast.Module) -> set[ast.stmt]:
    return {
        doc
        for node in tree.body
        if isinstance(node, Definition)
        and not node.name.startswith("_")
        and (doc := docstring_of(node)) is not None
    }


def position(source: str, offset: int) -> tuple[int, int]:
    line_start = source.rfind("\n", 0, offset) + 1
    return source.count("\n", 0, offset) + 1, offset - line_start


def find_forbidden_markup(
    source: str, pattern: re.Pattern[str]
) -> list[tuple[int, int]]:
    found = []
    leading = True
    previous_end = 0
    for match in pattern.finditer(source):
        comment = match.group("comment")
        leading = leading and not source[previous_end : match.start()].strip()
        previous_end = match.end()
        if comment is None:
            leading = False
        elif not ((leading and is_licence(comment)) or has_kept_link(comment)):
            found.append(position(source, match.start()))
    return found


def find_forbidden(source: str, filename: str) -> list[tuple[int, int]]:
    suffix = Path(filename).suffix
    if suffix == ".html":
        return find_forbidden_markup(source, html_comment)
    if suffix == ".css":
        return find_forbidden_markup(source, css_string_or_comment)
    tree = ast.parse(source, filename)
    allowed = set() if is_test_module(filename) else public_api_docstrings(tree)
    strings = [
        (node.lineno, node.col_offset)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and (
            isinstance(node.value, ast.JoinedStr)
            or (
                isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str | bytes)
            )
        )
        and node not in allowed
    ]
    comments = []
    leading = True
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            if not is_kept_comment(token.string, token.start, leading):
                comments.append(token.start)
        elif token.type not in (tokenize.NL, tokenize.NEWLINE):
            leading = False
    return sorted(strings + comments)


def checked_files_in_repository() -> list[Path]:
    listing = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [
        Path(name)
        for name in listing.split("\0")
        if name.endswith(checked_suffixes) and Path(name).is_file()
    ]


def findings_for(path: Path) -> list[str]:
    if path.suffix == ".ipynb":
        return [f"{path}:1:1: {NOTEBOOK_MESSAGE}"]
    source = path.read_text(encoding="utf-8")
    return [
        f"{path}:{line}:{column + 1}: {MESSAGE}"
        for line, column in find_forbidden(source, str(path))
    ]


def main(arguments: list[str]) -> int:
    paths = [Path(argument) for argument in arguments] or checked_files_in_repository()
    findings = [finding for path in paths for finding in findings_for(path)]
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
