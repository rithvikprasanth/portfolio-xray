# Development Progress

The project is built in phases. This file records what each completed phase delivered and any known limitations.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 0 | Repository setup and project skeleton | Complete |
| 1 | Data layer | Complete |
| 2 | Overlap analysis | Complete |
| 3 | Risk and return metrics | Complete |
| 4 | Portfolio optimiser | Complete |
| 5a | Backend API (FastAPI) | Complete |
| 5b | Frontend (Next.js) | Complete |
| 6 | Unit tests and first deployment to Vercel | Tests and config complete; waiting for the repository to be connected to Vercel |
| 7 | AI explainer chatbot | Complete |
| 8 | Final documentation and cleanup | Complete, except the live link and screenshots, which need the Vercel deployment |

## Completed phases

### Phase 0: Repository setup

- Project layout with module stubs for each component (`src/`), `data/` and `tests/` directories
- `.gitignore` covering secrets (`.env`, `.streamlit/secrets.toml`), the virtual environment and the API cache
- Dependencies listed in `requirements.txt` and verified to install on Python 3.14
- MIT licence

### Phase 1: Data layer

Implemented in `src/data.py`.

- Fund search against mfapi.in, filtered to Direct Growth plans
- NAV history download with a 24-hour local cache in `data/cache/`; if the API is unavailable, the last cached copy is used
- Fund list (`data/funds.csv`) mapping short names to scheme codes for 8 funds across large cap, flexi cap, mid cap and index categories
- Holdings loader with validation: required columns, blank cells, non-numeric or out-of-range weights, duplicate stocks within a fund, and fund totals above 100%
- Conversion of NAVs to daily returns, with all funds aligned to their common trading dates before returns are calculated
- A minimum of 250 shared trading days (about one year) is required before analysis

Errors that a user can trigger (unknown fund, API unavailable, insufficient history, invalid CSV) raise `DataError` with a readable message.

### Phase 2: Overlap analysis

Implemented in `src/overlap.py`.

- Jaccard similarity (shared stocks / all unique stocks) and weighted overlap (sum of the smaller weight of each shared stock) for every pair of selected funds
- Square overlap matrix for the heatmap, and a table of the top common stocks for any two funds
- Plain-English verdict per pair: high (50% or more), moderate (25–50%) or low overlap by weight
- K-means clustering written in NumPy, with each fund's weights scaled to sum to 1 so funds that disclose more holdings are not treated as different. The number of groups is chosen by the best silhouette score; clustering is skipped for fewer than 3 funds
- Results checked against scikit-learn's KMeans and silhouette score (identical), after which scikit-learn was removed from the dependencies

### Phase 3: Risk and return metrics

Implemented in `src/metrics.py`.

- CAGR (period length taken from the dates), annualised mean return, annualised volatility (× √252), Sharpe ratio with a configurable risk-free rate (default 6.5%), and maximum drawdown with its peak and trough dates
- `fund_metrics()` returns every metric for every selected fund in one table
- Correlation matrix of daily returns
- `portfolio_returns()` combines funds with given weights (validated: known funds, no negative weights, sum to 100%) so the same metrics apply to the whole portfolio
- One-line plain-English explanation of each metric (`METRIC_EXPLANATIONS`) for tooltips in the UI

Checks: hand-worked examples for growth, CAGR, drawdown, volatility and Sharpe; CAGR from returns matches CAGR from raw NAVs for five real funds; portfolio variance equals wᵀΣw and portfolio mean return equals the weighted sum of fund means.

### Phase 4: Portfolio optimiser

Implemented in `src/optimizer.py`.

- Annualised mean returns and covariance matrix from daily returns; portfolio return = w · μ, volatility = √(wᵀΣw)
- Monte Carlo simulation of 10,000 allocations drawn from a Dirichlet distribution, with optional per-fund maximum weight
- Exact max-Sharpe and min-volatility allocations with `scipy.optimize.minimize` (SLSQP): weights sum to 1, no shorting, optional cap per fund, with a clear error when the cap makes 100% impossible
- `compare_allocations()` puts the user's current weights next to both optimised portfolios

Checks: the 2-fund worked example (10% return, 12.04% volatility) is reproduced exactly; on five real funds the exact optimiser beats the best Monte Carlo portfolio on both Sharpe (1.003 vs 0.996) and volatility (11.86% vs 11.92%); results agree with `src/metrics.py`.

### Phase 5a: Backend API

Implemented in `api/index.py`.

- FastAPI app with `/api/health`, `/api/funds`, `/api/overlap`, `/api/metrics` and `/api/optimize`; interactive docs at `/api/docs`
- Analysis endpoints are GET requests with `Cache-Control: s-maxage=21600, stale-while-revalidate=86400`, so Vercel's CDN can serve repeat requests
- Input checks: 2–6 distinct known funds, risk-free rate 0–20%, maximum weight 0–100%, one weight per fund; `DataError` becomes HTTP 400 with its message, unexpected errors become a generic HTTP 500
- Results are made JSON-safe (NaN to null, dates to ISO strings); the Monte Carlo cloud is sent as rounded arrays (about 116 KB for 10,000 portfolios)
- On Vercel the NAV cache moves to the temporary directory, the only writable location
- Streamlit and `app.py` removed; runtime dependencies (`requirements.txt`) separated from development tools (`requirements-dev.txt`)
- Optimiser weights below 0.0001% are rounded to zero to remove solver noise

### Phase 5b: Frontend

Next.js (App Router, TypeScript, Tailwind CSS) in `app/`, `components/` and `lib/`.

- Fund picker grouped by category (2–6 funds), risk-free rate, per-fund cap and an optional current allocation with a live total and "split evenly"
- Tabs: Overlap (verdicts, weighted/Jaccard heatmap, shared-stock table per pair, k-means groups), Metrics (metrics table with explanations on hover, correlation heatmap, combined portfolio row), Optimiser (summary cards, Monte Carlo scatter coloured by Sharpe with the optimised and current portfolios marked, grouped weight chart and table), Ask AI (placeholder)
- The three API calls run in parallel; each tab has its own loading and error state
- Plotly.js is loaded only in the browser when a chart first appears; colours follow a fixed categorical order and a single-hue sequential scale, with separate light and dark values and in-cell labels that switch between dark and light text for contrast
- Sample-data banner and disclaimer always visible; layout adapts to narrow screens
- `npm run dev` runs the API and the frontend together; `/api/*` is proxied to port 8000 in development

Checked in the browser with four funds and a 25% each allocation: all tabs render, values match the API, no console errors.

### Phase 6: Tests and deployment setup

- 45 pytest tests in `tests/`: overlap (Jaccard, weighted overlap, verdict thresholds, k-means, silhouette worked by hand), metrics (growth, CAGR, volatility, Sharpe, drawdown and its dates, portfolio returns, invalid weights), optimiser (two-fund example, agreement with the metrics module, constraints, exact result beating Monte Carlo, impossible caps) and API (response shapes, cache headers, friendly errors), with NAV downloads replaced by synthetic data
- `vercel.json`: Python Function for `api/index.py` with the `src/` modules and CSV files included and frontend/test files excluded, 30-second limit, and a rewrite sending `/api/*` to it
- Python bundle measured with Linux wheels: 308 MB unpacked (limit 500 MB)
- `next build` succeeds; the page is prerendered as static content
- `overlap.build_weight_matrix()` now converts weights to floats first, fixing a pandas future-compatibility warning for whole-number weights

**Remaining step (manual):** import the GitHub repository in Vercel, then add the live link and screenshots to the README.

### Phase 7: AI explainer

- `src/chatbot.py`: builds the request (system prompt with rules and the results summary, last 8 messages, length checks), calls any OpenAI-compatible chat endpoint and streams the reply; friendly errors for a missing key, a rejected key, an unknown model and rate limits
- Provider chosen with `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL`; presets for Google Gemini, Groq and Anthropic in `.env.example`. The key is read from `.env` locally (via python-dotenv) or Vercel environment variables, and never reaches the browser
- API: `GET /api/chat/status` and `POST /api/chat` (streamed plain text); a missing key returns 503 with a setup message
- Frontend: Ask AI tab with starter questions, streamed replies, a 500-character limit and a notice when no key is configured. The conversation is held in browser memory and survives switching tabs
- `lib/chat.ts` builds the grounding summary (funds, overlap pairs, metrics, correlations, portfolio and optimised weights)
- 10 new tests; streaming checked end to end against a local fake provider
- After deployment: `gemini-2.5-flash` was no longer recognised, so the default became `gemini-3.8-flash`. Provider timeouts were shortened below the 30-second Vercel limit, and "busy" (5xx) and timeout errors now show friendly messages

### Phase 8: Final polish

- README: architecture diagram (Mermaid), limitations section, accurate tech stack (shadcn/ui was planned but not used; the UI components are written with Tailwind)
- Remaining missing type hints and docstrings added in `src/optimizer.py` and `api/index.py`

- GitHub repository description and topics added

**Remaining steps (manual):** deploy on Vercel, then add the live link and screenshots to the README.

## Decisions

- **Dec 2026: Streamlit replaced with Next.js + FastAPI on Vercel.** The goal is a more polished web interface. The analysis stays in Python (`src/`) and is exposed through a FastAPI backend deployed as Vercel Python Functions. Measured size of the main Python dependencies is about 315 MB, within Vercel's 500 MB limit for Python functions. Because Vercel functions cannot keep files between invocations, the local file cache is replaced by CDN caching in deployment. Streamlit and `app.py` will be removed in Phase 5a.
- **Dec 2026: k-means written in NumPy instead of scikit-learn.** With at most 8 funds the algorithm is small, and dropping scikit-learn reduces the deployed bundle by about 45 MB. It has been removed from `requirements.txt`.

## Known limitations

- `data/holdings.csv` contains sample data, not official AMC disclosures.
- The holdings file lists only each fund's top holdings, so overlap figures are lower bounds.
- Clustering needs at least 3 funds; with 2 funds only the pairwise overlap is available.
- Portfolio metrics assume daily rebalancing to the target weights. Real portfolios drift between rebalances, so actual results would differ slightly.
- All metrics describe the past only; they are not forecasts.
- AI explainer answers can be wrong; the system prompt restricts it to the provided figures, but it is a language model. Free-tier providers enforce rate limits, which show as a "please wait" message.
- The chat conversation is lost when the page is reloaded.
- Optimised weights depend heavily on the historical period and tend to concentrate in a few funds; the per-fund cap exists to limit this.
- With a tight per-fund cap, many random Monte Carlo portfolios are rejected, so the scatter plot has fewer points.
- mfapi.in occasionally returns data one day behind for some funds, so the latest date can differ between funds. Aligning on common dates handles this.
- `src/overlap.py` was replaced by a parallel editing session during Phase 2; the committed version was re-checked against scikit-learn (identical inertia, groupings and silhouette scores for k = 2 to 7) and the API uses its field names (`jaccard_pct`, `overlap_contribution`, `cluster_by_fund`).

## Development notes

- On Windows, if PowerShell refuses to run `venv\Scripts\Activate.ps1`, allow local scripts once with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- If the `python` command opens the Microsoft Store, use the `py` launcher instead (`py -m venv venv`).
