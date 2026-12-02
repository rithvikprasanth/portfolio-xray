# Portfolio X-Ray

A web app for analysing a portfolio of Indian mutual funds. Given 2 to 6 funds, it measures how much their stock holdings overlap, compares their historical risk and return, and finds the allocation that would have given the best risk-adjusted return over the period.

Many investors hold several funds expecting diversification, while the funds own largely the same stocks. This project quantifies that overlap and shows what the combination looked like historically.

**Status:** feature-complete. Deployment to Vercel and the live demo link are the remaining steps. See [PROGRESS.md](PROGRESS.md) for the development history.

## Features

| Module | Description | Status |
|---|---|---|
| Data layer | NAV history from mfapi.in with local caching, holdings validation, daily returns aligned across funds | Done |
| Overlap analysis | Jaccard similarity, weighted overlap, shared-stock breakdown, k-means clustering of funds | Done |
| Risk and return | CAGR, annualised volatility, Sharpe ratio, maximum drawdown, correlation matrix, combined-portfolio metrics | Done |
| Portfolio optimiser | Monte Carlo simulation and constrained max-Sharpe / min-volatility optimisation (SciPy), comparison with the user's allocation | Done |
| API | FastAPI service exposing the analysis as JSON endpoints | Done |
| Web interface | Next.js frontend: fund picker, overlap heatmap, metrics table, correlation heatmap, Monte Carlo scatter, allocation comparison; light and dark mode | Done |
| AI explainer | Chat assistant that explains results using the user's computed figures, with streamed replies | Done |

## Architecture

The analysis is written in Python and kept separate from the web layer, so each part can be developed and tested on its own.

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | Next.js (TypeScript), Tailwind CSS, Plotly.js | Fund selection, charts, results, chat |
| API | FastAPI on Vercel Python Functions | Validates requests and returns analysis results as JSON |
| Analysis | Python: Pandas, NumPy, SciPy | Data loading, overlap, risk metrics, optimisation |
| Hosting | Vercel | Frontend and API deployed together from this repository |

```mermaid
flowchart LR
    U[Browser<br/>Next.js + Plotly.js] -->|"GET /api/overlap, /metrics, /optimize"| A[FastAPI<br/>api/index.py]
    U -->|"POST /api/chat<br/>question + results summary"| A
    A --> S[Analysis modules<br/>src/]
    S -->|NAV history| M[(mfapi.in)]
    S -->|holdings| H[(data/holdings.csv)]
    A -->|"system prompt with results"| L[LLM provider<br/>Gemini / Groq / Claude]
    L -->|streamed reply| A
    A -->|JSON, cached at Vercel's CDN| U
```

The frontend never calls mfapi.in or the LLM provider directly: every request goes through the API, which keeps the API key on the server and lets Vercel's CDN cache the analysis responses for six hours.

## Data

**NAV history** comes from [mfapi.in](https://www.mfapi.in/), a free public API for Indian mutual fund NAVs. When running locally, responses are cached in `data/cache/` for 24 hours; if the API is unavailable, the most recent cached copy is used instead. Only Direct Growth plans are used, because IDCW plans' NAVs drop on payout dates, which would show up as losses in the return series.

**Fund list** (`data/funds.csv`) maps each fund's short name to its mfapi.in scheme code.

**Holdings** (`data/holdings.csv`) contain **sample data**. The figures are representative of each fund's top holdings but are not official disclosures and should not be relied on. To use real data, replace the file with figures from each AMC's monthly portfolio disclosure, keeping the columns `fund_name`, `stock_name` and `weight_pct`. Fund names must match `data/funds.csv`, and each stock must be spelled the same way in every fund (for example `HDFC Bank`, not `HDFC Bank Ltd.`); otherwise overlap will be understated.

Because the sample file lists only each fund's top holdings (roughly 30–70% of each portfolio), the overlap figures it produces are lower bounds: with complete holdings, overlap can only be equal or higher.

To add a fund, look up its scheme code with `search_funds()` in `src/data.py` and add a row to `data/funds.csv`.

## How it works

### Overlap analysis

For every pair of selected funds, two measures are calculated from the holdings:

- **Jaccard similarity** is the number of stocks both funds hold divided by the number of distinct stocks across the two. It measures whether the funds hold the same names, regardless of position size.
- **Weighted overlap** adds up, for each shared stock, the smaller of the two funds' weights. If one fund holds 40% in a stock and the other holds 20%, only 20% is common to both. The result is the share of each portfolio invested in the same stocks, which is what matters for diversification, so it is the main measure used for verdicts (50% or more is classed as high overlap, 25–50% as moderate).

Funds are also grouped with **k-means clustering**, implemented in NumPy. Each fund is represented by its stock weights, rescaled to sum to 1 so that funds disclosing different amounts of their portfolio are comparable. The number of groups is chosen by the highest average **silhouette score**, which compares how close each fund is to its own group with how close it is to the nearest other group. The implementation was checked against scikit-learn and gives identical groupings and scores on the sample data.

### Risk and return

All metrics are calculated from daily returns over the dates every selected fund shares.

| Metric | Calculation | What it tells you |
|---|---|---|
| CAGR | (final value) ^ (1 / years) − 1, with years taken from the dates | The steady yearly growth rate over the period |
| Annualised volatility | Standard deviation of daily returns × √252 | How much returns swing in a typical year |
| Sharpe ratio | (mean daily return × 252 − risk-free rate) ÷ annualised volatility | Return earned per unit of risk; the risk-free rate defaults to 6.5% |
| Maximum drawdown | Largest fall from a previous high in the value of ₹1 invested | The worst loss an investor would have been sitting on |
| Correlation | Pearson correlation of daily returns | Whether two funds tend to rise and fall together |

The Sharpe ratio uses the arithmetic mean return rather than CAGR, because a portfolio's mean return is exactly the weighted sum of its funds' mean returns. The optimiser relies on that property, so both use the same definition.

The same metrics are calculated for a combined portfolio. Its daily return is the weighted sum of the funds' daily returns, which assumes the portfolio is rebalanced to its target weights every day.

### Portfolio optimisation

For weights *w*, annualised mean returns *μ* and annualised covariance matrix *Σ*:

- expected return = *w* · *μ*
- volatility = √(*w*ᵀ *Σ* *w*)

Two methods search for good weights:

- **Monte Carlo simulation** evaluates 10,000 random allocations, drawn from a Dirichlet distribution so that every allocation is equally likely, and plots return against volatility.
- **Constrained optimisation** with SciPy's SLSQP solver finds the exact maximum-Sharpe and minimum-volatility allocations, subject to weights summing to 100%, no short selling and an optional maximum weight per fund. The exact result always matches or improves on the best Monte Carlo portfolio, which is used as a check.

A user's current allocation is evaluated the same way and shown next to both optimised portfolios. The optimised weights are the ones that would have performed best over the historical period; they are not a prediction.

### AI explainer

The chat assistant answers questions such as "which two of my funds overlap the most?" using the user's actual results. A language model has no access to the page, so the results are passed to it with each question, a technique known as grounding:

1. The browser builds a compact JSON summary of the loaded results: selected funds, overlap scores, per-fund metrics, correlations and optimised weights, with numbers rounded to keep it small.
2. The API places that summary in the system prompt, together with rules: explain using the figures provided, give no buy or sell recommendations, make no return predictions, and say so when the data needed is missing.
3. The model's reply is streamed back to the browser as it is generated.

The conversation is kept in the browser only. To limit cost and stay within free-tier rate limits, questions are capped at 500 characters, only the last 8 messages are sent, the summary is capped at 6,000 characters and replies at 600 tokens. The API key is read on the server and is never sent to the browser.

The backend calls any provider with an OpenAI-compatible chat endpoint, selected with three environment variables (see `.env.example`): Google Gemini and Groq both offer free tiers; Anthropic's Claude is pay-as-you-go.

## Project structure

```
portfolio-xray/
├── api/
│   └── index.py        FastAPI app (Vercel Python Function)
├── src/
│   ├── data.py         NAV fetching, caching, holdings loading, returns
│   ├── overlap.py      Holdings overlap and clustering
│   ├── metrics.py      Risk and return metrics
│   ├── optimizer.py    Portfolio optimisation
│   └── chatbot.py      AI explainer
├── data/
│   ├── funds.csv       Fund names and scheme codes
│   └── holdings.csv    Fund holdings (sample)
├── app/                Next.js pages (App Router)
├── components/         Dashboard, tabs and chart wrapper
├── lib/                API client, formatting, chart colours
├── tests/              pytest unit and API tests
└── vercel.json         Vercel Python Function and routing settings
```


## Running locally

Requires Python 3.11 or later.

```powershell
git clone https://github.com/rithvikprasanth/portfolio-xray.git
cd portfolio-xray
py -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
npm install
npm run dev
```

`npm run dev` starts the FastAPI server on port 8000 and the Next.js app on port 3000 together (run it with the virtual environment activated). Open `http://localhost:3000`. The frontend forwards `/api/*` requests to the API in development; interactive API documentation is at `http://localhost:8000/api/docs`.

Requires Node.js 20 or later in addition to Python.

The AI explainer is optional. To enable it, copy `.env.example` to `.env`, uncomment one provider block and add your API key. `.env` is excluded from Git. Without a key, the rest of the app works and the Ask AI tab explains how to set one up.

### API endpoints

| Endpoint | Returns |
|---|---|
| `GET /api/funds` | Funds available for analysis |
| `GET /api/overlap?funds=A&funds=B` | Pairwise overlap, heatmap matrices, shared stocks, verdicts and clustering |
| `GET /api/metrics?funds=A&funds=B&risk_free_rate=6.5` | Per-fund metrics, correlation matrix and, with `weights`, combined-portfolio metrics |
| `GET /api/optimize?funds=A&funds=B&max_weight=60&weights=50&weights=50` | Monte Carlo results, max-Sharpe and min-volatility portfolios, and the current allocation |
| `GET /api/chat/status` | Whether an LLM API key is configured |
| `POST /api/chat` | Streams the AI explainer's reply; body: `{"messages": [...], "context": {...}}` |

Percentages (`risk_free_rate`, `max_weight`, `weights`) are given in percent; `weights` follow the order of `funds`. Analysis endpoints are GET requests so that responses can be cached by Vercel's CDN.

The commands above are for Windows PowerShell. On macOS or Linux, create the environment with `python3 -m venv venv` and activate it with `source venv/bin/activate`.

## Tests

```powershell
pytest
```

55 tests cover the overlap, metrics and optimiser modules with small hand-calculated examples (for example, the two-fund portfolio with 10% return and 12.04% volatility), the API endpoints and the chatbot's message handling. API tests replace NAV downloads with synthetic data and chatbot tests replace the LLM provider with a fake response, so they run without internet access or an API key.

## Deployment

The app is deployed as a single Vercel project: Next.js serves the frontend, and `api/index.py` runs as a Python Function that handles every `/api/*` request (see `vercel.json`). To deploy your own copy, import the GitHub repository in Vercel; the framework is detected as Next.js and the Python dependencies are installed from `requirements.txt`. No environment variables are needed for the analysis features. For the AI explainer, add `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` under Project Settings > Environment Variables.

The Python dependencies come to about 308 MB unpacked on Linux, within Vercel's 500 MB limit for Python Functions.

## Limitations

- Holdings are sample data covering each fund's top holdings, so overlap figures are illustrative and understate true overlap. Replacing `data/holdings.csv` with figures from AMC monthly factsheets makes them real.
- All metrics and optimised weights describe the past. Optimised weights are sensitive to the period chosen and tend to concentrate in a few funds.
- Portfolio metrics assume daily rebalancing to the target weights.
- The fund list is limited to the funds in `data/funds.csv`, because overlap needs holdings for each fund.
- AI explainer answers can contain mistakes; they are constrained to the computed figures but should be checked against them.

## Disclaimer

This project is for educational purposes only and is not financial advice. All analysis is based on historical data, and past performance does not guarantee future results.

## License

[MIT](LICENSE)
