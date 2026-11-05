"""Model plumbing tested without any weights: fake encoder plus a local HTTP server."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

import bench
import models


def hash_encode(texts, is_query):
    """Bag-of-hashed-words encoder, L2 normalised."""
    out = np.zeros((len(texts), 64), dtype="float32")
    for i, t in enumerate(texts):
        for w in bench.tokenize_nodiac(t):
            out[i, hash(w) % 64] += 1
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def small_chunks():
    return [bench.Chunk("a", "a#0", "quy trinh tao san pham"), bench.Chunk("b", "b#0", "ty gia tu dong moi ngay"),
            bench.Chunk("c", "c#0", "giao hang dropship gearment")]


def test_dense_retriever_ranks_matching_chunk_first(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "CACHE_DIR", tmp_path)
    r = models.Dense("fake", hash_encode, cache_key="fake")
    ch = small_chunks()
    r.build(ch)
    assert r.search("ty gia", 3)[0][0] == 1
    r2 = models.Dense("fake", lambda *a: (_ for _ in ()).throw(AssertionError("cache not used")), cache_key="fake")
    r2.build(ch)  # served from the .npy cache, encoder must not be called
    assert r2.D.shape == (3, 64)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.headers["Authorization"] == "Bearer k"
        if self.path.endswith("/embeddings"):
            vecs = hash_encode(body["input"], False)
            data = [{"index": i, "embedding": v.tolist()} for i, v in reversed(list(enumerate(vecs)))]
            resp = {"data": data}
        else:  # /rerank: score = number of shared words with the query
            q = set(body["query"].split())
            resp = {"results": [{"index": i, "relevance_score": len(q & set(d.split()))}
                                for i, d in enumerate(body["documents"])]}
        raw = json.dumps(resp).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@pytest.fixture()
def server():
    s = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/v1"
    s.shutdown()


def test_openai_embeddings_client_and_api_reranker(server, tmp_path, monkeypatch):
    monkeypatch.setattr(models, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("KB_BENCH_EMBED_BASE_URL", server)
    monkeypatch.setenv("KB_BENCH_EMBED_API_KEY", "k")
    monkeypatch.setenv("KB_BENCH_EMBED_MODEL", "m")
    r = models.api_embeddings()
    r.build(small_chunks())
    assert r.search("giao hang", 3)[0][0] == 2  # also proves out-of-order `index` handling
    rr = models.APIReranker(server, "k", "m")
    rer = models.Rerank("rr", bench.BM25("b", bench.tokenize_nodiac), rr, depth=3)
    rer.build(small_chunks())
    assert rer.search("gearment", 3)[0][0] == 2


def test_models_skip_cleanly_without_config(monkeypatch):
    for v in ("KB_BENCH_EMBED_BASE_URL", "KB_BENCH_EMBED_API_KEY", "KB_BENCH_RERANK_BASE_URL"):
        monkeypatch.delenv(v, raising=False)
    with pytest.raises(bench.Skipped, match="KB_BENCH_EMBED_BASE_URL"):
        models.api_embeddings()
    with pytest.raises(bench.Skipped, match="KB_BENCH_RERANK_BASE_URL"):
        models.api_reranker()


def test_hf_unreachable_is_a_skip(monkeypatch):
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.setenv("HF_ENDPOINT", "http://127.0.0.1:9")  # nothing listens here
    with pytest.raises(bench.Skipped, match="unreachable"):
        models.check_hf("BAAI/bge-m3", timeout=2)


def test_model_matrix_lists_every_requested_model():
    names = set(models.model_matrix(bench.baseline_registry()))
    for need in ("st_bge_m3", "st_multilingual_e5_large", "st_aiteamvn_vi_embedding",
                 "st_dangvantuan_vi_embedding", "api_embeddings", "rerank_bge_v2m3", "rerank_api"):
        assert need in names
