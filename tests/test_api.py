"""Tests for the FastAPI app. NAV downloads are replaced with synthetic data,
so these tests don't need the internet."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import api.index as api_module

FUNDS = ["SBI Large Cap", "UTI Nifty 50 Index", "Axis Midcap"]


@pytest.fixture
def client(monkeypatch) -> TestClient:
    def fake_aligned_returns(fund_names, fund_list=None):
        rng = np.random.default_rng(1)
        dates = pd.bdate_range("2020-01-01", periods=600)
        return pd.DataFrame({name: rng.normal(0.0005, 0.01, len(dates)) for name in fund_names}, index=dates)

    monkeypatch.setattr(api_module.data, "get_aligned_returns", fake_aligned_returns)
    return TestClient(api_module.app, raise_server_exceptions=False)


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_funds_lists_sample_data(client):
    body = client.get("/api/funds").json()
    assert body["holdings_are_sample_data"] is True
    assert len(body["funds"]) == 8


def test_overlap_response_shape(client):
    response = client.get("/api/overlap", params={"funds": FUNDS})
    assert response.status_code == 200
    assert "s-maxage" in response.headers["cache-control"]
    body = response.json()
    assert len(body["pairs"]) == 3
    assert body["weighted_overlap_matrix"][0][0] is None  # NaN diagonal becomes null
    assert body["clustering"]["k"] == 2


def test_metrics_with_portfolio(client):
    body = client.get("/api/metrics", params={"funds": FUNDS, "weights": [40, 40, 20]}).json()
    assert len(body["fund_metrics"]) == 3
    assert body["portfolio"]["weights"]["Axis Midcap"] == pytest.approx(0.2)


def test_optimize_response(client):
    body = client.get("/api/optimize", params={"funds": FUNDS, "simulations": 500, "max_weight": 60}).json()
    assert len(body["monte_carlo"]["volatility"]) > 0
    assert sum(body["max_sharpe"]["weights"].values()) == pytest.approx(1.0)
    assert max(body["max_sharpe"]["weights"].values()) <= 0.6 + 1e-6
    assert body["current"] is None


@pytest.mark.parametrize(
    ("path", "params", "message"),
    [
        ("/api/overlap", {"funds": ["SBI Large Cap"]}, "between 2 and 6"),
        ("/api/overlap", {"funds": ["SBI Large Cap", "Nope"]}, "Unknown fund"),
        ("/api/metrics", {"funds": FUNDS, "weights": [50, 50]}, "one weight for each"),
        ("/api/optimize", {"funds": FUNDS, "max_weight": 20}, "at least 33%"),
    ],
)
def test_friendly_errors(client, path, params, message):
    response = client.get(path, params=params)
    assert response.status_code == 400
    assert message in response.json()["detail"]
