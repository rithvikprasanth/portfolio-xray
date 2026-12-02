# Project: Portfolio X-Ray
Mutual Fund Overlap Finder + Portfolio Optimizer + AI Explainer Chatbot

## About me
- 2nd-year CSE student (India). I know basic Python, Pandas, NumPy, SQL.
- I'm NOT experienced with finance math or Git workflows. I know my way
  around Vercel. The language doesn't matter to me: I want an app that
  works, with a great frontend UI and a solid backend.
- This is a portfolio project for data analytics / BI internships at fintech
  companies. Code quality, a clear README, a clean GitHub history, and a live
  demo matter more than fancy features.
- I'm on Windows.

## How to work with me (IMPORTANT)
- We build this in PHASES (listed below). Do ONLY the phase I ask for.
  Never start the next phase on your own.
- At the start of each session: read this file and check `PROGRESS.md` to see
  which phases are done.
- Before writing code for any algorithm, explain the logic in plain language
  with a tiny example (2–3 funds, small numbers). Then write the code.
- Write clean, beginner-friendly code: small functions, clear names, docstrings,
  type hints, no clever one-liners.
- Flag common mistakes as you go (e.g., using prices instead of returns).
- Don't add features I didn't ask for. Ask me if something is unclear.
- At the end of each phase:
  1. Tell me exactly how to run and test what you built.
  2. Update `PROGRESS.md` (phase done, what was built, known issues).
  3. Update the README sections that are relevant.
  4. Make clean git commits (see Git rules) and ask me before pushing.
  5. Give me 2–3 questions I should be able to answer about this phase
     (interview practice). Don't give the answers unless I ask.
  6. Stop and wait.

## Git & GitHub rules
- Use small, meaningful commits with conventional messages
  (e.g., `feat: add Jaccard overlap calculation`, `docs: update README`).
  Prefer several logical commits per phase over one giant commit.
- NEVER add Claude/AI attribution to commits or PRs (no `Co-Authored-By:
  Claude` trailer, no "Generated with Claude Code" line). I don't want Claude
  listed as a contributor on my GitHub.
- ALWAYS ask me before `git push` or creating/changing anything on GitHub.
- Never commit secrets: `.env`, `.env.local`, API keys, `.vercel/`, or cache
  files. Make sure `.gitignore` covers them BEFORE they could be committed.
- Never force-push or rewrite history.
- I authenticate GitHub myself (`gh auth login`). Never ask me to paste
  a token or password into the chat.

## What the app does
A web app (Next.js frontend + Python API, hosted on Vercel) where a user picks
2–6 Indian mutual funds and gets:
1. **Overlap analysis**: how similar their holdings are
2. **Risk/return analysis**: of each fund and the combined portfolio
3. **Optimized allocation**: the best weights for the chosen funds
4. **AI chatbot**: explains the results and the concepts in plain language

## Tech stack
- **Analysis (Python 3.11+)**: Pandas, NumPy, SciPy, pytest. All finance
  math stays in plain Python modules in `src/` with no web framework imports,
  so it can be tested on its own. (scikit-learn only if needed; k-means can be
  written in NumPy to keep the Vercel bundle small. Decide in Phase 2.)
- **Backend API**: FastAPI, deployed as Vercel Python Functions in `api/`.
  Returns JSON. Vercel's Python bundle limit is 500 MB (checked Dec 2026), so
  keep runtime dependencies lean and exclude tests/extras via `vercel.json`.
- **Frontend**: Next.js (TypeScript, App Router), Tailwind CSS, shadcn/ui,
  Plotly.js for charts. Explain any frontend concept I might not know.
- **Caching on Vercel**: functions can't keep files between runs, so the
  `data/cache/` file cache only works locally. On Vercel, cache API responses
  with `Cache-Control` headers (CDN caching).
- NAV data: mfapi.in (free, no API key). Verify the endpoint works before
  building on it, and handle failures gracefully.
- Holdings data: free holdings APIs are unreliable, so use a local CSV
  `data/holdings.csv` (columns: fund_name, stock_name, weight_pct). Start with a
  realistic SAMPLE file for ~8 popular funds (large cap, flexi cap, mid cap,
  index). Clearly label it as sample data in the app and README. Make it easy
  to replace with real data from AMC monthly factsheets later.
- Chatbot LLM: decided in Phase 7 (see below)
- Deployment: one Vercel project (frontend + API on the same domain),
  deployed from the GitHub repo. I set up the Vercel project myself; ask
  before changing Vercel settings.

## Phases

### Phase 0: Git + GitHub setup
- Check that git and the GitHub CLI (`gh`) are installed. If not, give me
  Windows install steps and wait.
- Walk me through `gh auth login` (I run it myself).
- Project skeleton: `app.py`, `src/` (data.py, overlap.py, metrics.py,
  optimizer.py, chatbot.py as empty stubs), `data/`, `tests/`,
  `requirements.txt`, `.gitignore`, `README.md` (skeleton), `PROGRESS.md`,
  `LICENSE` (MIT)
- Virtual environment instructions for Windows
- `git init`, first commit, then (after my OK) create a PUBLIC GitHub repo
  named `portfolio-xray` with `gh repo create` and push
- Explain each git command you run in one line. I'm learning Git too.

### Phase 1: Data layer
- Search funds by name and fetch NAV history from mfapi.in
- Cache API responses locally so I don't hit the API repeatedly
- Load and validate holdings.csv
- Convert NAVs to daily returns (explain why we use returns, not prices)
- Align funds with different start dates onto common dates

### Phase 2: Overlap Finder
- **Jaccard similarity**: shared stocks ÷ total unique stocks, for every fund pair
- **Weighted overlap**: sum of min(weight in A, weight in B) across common
  stocks (explain why this is more meaningful than Jaccard)
- Data for an overlap heatmap + table of top common stocks (charts are drawn
  by the frontend in Phase 5b)
- **K-means clustering** to group similar funds (explain how to pick k)
- Plain-English verdict, e.g. "Fund A and Fund B are 64% the same; holding
  both adds little diversification"

### Phase 3: Risk/return metrics
- CAGR, annualized volatility, Sharpe ratio (configurable risk-free rate,
  default 6.5%), max drawdown
- Correlation matrix of fund returns
- A one-line plain-English explanation of each metric (shown as tooltips in
  the UI in Phase 5b)

### Phase 4: Portfolio Optimizer
- Explain the math first with a 2-fund example: expected return = weighted
  average; portfolio variance = wᵀΣw
- **Monte Carlo**: 10,000 random weight combinations → data for a scatter
  plot of return vs. volatility, colored by Sharpe
- **Exact optimization** with scipy.optimize.minimize: max-Sharpe and
  min-volatility portfolios (weights sum to 1, no shorting, optional max weight
  per fund). Compare against the Monte Carlo result.
- User enters their current allocation → compare it with the optimized one

### Phase 5a: Backend API (FastAPI)
- Remove Streamlit (`app.py`, requirement) now that it's replaced
- FastAPI app in `api/` that wraps `src/`: list funds, overlap, metrics,
  optimize. Validate inputs (2–6 funds, weights) with Pydantic models.
- Map `DataError` to clear JSON errors with proper HTTP status codes
- CDN caching headers for NAV-based responses
- Run locally with uvicorn; explain how to try each endpoint (/docs page)

### Phase 5b: Frontend (Next.js)
- Fund picker (2–6 funds), sections/tabs: Overlap / Metrics / Optimizer /
  Ask AI (placeholder)
- Charts with Plotly.js: overlap heatmap, correlation matrix, Monte Carlo
  scatter with optimal portfolios marked, allocation comparison
- Loading states, friendly error messages, sample-data banner, responsive
  layout (works on mobile), light/dark mode
- Disclaimer visible in the app
- One command to run frontend + API together locally

### Phase 6: Tests + deploy v1
- pytest unit tests for overlap, metrics, and optimizer using tiny
  hand-calculated examples; basic API tests with FastAPI's TestClient
- `vercel.json` (Python runtime, excluded files), check the bundle size
- Deploy to Vercel from the GitHub repo (I connect the repo myself)
- Add the live link + screenshots to the README

### Phase 7: AI Explainer Chatbot
- First, present LLM options and let me choose: Google Gemini API (has a
  free tier), Groq (free tier, open models), Anthropic Claude API (paid,
  pay-as-you-go). Check current free-tier limits; don't rely on memory.
- API key handling: `.env` locally, Vercel environment variables in
  deployment, never in code or git, never sent to the browser (the LLM is
  called only from the backend). Add a check that shows a friendly message if the key is missing.
- The chatbot is GROUNDED: each request includes a compact summary of the
  user's current results (selected funds, overlap scores, metrics, optimized
  weights) so it can answer "why is my Sharpe ratio low?" or "which two of my
  funds overlap the most?" using the actual numbers.
- It also explains concepts (Sharpe, overlap, efficient frontier) simply.
- System prompt rules: educational only, no buy/sell recommendations, no
  return predictions; if asked for advice, explain the tradeoffs instead.
- Chat endpoint in the API; chat UI in the frontend that keeps the
  conversation history in the browser and streams replies. Add suggested
  starter questions as buttons.
- Limit message length and history to control API cost/rate limits.
- Explain how "grounding with context" works (this is a common interview topic).

### Phase 8: Final polish
- README: problem statement, screenshots/GIF, "How it works" (each algorithm
  in plain English), architecture diagram (Mermaid), tech stack, how to run
  locally, limitations, live demo link
- Clean up code, add type hints/docstrings where missing
- Add repo description + topics on GitHub (ask me first)

## Rules (always)
- This is an analysis tool, NOT financial advice. Show a disclaimer in the app
  and README. Never claim it predicts returns. Optimization uses past data, and
  past performance doesn't guarantee future results.
- No secrets in code or git. No large data files in git.
- Handle errors properly: fund not found, API down, too little history,
  missing API key.
