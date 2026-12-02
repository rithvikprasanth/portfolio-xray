# 📊 Portfolio X-Ray

> Find hidden overlap between your mutual funds, see their real risk/return, and get an optimized allocation, with an AI assistant that explains the results.

🚧 **Work in progress**: built in phases. See [PROGRESS.md](PROGRESS.md).

## Features (planned)
- **Overlap Finder**: Jaccard similarity, weighted overlap, k-means clustering of funds
- **Risk/Return Metrics**: CAGR, volatility, Sharpe ratio, max drawdown, correlation
- **Portfolio Optimizer**: Monte Carlo simulation + max-Sharpe / min-volatility optimization
- **AI Explainer**: a chatbot grounded in your results

## Tech Stack
Python · Pandas · NumPy · SciPy · scikit-learn · Plotly · Streamlit

## Data
| What | Source | Notes |
|---|---|---|
| Daily NAV history | [mfapi.in](https://www.mfapi.in/) (free, no API key) | Cached in `data/cache/` for 24 hours. If the API is down, an older cached copy is used. |
| Fund list | `data/funds.csv` | Short fund name → mfapi.in scheme code. Uses **Direct – Growth** plans only (IDCW plans' NAV drops on payout days, which looks like a fake loss). |
| Stock holdings | `data/holdings.csv` | ⚠️ **SAMPLE DATA**: realistic but illustrative top holdings, not official figures. |

**Using real holdings:** replace `data/holdings.csv` with figures from each AMC's monthly portfolio disclosure, keeping the columns `fund_name, stock_name, weight_pct`. Each `fund_name` must match `data/funds.csv`, and stock names must be spelled identically across funds (`HDFC Bank`, not `HDFC Bank Ltd.`), or overlap will be undercounted. To add a fund, find its scheme code with `search_funds()` in `src/data.py` and add a row to `data/funds.csv`.

## Run Locally
Requires Python 3.11+. On Windows (PowerShell):
```powershell
git clone https://github.com/rithvikprasanth/portfolio-xray.git
cd portfolio-xray
py -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```
On macOS/Linux, use `python3 -m venv venv` and `source venv/bin/activate` instead.

## Disclaimer
Educational project only. Not financial advice. Results use historical data, and past performance does not guarantee future returns.
