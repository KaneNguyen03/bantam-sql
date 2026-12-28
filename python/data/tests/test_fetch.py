import hashlib
from pathlib import Path

import pytest
from bantam_data import fetch
from bantam_data.sources import File, Seed

GOOD = b"the pinned bytes\n"
SEED = Seed(
    "toxicology", "harbor-minidev1024-r1-toxicology-4df4094208e0-1e876b3a", "", None
)


def pin(tmp_path: Path, served: bytes, name: str = "set.json") -> File:
    source = tmp_path / "served" / name
    source.parent.mkdir(exist_ok=True)
    source.write_bytes(served)
    return File(name, source.as_uri(), hashlib.sha256(GOOD).hexdigest(), len(GOOD))


def test_a_file_with_its_pinned_bytes_is_kept(tmp_path: Path) -> None:
    path = fetch.fetch_file(pin(tmp_path, GOOD), tmp_path / "data")
    assert path.read_bytes() == GOOD


def test_a_set_served_under_the_same_name_with_other_content_is_refused(
    tmp_path: Path,
) -> None:
    with pytest.raises(fetch.FetchError, match="SHA-256"):
        fetch.fetch_file(
            pin(tmp_path, GOOD.replace(b"pinned", b"PINNED")), tmp_path / "data"
        )


def test_a_cached_file_with_other_content_is_refused_not_fetched_again(
    tmp_path: Path,
) -> None:
    cached = tmp_path / "data" / "set.json"
    cached.parent.mkdir()
    cached.write_bytes(GOOD + b"x")
    with pytest.raises(fetch.FetchError, match="bytes"):
        fetch.fetch_file(pin(tmp_path, GOOD), tmp_path / "data")
    assert cached.read_bytes() == GOOD + b"x"


def test_a_database_of_another_version_is_refused() -> None:
    with pytest.raises(fetch.FetchError, match="pinned"):
        fetch.verify("a" * 64, "b" * 64, "formula_1", discover=False)
    with pytest.raises(fetch.FetchError, match="no SHA-256 pinned"):
        fetch.verify("a" * 64, None, "formula_1", discover=False)
    fetch.verify("a" * 64, None, "formula_1", discover=True)


def test_a_seed_must_match_the_digest_its_image_tag_names() -> None:
    fetch.check_seed(SEED, "4df4094208e0" + "0" * 52, discover=True)
    with pytest.raises(fetch.FetchError, match="tag"):
        fetch.check_seed(SEED, "4df4094208e1" + "0" * 52, discover=True)
