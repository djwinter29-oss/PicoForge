#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Ji Dong

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
if [[ -z "${PYTHON:-}" ]]; then
	if [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then
		PYTHON="$REPO_ROOT/.venv/bin/python"
	elif [[ -x "$REPO_ROOT/.venv/Scripts/python.exe" ]]; then
		PYTHON="$REPO_ROOT/.venv/Scripts/python.exe"
	else
		PYTHON=python3
	fi
fi
exec "$PYTHON" "$SCRIPT_DIR/../test_env/setup.py" coverage "$@"
