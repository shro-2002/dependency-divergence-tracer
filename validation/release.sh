#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 1 ]]; then
    echo "Usage: $0 NEW_ARTIFACT_DIRECTORY" >&2
    exit 2
fi
mkdir -p -- "$(dirname -- "$1")"
if ! mkdir -- "$1"; then
    echo "Cannot reserve a new artifact directory: $1" >&2
    exit 2
fi
reports=$(cd "$1" && pwd)
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
python_version=$(cat .python-version)

unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE NPY_PROMOTION_STATE
export PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PROJ_NETWORK=OFF
export C1_SOURCE_REVISION
C1_SOURCE_REVISION=$(git rev-parse HEAD)
checkout_status=$(git status --porcelain --untracked-files=normal)
if [[ -n $checkout_status ]]; then
    echo "Release verification requires a clean source checkout" >&2
    exit 2
fi
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$C1_SOURCE_REVISION")
printf 'Revision %s\n' "$C1_SOURCE_REVISION"
uv --version
# Export the recorded revision so ignored build output cannot enter the wheel.
mkdir "$scratch/source"
git archive "$C1_SOURCE_REVISION" | tar -xf - -C "$scratch/source"
uv --no-config build --require-hashes --build-constraints validation/build.txt --python "$python_version" \
    --wheel --out-dir "$reports/wheel" "$scratch/source"
wheels=("$reports"/wheel/*.whl)
[[ ${#wheels[@]} == 1 ]]
wheel=${wheels[0]}
(cd "$reports/wheel" && shasum -a 256 "${wheel##*/}" > SHA256SUMS)
{
    printf 'Revision %s\nSOURCE_DATE_EPOCH %s\nCPython %s\n' "$C1_SOURCE_REVISION" "$SOURCE_DATE_EPOCH" "$python_version"
    uv --version
    cat validation/build.txt
} > "$reports/wheel/BUILD.txt"
uv --no-config venv --python "$python_version" "$scratch/tool"
tool_python=$scratch/tool/bin/python
uv --no-config pip install --python "$tool_python" --no-deps "$wheel"
"$tool_python" -c 'from importlib.metadata import version; print("Installed", version("dependency-divergence-tracer"))'

C1_ARTIFACT_DIR="$reports/numpy" ./run-mvp-tests.sh --wheel "$wheel"
./validation/replay.sh "$reports/migrations" --wheel "$wheel"
"$tool_python" validation/verify_release.py "$reports" "$scratch/tool/bin/divergence-tracer"

uv --no-config pip install --python "$tool_python" --require-hashes --only-binary :all: -r examples/dependency-upgrade/after.txt
OPENBLAS_NUM_THREADS=1 "$tool_python" validation/benchmark/measure.py > "$scratch/benchmark.json"
mv "$scratch/benchmark.json" "$reports/benchmark.json"
"$tool_python" validation/benchmark/evaluate.py "$reports/benchmark.json" | tee "$reports/performance-envelope.json"
