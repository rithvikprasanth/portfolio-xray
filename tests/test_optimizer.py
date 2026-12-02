"""Tests for src/optimizer.py."""

import numpy as np
import pytest

from src import metrics, optimizer
from src.data import DataError


def test_two_fund_example_by_hand():
    # Fund A: 12% return, 20% vol. Fund B: 8% return, 10% vol. Correlation 0.2. 50/50.
    weights = np.array([0.5, 0.5])
    means = np.array([0.12, 0.08])
    covariance = np.array([[0.04, 0.004], [0.004, 0.01]])
    expected_return, volatility, sharpe = optimizer._performance_numbers(weights, means, covariance, 0.065)
    assert expected_return == pytest.approx(0.10)
    assert volatility == pytest.approx(np.sqrt(0.0145))
    assert sharpe == pytest.approx((0.10 - 0.065) / np.sqrt(0.0145))


def test_portfolio_performance_matches_metrics_module(random_returns):
    weights = {"Low": 0.2, "Steady": 0.5, "High": 0.3}
    performance = optimizer.portfolio_performance(weights, random_returns)
    combined = metrics.portfolio_returns(random_returns, weights)
    assert performance.volatility == pytest.approx(metrics.annualized_volatility(combined))
    assert performance.sharpe_ratio == pytest.approx(metrics.sharpe_ratio(combined))


def test_random_weights_are_valid():
    weights = optimizer.random_weights(4, 500, np.random.default_rng(0))
    assert (weights >= 0).all()
    assert np.allclose(weights.sum(axis=1), 1)


def test_exact_optimiser_beats_monte_carlo(random_returns):
    simulated = optimizer.monte_carlo(random_returns, simulations=5000)
    best = optimizer.max_sharpe_portfolio(random_returns)
    lowest = optimizer.min_volatility_portfolio(random_returns)
    assert best.sharpe_ratio >= simulated["sharpe_ratio"].max() - 1e-9
    assert lowest.volatility <= simulated["volatility"].min() + 1e-9


def test_optimised_weights_respect_constraints(random_returns):
    result = optimizer.max_sharpe_portfolio(random_returns, max_weight=0.4)
    weights = np.array(list(result.weights.values()))
    assert weights.sum() == pytest.approx(1.0)
    assert (weights >= 0).all()
    assert (weights <= 0.4 + 1e-6).all()


def test_monte_carlo_respects_cap(random_returns):
    simulated = optimizer.monte_carlo(random_returns, simulations=3000, max_weight=0.5)
    assert simulated[["Low", "Steady", "High"]].to_numpy().max() <= 0.5 + 1e-6


def test_impossible_cap_raises(random_returns):
    with pytest.raises(DataError):
        optimizer.max_sharpe_portfolio(random_returns, max_weight=0.3)  # 3 x 30% < 100%


def test_compare_allocations_rows(random_returns):
    table = optimizer.compare_allocations({"Low": 0.4, "Steady": 0.4, "High": 0.2}, random_returns)
    assert list(table.index) == ["Current", "Max Sharpe", "Min Volatility"]
    assert table.loc["Max Sharpe", "sharpe_ratio"] >= table.loc["Current", "sharpe_ratio"] - 1e-9
