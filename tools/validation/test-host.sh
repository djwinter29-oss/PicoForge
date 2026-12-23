#!/usr/bin/env sh
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Ji Dong

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)
if [ -x "$REPO_ROOT/.venv/Scripts/python.exe" ]; then
    DEFAULT_PYTHON="$REPO_ROOT/.venv/Scripts/python.exe"
else
    DEFAULT_PYTHON="$REPO_ROOT/.venv/bin/python"
fi
PYTHON=${PYTHON:-$DEFAULT_PYTHON}
NODE=${NODE:-node}
DOTNET=${DOTNET:-dotnet}

for tool in "$PYTHON" "$NODE" "$DOTNET"; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Required host test tool not found: %s\n' "$tool" >&2
        exit 1
    fi
done

printf '%s\n' '=== Python host tests ==='
"$PYTHON" -m pyright --project "$REPO_ROOT/host/python/pyproject.toml"
"$PYTHON" -m unittest discover -s "$REPO_ROOT/host/python/tests" -v

printf '%s\n' '=== Direct dashboard tests ==='
"$NODE" "$REPO_ROOT/host/direct/tests/run-tests.mjs"
"$PYTHON" -m unittest discover -s "$REPO_ROOT/host/direct/tests" -p 'test_*.py' -v

printf '%s\n' '=== Python/.NET dashboard tests ==='
"$NODE" "$REPO_ROOT/host/web/tests/run-tests.mjs"

printf '%s\n' '=== .NET host tests ==='
"$DOTNET" test "$REPO_ROOT/host/dotnet/PicoForge.sln" \
    --configuration Release --nologo --filter "Category!=Performance"