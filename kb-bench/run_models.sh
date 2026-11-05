#!/usr/bin/env bash
# Run the full model matrix on a box that can reach Hugging Face (and optionally an
# embeddings / rerank API). Writes results/models-<date>.md and .json.
#
#   ./run_models.sh                       # all local models
#   KB_BENCH_EMBED_BASE_URL=https://api.openai.com/v1 KB_BENCH_EMBED_API_KEY=... \
#     KB_BENCH_EMBED_MODEL=text-embedding-3-large ./run_models.sh
#   KB_BENCH_RERANK_BASE_URL=https://api.cohere.com/v1 KB_BENCH_RERANK_API_KEY=... \
#     KB_BENCH_RERANK_MODEL=rerank-multilingual-v3.0 ./run_models.sh
#
# Needs network access to: huggingface.co, cdn-lfs.huggingface.co and *.hf.co (weights),
# plus pypi.org / files.pythonhosted.org / download.pytorch.org for the install step.
set -euo pipefail
cd "$(dirname "$0")"

VENV="${KB_BENCH_VENV:-.venv}"
if [ ! -d "$VENV" ]; then
  python3 -m venv "$VENV"
fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"
pip install -q -r requirements.txt
if ! python -c "import sentence_transformers" 2>/dev/null; then
  if ! command -v nvidia-smi >/dev/null 2>&1; then
    pip install -q torch --index-url https://download.pytorch.org/whl/cpu
  fi
  pip install -q -r requirements-models.txt
fi

endpoint="${HF_ENDPOINT:-https://huggingface.co}"
if curl -fsS -m 10 -o /dev/null -I "$endpoint/BAAI/bge-m3/resolve/main/config.json"; then
  echo "Hugging Face reachable at $endpoint"
else
  echo "WARNING: $endpoint is not reachable; local model rows will be reported as skipped." >&2
fi

DATE="$(date +%F)"
python -m pytest -q tests
python bench.py baseline --date "$DATE"
python bench.py models --date "$DATE"
echo "Done: results/baseline-$DATE.md and results/models-$DATE.md"
