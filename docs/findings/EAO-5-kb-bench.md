# EAO-5: Vietnamese retrieval benchmark (harness and baselines)

Date: 2026-11-05. Status: harness, corpus, gold set and lexical baselines done. Embedding and reranker runs are blocked here (no Hugging Face access) and are one command on a box that has it.

Purpose: choose embeddings and a reranker for the knowledge engine in ADR-0007 ("chosen by a benchmark on Vietnamese gold sets"). Nothing here is a decision yet.

## What was built (all under `kb-bench/`)

| path | what |
|---|---|
| `corpus/` | 49 documents: 28 Vietnamese, 21 English. 15 pages from Confluence HEP (business Vietnamese), 8 from space E (ADR-0001..0007 and the vision page), 26 site-copy sections from `erptek/src/i18n/copy.ts` (EN and VI twins). Internal; see `corpus/README.md`. |
| `gold/gold.jsonl` | 72 questions: 50 Vietnamese, 22 English, 13 cross-lingual, 12 without diacritics, 7 with typos. Written by Claude, **not yet reviewed by a Vietnamese speaker** (see below). |
| `bench.py` | corpus loader, chunker (about 400 tokens, 50 overlap), gold validation, metrics, lexical retrievers, report writer. |
| `models.py` | sentence-transformers (`BAAI/bge-m3`, `intfloat/multilingual-e5-large`, `AITeamVN/Vietnamese_Embedding`, `dangvantuan/vietnamese-embedding`), OpenAI-compatible `/v1/embeddings`, `BAAI/bge-reranker-v2-m3`, API reranker, dense+BM25 hybrids. Each skips with a reason when it cannot run. |
| `run_models.sh` | installs, checks Hugging Face, runs tests, baselines and the model matrix, writes `results/models-<date>.md`. |
| `tests/` | 29 pytest tests: metric maths on a toy example, diacritic stripping, chunker, gold-set schema and corpus references, personal-data scan, and the model plumbing against a fake HTTP server. |
| `results/baseline-2026-11-05.{md,json}`, `results/models-2026-11-05.{md,json}` | the numbers below; the models file lists every model row as skipped with its reason. |

## Baseline numbers

72 questions, 49 documents, 78 chunks, document-level metrics. CPU only, 4 cores. Full tables, including `hit@5` and every slice, are in `results/baseline-2026-11-05.md`.

| retriever | recall@1 | recall@5 | recall@10 | hit@5 | MRR@10 | p50 ms |
|---|---|---|---|---|---|---|
| bm25_raw (lowercased syllables) | 0.454 | 0.740 | 0.826 | 0.861 | 0.731 | 0.0 |
| bm25_nodiac (accents stripped both sides) | 0.503 | 0.782 | 0.843 | 0.889 | 0.795 | 0.0 |
| bm25_qfold (query-side accent expansion) | 0.503 | 0.794 | 0.834 | 0.903 | 0.788 | 0.1 |
| bm25_pyvi (word segmentation) | 0.451 | 0.731 | 0.773 | 0.847 | 0.731 | 0.1 |
| bm25_underthesea (word segmentation) | 0.431 | 0.735 | 0.799 | 0.847 | 0.724 | 0.2 |
| tfidf_char (char 3-5-grams) | 0.497 | 0.787 | 0.858 | 0.889 | 0.792 | 1.0 |
| hybrid_bm25_char (RRF of bm25_nodiac + tfidf_char) | 0.510 | 0.795 | 0.862 | 0.889 | 0.815 | 1.1 |

recall@5 by slice for the three that matter most:

| retriever | vi (n=50) | en (n=22) | cross-lingual (n=13) | no diacritics (n=12) | typo (n=7) |
|---|---|---|---|---|---|
| bm25_raw | 0.778 | 0.652 | 0.372 | 0.549 | 0.786 |
| bm25_nodiac | 0.840 | 0.652 | 0.410 | 0.875 | 0.714 |
| hybrid_bm25_char | 0.865 | 0.636 | 0.538 | 0.854 | 0.857 |

`recall@k` is the share of relevant documents found; EN/VI twins and overlapping process/guide pages are all marked relevant, which caps it below 1 when only one is found. `hit@5` is the "any relevant doc" version.

## What the numbers suggest

These are read with a paired bootstrap (95% interval) on the per-question differences, because the set is small.

- **Diacritic handling matters for staff-style queries, and little otherwise.** On the 12 no-diacritic questions, stripping accents (or expanding the query to all accented variants) lifts recall@5 from 0.549 to 0.875 (+0.33, interval +0.08 to +0.58), and MRR@10 from 0.41 to 0.75. Over all 72 questions the gain is +0.04 (interval -0.02 to +0.10), so it is not distinguishable from noise there. Reason to keep it anyway: it is free, and staff do type without accents. `bm25_qfold` keeps precision for accented queries (best overall hit@5, 0.903) at the same recall on unaccented ones; the two are not separable on this set.
- **Word segmentation did not help BM25.** pyvi and underthesea are 0.00 to 0.01 below raw syllables overall and clearly worse on unaccented queries (hit@5 0.67 vs 1.00), because they cannot segment text without diacritics. Both ran offline (their models ship in the PyPI packages, no Hugging Face). Segmentation may still matter for the PhoBERT-based `dangvantuan/vietnamese-embedding`, which expects segmented input; `models.py` applies pyvi for that model only.
- **The hybrid of BM25 and character n-grams is the best baseline, but only just.** +0.056 recall@5 over raw BM25 (interval -0.01 to +0.13) and +0.013 over accent-stripped BM25 (interval -0.04 to +0.07). Its clear advantage is cross-lingual and typo-tolerance (char n-grams catch "refun", "Gearmet"). Cross-lingual recall@5 is still only about 0.54: the lexical score comes from shared English terms inside Vietnamese pages (Etsy, Gearment, tracking). Real cross-lingual retrieval needs a multilingual embedding; this is the main thing the model run must answer.
- **English questions score lowest among the lexical rows (0.60 to 0.65).** Many English items target the EN/VI site-copy twins or short ADRs; this says little yet.
- **Latency is not a differentiator for lexical methods** (about 1 ms per query at this size). It will be for dense models and rerankers.

## Limits of this baseline

- 72 questions: one question is 1.4 points overall and 2 points on the Vietnamese split. Differences under about 5 points are not meaningful.
- The questions were written by the same author who read the documents, so lexical overlap is probably higher than for real staff queries. This favours BM25 over what production will see.
- 49 documents give only 78 chunks, so chunking (the 300 to 500 token rule) is barely exercised, and retrieval is easy compared with a company corpus of thousands of documents. Re-run on a larger corpus before trusting rank differences.
- The HEP pages were shortened (UAT checklists and image placeholders dropped, some pages condensed), see `corpus/README.md`.
- The `bin` codes on documents were assigned for the benchmark, not by owners.

## Blocked: Hugging Face

huggingface.co is not reachable from this box (the proxy returns an error; `models.check_hf` records it per model). No weights could be downloaded, so these were **not run**: `BAAI/bge-m3`, `intfloat/multilingual-e5-large`, `AITeamVN/Vietnamese_Embedding`, `dangvantuan/vietnamese-embedding`, `BAAI/bge-reranker-v2-m3`, and the dense+BM25 hybrids built on them. The OpenAI-compatible embeddings and API reranker need only a key; none was set (and the session's own credentials were deliberately not used).

Network domains needed on the box that runs the models:

- `huggingface.co` (model metadata and small files)
- `cdn-lfs.huggingface.co` and other `*.hf.co` hosts (large weights; the newer Xet storage serves from `cas-bridge.xethub.hf.co` and `transfer.xethub.hf.co`), so allow `*.hf.co`
- for installing: `pypi.org`, `files.pythonhosted.org`, and `download.pytorch.org` (CPU torch wheels)
- for the API rows: the embeddings and rerank API hosts you choose

Alternative if the allowlist cannot change: download the model folders elsewhere, copy them to this box, and point `KB_BENCH_ST_BGE_M3=/path/to/bge-m3` (and the other `KB_BENCH_ST_*` variables listed in `models.py`) at them, with `HF_HUB_OFFLINE=1`.

## Recommended next run and decision rule

Run (on a box with the domains above, 16 GB RAM, a GPU helps but is not required for 78 chunks):

```
cd kb-bench
./run_models.sh                                  # local models + lexical rows
KB_BENCH_EMBED_BASE_URL=... KB_BENCH_EMBED_API_KEY=... KB_BENCH_EMBED_MODEL=... ./run_models.sh   # adds the API row
```

Before that run, do the two things that would otherwise waste it: get the gold set reviewed (below), and add 100 to 200 real staff questions with a larger corpus slice if available.

Decision rule, applied to the `lang:vi` slice of `results/models-<date>.md`:

1. Candidates are the dense models and their BM25 hybrids (and the same plus a reranker). Take the best `recall@5` on the Vietnamese split.
2. Choose the **cheapest** candidate within **2 points** of that best recall@5. Cost order: lexical hybrid, then local dense model (by size and latency), then API embeddings (per-token cost and data leaving the cell, which conflicts with ADR-0005 unless the client agrees), then adding a reranker.
3. Guard rails: it must not lose more than 5 points to the best on the `no_diacritic` or `cross_lingual` slices, and p95 query latency must fit the budget for `kb-mcp search` (propose 300 ms excluding the reranker, 1.5 s with it).
4. Add a reranker only if it raises MRR@10 on the Vietnamese split by at least 3 points over the same first stage.
5. A 2-point gap is one Vietnamese question, so confirm with a paired bootstrap (as above) and, if the top two are inside the interval, prefer the cheaper one and re-test on the larger gold set.

Keep the lexical hybrid (BM25 on accent-stripped text plus char n-grams) in any final design regardless: it is the fallback and it covers typos.

## Gold-set review needed

A Vietnamese speaker who works with these processes must review `gold/gold.jsonl` before any model result is trusted (details in `gold/README.md`): naturalness and tone of the 50 Vietnamese questions, the invented typos, completeness of each `relevant_doc_ids` list, and whether the EN/VI twin rule (all twins relevant) is what we want. The mechanical checks pass (`python bench.py validate`; snippets appear verbatim in the relevant documents) but they cannot judge any of that.

## Postgres and pgvector

The harness keeps vectors in memory, so pgvector is not required for any result above. The extension was not installed here; `apt-get update` followed by `apt-get install postgresql-16-pgvector` installed version 0.6.0, and `CREATE EXTENSION vector` works in the local `postgres` database. That changed this box (a package install and one extension in the `postgres` database), nothing in the repo. A later step should test the chosen retriever through pgvector (HNSW) and `tsvector` to confirm that recall and latency hold in the real store.

## Not verified

- The sentence-transformers and CrossEncoder code paths were never run against real weights (`models.py` is only exercised through a fake encoder and a local HTTP server for the API clients). The `dangvantuan` model's expected input format (pyvi-segmented) is taken from its model card from memory, and the e5 `query:`/`passage:` prefixes likewise.
- `run_models.sh` was syntax-checked (`bash -n`) but not run end to end, because it installs torch and needs Hugging Face.
- Underthesea and pyvi segmentation quality was not inspected beyond the retrieval scores.
