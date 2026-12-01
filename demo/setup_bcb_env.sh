#!/usr/bin/env bash
# Build the BigCodeBench eval env used by scorers_ds.score_bcb ($0, no model call). Needs uv and bubblewrap (bwrap).
#   ./setup_bcb_env.sh [ENV_DIR]        default: data/.cache/bcb-env (gitignored)
#   export BCB_PYTHON=<ENV_DIR>/bin/python
# Model-written code only ever runs inside bwrap (no network, no $HOME); see scorers_ds._bwrap_cmd.
set -euo pipefail
cd "$(dirname "$0")"
ENV_DIR="${1:-data/.cache/bcb-env}"
HEAVY=numpy,scipy,scikit-image,numba,llvmlite,tensorflow,pandas,scikit-learn,lxml,opencv-python-headless,matplotlib,shapely,gensim,librosa,statsmodels,cryptography,pillow,geopandas,blake3,levenshtein,python-levenshtein,psutil,wordcloud,soundfile,pyyaml,pycryptodome,h5py,grpcio
uv python install 3.10
[ -x "$ENV_DIR/bin/python" ] || uv venv -p 3.10 "$ENV_DIR"
VIRTUAL_ENV="$PWD/$ENV_DIR" uv pip install --only-binary "$HEAVY" -r bcb_eval_requirements.txt
VIRTUAL_ENV="$PWD/$ENV_DIR" uv pip freeze > data/.cache/bcb-env.freeze.txt
# nltk data for tasks that call nltk.download() (no network in the sandbox); pinned nltk_data commit + sha256
NLTK=data/.cache/bcb_nltk_data
C=550b6625bcef1f2abff2ff770a5a0d272c9c6b2a
mkdir -p "$NLTK/tokenizers" "$NLTK/corpora"
fetch() {  # url sha dest
  curl -sSL -o "$3" "$1"
  echo "$2  $3" | sha256sum -c -
}
fetch "https://raw.githubusercontent.com/nltk/nltk_data/$C/packages/tokenizers/punkt.zip" \
  51c3078994aeaf650bfc8e028be4fb42b4a0d177d41c012b6a983979653660ec "$NLTK/punkt.zip"
fetch "https://raw.githubusercontent.com/nltk/nltk_data/$C/packages/corpora/stopwords.zip" \
  48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b "$NLTK/stopwords.zip"
unzip -qo "$NLTK/punkt.zip" -d "$NLTK/tokenizers"
unzip -qo "$NLTK/stopwords.zip" -d "$NLTK/corpora"
echo "OK: export BCB_PYTHON=$PWD/$ENV_DIR/bin/python"
