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
