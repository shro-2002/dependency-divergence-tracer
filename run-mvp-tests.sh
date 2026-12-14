#!/bin/sh
set -eu
cd "$(dirname "$0")"
python_version=$(cat .python-version)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

unset PYTHONPATH PYTHONHOME NPY_PROMOTION_STATE
if [ -n "${C1_ARTIFACT_DIR:-}" ]; then
    mkdir -p "$C1_ARTIFACT_DIR"
    C1_ARTIFACT_DIR=$(cd "$C1_ARTIFACT_DIR" && pwd)
    export C1_ARTIFACT_DIR
fi
export PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

uv --no-config venv --python "$python_version" "$scratch/tool"
uv --no-config venv --python "$python_version" "$scratch/before"
uv --no-config venv --python "$python_version" "$scratch/after"
if [ -z "${C1_WHEEL:-}" ]; then
    uv --no-config build --python "$python_version" --wheel --out-dir "$scratch/dist"
    set -- "$scratch"/dist/*.whl
    C1_WHEEL=$1
fi
uv --no-config pip install --python "$scratch/tool/bin/python" --no-deps "$C1_WHEEL"
uv --no-config pip install --python "$scratch/before/bin/python" --only-binary :all: numpy==1.26.4
uv --no-config pip install --python "$scratch/after/bin/python" --only-binary :all: numpy==2.0.2

"$scratch/before/bin/python" -m unittest -v test_consumer
"$scratch/after/bin/python" -m unittest -v test_consumer
C1_CLI="$scratch/tool/bin/divergence-tracer" C1_BEFORE="$scratch/before/bin/python" \
    C1_AFTER="$scratch/after/bin/python" "$scratch/tool/bin/python" -m unittest discover -s mvp_tests -v
