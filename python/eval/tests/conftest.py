import json
import sqlite3
import types
from pathlib import Path
from typing import Any

import pytest
from bantam_data.fetch import data_root
from bantam_eval import official
from bantam_eval.execute import Limits

FIXTURES = Path(__file__).parent / "fixtures"
LIMITS = Limits(steps=2_000_000, rows=1_000, wall=60.0)
SCHEMA = """
CREATE TABLE team (id INTEGER PRIMARY KEY, name TEXT, city TEXT, score INTEGER,
                   ratio REAL, founded TEXT);
INSERT INTO team VALUES
  (1, 'Ants', 'Hanoi', 10, 0.5, '2001-01-01'),
  (2, 'Bees', 'Hue', 10, 0.25, '1999-05-05'),
  (3, 'Cats', NULL, 7, NULL, '2010-10-10'),
  (4, 'Dogs', 'Hanoi', 3, 1.0 / 3, '2005-03-03'),
  (5, 'Eels', '', 7, 0.1, '2020-02-02');
CREATE TABLE player (id INTEGER PRIMARY KEY, team_id INTEGER, name TEXT, height REAL);
INSERT INTO player VALUES
  (1, 1, 'An', 1.8), (2, 1, 'Binh', 1.75), (3, 2, 'Chi', 1.6), (4, 3, 'Dung', NULL),
  (5, 4, 'An', 1.9);
"""


@pytest.fixture(scope="session")
def database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("made") / "made.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    connection.commit()
    connection.close()
    return path


@pytest.fixture(scope="session")
def cases() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((FIXTURES / "cases.json").read_text("utf-8"))
    return loaded


@pytest.fixture(scope="session")
def limits() -> Limits:
    return LIMITS


@pytest.fixture(scope="session")
def bird() -> dict[str, types.ModuleType]:
    return official.load(data_root())
