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


def find_forbidden(source: str, filename: str) -> list[tuple[int, int]]:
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


def python_files_in_repository() -> list[Path]:
    listing = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [
        Path(name)
        for name in listing.split("\0")
        if name.endswith(".py") and Path(name).is_file()
    ]


def main(arguments: list[str]) -> int:
    paths = [Path(argument) for argument in arguments] or python_files_in_repository()
    findings = [
        f"{path}:{line}:{column + 1}: {MESSAGE}"
        for path in paths
        for line, column in find_forbidden(path.read_text(encoding="utf-8"), str(path))
    ]
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
