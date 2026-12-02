"""Overlap Finder: how similar are the stock holdings of several funds?

What lives here:
- build_weight_matrix()   -> funds x stocks table of weights (0 if not held)
- jaccard_similarity()    -> shared stocks / all unique stocks
- weighted_overlap()      -> sum of min(weight in A, weight in B)
- pairwise_overlap()      -> both scores for every pair of funds
- overlap_matrix()        -> square table for a heatmap
- common_stocks()         -> the shared stocks of two funds, biggest first
- overlap_verdict()       -> a plain-English sentence for one pair
- kmeans(), silhouette_score(), cluster_funds() -> group similar funds

All functions are plain Python/NumPy/Pandas so they can be tested on their own.
"""

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd

from src.data import DataError

# Verdict thresholds for weighted overlap (in %).
HIGH_OVERLAP_PCT = 50.0
MODERATE_OVERLAP_PCT = 25.0


# ---------------------------------------------------------------------------
# Preparing the data
# ---------------------------------------------------------------------------
def _check_fund_names(holdings: pd.DataFrame, fund_names: list[str]) -> None:
    """Raise DataError if fewer than 2 funds are given or any is unknown."""
    if len(fund_names) < 2:
        raise DataError("Pick at least 2 funds to compare.")

    if len(set(fund_names)) != len(fund_names):
        raise DataError("The same fund was selected more than once.")

    known_funds = set(holdings["fund_name"])
    unknown = [name for name in fund_names if name not in known_funds]
    if unknown:
        raise DataError(f"No holdings data for: {unknown}")


def build_weight_matrix(holdings: pd.DataFrame, fund_names: list[str]) -> pd.DataFrame:
    """Turn the long holdings table into a funds x stocks table.

    Example result:
                  X     Y     Z     W
        Fund A  40.0  30.0  10.0   0.0
        Fund B  20.0  35.0   0.0  25.0

    Args:
        holdings: Output of data.load_holdings().
        fund_names: The funds to include, in the order you want the rows.

    Returns:
        DataFrame with one row per fund and one column per stock (weights in %).
    """
    _check_fund_names(holdings, fund_names)

    selected = holdings[holdings["fund_name"].isin(fund_names)]
    # Whole-number weights (e.g. 40) would make pandas fill gaps with 0.0 into
    # an integer column, which future pandas versions will reject.
    selected = selected.astype({"weight_pct": float})
    matrix = selected.pivot_table(
        index="fund_name",
        columns="stock_name",
        values="weight_pct",
        aggfunc="sum",
        fill_value=0.0,
    )
    return matrix.reindex(fund_names)


# ---------------------------------------------------------------------------
# Overlap scores
# ---------------------------------------------------------------------------
def jaccard_similarity(stocks_a: set[str], stocks_b: set[str]) -> float:
    """Shared stocks divided by all unique stocks (0.0 to 1.0).

    Example: {X, Y, Z} and {X, Y, W} share 2 of 4 unique stocks -> 0.5
    """
    all_stocks = stocks_a | stocks_b
    if not all_stocks:
        return 0.0
    shared_stocks = stocks_a & stocks_b
    return len(shared_stocks) / len(all_stocks)


def weighted_overlap(weights_a: pd.Series, weights_b: pd.Series) -> float:
    """Sum of the smaller weight of each stock both funds hold (in %).

    Example: X is 40% in A and 20% in B -> counts 20.
             Y is 30% in A and 35% in B -> counts 30.  Total = 50%.

    Both Series must be indexed by stock name; missing stocks count as 0.
    """
    weights_a, weights_b = weights_a.align(weights_b, fill_value=0.0)
    smaller_weights = np.minimum(weights_a, weights_b)
    return float(smaller_weights.sum())


def pairwise_overlap(holdings: pd.DataFrame, fund_names: list[str]) -> pd.DataFrame:
    """Compute Jaccard and weighted overlap for every pair of funds.

    Returns:
        DataFrame with columns fund_a, fund_b, common_stocks,
        jaccard_pct, weighted_overlap_pct. Sorted by weighted overlap,
        highest first.
    """
    matrix = build_weight_matrix(holdings, fund_names)

    rows = []
    for fund_a, fund_b in combinations(fund_names, 2):
        weights_a = matrix.loc[fund_a]
        weights_b = matrix.loc[fund_b]
        stocks_a = set(weights_a[weights_a > 0].index)
        stocks_b = set(weights_b[weights_b > 0].index)

        rows.append(
            {
                "fund_a": fund_a,
                "fund_b": fund_b,
                "common_stocks": len(stocks_a & stocks_b),
                "jaccard_pct": round(jaccard_similarity(stocks_a, stocks_b) * 100, 1),
                "weighted_overlap_pct": round(weighted_overlap(weights_a, weights_b), 1),
            }
        )

    pairs = pd.DataFrame(rows)
    pairs = pairs.sort_values("weighted_overlap_pct", ascending=False)
    return pairs.reset_index(drop=True)


def overlap_matrix(pairs: pd.DataFrame, fund_names: list[str], score_column: str) -> pd.DataFrame:
    """Square funds x funds table of one score, for drawing a heatmap.

    The diagonal (a fund compared with itself) is left empty (NaN), because
    "100% similar to itself" adds nothing and would dominate the colour scale.

    Args:
        pairs: Output of pairwise_overlap().
        fund_names: Row/column order.
        score_column: "jaccard_pct" or "weighted_overlap_pct".
    """
    matrix = pd.DataFrame(np.nan, index=fund_names, columns=fund_names)
    for row in pairs.itertuples():
        score = getattr(row, score_column)
        matrix.loc[row.fund_a, row.fund_b] = score
        matrix.loc[row.fund_b, row.fund_a] = score
    return matrix


def common_stocks(holdings: pd.DataFrame, fund_a: str, fund_b: str, top_n: int = 10) -> pd.DataFrame:
    """The stocks two funds share, ordered by how much they add to the overlap.

    Returns:
        DataFrame with columns stock_name, weight_a, weight_b,
        overlap_contribution (= the smaller of the two weights).
    """
    matrix = build_weight_matrix(holdings, [fund_a, fund_b])
    weights_a = matrix.loc[fund_a]
    weights_b = matrix.loc[fund_b]

    is_shared = (weights_a > 0) & (weights_b > 0)
    shared = pd.DataFrame(
        {
            "stock_name": matrix.columns[is_shared],
            "weight_a": weights_a[is_shared].values,
            "weight_b": weights_b[is_shared].values,
        }
    )
    shared["overlap_contribution"] = np.minimum(shared["weight_a"], shared["weight_b"])
    shared = shared.sort_values("overlap_contribution", ascending=False)
    return shared.head(top_n).reset_index(drop=True)


def overlap_verdict(fund_a: str, fund_b: str, weighted_overlap_pct: float) -> str:
    """A plain-English sentence describing how much two funds overlap."""
    summary = f"{fund_a} and {fund_b} are {weighted_overlap_pct:.0f}% the same by weight"

    if weighted_overlap_pct >= HIGH_OVERLAP_PCT:
        return f"{summary}; holding both adds little diversification."
    if weighted_overlap_pct >= MODERATE_OVERLAP_PCT:
        return f"{summary}; they share a meaningful part of their portfolios."
    return f"{summary}; they hold mostly different stocks."


# ---------------------------------------------------------------------------
# K-means clustering (written in NumPy so we don't need scikit-learn)
# ---------------------------------------------------------------------------
@dataclass
class KMeansResult:
    """Output of one k-means run."""

    labels: np.ndarray      # group number of each point, e.g. [0, 0, 1]
    centroids: np.ndarray   # centre of each group
    inertia: float          # sum of squared distances to own centre (lower = tighter)


@dataclass
class ClusteringResult:
    """Output of cluster_funds()."""

    k: int
    cluster_by_fund: dict[str, int]
    silhouette_by_k: dict[int, float] = field(default_factory=dict)
    inertia_by_k: dict[int, float] = field(default_factory=dict)


def _squared_distances(points: np.ndarray, centroids: np.ndarray) -> np.ndarray:
    """Squared distance from every point to every centroid (points x centroids)."""
    differences = points[:, np.newaxis, :] - centroids[np.newaxis, :, :]
    return (differences**2).sum(axis=2)


def _kmeans_single_run(points: np.ndarray, k: int, rng: np.random.Generator, max_iterations: int) -> KMeansResult:
    """One k-means run from one random start."""
    start_indices = rng.choice(len(points), size=k, replace=False)
    centroids = points[start_indices].copy()
    labels = np.zeros(len(points), dtype=int)

    for _ in range(max_iterations):
        # Step 1: assign each point to its nearest centroid.
        new_labels = _squared_distances(points, centroids).argmin(axis=1)

        # Step 2: move each centroid to the average of its points.
        for cluster in range(k):
            members = points[new_labels == cluster]
            if len(members) > 0:
                centroids[cluster] = members.mean(axis=0)

        # Stop when no point changed group.
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels

    distances = _squared_distances(points, centroids)
    inertia = float(distances[np.arange(len(points)), labels].sum())
    return KMeansResult(labels=labels, centroids=centroids, inertia=inertia)


def kmeans(points: np.ndarray, k: int, n_restarts: int = 10, max_iterations: int = 100, seed: int = 42) -> KMeansResult:
    """Group points into k clusters.

    K-means can get stuck depending on where it starts, so we run it
    `n_restarts` times from different random starts and keep the tightest
    result (lowest inertia). A fixed seed makes results repeatable.
    """
    if not 1 <= k <= len(points):
        raise ValueError(f"k must be between 1 and the number of points ({len(points)}).")

    rng = np.random.default_rng(seed)
    best_result = None
    for _ in range(n_restarts):
        result = _kmeans_single_run(points, k, rng, max_iterations)
        if best_result is None or result.inertia < best_result.inertia:
            best_result = result
    return best_result


def silhouette_score(points: np.ndarray, labels: np.ndarray) -> float:
    """How well separated the clusters are: from -1 (bad) to 1 (great).

    For each point:
      a = average distance to the other points in its own cluster
      b = average distance to the points of the nearest other cluster
      s = (b - a) / max(a, b)
    The score is the average s over all points. A point alone in its
    cluster gets s = 0 (the usual convention).
    """
    distances = np.sqrt(_squared_distances(points, points))
    scores = []

    for i in range(len(points)):
        same_cluster = (labels == labels[i]) & (np.arange(len(points)) != i)
        if not same_cluster.any():
            scores.append(0.0)
            continue

        a = distances[i, same_cluster].mean()
        b = min(
            distances[i, labels == other].mean()
            for other in np.unique(labels)
            if other != labels[i]
        )
        scores.append((b - a) / max(a, b) if max(a, b) > 0 else 0.0)

    return float(np.mean(scores))


def cluster_funds(holdings: pd.DataFrame, fund_names: list[str], k: int | None = None) -> ClusteringResult | None:
    """Group similar funds with k-means on their holdings.

    Each fund's weights are scaled to add up to 1 first. Funds disclose
    different amounts (e.g. 68% vs 32% of the portfolio), and without
    scaling they'd be grouped by how much they disclosed, not what they hold.

    Args:
        holdings: Output of data.load_holdings().
        fund_names: Funds to group (at least 3).
        k: Number of groups. If None, every k from 2 to (funds - 1) is tried
           and the one with the best silhouette score is used.

    Returns:
        ClusteringResult, or None if there are fewer than 3 funds
        (grouping 2 funds tells you nothing the overlap score doesn't).
    """
    if len(fund_names) < 3:
        return None

    matrix = build_weight_matrix(holdings, fund_names)
    points = matrix.to_numpy()
    points = points / points.sum(axis=1, keepdims=True)

    if k is not None:
        result = kmeans(points, k)
        return ClusteringResult(k=k, cluster_by_fund=_label_funds(fund_names, result.labels))

    silhouette_by_k = {}
    inertia_by_k = {}
    labels_by_k = {}
    for candidate_k in range(2, len(fund_names)):
        result = kmeans(points, candidate_k)
        labels_by_k[candidate_k] = result.labels
        inertia_by_k[candidate_k] = round(result.inertia, 4)
        silhouette_by_k[candidate_k] = round(silhouette_score(points, result.labels), 4)

    best_k = max(silhouette_by_k, key=silhouette_by_k.get)
    return ClusteringResult(
        k=best_k,
        cluster_by_fund=_label_funds(fund_names, labels_by_k[best_k]),
        silhouette_by_k=silhouette_by_k,
        inertia_by_k=inertia_by_k,
    )


def _label_funds(fund_names: list[str], labels: np.ndarray) -> dict[str, int]:
    """Map fund -> group number, renumbered so groups appear in order 1, 2, 3..."""
    renumbered = {}
    cluster_by_fund = {}
    for fund, label in zip(fund_names, labels):
        if label not in renumbered:
            renumbered[label] = len(renumbered) + 1
        cluster_by_fund[fund] = renumbered[label]
    return cluster_by_fund
