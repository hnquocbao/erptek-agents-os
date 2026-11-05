"""Model-backed retrievers and rerankers for kb-bench.

Nothing here runs at import time. Every factory raises `bench.Skipped` with a clear
message when weights or an API are not reachable, so `python bench.py models` always
finishes and its report lists what was skipped and why.

Environment
  HF_ENDPOINT                 default https://huggingface.co (set to a mirror if you have one)
  HF_HUB_OFFLINE=1            use only models already in the local cache / local paths
  KB_BENCH_ST_BGE_M3 ...      optional local path overriding a Hugging Face model id (see MODEL_SPECS)
  KB_BENCH_EMBED_BASE_URL     OpenAI-compatible base, e.g. https://api.openai.com/v1
  KB_BENCH_EMBED_API_KEY      bearer key for the embeddings endpoint
  KB_BENCH_EMBED_MODEL        e.g. text-embedding-3-large
  KB_BENCH_EMBED_QUERY_PREFIX / KB_BENCH_EMBED_DOC_PREFIX   optional text prefixes
  KB_BENCH_RERANK_BASE_URL    Cohere/Jina/Voyage style endpoint with POST {base}/rerank
  KB_BENCH_RERANK_API_KEY, KB_BENCH_RERANK_MODEL

These variables are deliberately separate from any ANTHROPIC_* or session credentials.
"""
from __future__ import annotations

import functools
import hashlib
import os
import time
from pathlib import Path

from bench import Chunk, Hybrid, Retriever, Skipped, strip_diacritics  # noqa: F401

CACHE_DIR = Path(__file__).resolve().parent / ".cache"

# env-var suffix -> (hf id, query prefix, doc prefix, segment with pyvi first, max seq len)
MODEL_SPECS = {
    "st_bge_m3": ("BAAI/bge-m3", "", "", False, 512),
    "st_multilingual_e5_large": ("intfloat/multilingual-e5-large", "query: ", "passage: ", False, 512),
    "st_aiteamvn_vi_embedding": ("AITeamVN/Vietnamese_Embedding", "", "", False, 512),
    # PhoBERT based: its model card asks for word-segmented input.
    "st_dangvantuan_vi_embedding": ("dangvantuan/vietnamese-embedding", "", "", True, 256),
}
RERANKER_ID = "BAAI/bge-reranker-v2-m3"

DESCRIPTIONS = {
    **{k: f"sentence-transformers `{v[0]}` dense retrieval (cosine)" for k, v in MODEL_SPECS.items()},
    "api_embeddings": "OpenAI-compatible /v1/embeddings (model from KB_BENCH_EMBED_MODEL)",
    "rerank_bge_v2m3": f"`{RERANKER_ID}` cross-encoder over the top 30 chunks of the best hybrid",
    "rerank_api": "API reranker (POST /rerank) over the top 30 chunks of the best hybrid",
}


def environment_note() -> str:
    hf = os.environ.get("HF_ENDPOINT", "https://huggingface.co")
    return (f"Environment: HF endpoint `{hf}`, HF_HUB_OFFLINE={os.environ.get('HF_HUB_OFFLINE', '0')}, "
            f"embeddings API {'set' if os.environ.get('KB_BENCH_EMBED_BASE_URL') else 'not set'}, "
            f"rerank API {'set' if os.environ.get('KB_BENCH_RERANK_BASE_URL') else 'not set'}.")


# ---------------------------------------------------------------- availability

def check_hf(model_id: str, timeout: float = 6.0) -> None:
    """Raise Skipped unless the model can be loaded (local path, offline cache, or reachable hub)."""
    if Path(model_id).exists() or os.environ.get("HF_HUB_OFFLINE") == "1":
        return
    import requests
    endpoint = os.environ.get("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
    url = f"{endpoint}/{model_id}/resolve/main/config.json"
    try:
        r = requests.head(url, timeout=timeout, allow_redirects=True)
    except Exception as e:  # noqa: BLE001
        raise Skipped(f"{endpoint} unreachable ({type(e).__name__}); weights for {model_id} cannot be downloaded")
    if r.status_code >= 400:
        raise Skipped(f"{endpoint} answered HTTP {r.status_code} for {model_id}; weights cannot be downloaded "
                      f"(allow huggingface.co and cdn-lfs.huggingface.co / *.hf.co, or set HF_ENDPOINT/HF_HUB_OFFLINE)")


def _import_st():
    try:
        import sentence_transformers  # noqa: F401
        return sentence_transformers
    except ImportError:
        raise Skipped("sentence-transformers not installed (pip install -r requirements-models.txt)")


# --------------------------------------------------------------------- dense

class Dense(Retriever):
    """Dense retrieval with an injected `encode(texts, is_query) -> ndarray (n, d), L2-normalised`.

    Document embeddings are cached on disk by (cache_key, text hash) so reruns are cheap.
    """

    def __init__(self, name, encode, cache_key=None):
        self.name, self.encode, self.cache_key = name, encode, cache_key

    def build(self, chunks):
        import numpy as np
        self.chunks = chunks
        texts = [c.index_text for c in chunks]
        path = None
        if self.cache_key:
            h = hashlib.sha1("\n".join(texts).encode()).hexdigest()[:16]
            CACHE_DIR.mkdir(exist_ok=True)
            path = CACHE_DIR / f"{self.cache_key.replace('/', '_')}-{h}.npy"
            if path.exists():
                self.D = np.load(path)
                return
        self.D = np.asarray(self.encode(texts, False), dtype="float32")
        if path:
            np.save(path, self.D)

    def search(self, query, k=50):
        import numpy as np
        q = np.asarray(self.encode([query], True), dtype="float32")[0]
        s = self.D @ q
        idx = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in idx]


@functools.lru_cache(maxsize=None)
def _st_encoder(name: str):
    """Load a sentence-transformers model once per process; returns (encode, cache_key)."""
    model_id, qp, dp, segment, max_len = MODEL_SPECS[name]
    model_id = os.environ.get(f"KB_BENCH_{name.upper()}", model_id)
    check_hf(model_id)
    _import_st()
    from sentence_transformers import SentenceTransformer
    try:
        model = SentenceTransformer(model_id)
        model.max_seq_length = max_len
    except Exception as e:  # noqa: BLE001
        raise Skipped(f"could not load {model_id}: {type(e).__name__}: {e}")
    seg = None
    if segment:
        from pyvi import ViTokenizer
        seg = ViTokenizer.tokenize

    def encode(texts, is_query):
        texts = [(qp if is_query else dp) + (seg(t) if seg else t) for t in texts]
        return model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False)
    return encode, model_id


def sentence_transformer(name: str):
    encode, model_id = _st_encoder(name)
    return Dense(name, encode, cache_key=model_id)


class OpenAIEmbeddings:
    """Minimal client for any OpenAI-compatible `/embeddings` endpoint."""

    def __init__(self, base_url, api_key, model, q_prefix="", d_prefix="", batch=64, session=None):
        import requests
        self.url = base_url.rstrip("/") + "/embeddings"
        self.headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self.model, self.qp, self.dp, self.batch = model, q_prefix, d_prefix, batch
        self.http = session or requests

    def __call__(self, texts, is_query):
        import numpy as np
        out = []
        for i in range(0, len(texts), self.batch):
            part = [(self.qp if is_query else self.dp) + t for t in texts[i:i + self.batch]]
            for attempt in range(4):
                r = self.http.post(self.url, headers=self.headers, json={"model": self.model, "input": part}, timeout=60)
                if r.status_code in (429, 500, 502, 503) and attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                r.raise_for_status()
                break
            data = sorted(r.json()["data"], key=lambda d: d["index"])
            out.extend(d["embedding"] for d in data)
        m = np.asarray(out, dtype="float32")
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


def api_embeddings():
    base, key, model = (os.environ.get(f"KB_BENCH_EMBED_{x}") for x in ("BASE_URL", "API_KEY", "MODEL"))
    if not (base and key and model):
        raise Skipped("set KB_BENCH_EMBED_BASE_URL, KB_BENCH_EMBED_API_KEY and KB_BENCH_EMBED_MODEL")
    enc = OpenAIEmbeddings(base, key, model, os.environ.get("KB_BENCH_EMBED_QUERY_PREFIX", ""),
                           os.environ.get("KB_BENCH_EMBED_DOC_PREFIX", ""))
    return Dense("api_embeddings", enc, cache_key=f"api-{model}")


# ------------------------------------------------------------------ rerankers

class CrossEncoderReranker:
    def __init__(self, model_id=RERANKER_ID):
        check_hf(model_id)
        _import_st()
        from sentence_transformers import CrossEncoder
        try:
            self.model = CrossEncoder(model_id, max_length=512)
        except Exception as e:  # noqa: BLE001
            raise Skipped(f"could not load {model_id}: {type(e).__name__}: {e}")

    def score(self, query: str, texts: list[str]) -> list[float]:
        return [float(s) for s in self.model.predict([(query, t) for t in texts], show_progress_bar=False)]


class APIReranker:
    def __init__(self, base_url, api_key, model, session=None):
        import requests
        self.url = base_url.rstrip("/") + "/rerank"
        self.headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self.model = model
        self.http = session or requests

    def score(self, query, texts):
        r = self.http.post(self.url, headers=self.headers, timeout=60,
                           json={"model": self.model, "query": query, "documents": texts, "top_n": len(texts)})
        r.raise_for_status()
        scores = [0.0] * len(texts)
        for x in r.json()["results"]:
            scores[x["index"]] = float(x["relevance_score"])
        return scores


def api_reranker():
    base, key, model = (os.environ.get(f"KB_BENCH_RERANK_{x}") for x in ("BASE_URL", "API_KEY", "MODEL"))
    if not (base and key and model):
        raise Skipped("set KB_BENCH_RERANK_BASE_URL, KB_BENCH_RERANK_API_KEY and KB_BENCH_RERANK_MODEL")
    return APIReranker(base, key, model)


class Rerank(Retriever):
    """Rerank the top `depth` chunks of a first-stage retriever."""

    def __init__(self, name, base: Retriever, reranker, depth=30):
        self.name, self.base, self.reranker, self.depth = name, base, reranker, depth

    def build(self, chunks):
        self.chunks = chunks
        self.base.build(chunks)

    def search(self, query, k=50):
        cands = self.base.search(query, self.depth)
        if not cands:
            return []
        scores = self.reranker.score(query, [self.chunks[i].index_text for i, _ in cands])
        order = sorted(zip((i for i, _ in cands), scores), key=lambda x: -x[1])
        return order[:k]


# --------------------------------------------------------------------- matrix

def registry(base_registry: dict) -> dict:
    """All model retrievers by name (for `bench.py run`)."""
    reg = {n: (lambda n=n: sentence_transformer(n)) for n in MODEL_SPECS}
    reg["api_embeddings"] = api_embeddings
    return reg


def model_matrix(base_registry: dict) -> dict:
    """Ordered name -> factory: baselines for reference, dense, dense+BM25 hybrids, rerankers.

    A hybrid or reranker whose dense part is unavailable is reported as skipped with the
    same reason, not silently dropped.
    """
    from bench import BM25, tokenize_nodiac

    matrix = {"bm25_nodiac": base_registry["bm25_nodiac"], "hybrid_bm25_char": base_registry["hybrid_bm25_char"]}
    dense = {n: (lambda n=n: sentence_transformer(n)) for n in MODEL_SPECS}
    dense["api_embeddings"] = api_embeddings
    hybrids = {}
    for n, f in dense.items():
        matrix[n] = f

    def make_hybrid(n, f):
        return lambda: Hybrid(f"hybrid_{n}+bm25", [f(), BM25("bm25_nodiac", tokenize_nodiac)])
    for n, f in dense.items():
        hybrids[f"hybrid_{n}+bm25"] = make_hybrid(n, f)
    matrix.update(hybrids)

    # Rerankers run on the first hybrid whose dense model loads, else on the lexical hybrid.
    def first_stage():
        for n, f in hybrids.items():
            try:
                return f()
            except Skipped:
                continue
        return base_registry["hybrid_bm25_char"]()
    matrix["rerank_bge_v2m3"] = lambda: Rerank("rerank_bge_v2m3", first_stage(), CrossEncoderReranker())
    matrix["rerank_api"] = lambda: Rerank("rerank_api", first_stage(), api_reranker())
    return matrix
