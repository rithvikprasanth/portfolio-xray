"""Risk/return metrics for funds and portfolios.

What lives here:
- cagr()                     -> compound annual growth rate
- annualized_mean_return()   -> average daily return scaled to a year
- annualized_volatility()    -> how much returns swing, scaled to a year
- sharpe_ratio()             -> return earned per unit of risk
- max_drawdown()             -> worst fall from a peak, with dates
- fund_metrics()             -> all of the above for every fund
- correlation_matrix()       -> how closely funds move together
- portfolio_returns()        -> daily returns of a weighted mix of funds
- METRIC_EXPLANATIONS        -> one-line descriptions for the UI

All functions take DAILY RETURNS as decimals (0.01 = 1%), as produced by
data.get_aligned_returns(). Never pass NAVs (prices) here.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.data import DataError

TRADING_DAYS_PER_YEAR = 252
DAYS_PER_YEAR = 365.25
DEFAULT_RISK_FREE_RATE = 0.065  # 6.5% a year, roughly an Indian government bond
WEIGHT_SUM_TOLERANCE = 1e-6

METRIC_EXPLANATIONS = {
    "cagr": "The steady yearly growth rate that would turn the starting value into the final value.",
    "annualized_return": "The average daily return scaled to a year; used for the Sharpe ratio and the optimiser.",
    "annualized_volatility": "How much returns swing around their average in a year; higher means a bumpier ride.",
    "sharpe_ratio": "Return above the risk-free rate for each unit of volatility; higher means better reward for the risk taken.",
    "max_drawdown": "The largest fall from a previous high; the worst loss an investor could have been sitting on.",
    "correlation": "How closely two funds' daily returns move together, from -1 (opposite) to +1 (in lockstep).",
}


# ---------------------------------------------------------------------------
# Single-series metrics
# ---------------------------------------------------------------------------
def _check_returns(returns: pd.Series) -> None:
    """Basic sanity checks so metrics fail with a clear message."""
    if len(returns) < 2:
        raise DataError("Need at least 2 daily returns to calculate metrics.")
    if returns.isna().any():
        raise DataError("Returns contain missing values; align the funds first.")


def growth_of_one_rupee(returns: pd.Series) -> pd.Series:
    """Value over time of 1 rupee invested at the start (compounded daily).

    Example: returns +10%, -5%, +20% -> 1.10, 1.045, 1.254
    """
    return (1 + returns).cumprod()


def _years_covered(returns: pd.Series) -> float:
    """Length of the period in years, from the dates (not the row count)."""
    days = (returns.index[-1] - returns.index[0]).days
    return days / DAYS_PER_YEAR


def cagr(returns: pd.Series) -> float:
    """Compound annual growth rate.

    CAGR = final value ^ (1 / years) - 1, starting from 1 rupee.

    Example: 1 rupee grows to 1.254 over 2 years -> 1.254 ** 0.5 - 1 = 12.0%
    """
    _check_returns(returns)
    years = _years_covered(returns)
    if years <= 0:
        raise DataError("The returns cover less than a day, so CAGR is undefined.")

    final_value = growth_of_one_rupee(returns).iloc[-1]
    return float(final_value ** (1 / years) - 1)


def annualized_mean_return(returns: pd.Series) -> float:
    """Average daily return x 252.

    Unlike CAGR, this adds up across funds: a portfolio's mean return is the
    weighted sum of its funds' mean returns. That's why the Sharpe ratio and
    the optimiser use it.
    """
    _check_returns(returns)
    return float(returns.mean() * TRADING_DAYS_PER_YEAR)


def annualized_volatility(returns: pd.Series) -> float:
    """Standard deviation of daily returns x sqrt(252).

    Spread grows with the square root of time when daily moves are independent,
    so 1% daily volatility is about 1% x 15.87 = 15.9% a year.
    """
    _check_returns(returns)
    return float(returns.std() * np.sqrt(TRADING_DAYS_PER_YEAR))


def sharpe_ratio(returns: pd.Series, risk_free_rate: float = DEFAULT_RISK_FREE_RATE) -> float:
    """(Annualised mean return - risk-free rate) / annualised volatility.

    Args:
        returns: Daily returns as decimals.
        risk_free_rate: Yearly rate as a decimal (0.065 = 6.5%).
    """
    volatility = annualized_volatility(returns)
    if volatility == 0:
        raise DataError("Volatility is zero, so the Sharpe ratio is undefined.")

    excess_return = annualized_mean_return(returns) - risk_free_rate
    return float(excess_return / volatility)


@dataclass
class DrawdownResult:
    """The worst peak-to-bottom fall in a return series."""

    max_drawdown: float  # negative decimal, e.g. -0.35 = a 35% fall
    peak_date: pd.Timestamp  # when the high before the fall was reached
    trough_date: pd.Timestamp  # the bottom of the fall


def drawdown_series(returns: pd.Series) -> pd.Series:
    """How far below its previous high the investment is on each day (<= 0)."""
    value = growth_of_one_rupee(returns)
    highest_so_far = value.cummax()
    return value / highest_so_far - 1


def max_drawdown(returns: pd.Series) -> DrawdownResult:
    """The largest fall from a previous high.

    Example: value 1.10 -> 1.045 -> 1.254: the high is 1.10, the low after
    it is 1.045, so the max drawdown is 1.045 / 1.10 - 1 = -5%.
    """
    _check_returns(returns)
    drawdowns = drawdown_series(returns)

    trough_date = drawdowns.idxmin()
    value = growth_of_one_rupee(returns)
    peak_date = value.loc[:trough_date].idxmax()

    return DrawdownResult(
        max_drawdown=float(drawdowns.min()),
        peak_date=peak_date,
        trough_date=trough_date,
    )


# ---------------------------------------------------------------------------
# Several funds
# ---------------------------------------------------------------------------
def fund_metrics(returns: pd.DataFrame, risk_free_rate: float = DEFAULT_RISK_FREE_RATE) -> pd.DataFrame:
    """All metrics for every fund (one row per fund).

    Args:
        returns: Daily returns, one column per fund (aligned dates).
        risk_free_rate: Yearly rate as a decimal.

    Returns:
        DataFrame with columns cagr, annualized_return, annualized_volatility,
        sharpe_ratio, max_drawdown, drawdown_peak_date, drawdown_trough_date.
    """
    rows = {}
    for fund in returns.columns:
        fund_returns = returns[fund]
        drawdown = max_drawdown(fund_returns)
        rows[fund] = {
            "cagr": cagr(fund_returns),
            "annualized_return": annualized_mean_return(fund_returns),
            "annualized_volatility": annualized_volatility(fund_returns),
            "sharpe_ratio": sharpe_ratio(fund_returns, risk_free_rate),
            "max_drawdown": drawdown.max_drawdown,
            "drawdown_peak_date": drawdown.peak_date,
            "drawdown_trough_date": drawdown.trough_date,
        }
    return pd.DataFrame.from_dict(rows, orient="index")


def correlation_matrix(returns: pd.DataFrame) -> pd.DataFrame:
    """Pearson correlation of daily returns between every pair of funds."""
    if returns.shape[1] < 2:
        raise DataError("Need at least 2 funds to calculate correlations.")
    return returns.corr()


def portfolio_returns(returns: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    """Daily returns of a portfolio holding the funds in fixed proportions.

    portfolio return each day = sum of (weight x that fund's return).
    This assumes the portfolio is rebalanced back to the target weights every
    day, the standard simplification for this kind of analysis.

    Args:
        returns: Daily returns, one column per fund.
        weights: {fund name: weight as a decimal}; must be >= 0 and sum to 1.
    """
    unknown = [fund for fund in weights if fund not in returns.columns]
    if unknown:
        raise DataError(f"No return data for: {unknown}")
    if any(weight < 0 for weight in weights.values()):
        raise DataError("Weights can't be negative (no short selling).")
    total = sum(weights.values())
    if abs(total - 1) > WEIGHT_SUM_TOLERANCE:
        raise DataError(f"Weights must add up to 100% (they add up to {total:.1%}).")

    weight_vector = pd.Series(weights)
    combined = returns[weight_vector.index] @ weight_vector
    combined.name = "Portfolio"
    return combined
