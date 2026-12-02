"""Shared test fixtures: tiny, hand-checkable data sets."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Make "src" and "api" importable when pytest runs from the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def tiny_holdings() -> pd.DataFrame:
    """Fund A: X 40, Y 30, Z 10.  Fund B: X 20, Y 35, W 25.  Fund C: only V."""
    return pd.DataFrame(
        {
            "fund_name": ["A", "A", "A", "B", "B", "B", "C"],
            "stock_name": ["X", "Y", "Z", "X", "Y", "W", "V"],
            "weight_pct": [40, 30, 10, 20, 35, 25, 50],
        }
    )


@pytest.fixture
def three_day_returns() -> pd.Series:
    """+10%, -5%, +20%: 1 rupee becomes 1.10, 1.045, 1.254."""
    dates = pd.to_datetime(["2022-01-01", "2023-01-01", "2024-01-01"])
    return pd.Series([0.10, -0.05, 0.20], index=dates)


@pytest.fixture
def random_returns() -> pd.DataFrame:
    """Three funds of synthetic daily returns (fixed seed, about 4 years)."""
    rng = np.random.default_rng(7)
    dates = pd.bdate_range("2020-01-01", periods=1000)
    means = [0.0006, 0.0004, 0.0008]
    stds = [0.010, 0.006, 0.014]
    data = {name: rng.normal(mean, std, len(dates)) for name, mean, std in zip(["Low", "Steady", "High"], means, stds)}
    return pd.DataFrame(data, index=dates)
