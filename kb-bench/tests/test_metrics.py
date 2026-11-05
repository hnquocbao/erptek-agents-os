import math

import pytest

from bench import hit_at_k, recall_at_k, reciprocal_rank, collapse_to_docs, Chunk, percentile, rrf


def test_recall_at_k_toy():
    ranked = ["d3", "d1", "d9", "d2", "d7"]
    relevant = ["d1", "d2"]
    assert recall_at_k(ranked, relevant, 1) == 0.0
    assert recall_at_k(ranked, relevant, 2) == 0.5
    assert recall_at_k(ranked, relevant, 5) == 1.0
    assert recall_at_k(ranked, ["zzz"], 5) == 0.0


def test_reciprocal_rank_toy():
    assert reciprocal_rank(["a", "b", "c"], ["a"]) == 1.0
    assert reciprocal_rank(["a", "b", "c"], ["c", "b"]) == pytest.approx(0.5)  # first hit at rank 2
    assert reciprocal_rank(["a", "b", "c"], ["x"]) == 0.0
    # a hit beyond the cut-off does not count
    ranked = [f"d{i}" for i in range(12)]
    assert reciprocal_rank(ranked, ["d11"], k=10) == 0.0
    assert reciprocal_rank(ranked, ["d9"], k=10) == pytest.approx(0.1)


def test_mean_over_queries_toy():
    queries = [(["a", "b"], ["a"]), (["x", "a"], ["a"]), (["x", "y"], ["a"])]
    mrr = sum(reciprocal_rank(r, rel) for r, rel in queries) / len(queries)
    assert mrr == pytest.approx((1 + 0.5 + 0) / 3)


def test_collapse_to_docs_keeps_best_chunk_order():
    chunks = [Chunk("A", "A#0", ""), Chunk("A", "A#1", ""), Chunk("B", "B#0", "")]
    assert collapse_to_docs([(1, .9), (2, .8), (0, .7)], chunks) == ["A", "B"]


def test_rrf_prefers_items_ranked_high_in_both():
    a = [(1, 3.0), (2, 2.0), (3, 1.0)]
    b = [(2, 9.0), (1, 8.0), (4, 1.0)]
    fused = [i for i, _ in rrf([a, b])]
    assert fused[:2] == [1, 2] or fused[:2] == [2, 1]
    assert set(fused) == {1, 2, 3, 4}


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert percentile([], 0.5) == 0.0
    assert math.isclose(percentile(list(range(1, 101)), 0.95), 95)


def test_hit_at_k():
    assert hit_at_k(["a", "b", "c"], ["c", "z"], 2) == 0.0
    assert hit_at_k(["a", "b", "c"], ["c", "z"], 3) == 1.0
