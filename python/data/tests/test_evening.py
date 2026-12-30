import itertools
import json
from pathlib import Path
from typing import Any

import pytest
from bantam_data import __main__ as command
from bantam_data import evening

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def rows() -> list[dict[str, Any]]:
    loaded: list[dict[str, Any]] = json.loads(
        (ROOT / "testsets" / "manifest.json").read_text("utf-8")
    )["rows"]
    return loaded


def test_the_first_prompts_of_the_evening_render_to_their_pinned_hashes(
    data: Path, rows: list[dict[str, Any]]
) -> None:
    first = list(itertools.islice(evening.render(data, rows), 5))
    turns = evening.order(rows)[:5]
    assert [(p["part"], p["id"], p["hash"]) for p in first] == [
        (t.part, t.id, t.hash) for t in turns
    ]
    assert all(
        p["text"].endswith("<|start_of_role|>assistant<|end_of_role|>") for p in first
    )
    assert all(p["reference"] for p in first)


def test_a_prompt_that_does_not_match_the_manifest_stops_the_file(
    data: Path, rows: list[dict[str, Any]]
) -> None:
    first = evening.order(rows)[0]
    changed = [
        {**r, "prompt": "0" * 16} if (r["set"], r["id"]) == (first.set, first.id) else r
        for r in rows
    ]
    with pytest.raises(ValueError, match="does not match the manifest"):
        next(evening.render(data, changed))


def test_blocks_hold_sixty_four_questions_and_the_last_one_the_rest(
    rows: list[dict[str, Any]],
) -> None:
    turns = [t for t in evening.order(rows) if t.part == "known, no examples"]
    sizes = [sum(t.block == b for t in turns) for b in range(9)]
    assert sizes == [64] * 8 + [16]
    assert [t.position for t in turns] == list(range(528))


@pytest.mark.parametrize(
    ("flags", "name", "parts"),
    [
        ([], "evening-prompts.jsonl", evening.PARTS),
        (["--gate"], "gate-prompts.jsonl", evening.GATE),
    ],
)
def test_the_prompts_command_writes_the_gate_only_when_asked(
    data: Path,
    monkeypatch: pytest.MonkeyPatch,
    flags: list[str],
    name: str,
    parts: tuple[evening.Part, ...],
) -> None:
    asked: list[tuple[Path, tuple[evening.Part, ...]]] = []

    def noting(
        root: Path, rows: list[Any], out: Path, parts: tuple[evening.Part, ...]
    ) -> int:
        asked.append((out, parts))
        return len(evening.order(rows, parts))

    monkeypatch.setattr(evening, "write", noting)
    monkeypatch.setattr("sys.argv", ["bantam_data", "prompts", *flags])
    monkeypatch.chdir(ROOT)
    assert command.main() == 0
    assert asked == [(data / name, parts)]
