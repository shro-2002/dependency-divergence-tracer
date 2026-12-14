#!/bin/sh
set -eu
cd "$(dirname "$0")"
python_version=$(cat .python-version)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

unset PYTHONPATH PYTHONHOME NPY_PROMOTION_STATE
export PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

uv --no-config venv --python "$python_version" "$scratch/before" >&2
uv --no-config venv --python "$python_version" "$scratch/after" >&2
uv --no-config pip install --python "$scratch/before/bin/python" --only-binary :all: numpy==1.26.4 >&2
uv --no-config pip install --python "$scratch/after/bin/python" --only-binary :all: numpy==2.0.2 >&2
"$scratch/before/bin/python" compare.py "$scratch/before/bin/python" "$scratch/after/bin/python"
