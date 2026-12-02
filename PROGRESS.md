# Development Progress

The project is built in phases. This file records what each completed phase delivered and any known limitations.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 0 | Repository setup and project skeleton | Complete |
| 1 | Data layer | Complete |
| 2 | Overlap analysis | Not started |
| 3 | Risk and return metrics | Not started |
| 4 | Portfolio optimiser | Not started |
| 5a | Backend API (FastAPI) | Not started |
| 5b | Frontend (Next.js) | Not started |
| 6 | Unit tests and first deployment to Vercel | Not started |
| 7 | AI explainer chatbot | Not started |
| 8 | Final documentation and cleanup | Not started |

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

## Decisions

- **Dec 2026: Streamlit replaced with Next.js + FastAPI on Vercel.** The goal is a more polished web interface. The analysis stays in Python (`src/`) and is exposed through a FastAPI backend deployed as Vercel Python Functions. Measured size of the main Python dependencies is about 315 MB, within Vercel's 500 MB limit for Python functions. Because Vercel functions cannot keep files between invocations, the local file cache is replaced by CDN caching in deployment. Streamlit and `app.py` will be removed in Phase 5a.

## Known limitations

- `data/holdings.csv` contains sample data, not official AMC disclosures.
- mfapi.in occasionally returns data one day behind for some funds, so the latest date can differ between funds. Aligning on common dates handles this.
- Automated tests are not yet in place; they are scheduled for Phase 6.

## Development notes

- On Windows, if PowerShell refuses to run `venv\Scripts\Activate.ps1`, allow local scripts once with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- If the `python` command opens the Microsoft Store, use the `py` launcher instead (`py -m venv venv`).
