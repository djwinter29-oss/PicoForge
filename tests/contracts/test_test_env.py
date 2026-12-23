# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Ji Dong

"""Check shared test environment setup without installing packages."""

import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "tools/test_env/setup.py"
pytestmark = pytest.mark.contracts


def test_default_environment_is_at_repository_root(tmp_path, monkeypatch):
    setup = runpy.run_path(str(SETUP))
    monkeypatch.setitem(setup["main"].__globals__, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", [str(SETUP), "project"])
    calls = []

    def run(command, *, check):
        assert check
        calls.append(command)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "check_output",
                        lambda *args, **kwargs: f"{sys.version_info.major}.{sys.version_info.minor}\n")
    setup["main"]()
    assert calls[0][1:] == ["-m", "venv", str(tmp_path / ".venv")]
    assert Path(calls[1][0]).parent.parent == tmp_path / ".venv"


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell wrapper")
@pytest.mark.parametrize("wrapper", ["test-host.sh", "validate.sh"])
def test_validation_wrappers_use_root_environment_without_activation(tmp_path, monkeypatch, wrapper):
    script_dir = tmp_path / "tools/validation"
    script_dir.mkdir(parents=True)
    shutil.copyfile(ROOT / "tools/validation" / wrapper, script_dir / wrapper)
    bin_dir = tmp_path / ".venv/bin"
    bin_dir.mkdir(parents=True)
    log = tmp_path / "commands"
    python = bin_dir / "python"
    python.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$TEST_LOG"\n')
    python.chmod(0o755)
    fake_tools = tmp_path / "bin"
    fake_tools.mkdir()
    for tool in ("node", "dotnet"):
        executable = fake_tools / tool
        executable.write_text("#!/bin/sh\nexit 0\n")
        executable.chmod(0o755)
    ceedling = script_dir / "setup-ceedling-testing.sh"
    ceedling.write_text('#!/bin/sh\nprintf "ceedling-python=%s\\n" "$PYTHON" >> "$TEST_LOG"\n')
    ceedling.chmod(0o755)
    (tmp_path / "firmware/tests").mkdir(parents=True)
    (tmp_path / "firmware/tests/test_fake.c").touch()
    monkeypatch.delenv("PYTHON", raising=False)
    monkeypatch.setenv("PATH", str(fake_tools) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("TEST_LOG", str(log))
    args = ["sh", str(script_dir / wrapper)]
    if wrapper == "validate.sh":
        args.append("--skip-firmware")
    subprocess.run(args, check=True, capture_output=True, text=True)
    lines = log.read_text().splitlines()
    if wrapper == "test-host.sh":
        assert lines[0].startswith("-m pyright ")
        assert sum(line.startswith("-m unittest ") for line in lines) == 2
    else:
        assert "-m pytest tests -m contracts" in lines
        assert "-m pytest tests -m pio" in lines
        assert f"ceedling-python={python}" in lines


def test_profiles_share_one_environment_and_add_host_only_when_requested(tmp_path, monkeypatch):
    setup = runpy.run_path(str(SETUP))
    venv = tmp_path / "test-env"
    bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    github_path = tmp_path / "github-path"
    monkeypatch.setenv("GITHUB_PATH", str(github_path))
    commands = []

    def run(command, *, check):
        assert check
        commands.append(command)
        if command[1:3] == ["-m", "venv"]:
            bin_dir.mkdir(parents=True)
            python.touch()

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "check_output",
                        lambda *args, **kwargs: f"{sys.version_info.major}.{sys.version_info.minor}\n")
    monkeypatch.setattr(sys, "argv", [str(SETUP), "--venv-dir", str(venv), "project", "browser", "--github-path"])
    setup["main"]()
    monkeypatch.setattr(sys, "argv", [str(SETUP), "--venv-dir", str(venv), "host"])
    setup["main"]()

    assert len(commands) == 5
    assert commands[0][1:] == ["-m", "venv", str(venv)]
    assert str(ROOT / "tools/test_env/project.txt") in commands[1]
    assert str(ROOT / "tools/test_env/browser.txt") in commands[1]
    assert "--editable" not in commands[1]
    assert commands[2] == [str(python), "-m", "pip", "check"]
    assert str(ROOT / "tools/test_env/host.txt") in commands[3]
    assert commands[3][-2:] == ["--editable", str(ROOT / "host/python")]
    assert "--upgrade" in commands[1] and "--upgrade" in commands[3]
    assert commands[4] == [str(python), "-m", "pip", "check"]
    assert github_path.read_text().splitlines() == [str(bin_dir)]


def test_invalid_existing_environment_is_not_overwritten(tmp_path, monkeypatch, capsys):
    setup = runpy.run_path(str(SETUP))
    venv = tmp_path / "existing"
    venv.mkdir()
    marker = venv / "keep"
    marker.write_text("untouched")
    monkeypatch.setattr(sys, "argv", [str(SETUP), "--venv-dir", str(venv), "project"])
    with pytest.raises(SystemExit):
        setup["main"]()
    assert "has no Python interpreter" in capsys.readouterr().err
    assert marker.read_text() == "untouched"


def test_existing_environment_with_different_python_is_rejected(tmp_path, monkeypatch, capsys):
    setup = runpy.run_path(str(SETUP))
    venv = tmp_path / "test-env"
    bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")
    bin_dir.mkdir(parents=True)
    (bin_dir / ("python.exe" if os.name == "nt" else "python")).touch()
    monkeypatch.setattr(sys, "argv", [str(SETUP), "--venv-dir", str(venv), "project"])
    monkeypatch.setattr(subprocess, "check_output", lambda *args, **kwargs: "2.7\n")
    with pytest.raises(SystemExit):
        setup["main"]()
    assert "uses Python 2.7" in capsys.readouterr().err


def test_failed_install_does_not_add_environment_to_github_path(tmp_path, monkeypatch):
    setup = runpy.run_path(str(SETUP))
    venv = tmp_path / "test-env"
    bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")
    bin_dir.mkdir(parents=True)
    (bin_dir / ("python.exe" if os.name == "nt" else "python")).touch()
    github_path = tmp_path / "github-path"
    monkeypatch.setenv("GITHUB_PATH", str(github_path))
    monkeypatch.setattr(sys, "argv", [str(SETUP), "--venv-dir", str(venv), "host", "--github-path"])
    monkeypatch.setattr(subprocess, "check_output",
                        lambda *args, **kwargs: f"{sys.version_info.major}.{sys.version_info.minor}\n")

    def fail(command, *, check):
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        setup["main"]()
    assert not github_path.exists()
