"""Tests for src/metrics.py with small hand-calculated examples."""

import numpy as np
import pandas as pd
import pytest

from src import metrics
from src.data import DataError


def test_growth_of_one_rupee(three_day_returns):
    growth = metrics.growth_of_one_rupee(three_day_returns)
    assert list(growth.round(4)) == [1.10, 1.045, 1.254]


def test_cagr_uses_calendar_years(three_day_returns):
    # 1.254 over 730 days (2022-01-01 to 2024-01-01).
    years = 730 / 365.25
    assert metrics.cagr(three_day_returns) == pytest.approx(1.254 ** (1 / years) - 1)


def test_cagr_is_not_the_average_return():
    # +50% then -50% averages 0% but loses 25% of the money.
    returns = pd.Series([0.5, -0.5], index=pd.to_datetime(["2020-01-01", "2021-01-01"]))
    assert metrics.cagr(returns) < 0


def test_annualized_volatility_scales_by_sqrt_252():
    returns = pd.Series(np.tile([0.01, -0.01], 50), index=pd.bdate_range("2024-01-01", periods=100))
    assert metrics.annualized_volatility(returns) == pytest.approx(returns.std() * np.sqrt(252))


def test_sharpe_ratio_by_hand(random_returns):
    fund = random_returns["Low"]
    expected = (fund.mean() * 252 - 0.065) / (fund.std() * np.sqrt(252))
    assert metrics.sharpe_ratio(fund, 0.065) == pytest.approx(expected)


def test_max_drawdown_and_dates(three_day_returns):
    drawdown = metrics.max_drawdown(three_day_returns)
    # Peak 1.10, then 1.045: a 5% fall.
    assert drawdown.max_drawdown == pytest.approx(-0.05)
    assert drawdown.peak_date == pd.Timestamp("2022-01-01")
    assert drawdown.trough_date == pd.Timestamp("2023-01-01")


def test_fund_metrics_has_one_row_per_fund(random_returns):
    table = metrics.fund_metrics(random_returns)
    assert list(table.index) == list(random_returns.columns)
    assert {"cagr", "annualized_volatility", "sharpe_ratio", "max_drawdown"} <= set(table.columns)


def test_correlation_diagonal_is_one(random_returns):
    matrix = metrics.correlation_matrix(random_returns)
    assert np.allclose(np.diag(matrix), 1.0)


def test_portfolio_returns_are_weighted_sums(random_returns):
    weights = {"Low": 0.5, "Steady": 0.3, "High": 0.2}
    combined = metrics.portfolio_returns(random_returns, weights)
    expected = 0.5 * random_returns["Low"] + 0.3 * random_returns["Steady"] + 0.2 * random_returns["High"]
    assert np.allclose(combined, expected)


@pytest.mark.parametrize(
    "weights",
    [{"Low": 0.5, "Steady": 0.4}, {"Low": 1.2, "Steady": -0.2}, {"Missing": 1.0}],
)
def test_bad_portfolio_weights_raise(random_returns, weights):
    with pytest.raises(DataError):
        metrics.portfolio_returns(random_returns, weights)


def test_too_few_returns_raise():
    with pytest.raises(DataError):
        metrics.cagr(pd.Series([0.01], index=pd.to_datetime(["2024-01-01"])))
