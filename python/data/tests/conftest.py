from pathlib import Path

import pytest
from bantam_data import fetch


@pytest.fixture(scope="session")
def data() -> Path:
    root = fetch.data_root()
    fetch.fetch_small(root)
    return root
