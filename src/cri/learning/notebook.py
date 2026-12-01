"""Helpers for the lesson notebooks (T11): run a query, check an answer, ask a hint.

``sql`` runs only single read-only queries, with the same filter as the checker, so
exploring in a notebook can never change the lesson data.
"""

from __future__ import annotations

import pandas as pd

from cri.learning.checker import _filter, check, hint
from cri.learning.datasets import connect_readonly, dataset_path

__all__ = ["check", "hint", "sql"]


def sql(query: str, dataset: str = "golden") -> pd.DataFrame:
    """Run one read-only query on a lesson dataset and return the result table."""
    refused = _filter(query)
    if refused:
        raise ValueError(refused[1])
    con = connect_readonly(dataset_path(dataset))
    try:
        return con.execute(query).df()
    finally:
        con.close()
