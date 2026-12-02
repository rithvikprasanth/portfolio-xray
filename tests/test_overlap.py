"""Tests for src/overlap.py using the hand-worked Fund A / Fund B example."""

import numpy as np
import pytest

from src import overlap
from src.data import DataError


def test_jaccard_counts_names_only():
    # {X, Y, Z} and {X, Y, W}: 2 shared out of 4 distinct stocks.
    assert overlap.jaccard_similarity({"X", "Y", "Z"}, {"X", "Y", "W"}) == 0.5


def test_jaccard_of_two_empty_funds_is_zero():
    assert overlap.jaccard_similarity(set(), set()) == 0.0


def test_weighted_overlap_takes_the_smaller_weight(tiny_holdings):
    matrix = overlap.build_weight_matrix(tiny_holdings, ["A", "B"])
    # X: min(40, 20) = 20, Y: min(30, 35) = 30 -> 50
    assert overlap.weighted_overlap(matrix.loc["A"], matrix.loc["B"]) == pytest.approx(50.0)


def test_pairwise_overlap_table(tiny_holdings):
    pairs = overlap.pairwise_overlap(tiny_holdings, ["A", "B", "C"])
    first = pairs.iloc[0]
    assert (first.fund_a, first.fund_b) == ("A", "B")
    assert first.common_stocks == 2
    assert first.jaccard_pct == pytest.approx(50.0)
    assert first.weighted_overlap_pct == pytest.approx(50.0)
    # C shares nothing with A or B.
    assert (pairs.iloc[1:]["weighted_overlap_pct"] == 0).all()


def test_overlap_matrix_is_symmetric_with_empty_diagonal(tiny_holdings):
    pairs = overlap.pairwise_overlap(tiny_holdings, ["A", "B", "C"])
    matrix = overlap.overlap_matrix(pairs, ["A", "B", "C"], "weighted_overlap_pct")
    assert np.isnan(matrix.loc["A", "A"])
    assert matrix.loc["A", "B"] == matrix.loc["B", "A"] == pytest.approx(50.0)


def test_common_stocks_sorted_by_contribution(tiny_holdings):
    shared = overlap.common_stocks(tiny_holdings, "A", "B")
    assert list(shared["stock_name"]) == ["Y", "X"]
    assert list(shared["overlap_contribution"]) == [30.0, 20.0]


@pytest.mark.parametrize(
    ("overlap_pct", "expected_phrase"),
    [(64, "adds little diversification"), (30, "meaningful part"), (5, "mostly different")],
)
def test_verdict_thresholds(overlap_pct, expected_phrase):
    assert expected_phrase in overlap.overlap_verdict("A", "B", overlap_pct)


@pytest.mark.parametrize("fund_names", [["A"], ["A", "A"], ["A", "Missing"]])
def test_bad_fund_selections_raise(tiny_holdings, fund_names):
    with pytest.raises(DataError):
        overlap.pairwise_overlap(tiny_holdings, fund_names)


def test_kmeans_separates_two_obvious_groups():
    points = np.array([[0.0, 0.0], [0.1, 0.0], [5.0, 5.0], [5.1, 5.0]])
    result = overlap.kmeans(points, k=2)
    assert result.labels[0] == result.labels[1]
    assert result.labels[2] == result.labels[3]
    assert result.labels[0] != result.labels[2]


def test_silhouette_by_hand():
    # Points 0 and 1 on a line, cluster [0, 0] vs [10]. For point 0: a = 1, b = 10.
    points = np.array([[0.0], [1.0], [10.0]])
    labels = np.array([0, 0, 1])
    s0 = (10 - 1) / 10
    s1 = (9 - 1) / 9
    s2 = 0.0  # alone in its cluster
    assert overlap.silhouette_score(points, labels) == pytest.approx((s0 + s1 + s2) / 3)


def test_cluster_funds_needs_three_funds(tiny_holdings):
    assert overlap.cluster_funds(tiny_holdings, ["A", "B"]) is None
    result = overlap.cluster_funds(tiny_holdings, ["A", "B", "C"])
    # A and B overlap; C holds something else entirely.
    assert result.cluster_by_fund["A"] == result.cluster_by_fund["B"] != result.cluster_by_fund["C"]
