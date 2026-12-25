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

documentation_hosts: list[str] = json.loads(
    (Path(__file__).parent / "documentation-hosts.json").read_text(encoding="utf-8")
)
documentation_link = re.compile(
    "https://(?:" + "|".join(map(re.escape, documentation_hosts)) + ")/"
)
issue_or_pull_request_link = re.compile(
    r"https://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/\d+"
)
rfc_link = re.compile(
    r"https://(?:www\.rfc-editor\.org/rfc/rfc|datatracker\.ietf\.org/doc/html/rfc)\d+"
)
licence_header = re.compile(r"^#\s*(?:SPDX-License-Identifier:|Copyright\b)")
justified_suppression = re.compile(
    r"^#\s*(?:noqa:\s*[A-Z]+\d+(?:[\s,]+[A-Z]+\d+)*"
    r"|ruff:\s*(?:ignore|disable)\[[A-Z\d, ]+\]"
    r"|type:\s*ignore\[[\w, -]+\])"
    r"\s+#\s*\S"
)
range_suppression_end = re.compile(r"^#\s*ruff:\s*enable\[[A-Z\d, ]+\]\s*$")

kept_comment_patterns = (
    licence_header,
    justified_suppression,
    range_suppression_end,
    documentation_link,
    issue_or_pull_request_link,
    rfc_link,
)

Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


def is_kept_comment(text: str, start: tuple[int, int]) -> bool:
    is_shebang = start == (1, 0) and text.startswith("#!")
    return is_shebang or any(pattern.search(text) for pattern in kept_comment_patterns)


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
    public: list[Definition] = []
    for node in tree.body:
        if isinstance(node, Definition) and not node.name.startswith("_"):
            public.append(node)
            if isinstance(node, ast.ClassDef):
                public.extend(
                    member
                    for member in node.body
                    if isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef)
                    and not member.name.startswith("_")
                )
    return {doc for node in public if (doc := docstring_of(node)) is not None}


def find_forbidden(source: str, filename: str) -> list[tuple[int, int]]:
    tree = ast.parse(source, filename)
    allowed = set() if is_test_module(filename) else public_api_docstrings(tree)
    strings = [
        (node.lineno, node.col_offset)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
        and node not in allowed
    ]
    comments = [
        token.start
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT
        and not is_kept_comment(token.string, token.start)
    ]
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
