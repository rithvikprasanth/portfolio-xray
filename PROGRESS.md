# Progress

| Phase | Status | Notes |
|---|---|---|
| 0: Git + GitHub setup | ✅ Done | Skeleton, .gitignore, venv verified (Python 3.14), public repo: https://github.com/rithvikprasanth/portfolio-xray |
| 1: Data layer | ✅ Done | `src/data.py`: fund search + NAV fetch from mfapi.in with 24h local cache (stale-cache fallback if API is down), `funds.csv` + sample `holdings.csv` (8 funds) with validation, NAV → daily returns, alignment on common dates (min 250 days). |
| 2: Overlap Finder | ⬜ Not started | |
| 3: Risk/return metrics | ⬜ Not started | |
| 4: Portfolio Optimizer | ⬜ Not started | |
| 5: UI polish | ⬜ Not started | |
| 6: Tests + deploy v1 | ⬜ Not started | |
| 7: AI chatbot | ⬜ Not started | |
| 8: Final polish | ⬜ Not started | |

## Known issues
- `holdings.csv` is SAMPLE data, not official AMC figures.
- mfapi.in sometimes serves a copy that is a day behind for some funds, so funds can end on slightly different dates (alignment handles this).
- No automated tests yet (planned for Phase 6).

## Setup notes (Windows)
- Use `py` instead of `python` (the `python` command opens the Microsoft Store on this machine).
- Create venv: `py -m venv venv`, activate: `venv\Scripts\Activate.ps1`
- If PowerShell blocks activation: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
