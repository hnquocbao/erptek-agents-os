#!/usr/bin/env python3
"""Vietnamese retrieval benchmark harness for the ERPTEK knowledge engine (ADR-0007).

Subcommands
  baseline   lexical baselines that run anywhere (BM25 variants, char n-gram TF-IDF, hybrid)
  models     embedding models, API embeddings and rerankers; each one skips cleanly
             when its weights or API are not reachable (see models.py)
  validate   check the gold set against the corpus
  run        run an explicit list of retrievers: --retrievers bm25_raw,hybrid_bm25_char

Metrics are computed on documents: chunks are scored, then collapsed to documents by
their best chunk (rank order kept). recall@k = |relevant in top k| / |relevant|.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import statistics
import sys
import time
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

if __name__ == "__main__":  # models.py does `from bench import Skipped`; make it the same module object
    sys.modules.setdefault("bench", sys.modules["__main__"])

ROOT = Path(__file__).resolve().parent
CORPUS_DIR = ROOT / "corpus"
GOLD_PATH = ROOT / "gold" / "gold.jsonl"
RESULTS_DIR = ROOT / "results"

KS = (1, 5, 10)
CHUNK_TARGET, CHUNK_MAX, CHUNK_OVERLAP, CHUNK_MIN = 400, 500, 50, 150


# --------------------------------------------------------------------------- text

def strip_diacritics(s: str) -> str:
    """Lowercase and remove Vietnamese diacritics (including d-stroke -> d)."""
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return unicodedata.normalize("NFC", s).lower()


def has_diacritics(s: str) -> bool:
    return strip_diacritics(s) != unicodedata.normalize("NFC", s).lower()


_WORD = re.compile(r"\w+", re.UNICODE)


def tokenize_raw(s: str) -> list[str]:
    """Lowercased syllables / words (Vietnamese syllables are whitespace separated)."""
    return _WORD.findall(unicodedata.normalize("NFC", s).lower())


def tokenize_nodiac(s: str) -> list[str]:
    return _WORD.findall(strip_diacritics(s))


# ------------------------------------------------------------------------- corpus

@dataclass
class Doc:
    id: str
    title: str
    lang: str
    bin: str
    source_url: str
    text: str


@dataclass
class Chunk:
    doc_id: str
    chunk_id: str
    text: str
    title: str = ""

    @property
    def index_text(self) -> str:
        return f"{self.title}\n{self.text}" if self.title else self.text


def parse_front_matter(raw: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        raise ValueError("missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1].replace('\\"', '"')
            meta[k.strip()] = v
    return meta, m.group(2).lstrip("\n")


def load_corpus(path: Path = CORPUS_DIR) -> list[Doc]:
    docs = []
    for p in sorted(Path(path).glob("*.md")):
        if p.name.lower() == "readme.md":
            continue
        meta, body = parse_front_matter(p.read_text(encoding="utf-8"))
        for key in ("id", "title", "source_url", "lang", "bin"):
            if key not in meta:
                raise ValueError(f"{p.name}: front matter lacks '{key}'")
        docs.append(Doc(meta["id"], meta["title"], meta["lang"], meta["bin"], meta["source_url"], body))
    return docs


def chunk_text(text: str, target=CHUNK_TARGET, max_tokens=CHUNK_MAX, overlap=CHUNK_OVERLAP,
               min_tokens=CHUNK_MIN) -> list[str]:
    """Paragraph-aware chunker. A token is a whitespace-separated word (a Vietnamese syllable).

    Chunks close once they reach `target` tokens or when the next paragraph would push
    them past `max_tokens`; the next chunk starts with the last `overlap` tokens of the
    previous one. A short tail is merged into the previous chunk when it fits.
    """
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    pieces: list[str] = []
    for b in blocks:
        words = b.split()
        if len(words) <= max_tokens:
            pieces.append(b)
            continue
        for i in range(0, len(words), target):  # oversized block: fixed windows
            pieces.append(" ".join(words[i:i + target]))
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    new_len = 0  # tokens in cur that are not overlap
    for p in pieces:
        n = len(p.split())
        if cur and (cur_len >= target or cur_len + n > max_tokens):
            chunks.append("\n\n".join(cur))
            tail = " ".join(chunks[-1].split()[-overlap:]) if overlap else ""
            cur, cur_len, new_len = ([tail], len(tail.split()), 0) if tail else ([], 0, 0)
        cur.append(p)
        cur_len += n
        new_len += n
    if cur and new_len:
        if chunks and new_len < min_tokens and len(chunks[-1].split()) + new_len <= max_tokens + overlap:
            chunks[-1] = chunks[-1] + "\n\n" + "\n\n".join(cur[1:] if new_len != cur_len else cur)
        else:
            chunks.append("\n\n".join(cur))
    return chunks


def chunk_corpus(docs: list[Doc], with_title: bool = True, **kw) -> list[Chunk]:
    out = []
    for d in docs:
        for i, t in enumerate(chunk_text(d.text, **kw)):
            out.append(Chunk(d.id, f"{d.id}#{i}", t, d.title if with_title else ""))
    return out


# --------------------------------------------------------------------------- gold

@dataclass
class Item:
    id: str
    question: str
    lang: str
    relevant_doc_ids: list[str]
    answer_snippet: str
    difficulty: str
    tags: list[str] = field(default_factory=list)


def load_gold(path: Path = GOLD_PATH) -> list[Item]:
    items = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            items.append(Item(o["id"], o["question"], o["lang"], o["relevant_doc_ids"],
                              o["answer_snippet"], o["difficulty"], o.get("tags", [])))
    return items


def _norm_snip(s: str) -> str:
    s = re.sub(r"[*`]", "", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def validate_gold(items: list[Item], docs: list[Doc]) -> list[str]:
    """Return a list of problems (empty list = valid)."""
    errs = []
    by_id = {d.id: d for d in docs}
    seen = set()
    for it in items:
        if it.id in seen:
            errs.append(f"{it.id}: duplicate id")
        seen.add(it.id)
        if it.lang not in ("vi", "en"):
            errs.append(f"{it.id}: lang must be vi or en")
        if it.difficulty not in ("easy", "medium", "hard"):
            errs.append(f"{it.id}: bad difficulty {it.difficulty!r}")
        if not it.question.strip() or not it.answer_snippet.strip():
            errs.append(f"{it.id}: empty question or snippet")
        if not it.relevant_doc_ids:
            errs.append(f"{it.id}: no relevant_doc_ids")
        for d in it.relevant_doc_ids:
            if d not in by_id:
                errs.append(f"{it.id}: unknown doc id {d}")
        for tag in it.tags:
            if tag not in ("no_diacritic", "typo"):
                errs.append(f"{it.id}: unknown tag {tag}")
        if "no_diacritic" in it.tags and has_diacritics(it.question):
            errs.append(f"{it.id}: tagged no_diacritic but has diacritics")
        rel = [by_id[d] for d in it.relevant_doc_ids if d in by_id]
        if rel and not any(_norm_snip(it.answer_snippet) in _norm_snip(d.text) for d in rel):
            errs.append(f"{it.id}: answer_snippet not found verbatim in any relevant doc")
    return errs


def item_slices(item: Item, docs_by_id: dict[str, Doc]) -> list[str]:
    s = ["all", f"lang:{item.lang}"]
    langs = {docs_by_id[d].lang for d in item.relevant_doc_ids if d in docs_by_id}
    if item.lang not in langs:
        s.append("cross_lingual")
    if "no_diacritic" in item.tags:
        s.append("no_diacritic")
    if "typo" in item.tags:
        s.append("typo")
    return s


# ------------------------------------------------------------------------ metrics

def recall_at_k(ranked: list[str], relevant: list[str], k: int) -> float:
    rel = set(relevant)
    return len(rel & set(ranked[:k])) / len(rel) if rel else 0.0


def hit_at_k(ranked: list[str], relevant: list[str], k: int) -> float:
    """1.0 if any relevant doc is in the top k (use when one relevant doc is enough)."""
    return 1.0 if set(relevant) & set(ranked[:k]) else 0.0


def reciprocal_rank(ranked: list[str], relevant: list[str], k: int = 10) -> float:
    rel = set(relevant)
    for i, d in enumerate(ranked[:k], 1):
        if d in rel:
            return 1.0 / i
    return 0.0


def collapse_to_docs(hits: list[tuple[int, float]], chunks: list[Chunk]) -> list[str]:
    """Chunk hits (best first) -> unique doc ids ordered by best chunk."""
    seen, out = set(), []
    for ci, _ in hits:
        d = chunks[ci].doc_id
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def percentile(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(math.ceil(p * len(xs))) - 1)]


# ------------------------------------------------------------------ retrievers

class Retriever:
    name = "base"
    chunks: list[Chunk]

    def build(self, chunks: list[Chunk]) -> None:
        raise NotImplementedError

    def search(self, query: str, k: int = 50) -> list[tuple[int, float]]:
        raise NotImplementedError


class BM25(Retriever):
    """Okapi BM25 over chunks. `doc_tok` / `query_tok` choose the text normalisation."""

    def __init__(self, name, doc_tok, query_tok=None, k1=1.5, b=0.75, expand=False):
        self.name, self.doc_tok, self.query_tok = name, doc_tok, query_tok or doc_tok
        self.k1, self.b, self.expand = k1, b, expand

    def build(self, chunks):
        self.chunks = chunks
        self.post: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.dl = []
        for i, c in enumerate(chunks):
            toks = self.doc_tok(c.index_text)
            self.dl.append(len(toks))
            tf: dict[str, int] = defaultdict(int)
            for t in toks:
                tf[t] += 1
            for t, n in tf.items():
                self.post[t].append((i, n))
        self.N = len(chunks)
        self.avgdl = sum(self.dl) / max(1, self.N)
        self.idf = {t: math.log(1 + (self.N - len(p) + 0.5) / (len(p) + 0.5)) for t, p in self.post.items()}
        if self.expand:  # folded form -> indexed variants (query-side diacritic insensitivity)
            self.fold: dict[str, list[str]] = defaultdict(list)
            for t in self.post:
                self.fold[strip_diacritics(t)].append(t)

    def _query_terms(self, query):
        terms = self.query_tok(query)
        if not self.expand:
            return terms
        out = []
        for t in terms:
            if has_diacritics(t) and t in self.post:  # user typed accents and they match: stay precise
                out.append(t)
            else:
                out.extend(self.fold.get(strip_diacritics(t), []))
        return out

    def search(self, query, k=50):
        scores: dict[int, float] = defaultdict(float)
        for t in set(self._query_terms(query)):
            post = self.post.get(t)
            if not post:
                continue
            idf = self.idf[t]
            for i, tf in post:
                norm = self.k1 * (1 - self.b + self.b * self.dl[i] / self.avgdl)
                scores[i] += idf * tf * (self.k1 + 1) / (tf + norm)
        return sorted(scores.items(), key=lambda x: -x[1])[:k]


class CharTfidf(Retriever):
    """Character n-gram TF-IDF (diacritics stripped), cosine similarity."""
    name = "tfidf_char"

    def __init__(self, ngram=(3, 5)):
        self.ngram = ngram

    def build(self, chunks):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.chunks = chunks
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=self.ngram, sublinear_tf=True,
                                   preprocessor=strip_diacritics)
        self.M = self.vec.fit_transform([c.index_text for c in chunks])

    def search(self, query, k=50):
        import numpy as np
        s = (self.M @ self.vec.transform([query]).T).toarray().ravel()
        idx = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in idx if s[i] > 0]


def rrf(rankings: list[list[tuple[int, float]]], k: int = 50, c: int = 60,
        weights: list[float] | None = None) -> list[tuple[int, float]]:
    """Reciprocal rank fusion of chunk rankings."""
    weights = weights or [1.0] * len(rankings)
    score: dict[int, float] = defaultdict(float)
    for w, r in zip(weights, rankings):
        for rank, (i, _) in enumerate(r, 1):
            score[i] += w / (c + rank)
    return sorted(score.items(), key=lambda x: -x[1])[:k]


class Hybrid(Retriever):
    def __init__(self, name, parts: list[Retriever], depth=50):
        self.name, self.parts, self.depth = name, parts, depth

    def build(self, chunks):
        self.chunks = chunks
        for p in self.parts:
            if not hasattr(p, "chunks") or p.chunks is not chunks:
                p.build(chunks)

    def search(self, query, k=50):
        return rrf([p.search(query, self.depth) for p in self.parts], k)


def make_pyvi_tokenizer():
    from pyvi import ViTokenizer
    cache: dict[str, list[str]] = {}

    def tok(s: str) -> list[str]:
        if s not in cache:
            cache[s] = _WORD.findall(ViTokenizer.tokenize(unicodedata.normalize("NFC", s).lower()))
        return cache[s]
    return tok


def make_underthesea_tokenizer():
    from underthesea import word_tokenize
    cache: dict[str, list[str]] = {}

    def tok(s: str) -> list[str]:
        if s not in cache:
            cache[s] = _WORD.findall(word_tokenize(unicodedata.normalize("NFC", s).lower(), format="text"))
        return cache[s]
    return tok


class Skipped(Exception):
    """A retriever cannot run here; the message goes into the report."""


def baseline_registry() -> dict:
    """name -> zero-arg factory. Factories raise Skipped when a dependency is missing."""
    def pyvi():
        try:
            return BM25("bm25_pyvi", make_pyvi_tokenizer())
        except Exception as e:  # noqa: BLE001
            raise Skipped(f"pyvi unavailable: {e}")

    def underthesea():
        try:
            return BM25("bm25_underthesea", make_underthesea_tokenizer())
        except Exception as e:  # noqa: BLE001
            raise Skipped(f"underthesea unavailable: {e}")

    return {
        "bm25_raw": lambda: BM25("bm25_raw", tokenize_raw),
        "bm25_nodiac": lambda: BM25("bm25_nodiac", tokenize_nodiac),
        "bm25_qfold": lambda: BM25("bm25_qfold", tokenize_raw, expand=True),
        "bm25_pyvi": pyvi,
        "bm25_underthesea": underthesea,
        "tfidf_char": lambda: CharTfidf(),
        "hybrid_bm25_char": lambda: Hybrid("hybrid_bm25_char",
                                           [BM25("bm25_nodiac", tokenize_nodiac), CharTfidf()]),
    }


DESCRIPTIONS = {
    "bm25_raw": "BM25, lowercased raw syllables, diacritics kept",
    "bm25_nodiac": "BM25, diacritics stripped on documents and queries",
    "bm25_qfold": "BM25 on raw syllables; unaccented/odd query tokens expand to every accented variant in the index",
    "bm25_pyvi": "BM25 on pyvi word-segmented tokens (compound words)",
    "bm25_underthesea": "BM25 on underthesea word-segmented tokens",
    "tfidf_char": "TF-IDF over character 3-5-grams (diacritics stripped)",
    "hybrid_bm25_char": "RRF fusion of bm25_nodiac and tfidf_char",
}


# ------------------------------------------------------------------- evaluation

def evaluate(retriever: Retriever, chunks: list[Chunk], items: list[Item], docs: list[Doc],
             depth: int = 50) -> dict:
    docs_by_id = {d.id: d for d in docs}
    t0 = time.perf_counter()
    retriever.build(chunks)
    index_s = time.perf_counter() - t0
    agg = defaultdict(lambda: defaultdict(list))
    lat, per_query = [], {}
    for it in items:
        t = time.perf_counter()
        hits = retriever.search(it.question, depth)
        lat.append((time.perf_counter() - t) * 1000)
        ranked = collapse_to_docs(hits, chunks)
        row = {f"recall@{k}": recall_at_k(ranked, it.relevant_doc_ids, k) for k in KS}
        row["hit@5"] = hit_at_k(ranked, it.relevant_doc_ids, 5)
        row["mrr@10"] = reciprocal_rank(ranked, it.relevant_doc_ids, 10)
        per_query[it.id] = {**row, "top5": ranked[:5]}
        for sl in item_slices(it, docs_by_id):
            for m, v in row.items():
                agg[sl][m].append(v)
    slices = {sl: {"n": len(m["mrr@10"]), **{k: statistics.fmean(v) for k, v in m.items()}}
              for sl, m in agg.items()}
    return {"slices": slices, "latency_ms_p50": statistics.median(lat), "latency_ms_p95": percentile(lat, 0.95),
            "index_s": index_s, "per_query": per_query}


def run_suite(names_factories: dict, chunks, items, docs, depth=50) -> dict:
    out = {}
    for name, factory in names_factories.items():
        print(f"[{name}] ...", end=" ", flush=True)
        try:
            r = evaluate(factory(), chunks, items, docs, depth)
            out[name] = {"status": "ok", **r}
            a = r["slices"]["all"]
            print(f"R@5={a['recall@5']:.3f} MRR@10={a['mrr@10']:.3f} p50={r['latency_ms_p50']:.1f}ms")
        except Skipped as e:
            out[name] = {"status": "skipped", "reason": str(e)}
            print(f"SKIPPED: {e}")
        except Exception as e:  # noqa: BLE001  a crashed retriever must not hide the others
            out[name] = {"status": "error", "reason": f"{type(e).__name__}: {e}"}
            print(f"ERROR: {type(e).__name__}: {e}")
    return out


SLICE_ORDER = ["all", "lang:vi", "lang:en", "cross_lingual", "no_diacritic", "typo"]


def render_markdown(title: str, results: dict, items: list[Item], docs: list[Doc], chunks: list[Chunk],
                    date: str, descriptions: dict | None = None, notes: str = "") -> str:
    descriptions = descriptions or DESCRIPTIONS
    ok = {k: v for k, v in results.items() if v["status"] == "ok"}
    docs_by_id = {d.id: d for d in docs}
    counts = defaultdict(int)
    for it in items:
        for s in item_slices(it, docs_by_id):
            counts[s] += 1
    L = [f"# {title}", "", f"Date: {date}. Corpus: {len(docs)} documents, {len(chunks)} chunks. "
         f"Gold: {len(items)} questions (" + ", ".join(f"{s}={counts[s]}" for s in SLICE_ORDER[1:]) + ").",
         "", "Metrics are document-level; recall@k = share of relevant docs in the top k; MRR@10 on the first "
         "relevant doc; hit@5 = any relevant doc in the top 5 (recall@5 is lower when several docs, such as EN/VI twins, are all marked relevant). Latency is per query on this box (4 CPU, no GPU), index build time separate.", ""]
    if notes:
        L += [notes, ""]
    L += ["## Overall", "", "| retriever | recall@1 | recall@5 | recall@10 | hit@5 | MRR@10 | p50 ms | p95 ms | index s |",
          "|---|---|---|---|---|---|---|---|---|"]
    for n, r in ok.items():
        a = r["slices"]["all"]
        L.append(f"| {n} | {a['recall@1']:.3f} | {a['recall@5']:.3f} | {a['recall@10']:.3f} | {a['hit@5']:.3f} | {a['mrr@10']:.3f} | "
                 f"{r['latency_ms_p50']:.1f} | {r['latency_ms_p95']:.1f} | {r['index_s']:.2f} |")
    for metric in ("recall@5", "hit@5", "mrr@10"):
        L += ["", f"## {metric} by slice", "",
              "| retriever | " + " | ".join(f"{s} (n={counts[s]})" for s in SLICE_ORDER) + " |",
              "|---|" + "---|" * len(SLICE_ORDER)]
        for n, r in ok.items():
            L.append(f"| {n} | " + " | ".join(f"{r['slices'][s][metric]:.3f}" if s in r["slices"] else "-"
                                              for s in SLICE_ORDER) + " |")
    skipped = {k: v for k, v in results.items() if v["status"] != "ok"}
    if skipped:
        L += ["", "## Not run", "", "| retriever | status | reason |", "|---|---|---|"]
        for n, r in skipped.items():
            L.append(f"| {n} | {r['status']} | {r['reason'].replace('|', '/')} |")
    L += ["", "## Retrievers", ""]
    for n in results:
        if n in descriptions:
            L.append(f"- `{n}`: {descriptions[n]}")
    return "\n".join(L) + "\n"


def write_results(prefix: str, date: str, title: str, results, items, docs, chunks, descriptions=None, notes=""):
    RESULTS_DIR.mkdir(exist_ok=True)
    md = render_markdown(title, results, items, docs, chunks, date, descriptions, notes)
    (RESULTS_DIR / f"{prefix}-{date}.md").write_text(md, encoding="utf-8")
    (RESULTS_DIR / f"{prefix}-{date}.json").write_text(
        json.dumps({"date": date, "n_docs": len(docs), "n_chunks": len(chunks), "n_questions": len(items),
                    "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote results/{prefix}-{date}.md and .json")


# --------------------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="baseline", choices=["baseline", "models", "validate", "run"])
    ap.add_argument("--retrievers", help="comma list (for `run`)")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--depth", type=int, default=50, help="chunks retrieved per query")
    ap.add_argument("--no-title", action="store_true", help="do not prepend the doc title to each chunk")
    args = ap.parse_args(argv)

    docs = load_corpus()
    items = load_gold()
    errs = validate_gold(items, docs)
    if args.cmd == "validate":
        print("\n".join(errs) or f"gold OK: {len(items)} questions, {len(docs)} docs")
        return 1 if errs else 0
    if errs:
        print("gold set invalid:\n" + "\n".join(errs), file=sys.stderr)
        return 1
    chunks = chunk_corpus(docs, with_title=not args.no_title)
    print(f"{len(docs)} docs, {len(chunks)} chunks, {len(items)} questions")

    if args.cmd == "baseline":
        results = run_suite(baseline_registry(), chunks, items, docs, args.depth)
        write_results("baseline", args.date, "Baseline retrieval results (lexical, runs offline)", results, items, docs, chunks)
    elif args.cmd == "run":
        reg = {**baseline_registry()}
        try:
            import models
            reg.update(models.registry(reg))
        except ImportError:
            pass
        want = [x for x in (args.retrievers or "").split(",") if x]
        missing = [w for w in want if w not in reg]
        if missing:
            print("unknown retrievers: " + ", ".join(missing) + "\navailable: " + ", ".join(reg), file=sys.stderr)
            return 2
        results = run_suite({w: reg[w] for w in want}, chunks, items, docs, args.depth)
        write_results("run", args.date, "Ad hoc run", results, items, docs, chunks)
    else:  # models
        import models
        base = baseline_registry()
        reg = models.model_matrix(base)
        results = run_suite(reg, chunks, items, docs, args.depth)
        write_results("models", args.date, "Model retrieval results (embeddings, hybrids, rerankers)",
                      results, items, docs, chunks, {**DESCRIPTIONS, **models.DESCRIPTIONS},
                      models.environment_note())
    return 0


if __name__ == "__main__":
    sys.exit(main())
