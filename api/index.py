"""Portfolio X-Ray API: exposes the analysis in src/ as JSON endpoints.

Run locally:   uvicorn api.index:app --reload --port 8000
Interactive docs: http://localhost:8000/api/docs

On Vercel this file is deployed as a Python Function, and every request to
/api/... is handled by `app`.

The analysis endpoints are GET requests with the funds in the query string
(e.g. /api/overlap?funds=A&funds=B), so Vercel's CDN can cache the responses.
"""

import math
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

# Make "src" importable when this file is run as a Vercel Function.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import chatbot, data, metrics, optimizer, overlap  # noqa: E402
from src.data import DataError  # noqa: E402

# Locally, read LLM settings from .env (never committed). On Vercel, the same
# names come from the project's environment variables instead.
try:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass

MIN_FUNDS = 2
MAX_FUNDS = 6

# Responses depend only on the query and on daily NAV data, so the CDN may
# reuse them for 6 hours, and serve a stale copy for a day while refreshing.
CACHE_HEADERS = {"Cache-Control": "public, s-maxage=21600, stale-while-revalidate=86400"}

app = FastAPI(
    title="Portfolio X-Ray API",
    description="Mutual fund overlap, risk/return metrics and portfolio optimisation. Educational use only; not financial advice.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------
@app.exception_handler(DataError)
async def handle_data_error(request: Request, error: DataError) -> JSONResponse:
    """Expected problems (bad input, API down, too little history) -> 400 with a readable message.

    A missing chatbot API key is a server setup issue rather than bad input, so it gets 503.
    """
    status_code = 503 if isinstance(error, chatbot.ChatNotConfiguredError) else 400
    return JSONResponse(status_code=status_code, content={"detail": str(error)})


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    """Anything else -> 500 without leaking internals to the user."""
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side. Please try again."})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _fund_list() -> pd.DataFrame:
    """funds.csv, loaded once per server process."""
    return data.load_fund_list()


@lru_cache(maxsize=1)
def _holdings() -> pd.DataFrame:
    """holdings.csv, loaded once per server process."""
    return data.load_holdings()


def _check_selection(funds: list[str]) -> list[str]:
    """2 to 6 distinct funds that all exist in funds.csv."""
    if len(funds) != len(set(funds)):
        raise DataError("Each fund can only be selected once.")
    if not MIN_FUNDS <= len(funds) <= MAX_FUNDS:
        raise DataError(f"Select between {MIN_FUNDS} and {MAX_FUNDS} funds.")
    known = set(_fund_list()["fund_name"])
    unknown = [fund for fund in funds if fund not in known]
    if unknown:
        raise DataError(f"Unknown fund(s): {unknown}")
    return funds


def _parse_weights(funds: list[str], weights: list[float] | None) -> dict[str, float] | None:
    """Turn ?weights=40&weights=60 (percentages, same order as funds) into decimals."""
    if not weights:
        return None
    if len(weights) != len(funds):
        raise DataError("Enter one weight for each selected fund.")
    return {fund: weight / 100 for fund, weight in zip(funds, weights)}


def _clean(value: object) -> object:
    """Make a value JSON-safe: NaN/inf -> None, numpy numbers -> Python, dates -> ISO strings."""
    if isinstance(value, dict):
        return {str(key): _clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if hasattr(value, "item"):  # numpy scalar
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _frame_to_records(frame: pd.DataFrame, index_name: str) -> list[dict]:
    """DataFrame -> list of row dicts, with the index as a named field."""
    return _clean(frame.reset_index(names=index_name).to_dict(orient="records"))


def _matrix(frame: pd.DataFrame) -> list[list]:
    """Square DataFrame -> nested list (row order = column order = fund order)."""
    return _clean(frame.to_numpy().tolist())


def _json(content: dict) -> JSONResponse:
    """A JSON response the CDN is allowed to cache."""
    return JSONResponse(content=content, headers=CACHE_HEADERS)


FundsQuery = Query(..., description="2 to 6 fund names from /api/funds; repeat the parameter for each fund.")
RiskFreeQuery = Query(metrics.DEFAULT_RISK_FREE_RATE * 100, ge=0, le=20, description="Risk-free rate in % per year.")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    """Simple check that the API is running."""
    return {"status": "ok"}


@app.get("/api/funds")
def list_funds() -> JSONResponse:
    """The funds that can be analysed."""
    funds = _fund_list()
    with_holdings = set(_holdings()["fund_name"])
    records = [
        {
            "fund_name": row.fund_name,
            "category": row.category,
            "scheme_code": int(row.scheme_code),
            "has_holdings": row.fund_name in with_holdings,
        }
        for row in funds.itertuples()
    ]
    return _json({"funds": records, "holdings_are_sample_data": True})


@app.get("/api/overlap")
def get_overlap(funds: list[str] = FundsQuery) -> JSONResponse:
    """Pairwise overlap, heatmap matrices, shared stocks and (3+ funds) clustering."""
    funds = _check_selection(funds)
    holdings = _holdings()

    pairs = overlap.pairwise_overlap(holdings, funds)
    pair_records = []
    for row in pairs.itertuples():
        shared = overlap.common_stocks(holdings, row.fund_a, row.fund_b, top_n=10)
        pair_records.append(
            {
                "fund_a": row.fund_a,
                "fund_b": row.fund_b,
                "common_stocks": row.common_stocks,
                "jaccard_pct": row.jaccard_pct,
                "weighted_overlap_pct": row.weighted_overlap_pct,
                "verdict": overlap.overlap_verdict(row.fund_a, row.fund_b, row.weighted_overlap_pct),
                "top_common_stocks": shared.to_dict(orient="records"),
            }
        )

    clustering = None
    result = overlap.cluster_funds(holdings, funds)  # None for fewer than 3 funds
    if result is not None:
        clustering = {
            "k": result.k,
            "cluster_by_fund": result.cluster_by_fund,
            "silhouette_by_k": result.silhouette_by_k,
            "inertia_by_k": result.inertia_by_k,
        }

    return _json(
        _clean(
            {
                "funds": funds,
                "pairs": pair_records,
                "weighted_overlap_matrix": _matrix(overlap.overlap_matrix(pairs, funds, "weighted_overlap_pct")),
                "jaccard_matrix": _matrix(overlap.overlap_matrix(pairs, funds, "jaccard_pct")),
                "clustering": clustering,
                "holdings_are_sample_data": True,
            }
        )
    )


@app.get("/api/metrics")
def get_metrics(
    funds: list[str] = FundsQuery,
    risk_free_rate: float = RiskFreeQuery,
    weights: list[float] | None = Query(None, description="Optional portfolio weights in %, same order as funds."),
) -> JSONResponse:
    """Risk/return metrics per fund, correlations and (optionally) a weighted portfolio."""
    funds = _check_selection(funds)
    rate = risk_free_rate / 100
    returns = data.get_aligned_returns(funds, _fund_list())

    content = {
        "funds": funds,
        "start_date": returns.index[0].date().isoformat(),
        "end_date": returns.index[-1].date().isoformat(),
        "trading_days": len(returns),
        "risk_free_rate": rate,
        "fund_metrics": _frame_to_records(metrics.fund_metrics(returns, rate), "fund_name"),
        "correlation_matrix": _matrix(metrics.correlation_matrix(returns)),
        "explanations": metrics.METRIC_EXPLANATIONS,
        "portfolio": None,
    }

    portfolio_weights = _parse_weights(funds, weights)
    if portfolio_weights is not None:
        combined = metrics.portfolio_returns(returns, portfolio_weights)
        portfolio_row = _frame_to_records(metrics.fund_metrics(combined.to_frame(), rate), "fund_name")[0]
        content["portfolio"] = {"weights": portfolio_weights, **portfolio_row}

    return _json(_clean(content))


@app.get("/api/optimize")
def get_optimization(
    funds: list[str] = FundsQuery,
    risk_free_rate: float = RiskFreeQuery,
    max_weight: float = Query(100, gt=0, le=100, description="Maximum weight per fund in %."),
    weights: list[float] | None = Query(None, description="Optional current weights in %, same order as funds."),
    simulations: int = Query(optimizer.DEFAULT_SIMULATIONS, ge=100, le=20_000),
) -> JSONResponse:
    """Monte Carlo cloud, max-Sharpe and min-volatility portfolios, and the user's allocation."""
    funds = _check_selection(funds)
    rate = risk_free_rate / 100
    cap = max_weight / 100
    returns = data.get_aligned_returns(funds, _fund_list())

    simulated = optimizer.monte_carlo(returns, simulations=simulations, risk_free_rate=rate, max_weight=cap)
    best_simulated = simulated.loc[simulated["sharpe_ratio"].idxmax()]

    def describe(performance: optimizer.PortfolioPerformance) -> dict:
        """Convert one portfolio's results to a JSON-friendly dict."""
        return {
            "weights": performance.weights,
            "expected_return": performance.expected_return,
            "volatility": performance.volatility,
            "sharpe_ratio": performance.sharpe_ratio,
        }

    current_weights = _parse_weights(funds, weights)
    current = None
    if current_weights is not None:
        current = describe(optimizer.portfolio_performance(current_weights, returns, rate))

    content = {
        "funds": funds,
        "risk_free_rate": rate,
        "max_weight": cap,
        "monte_carlo": {
            # Only the three numbers per point are needed for the scatter plot;
            # rounding keeps the response small.
            "expected_return": simulated["expected_return"].round(5).tolist(),
            "volatility": simulated["volatility"].round(5).tolist(),
            "sharpe_ratio": simulated["sharpe_ratio"].round(4).tolist(),
            "best": {
                "expected_return": best_simulated["expected_return"],
                "volatility": best_simulated["volatility"],
                "sharpe_ratio": best_simulated["sharpe_ratio"],
                "weights": {fund: best_simulated[fund] for fund in funds},
            },
        },
        "max_sharpe": describe(optimizer.max_sharpe_portfolio(returns, rate, cap)),
        "min_volatility": describe(optimizer.min_volatility_portfolio(returns, rate, cap)),
        "current": current,
    }
    return _json(_clean(content))


# ---------------------------------------------------------------------------
# AI explainer chat
# ---------------------------------------------------------------------------
class ChatMessage(BaseModel):
    """One message in the conversation, as sent by the browser."""

    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    """Body of POST /api/chat: the conversation plus the results summary."""

    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    context: dict | None = None  # compact summary of the user's current results


@app.get("/api/chat/status")
def chat_status() -> dict:
    """Whether the chatbot has an API key configured (the key itself is never returned)."""
    return {"configured": chatbot.is_configured()}


@app.post("/api/chat")
def chat(request: ChatRequest) -> StreamingResponse:
    """Stream the explainer's reply as plain text, grounded in the user's results."""
    history = [message.model_dump() for message in request.messages]
    reply = chatbot.stream_reply(history, request.context)
    return StreamingResponse(reply, media_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-store"})
