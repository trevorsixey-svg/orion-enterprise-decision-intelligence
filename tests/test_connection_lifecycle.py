import sqlite3

import pytest

from orion.datasets import DatasetStore
from orion.governance import GovernanceStore
from orion.storage import DecisionStore


@pytest.mark.parametrize("store_type", [DecisionStore, DatasetStore, GovernanceStore])
def test_store_connection_context_closes_sqlite_connection(tmp_path, store_type):
    store = store_type(tmp_path / f"{store_type.__name__}.sqlite")

    with store._connect() as connection:
        assert connection.execute("SELECT 1").fetchone()[0] == 1

    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")
