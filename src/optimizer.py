"""Portfolio Optimizer: find the best weights for a set of funds.

What lives here:
- annual_inputs()          -> mean returns and covariance matrix, per year
- portfolio_performance()  -> return, volatility and Sharpe for given weights
- monte_carlo()            -> many random portfolios (for a scatter plot)
- max_sharpe_portfolio()   -> exact best return-per-risk weights (SciPy)
- min_volatility_portfolio() -> exact lowest-risk weights (SciPy)
- compare_allocations()    -> a user's weights vs. the optimised ones

The maths, for weights w:
    expected return = w . mean_returns          (a weighted average)
    variance        = w^T . covariance . w
    volatility      = sqrt(variance)

Everything is based on PAST returns. The "optimal" weights are the ones that
would have worked best historically; they are not a forecast.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from src.data import DataError
from src.metrics import DEFAULT_RISK_FREE_RATE, TRADING_DAYS_PER_YEAR

DEFAULT_SIMULATIONS = 10_000
WEIGHT_SUM_TOLERANCE = 1e-6


@dataclass
class PortfolioPerformance:
    """Yearly return, volatility and Sharpe ratio of one set of weights."""

    weights: dict[str, float]
    expected_return: float
    volatility: float
    sharpe_ratio: float


# ---------------------------------------------------------------------------
# Inputs and basic maths
# ---------------------------------------------------------------------------
def annual_inputs(returns: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame]:
    """Annualised mean returns and covariance matrix from daily returns.

    Both are scaled by 252 trading days. (Volatility scales by sqrt(252), and
    variance is volatility squared, so variance scales by 252.)
    """
    if returns.shape[1] < 2:
        raise DataError("Need at least 2 funds to optimise a portfolio.")
    mean_returns = returns.mean() * TRADING_DAYS_PER_YEAR
    covariance = returns.cov() * TRADING_DAYS_PER_YEAR
    return mean_returns, covariance


def _performance_numbers(
    weights: np.ndarray, mean_returns: np.ndarray, covariance: np.ndarray, risk_free_rate: float
) -> tuple[float, float, float]:
    """Return, volatility and Sharpe ratio for one weight vector (arrays only)."""
    expected_return = float(weights @ mean_returns)
    volatility = float(np.sqrt(weights @ covariance @ weights))
    sharpe = (expected_return - risk_free_rate) / volatility
    return expected_return, volatility, sharpe


def portfolio_performance(
    weights: dict[str, float], returns: pd.DataFrame, risk_free_rate: float = DEFAULT_RISK_FREE_RATE
) -> PortfolioPerformance:
    """Return, volatility and Sharpe ratio for a given allocation.

    Args:
        weights: {fund name: weight as a decimal}; must cover the funds in
            `returns`, be >= 0 and sum to 1.
        returns: Daily returns, one column per fund.
        risk_free_rate: Yearly rate as a decimal.
    """
    _check_weights(weights, list(returns.columns))
    mean_returns, covariance = annual_inputs(returns)
    weight_vector = np.array([weights[fund] for fund in returns.columns])

    expected_return, volatility, sharpe = _performance_numbers(
        weight_vector, mean_returns.to_numpy(), covariance.to_numpy(), risk_free_rate
    )
    return PortfolioPerformance(
        weights={fund: float(weights[fund]) for fund in returns.columns},
        expected_return=expected_return,
        volatility=volatility,
        sharpe_ratio=sharpe,
    )


def _check_weights(weights: dict[str, float], fund_names: list[str]) -> None:
    """Weights must name exactly the selected funds, be >= 0 and sum to 1."""
    if set(weights) != set(fund_names):
        raise DataError("Enter a weight for each selected fund (and only those funds).")
    if any(weight < 0 for weight in weights.values()):
        raise DataError("Weights can't be negative (no short selling).")
    total = sum(weights.values())
    if abs(total - 1) > WEIGHT_SUM_TOLERANCE:
        raise DataError(f"Weights must add up to 100% (they add up to {total:.1%}).")


def _check_max_weight(max_weight: float, fund_count: int) -> None:
    """A cap per fund only works if the caps can add up to 100%."""
    if not 0 < max_weight <= 1:
        raise DataError("The maximum weight per fund must be between 0% and 100%.")
    if max_weight * fund_count < 1 - WEIGHT_SUM_TOLERANCE:
        minimum_cap = 1 / fund_count
        raise DataError(
            f"With {fund_count} funds, the maximum weight per fund must be at least "
            f"{minimum_cap:.0%}, otherwise the weights can't add up to 100%."
        )


# ---------------------------------------------------------------------------
# Monte Carlo simulation
# ---------------------------------------------------------------------------
def random_weights(fund_count: int, simulations: int, rng: np.random.Generator) -> np.ndarray:
    """Random weight vectors spread evenly over all possible allocations.

    A Dirichlet(1, ..., 1) draw gives non-negative weights that sum to 1, with
    every allocation equally likely. (Drawing rand() and dividing by the total
    is a common mistake: it crowds the samples around equal weights.)
    """
    return rng.dirichlet(np.ones(fund_count), size=simulations)


def monte_carlo(
    returns: pd.DataFrame,
    simulations: int = DEFAULT_SIMULATIONS,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
    max_weight: float = 1.0,
    seed: int = 42,
) -> pd.DataFrame:
    """Return, volatility and Sharpe ratio of many random portfolios.

    Portfolios with any weight above max_weight are dropped.

    Returns:
        DataFrame with one row per portfolio: expected_return, volatility,
        sharpe_ratio, then one weight column per fund.
    """
    fund_names = list(returns.columns)
    _check_max_weight(max_weight, len(fund_names))
    mean_returns, covariance = annual_inputs(returns)

    rng = np.random.default_rng(seed)
    weights = random_weights(len(fund_names), simulations, rng)
    weights = weights[weights.max(axis=1) <= max_weight + WEIGHT_SUM_TOLERANCE]
    if len(weights) == 0:
        raise DataError("No random portfolio met the maximum-weight limit; try a higher limit.")

    # Vectorised version of _performance_numbers() for every row at once.
    expected_returns = weights @ mean_returns.to_numpy()
    variances = np.einsum("ij,jk,ik->i", weights, covariance.to_numpy(), weights)
    volatilities = np.sqrt(variances)
    sharpe_ratios = (expected_returns - risk_free_rate) / volatilities

    results = pd.DataFrame(
        {"expected_return": expected_returns, "volatility": volatilities, "sharpe_ratio": sharpe_ratios}
    )
    weight_table = pd.DataFrame(weights, columns=fund_names)
    return pd.concat([results, weight_table], axis=1)


# ---------------------------------------------------------------------------
# Exact optimisation with SciPy
# ---------------------------------------------------------------------------
def _optimise(objective: Callable[[np.ndarray], float], returns: pd.DataFrame, max_weight: float, risk_free_rate: float) -> PortfolioPerformance:
    """Minimise `objective(weights)` with weights in [0, max_weight] summing to 1."""
    fund_names = list(returns.columns)
    fund_count = len(fund_names)
    _check_max_weight(max_weight, fund_count)

    starting_weights = np.full(fund_count, 1 / fund_count)  # equal weights
    bounds = [(0.0, max_weight)] * fund_count
    sum_to_one = {"type": "eq", "fun": lambda weights: weights.sum() - 1}

    result = minimize(objective, starting_weights, method="SLSQP", bounds=bounds, constraints=[sum_to_one])
    if not result.success:
        raise DataError(f"The optimiser could not find a solution ({result.message}).")

    # Clean tiny rounding noise (e.g. -1e-17) so weights are exactly >= 0 and sum to 1.
    weights = np.clip(result.x, 0, None)
    weights[weights < 1e-6] = 0.0
    weights = weights / weights.sum()
    return portfolio_performance(dict(zip(fund_names, weights)), returns, risk_free_rate)


def max_sharpe_portfolio(
    returns: pd.DataFrame, risk_free_rate: float = DEFAULT_RISK_FREE_RATE, max_weight: float = 1.0
) -> PortfolioPerformance:
    """The weights with the highest Sharpe ratio (minimise -Sharpe)."""
    mean_returns, covariance = annual_inputs(returns)
    means = mean_returns.to_numpy()
    cov = covariance.to_numpy()

    def negative_sharpe(weights: np.ndarray) -> float:
        """Minimising the negative Sharpe ratio maximises the Sharpe ratio."""
        _, _, sharpe = _performance_numbers(weights, means, cov, risk_free_rate)
        return -sharpe

    return _optimise(negative_sharpe, returns, max_weight, risk_free_rate)


def min_volatility_portfolio(
    returns: pd.DataFrame, risk_free_rate: float = DEFAULT_RISK_FREE_RATE, max_weight: float = 1.0
) -> PortfolioPerformance:
    """The weights with the lowest volatility."""
    _, covariance = annual_inputs(returns)
    cov = covariance.to_numpy()

    def volatility(weights: np.ndarray) -> float:
        """Annualised portfolio volatility: sqrt(w' * cov * w)."""
        return float(np.sqrt(weights @ cov @ weights))

    return _optimise(volatility, returns, max_weight, risk_free_rate)


# ---------------------------------------------------------------------------
# Comparing with the user's own allocation
# ---------------------------------------------------------------------------
def compare_allocations(
    current_weights: dict[str, float],
    returns: pd.DataFrame,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
    max_weight: float = 1.0,
) -> pd.DataFrame:
    """The user's allocation next to the max-Sharpe and min-volatility ones.

    Returns:
        DataFrame with rows "Current", "Max Sharpe", "Min Volatility" and
        columns expected_return, volatility, sharpe_ratio, then one weight
        column per fund.
    """
    portfolios = {
        "Current": portfolio_performance(current_weights, returns, risk_free_rate),
        "Max Sharpe": max_sharpe_portfolio(returns, risk_free_rate, max_weight),
        "Min Volatility": min_volatility_portfolio(returns, risk_free_rate, max_weight),
    }

    rows = {}
    for name, performance in portfolios.items():
        rows[name] = {
            "expected_return": performance.expected_return,
            "volatility": performance.volatility,
            "sharpe_ratio": performance.sharpe_ratio,
            **performance.weights,
        }
    return pd.DataFrame.from_dict(rows, orient="index")
