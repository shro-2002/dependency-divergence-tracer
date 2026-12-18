#!/usr/bin/env bash
set -euo pipefail
wheel=
if [[ $# == 3 && $2 == --wheel && -n $3 ]]; then
    case $3 in
        /*) wheel=$3 ;;
        *) wheel=$PWD/$3 ;;
    esac
elif [[ $# != 1 ]]; then
    echo "Usage: $0 REPORT_DIRECTORY [--wheel WHEEL]" >&2
    exit 2
fi
mkdir -p "$1"
reports=$(cd "$1" && pwd)
cd "$(dirname "$0")/.."
product=$PWD
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
python_version=$(cat .python-version)

unset PYTHONPATH PYTHONHOME
export PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PROJ_NETWORK=OFF
git rev-parse HEAD
uv --version
uv --no-config venv --python "$python_version" "$scratch/tool"
if [ -z "$wheel" ]; then
    uv --no-config build --require-hashes --build-constraints validation/build.txt --python "$python_version" --wheel --out-dir "$scratch/dist"
    set -- "$scratch"/dist/*.whl
    wheel=$1
fi
tool_python=$scratch/tool/bin/python
uv --no-config pip install --python "$tool_python" --no-deps "$wheel"

for family in pandas geopandas; do
    for side in before after; do
        environment=$scratch/$family-$side
        uv --no-config venv --python "$python_version" "$environment"
        requirements=(-r "validation/pandas/$side.txt")
        if [[ $family == geopandas ]]; then
            requirements+=(-r validation/geopandas/common.txt)
        fi
        uv --no-config pip install --python "$environment/bin/python" --require-hashes --only-binary :all: "${requirements[@]}"
        uv --no-config pip check --python "$environment/bin/python"
        uv --no-config pip freeze --python "$environment/bin/python" > "$reports/$family-$side-pins.txt"
    done
done

checkout=$scratch/geopandas
commit=81214bf9f3eaba9f5fdcfd141ae8d16fa17fd860
test_commit=5a3942c40830671bd613a4d09786afcdd7bcc5a1
git -c advice.detachedHead=false clone --quiet --depth 1 --branch v1.1.2 --single-branch https://github.com/geopandas/geopandas.git "$checkout"
test "$(git -C "$checkout" rev-parse HEAD)" = "$commit"
git -C "$checkout" fetch --quiet --depth 2 origin "$test_commit"
git -C "$checkout" show --format= "$test_commit" -- geopandas/tests/test_geoseries.py > "$scratch/upstream-tests.patch"
# The first hunk is the WKB regression. Later WKT hunks depend on another commit.
awk '/^@@/ { ++hunk } hunk <= 1' "$scratch/upstream-tests.patch" > "$scratch/upstream-test.patch"
git -C "$checkout" apply "$scratch/upstream-test.patch"
test "$(git -C "$checkout" diff --name-only)" = "geopandas/tests/test_geoseries.py"
git -C "$checkout" diff --check
cp "$product/validation/geopandas/workload.py" "$checkout/c1_validation_workload.py"

run_case() {
    local family=$1 root=$2 entry=$3 expected=$4
    local name="${entry#*:}" result=0
    "$scratch/tool/bin/divergence-tracer" compare \
        --before "$scratch/$family-before/bin/python" --after "$scratch/$family-after/bin/python" \
        --app-root "$root" --workload "$entry" --json "$reports/$family-$name.json" \
        > "$reports/$family-$name.log" 2>&1 || result=$?
    cat "$reports/$family-$name.log"
    echo "$family / $name: exit $result (expected $expected)" | tee -a "$reports/$family-$name.log"
    [[ $result == "$expected" ]] || failed=1
}

failed=0
for names in '1 inferred_dtype missing_after_cast shallow_copy_mutation' \
             '0 explicit_dtype missing_without_cast deep_copy_mutation' '3 raw_nullable_series'; do
    read -r expected cases <<< "$names"
    for name in $cases; do
        run_case pandas "$product/validation/pandas" "workloads:$name" "$expected"
    done
done
run_case geopandas "$checkout" c1_validation_workload:wkb_with_missing 3
run_case geopandas "$checkout" c1_validation_workload:wkb_without_missing 3
run_case geopandas "$checkout" c1_validation_workload:reported_hex_with_missing 2
run_case geopandas "$checkout" c1_validation_workload:reported_hex_control 3
exit "$failed"
