# kb-bench: Vietnamese retrieval benchmark (EAO-5)

Chooses the retrieval stack for the knowledge engine (ADR-0007). Findings: `docs/findings/EAO-5-kb-bench.md`.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q              # metrics, chunker, diacritics, gold-set schema
.venv/bin/python bench.py                  # lexical baselines -> results/baseline-<date>.md
./run_models.sh                            # dense models + rerankers; needs Hugging Face access
```

- `corpus/`: 49 internal ERPTEK documents (Confluence HEP and EAO, erptek.net copy). Internal; do not publish.
- `gold/gold.jsonl`: 72 questions (50 vi, 22 en). Written by an AI agent: **a Vietnamese speaker must review it before results are trusted.**
- Decision rule: the cheapest candidate within 2 points of the best recall@5 on the Vietnamese split.
