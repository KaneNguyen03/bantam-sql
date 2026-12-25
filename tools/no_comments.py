import ast
import io
import json
import re
import subprocess
import sys
import tokenize
from pathlib import Path
from typing import Any

MESSAGE = (
    "Remove this comment and let names, types and structure say it. "
    "AGENTS.md lists the comments that may stay."
)

NOTEBOOK_MESSAGE = (
    "Notebooks are refused in this repository. AGENTS.md rule 2 lists the checked "
    "file types."
)
UNREADABLE_MESSAGE = (
    "Cannot check this file: save it as UTF-8 without a byte order mark, "
    "with valid syntax."
)
checked_suffixes = (".py", ".pyi", ".html", ".css", ".ipynb")
list_keys = ("spdxIdentifiers", "copyrightHolders", "documentationHosts")
pattern_keys = ("repositoryLink", "rfcLink")


def read_kept_comments(value: object) -> dict[str, Any]:
    record: dict[str, Any] = value if isinstance(value, dict) else {}
    for key in list_keys:
        items = record.get(key)
        if not isinstance(items, list) or not all(
            isinstance(item, str) and item for item in items
        ):
            raise ValueError(
                f'tools/kept-comments.json: "{key}" must be a list of non-empty strings'
            )
    for key in pattern_keys:
        pattern = record.get(key)
        if not isinstance(pattern, str) or not pattern:
            raise ValueError(
                f'tools/kept-comments.json: "{key}" must be a non-empty pattern'
            )
    return record


kept_comments = read_kept_comments(
    json.loads(
        (Path(__file__).parent / "kept-comments.json").read_text(encoding="utf-8")
    )
)
documentation_hosts: set[str] = set(kept_comments["documentationHosts"])
spdx_identifiers: list[str] = kept_comments["spdxIdentifiers"]
copyright_holders: list[str] = kept_comments["copyrightHolders"]
link_to_this_repository = re.compile(kept_comments["repositoryLink"])
link_to_an_rfc = re.compile(kept_comments["rfcLink"])
link_on_host = re.compile(r"^https://([a-z0-9.-]+)/\S+$")
copyright_line = re.compile(r"^Copyright (?:\(c\) )?\d{4}(?:-\d{4})? (.+)$")
licence_start = re.compile(r"^(?:SPDX-License-Identifier|Copyright)")
python_pragma = re.compile(
    r"type\s*:|noqa|ruff\s*:|fmt\s*:|mypy\s*:|pragma\s*:|ty\s*:|pyrefly\s*:"
    r"|basedpyright\s*:|pyright\s*:|pylint\s*:|yapf\s*:|\w+\s*:\s*ignore",
    re.IGNORECASE,
)
rule_codes = r"[A-Z]+\d+(?:, [A-Z]+\d+)*"
allowed_pragma = re.compile(
    rf"^# (?:noqa: {rule_codes}|ruff: (?:ignore|disable)\[{rule_codes}\]"
    r"|type: ignore\[[a-z-]+(?:, [a-z-]+)*\])  # (?P<reason>\S.*)$"
    rf"|^# ruff: enable\[{rule_codes}\]$"
)
directive_in_reason = re.compile(r"#|\w:|noqa|nosec|pragma|pyre-", re.IGNORECASE)

html_comment = re.compile(r"<!--(?P<comment>.*?)-->", re.DOTALL)
css_string_or_comment = re.compile(
    r"""(?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|/\*(?P<comment>.*?)\*/""",
    re.DOTALL,
)

Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


def lines_of(text: str) -> list[str]:
    stripped = (re.sub(r"^[\s#*/]*", "", line).rstrip() for line in text.split("\n"))
    return [line for line in stripped if line]


def is_licence_line(line: str) -> bool:
    holder = copyright_line.match(line)
    return any(
        line == f"SPDX-License-Identifier: {spdx}" for spdx in spdx_identifiers
    ) or (holder is not None and holder.group(1) in copyright_holders)


def is_link_kept(token: str) -> bool:
    host = link_on_host.match(token)
    return (
        link_to_this_repository.match(token) is not None
        or link_to_an_rfc.match(token) is not None
        or (host is not None and host.group(1) in documentation_hosts)
    )


def is_kept_plain(text: str, leading: bool) -> bool:
    lines = lines_of(text)
    if lines and licence_start.match(lines[0]):
        return leading and all(is_licence_line(line) for line in lines)
    return any(is_link_kept(token) for token in text.split())


def is_kept_comment(text: str, start: tuple[int, int], leading: bool) -> bool:
    if start == (1, 0) and text.startswith("#!"):
        return True
    if python_pragma.search(text):
        allowed = allowed_pragma.match(text)
        reason = (allowed.group("reason") if allowed else None) or ""
        return (
            allowed is not None
            and not directive_in_reason.search(reason)
            and not python_pragma.search(reason)
        )
    return is_kept_plain(text, leading)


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
        elif not is_kept_plain(comment, leading):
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
    try:
        forbidden = find_forbidden(path.read_text(encoding="utf-8"), str(path))
    except (OSError, ValueError, SyntaxError, tokenize.TokenError) as error:
        return [f"{path}:1:1: {UNREADABLE_MESSAGE} {error}"]
    return [f"{path}:{line}:{column + 1}: {MESSAGE}" for line, column in forbidden]


def main(arguments: list[str]) -> int:
    paths = [Path(argument) for argument in arguments] or checked_files_in_repository()
    findings = [finding for path in paths for finding in findings_for(path)]
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
