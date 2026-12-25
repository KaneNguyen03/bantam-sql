import subprocess
import sys
from pathlib import Path

import pytest
from no_comments import find_forbidden, main

rejected = {
    "narration": "total = 1  # add one\n",
    "banner": "# ===== helpers =====\ntotal = 1\n",
    "commented-out code": "# total = 2\ntotal = 1\n",
    "unjustified noqa": "import os  # noqa: F401\n",
    "unjustified type ignore": "total: int = 'one'  # type: ignore[assignment]\n",
    "blanket noqa with reason": "import os  # noqa  # reason\n",
    "narration with an unlisted link": "# see https://example.com/post\ntotal = 1\n",
    "commented-out url": "# api = 'https://example.com/v1'\ntotal = 1\n",
    "module docstring": '"""Totals."""\ntotal = 1\n',
    "private function docstring": (
        'def _add(n: int) -> int:\n    """Add."""\n    return n\n'
    ),
    "nested function docstring": (
        "def add(n: int) -> int:\n"
        "    def inner() -> int:\n"
        '        """Inner."""\n'
        "        return n\n"
        "    return inner()\n"
    ),
    "dunder method docstring": (
        'class Total:\n    def __init__(self) -> None:\n        """Make."""\n'
    ),
    "string in a function body": (
        "def add(n: int) -> int:\n    n += 1\n    '''explain'''\n    return n\n"
    ),
    "shebang after line one": "total = 1\n#!/usr/bin/env python\n",
    "public method docstring": (
        "class Total:\n"
        "    def add(self, n: int) -> int:\n"
        '        """Add a count."""\n'
        "        return n\n"
    ),
    "documentation host without a page": (
        "# slow, rewrite later https://docs.python.org/\ntotal = 1\n"
    ),
    "listed host inside an unlisted URL": (
        "# see https://example.com/?u=https://docs.python.org/3/\ntotal = 1\n"
    ),
    "listed host not at a token start": (
        "# see(https://docs.python.org/3/library/)\ntotal = 1\n"
    ),
    "another repository's issue": (
        "# TODO fix later https://github.com/someone/else/issues/1\ntotal = 1\n"
    ),
    "licence after code": "total = 1\n# Copyright 2026 Kane Nguyen\n",
    "Copyright as a word": "# Copyright aside, this loop is slow\ntotal = 1\n",
    "f-string used as a comment": 'total = 1\nf"narration {total}"\n',
    "bytes used as a comment": 'b"narration"\ntotal = 1\n',
    "f-string in a function body": (
        'def add(n: int) -> int:\n    f"narration {n}"\n    return n\n'
    ),
}

rejected_even_with_a_link = {
    "type ignore with a link": (
        "total: int = 'one'  # type: ignore[assignment] https://mypy.readthedocs.io/en/stable/\n"
    ),
    "blanket type ignore": (
        "total: int = 'one'  # type: ignore  # https://mypy.readthedocs.io/en/stable/\n"
    ),
    "type ignore in upper case": (
        "total: int = 'one'  # TYPE: IGNORE[assignment]  # the vendor stub is wrong\n"
    ),
    "noqa with a link": "import os  # noqa: F401 https://docs.astral.sh/ruff/linter/\n",
    "noqa in upper case": "import os  # NOQA: F401  # re-exported for the test\n",
    "file-level ruff noqa": (
        "# ruff: noqa: F401  # https://docs.astral.sh/ruff/linter/\nimport os\n"
    ),
    "ruff noqa in mixed case": "# Ruff: NoQA  # https://docs.astral.sh/ruff/linter/\n",
    "fmt off": "# fmt: off  # https://docs.astral.sh/ruff/formatter/\ntotal = 1\n",
    "fmt skip": "total = 1  # fmt: skip  # https://docs.astral.sh/ruff/formatter/\n",
    "mypy inline config": (
        "# mypy: ignore-errors  # https://mypy.readthedocs.io/en/stable/inline_config.html\n"
        "total = 1\n"
    ),
    "mypy in upper case": "# MYPY: ignore-errors\ntotal = 1\n",
    "coverage pragma": "total = 1  # pragma: no cover  # https://docs.python.org/3/\n",
    "pragma inside narration": (
        "# this needs a noqa, see https://docs.astral.sh/ruff/linter/\ntotal = 1\n"
    ),
    "copyright with narration": "# Copyright 2026 the retry below waits\ntotal = 1\n",
    "copyright of another holder": "# Copyright 2026 Someone Else\ntotal = 1\n",
    "SPDX narration": "# SPDX-License-Identifier: retries-three-times\ntotal = 1\n",
    "copyright with an allowed link": (
        "# Copyright 2026 Kane Nguyen https://docs.python.org/3/\ntotal = 1\n"
    ),
    "RFC Editor page that is not an RFC": (
        "# see https://www.rfc-editor.org/about/\ntotal = 1\n"
    ),
    "issue link whose fragment is prose": (
        "# https://github.com/KaneNguyen03/bantam-sql/issues/1#slow-loop\ntotal = 1\n"
    ),
}

accepted_forms = {
    "range suppression": (
        "# ruff: disable[F401]  # re-exported\nimport os\n# ruff: enable[F401]\n"
    ),
    "noqa with two codes": "import os, sys  # noqa: E401, F401  # re-exported\n",
    "RFC section link": (
        "# Reserved: https://datatracker.ietf.org/doc/html/rfc2606#section-3\n"
        "domain = 'example.com'\n"
    ),
    "copyright with a range of years": (
        "# Copyright (c) 2025-2026 Kane Nguyen\ntotal = 1\n"
    ),
}

accepted = {
    "licence header": "# SPDX-License-Identifier: MIT\ntotal = 1\n",
    "copyright header": "# Copyright 2026 Kane Nguyen\ntotal = 1\n",
    "documentation link": (
        "# SQLite counts from 1: https://docs.python.org/3/library/sqlite3.html\n"
        "first = 1\n"
    ),
    "issue link": (
        "# Tracked in https://github.com/KaneNguyen03/bantam-sql/issues/1\ntotal = 1\n"
    ),
    "rfc link": (
        "# Status codes follow https://www.rfc-editor.org/rfc/rfc9110\nok = 200\n"
    ),
    "justified noqa": "import os  # noqa: F401  # re-exported for the test\n",
    "justified type ignore": (
        "total: int = 'one'  # type: ignore[assignment]  # the vendor stub is wrong\n"
    ),
    "justified ruff ignore": "import os  # ruff: ignore[F401]  # re-exported\n",
    "shebang": "#!/usr/bin/env python\ntotal = 1\n",
    "public function docstring": (
        'def add(n: int) -> int:\n    """Add one."""\n    return n\n'
    ),
    "public class docstring": 'class Total:\n    """A running total."""\n',
    "licence after a shebang": (
        "#!/usr/bin/env python\n# SPDX-License-Identifier: MIT\ntotal = 1\n"
    ),
    "hash inside a string": "pattern = '# not a comment'\n",
    "string expression assigned": "text = 'one'\n",
}


@pytest.mark.parametrize("source", rejected.values(), ids=rejected.keys())
def test_rejects(source: str) -> None:
    assert find_forbidden(source, "module.py") != []


@pytest.mark.parametrize("source", accepted.values(), ids=accepted.keys())
def test_accepts(source: str) -> None:
    assert find_forbidden(source, "module.py") == []


@pytest.mark.parametrize(
    "source",
    rejected_even_with_a_link.values(),
    ids=rejected_even_with_a_link.keys(),
)
def test_rejects_pragmas_and_licences_whatever_link_they_carry(source: str) -> None:
    assert find_forbidden(source, "module.py") != []


@pytest.mark.parametrize("source", accepted_forms.values(), ids=accepted_forms.keys())
def test_accepts_the_exact_forms(source: str) -> None:
    assert find_forbidden(source, "module.py") == []


def test_ruff_reads_every_tracked_python_file() -> None:
    listing = subprocess.run(
        ["git", "ls-files", "-z", "--", "*.py", "*.pyi"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    tracked = {name for name in listing.split("\0") if name}
    shown = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--show-files"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    root = Path.cwd().resolve()
    read = {
        Path(line).resolve().relative_to(root).as_posix()
        for line in shown.splitlines()
        if line
    }

    assert "tools/no_comments.py" in tracked
    assert sorted(tracked - read) == []


def test_rejects_public_docstrings_in_test_modules() -> None:
    source = 'def test_adds() -> None:\n    """Adds."""\n'
    assert find_forbidden(source, "test_total.py") == [(2, 4)]


def test_reports_each_planted_comment_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    planted = tmp_path / "planted.py"
    planted.write_text("total = 1\n# add one\n", encoding="utf-8")

    assert main([str(planted)]) == 1
    assert capsys.readouterr().out.startswith(f"{planted}:2:1: Remove this comment")


def test_passes_a_clean_file(tmp_path: Path) -> None:
    clean = tmp_path / "clean.py"
    clean.write_text("total = 1\n", encoding="utf-8")

    assert main([str(clean)]) == 0


markup_rejected = {
    "page.html": "<!doctype html>\n<!-- narration -->\n<p>x</p>\n",
    "style.css": "body {\n  margin: 0;\n}\n/* narration */\n",
    "late-licence.css": "body {\n  margin: 0;\n}\n/* Copyright 2026 Kane Nguyen */\n",
}

markup_accepted = {
    "page.html": "<!-- SPDX-License-Identifier: MIT -->\n<!doctype html>\n<p>x</p>\n",
    "style.css": "/* Copyright 2026 Kane Nguyen */\nbody {\n  margin: 0;\n}\n",
    "linked.css": (
        "/* Safari needs the prefix: https://developer.mozilla.org/docs/Web/CSS/x */\n"
        "body {\n  margin: 0;\n}\n"
    ),
    "string.css": 'a::after {\n  content: "/* not a comment */";\n}\n',
}


@pytest.mark.parametrize(
    ("filename", "source"), markup_rejected.items(), ids=markup_rejected.keys()
)
def test_rejects_markup_comments(filename: str, source: str) -> None:
    assert find_forbidden(source, filename) != []


@pytest.mark.parametrize(
    ("filename", "source"), markup_accepted.items(), ids=markup_accepted.keys()
)
def test_accepts_markup_comments(filename: str, source: str) -> None:
    assert find_forbidden(source, filename) == []


def test_checks_stubs_markup_and_refuses_notebooks_in_the_repository(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    for name, source in {
        "stub.pyi": "# narration\ntotal: int\n",
        "page.html": "<!-- narration -->\n",
        "style.css": "/* narration */\n",
        "notes.ipynb": "{}\n",
    }.items():
        (tmp_path / name).write_text(source, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert main([]) == 1
    reported = {line.split(":")[0] for line in capsys.readouterr().out.splitlines()}
    assert reported == {"stub.pyi", "page.html", "style.css", "notes.ipynb"}
