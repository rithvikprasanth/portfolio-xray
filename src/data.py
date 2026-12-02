"""Data layer: fetch NAV history (mfapi.in), load holdings, compute returns.

What lives here:
- search_funds()          -> find a fund's scheme code by name
- fetch_nav_history()     -> daily NAVs for one fund (cached locally)
- load_fund_list()        -> data/funds.csv (short name -> scheme code)
- load_holdings()         -> data/holdings.csv, validated
- build_nav_table()       -> NAVs of several funds on their common dates
- navs_to_returns()       -> daily returns from a NAV table
- get_aligned_returns()   -> all of the above in one call

Every "expected" failure (fund not found, API down, too little history,
bad CSV) raises DataError with a message that is safe to show to the user.
"""

import json
import os
import tempfile
import time
from pathlib import Path

import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
# On Vercel the project folder is read-only and only the temp folder is
# writable (and only for the life of one function instance). Locally, keep the
# cache in data/cache/ so it survives restarts.
if os.environ.get("VERCEL"):
    CACHE_DIR = Path(tempfile.gettempdir()) / "portfolio-xray-cache"
else:
    CACHE_DIR = DATA_DIR / "cache"
FUNDS_CSV = DATA_DIR / "funds.csv"
HOLDINGS_CSV = DATA_DIR / "holdings.csv"

MFAPI_BASE_URL = "https://api.mfapi.in/mf"
REQUEST_TIMEOUT_SECONDS = 15
CACHE_MAX_AGE_HOURS = 24

# About one year of trading days. Less than this is too little to judge risk.
MIN_COMMON_DAYS = 250

# Allow a tiny rounding error when checking that a fund's weights add to <= 100.
WEIGHT_TOTAL_TOLERANCE = 0.5


class DataError(Exception):
    """A data problem with a user-friendly message (safe to show in the app)."""


# ---------------------------------------------------------------------------
# Talking to mfapi.in
# ---------------------------------------------------------------------------
def _download_json(url: str, params: dict | None = None) -> dict | list:
    """Download a URL and return its JSON body.

    Raises DataError if the API can't be reached or replies with an error.
    """
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.Timeout:
        raise DataError("The NAV data service (mfapi.in) took too long to respond. Please try again.")
    except requests.exceptions.ConnectionError:
        raise DataError("Could not reach the NAV data service (mfapi.in). Check your internet connection.")
    except requests.exceptions.HTTPError as error:
        raise DataError(f"The NAV data service returned an error ({error.response.status_code}).")
    except ValueError:
        raise DataError("The NAV data service sent a reply that isn't valid JSON.")


def search_funds(query: str, direct_growth_only: bool = True) -> pd.DataFrame:
    """Search mfapi.in for funds whose name contains `query`.

    Args:
        query: Part of the fund name, e.g. "parag parikh flexi".
        direct_growth_only: Keep only "Direct ... Growth" plans. IDCW (dividend)
            plans drop in NAV when they pay out, which looks like a fake loss,
            so they would distort every return-based metric.

    Returns:
        DataFrame with columns scheme_code (int) and scheme_name (str).
        It is empty if nothing matched.
    """
    query = query.strip()
    if not query:
        raise DataError("Please type part of a fund name to search.")

    results = _download_json(f"{MFAPI_BASE_URL}/search", params={"q": query})
    funds = pd.DataFrame(results, columns=["schemeCode", "schemeName"])
    funds = funds.rename(columns={"schemeCode": "scheme_code", "schemeName": "scheme_name"})

    if direct_growth_only:
        name_lower = funds["scheme_name"].str.lower()
        is_direct_growth = name_lower.str.contains("direct") & name_lower.str.contains("growth")
        funds = funds[is_direct_growth]

    return funds.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Local cache (so we don't hit the API on every run)
# ---------------------------------------------------------------------------
def _cache_path(scheme_code: int) -> Path:
    """Where the cached API reply for one fund is stored."""
    return CACHE_DIR / f"nav_{scheme_code}.json"


def _cache_age_hours(path: Path) -> float:
    """How many hours ago the cache file was written."""
    seconds_old = time.time() - path.stat().st_mtime
    return seconds_old / 3600


def _read_cache(path: Path) -> dict:
    """Read a cached API reply from disk."""
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def _write_cache(path: Path, payload: dict) -> None:
    """Save an API reply to disk."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(payload, file)


def _get_nav_payload(scheme_code: int) -> dict:
    """Get the raw NAV reply for a fund: fresh cache > API > stale cache.

    If the API is down but we have an older cached copy, we use it rather
    than failing, because slightly old data beats no data.
    """
    path = _cache_path(scheme_code)
    has_cache = path.exists()

    if has_cache and _cache_age_hours(path) < CACHE_MAX_AGE_HOURS:
        return _read_cache(path)

    try:
        payload = _download_json(f"{MFAPI_BASE_URL}/{scheme_code}")
    except DataError:
        if has_cache:
            return _read_cache(path)
        raise

    # Only cache replies that actually contain data, so a bad scheme code
    # doesn't get "remembered" as an empty fund.
    if payload.get("data"):
        _write_cache(path, payload)
    return payload


# ---------------------------------------------------------------------------
# NAV history
# ---------------------------------------------------------------------------
def _parse_nav_payload(payload: dict, scheme_code: int) -> pd.Series:
    """Turn the API's JSON into a clean NAV Series (index = date, oldest first)."""
    rows = payload.get("data") or []
    if not rows:
        # mfapi.in returns status "SUCCESS" with empty data for unknown codes.
        raise DataError(f"No NAV data found for scheme code {scheme_code}. Is the code correct?")

    navs = pd.DataFrame(rows)
    # mfapi.in dates are day-month-year ("01-12-2026"). Without an explicit
    # format, pandas could read that as January 12th.
    navs["date"] = pd.to_datetime(navs["date"], format="%d-%m-%Y", errors="coerce")
    navs["nav"] = pd.to_numeric(navs["nav"], errors="coerce")

    # Drop unreadable rows and impossible NAVs (0 or negative).
    navs = navs.dropna(subset=["date", "nav"])
    navs = navs[navs["nav"] > 0]

    navs = navs.drop_duplicates(subset="date", keep="first")
    navs = navs.sort_values("date")  # the API gives newest first; we want oldest first

    nav_series = navs.set_index("date")["nav"]
    nav_series.name = str(scheme_code)
    return nav_series


def fetch_nav_history(scheme_code: int) -> pd.Series:
    """Daily NAV history for one fund, oldest date first.

    Args:
        scheme_code: The fund's mfapi.in scheme code, e.g. 122639.

    Returns:
        Series of NAV values indexed by date.
    """
    payload = _get_nav_payload(int(scheme_code))
    return _parse_nav_payload(payload, scheme_code)


# ---------------------------------------------------------------------------
# Local CSV files
# ---------------------------------------------------------------------------
def _read_csv_with_columns(path: Path, required_columns: list[str]) -> pd.DataFrame:
    """Read a CSV and check it has the required columns and no blank cells."""
    if not path.exists():
        raise DataError(f"File not found: {path.name}")

    table = pd.read_csv(path)
    table.columns = table.columns.str.strip()

    missing = [column for column in required_columns if column not in table.columns]
    if missing:
        raise DataError(f"{path.name} is missing column(s): {', '.join(missing)}")

    table = table[required_columns]
    if table.isna().any().any():
        bad_rows = table[table.isna().any(axis=1)].index + 2  # +2: header row + 1-based
        raise DataError(f"{path.name} has blank cells on line(s): {list(bad_rows)}")

    return table


def load_fund_list(path: Path = FUNDS_CSV) -> pd.DataFrame:
    """Load funds.csv: the short fund name used in holdings -> its scheme code.

    Returns:
        DataFrame with columns fund_name, scheme_code, category.
    """
    funds = _read_csv_with_columns(path, ["fund_name", "scheme_code", "category"])
    funds["fund_name"] = funds["fund_name"].str.strip()

    if funds["fund_name"].duplicated().any():
        duplicates = funds.loc[funds["fund_name"].duplicated(), "fund_name"].tolist()
        raise DataError(f"{path.name} lists these funds more than once: {duplicates}")

    funds["scheme_code"] = funds["scheme_code"].astype(int)
    return funds


def load_holdings(path: Path = HOLDINGS_CSV) -> pd.DataFrame:
    """Load and validate holdings.csv.

    Checks:
    - columns fund_name, stock_name, weight_pct exist and have no blanks
    - weight_pct is a number between 0 (exclusive) and 100
    - the same stock isn't listed twice for one fund
    - each fund's weights add up to at most 100%

    Returns:
        DataFrame with columns fund_name, stock_name, weight_pct.
    """
    holdings = _read_csv_with_columns(path, ["fund_name", "stock_name", "weight_pct"])

    # Extra spaces would make "ICICI Bank" and "ICICI Bank " two different stocks.
    holdings["fund_name"] = holdings["fund_name"].astype(str).str.strip()
    holdings["stock_name"] = holdings["stock_name"].astype(str).str.strip()

    holdings["weight_pct"] = pd.to_numeric(holdings["weight_pct"], errors="coerce")
    if holdings["weight_pct"].isna().any():
        bad_rows = holdings[holdings["weight_pct"].isna()].index + 2
        raise DataError(f"{path.name}: weight_pct is not a number on line(s): {list(bad_rows)}")

    out_of_range = (holdings["weight_pct"] <= 0) | (holdings["weight_pct"] > 100)
    if out_of_range.any():
        bad_rows = holdings[out_of_range].index + 2
        raise DataError(f"{path.name}: weight_pct must be between 0 and 100 (line(s): {list(bad_rows)})")

    is_duplicate = holdings.duplicated(subset=["fund_name", "stock_name"], keep=False)
    if is_duplicate.any():
        pairs = holdings.loc[is_duplicate, ["fund_name", "stock_name"]].drop_duplicates()
        examples = [f"{row.fund_name} / {row.stock_name}" for row in pairs.itertuples()]
        raise DataError(f"{path.name}: stock listed twice in the same fund: {examples}")

    totals = holdings.groupby("fund_name")["weight_pct"].sum()
    too_big = totals[totals > 100 + WEIGHT_TOTAL_TOLERANCE]
    if not too_big.empty:
        details = [f"{fund} ({total:.1f}%)" for fund, total in too_big.items()]
        raise DataError(f"{path.name}: weights add up to more than 100% for: {details}")

    return holdings


# ---------------------------------------------------------------------------
# Aligning funds and computing returns
# ---------------------------------------------------------------------------
def build_nav_table(nav_by_fund: dict[str, pd.Series]) -> pd.DataFrame:
    """Put several funds' NAVs side by side, keeping only dates ALL funds share.

    Funds start on different dates and sometimes miss a day. An inner join
    keeps just the common dates, so every fund is measured over the same days.

    Args:
        nav_by_fund: {fund name: NAV Series indexed by date}

    Returns:
        DataFrame: one row per common date, one column per fund.
    """
    if not nav_by_fund:
        raise DataError("No funds selected.")

    nav_table = pd.concat(nav_by_fund, axis=1, join="inner").sort_index()

    if len(nav_table) < MIN_COMMON_DAYS:
        newest_start = max(series.index.min() for series in nav_by_fund.values())
        raise DataError(
            f"These funds only share {len(nav_table)} days of NAV history "
            f"(need at least {MIN_COMMON_DAYS}, about one year). The youngest fund "
            f"started on {newest_start:%d %b %Y}. Try removing it."
        )
    return nav_table


def navs_to_returns(nav_table: pd.DataFrame) -> pd.DataFrame:
    """Convert NAVs to simple daily returns: today / previous day - 1.

    Example: NAV 10.0 -> 10.5 gives a return of 0.05 (+5%).
    The first row has no "previous day", so it is dropped.

    Args:
        nav_table: NAVs (rows = dates, columns = funds), already aligned.

    Returns:
        DataFrame of daily returns as decimals (0.01 = 1%).
    """
    returns = nav_table.pct_change()
    return returns.dropna()


def get_aligned_returns(fund_names: list[str], fund_list: pd.DataFrame | None = None) -> pd.DataFrame:
    """Fetch NAVs for the chosen funds, align them, and return daily returns.

    Args:
        fund_names: Short names from funds.csv, e.g. ["HDFC Flexi Cap", "SBI Large Cap"].
        fund_list: Output of load_fund_list(); loaded from disk if not given.

    Returns:
        DataFrame of daily returns, one column per fund, common dates only.
    """
    if fund_list is None:
        fund_list = load_fund_list()

    code_by_name = dict(zip(fund_list["fund_name"], fund_list["scheme_code"]))
    unknown = [name for name in fund_names if name not in code_by_name]
    if unknown:
        raise DataError(f"Unknown fund(s): {unknown}. Add them to funds.csv first.")

    nav_by_fund = {name: fetch_nav_history(code_by_name[name]) for name in fund_names}
    nav_table = build_nav_table(nav_by_fund)
    return navs_to_returns(nav_table)
