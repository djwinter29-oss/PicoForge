#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Ji Dong

"""Create or update the shared Python test environment."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PROFILES = ("project", "host", "browser", "coverage")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", nargs="+", choices=PROFILES, help="dependency profiles to install or upgrade")
    parser.add_argument("--venv-dir", type=Path, default=ROOT / ".venv")
    parser.add_argument("--github-path", action="store_true", help="add the environment to GITHUB_PATH")
    args = parser.parse_args()

    if sys.version_info < (3, 10):
        parser.error("Python 3.10 or newer is required")
    if args.github_path and not os.environ.get("GITHUB_PATH"):
        parser.error("--github-path requires GITHUB_PATH")
    venv = args.venv_dir.expanduser().resolve()
    bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    if not python.is_file():
        if venv.exists():
            parser.error(f"{venv} exists but has no Python interpreter; choose another --venv-dir")
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    version = subprocess.check_output(
        [str(python), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
        text=True,
    ).strip()
    expected = f"{sys.version_info.major}.{sys.version_info.minor}"
    if version != expected:
        parser.error(f"{venv} uses Python {version}, not {expected}; use its interpreter or another --venv-dir")

    command = [
        str(python), "-m", "pip", "install", "--upgrade", "--upgrade-strategy", "eager",
        "--disable-pip-version-check", "--no-input",
    ]
    for profile in dict.fromkeys(args.profiles):
        command.extend(["-r", str(Path(__file__).resolve().parent / f"{profile}.txt")])
    if "host" in args.profiles:
        command.extend(["--editable", str(ROOT / "host" / "python")])
    subprocess.run(command, check=True)
    subprocess.run([str(python), "-m", "pip", "check"], check=True)

    if args.github_path:
        with open(os.environ["GITHUB_PATH"], "a", encoding="utf-8") as path_file:
            print(bin_dir, file=path_file)
    print(f"Test environment ready: {venv}")
    print(f"Python: {python}")


if __name__ == "__main__":
    main()
