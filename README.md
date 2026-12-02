# Portfolio X-Ray

A Streamlit app for analysing a portfolio of Indian mutual funds. Given 2 to 6 funds, it measures how much their stock holdings overlap, compares their historical risk and return, and finds the allocation that would have given the best risk-adjusted return over the period.

Many investors hold several funds expecting diversification, while the funds own largely the same stocks. This project quantifies that overlap and shows what the combination looked like historically.

**Status:** under active development. The data layer is complete; analysis modules and the UI are in progress. See [PROGRESS.md](PROGRESS.md) for details.

## Features

| Module | Description | Status |
|---|---|---|
| Data layer | NAV history from mfapi.in with local caching, holdings validation, daily returns aligned across funds | Done |
| Overlap analysis | Jaccard similarity, weighted overlap, k-means clustering of funds, overlap heatmap | Planned |
| Risk and return | CAGR, annualised volatility, Sharpe ratio, maximum drawdown, correlation matrix | Planned |
| Portfolio optimiser | Monte Carlo simulation and constrained max-Sharpe / min-volatility optimisation (SciPy) | Planned |
| AI explainer | Chat assistant that explains results using the user's computed figures | Planned |

## Data

**NAV history** comes from [mfapi.in](https://www.mfapi.in/), a free public API for Indian mutual fund NAVs. Responses are cached in `data/cache/` for 24 hours; if the API is unavailable, the most recent cached copy is used instead. Only Direct Growth plans are used, because IDCW plans' NAVs drop on payout dates, which would show up as losses in the return series.

**Fund list** (`data/funds.csv`) maps each fund's short name to its mfapi.in scheme code.

**Holdings** (`data/holdings.csv`) contain **sample data**. The figures are representative of each fund's top holdings but are not official disclosures and should not be relied on. To use real data, replace the file with figures from each AMC's monthly portfolio disclosure, keeping the columns `fund_name`, `stock_name` and `weight_pct`. Fund names must match `data/funds.csv`, and each stock must be spelled the same way in every fund (for example `HDFC Bank`, not `HDFC Bank Ltd.`); otherwise overlap will be understated.

To add a fund, look up its scheme code with `search_funds()` in `src/data.py` and add a row to `data/funds.csv`.

## Project structure

```
portfolio-xray/
├── app.py              Streamlit entry point
├── src/
│   ├── data.py         NAV fetching, caching, holdings loading, returns
│   ├── overlap.py      Holdings overlap and clustering
│   ├── metrics.py      Risk and return metrics
│   ├── optimizer.py    Portfolio optimisation
│   └── chatbot.py      AI explainer
├── data/
│   ├── funds.csv       Fund names and scheme codes
│   └── holdings.csv    Fund holdings (sample)
└── tests/              Unit tests
```

## Tech stack

Python, Pandas, NumPy, SciPy, scikit-learn, Plotly, Streamlit, pytest.

## Running locally

Requires Python 3.11 or later.

```powershell
git clone https://github.com/rithvikprasanth/portfolio-xray.git
cd portfolio-xray
py -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

The commands above are for Windows PowerShell. On macOS or Linux, create the environment with `python3 -m venv venv` and activate it with `source venv/bin/activate`.

## Disclaimer

This project is for educational purposes only and is not financial advice. All analysis is based on historical data, and past performance does not guarantee future results.

## License

[MIT](LICENSE)
