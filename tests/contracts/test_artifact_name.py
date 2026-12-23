# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Ji Dong

"""Firmware output names and flash selection without hardware."""
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.contracts


def test_saved_clock_is_applied_first_in_main_before_peripheral_initialization():
    source = (ROOT / "firmware/src/main.c").read_text()
    body = source.split("int main(void)", 1)[1].lstrip()
    assert body.startswith("{\n    (void)pf_system_clock_apply();")
    assert "PICO_RUNTIME_INIT_FUNC_HW" not in source
    cmake = (ROOT / "firmware/CMakeLists.txt").read_text()
    assert "pico_enable_stdio_usb(pico_forge 0)" in cmake
    assert "pico_enable_stdio_uart(pico_forge 0)" in cmake


@pytest.mark.parametrize(("platform", "label"), [
    ("RP2040", "rp2040_125"),
    ("RP2350", "rp2350_150"),
])
@pytest.mark.parametrize("epoch,date,timezone", [
    ("1792324800", "20261018", "Pacific/Kiritimati"),
    ("1792411200", "20261019", "America/Los_Angeles"),
])
def test_artifact_name_uses_platform_clock_and_utc_date(tmp_path, platform, label, epoch, date, timezone):
    script = tmp_path / "name.cmake"
    script.write_text(
        f'set(PICO_{platform} 1)\n'
        f'include("{ROOT / "firmware/cmake/artifact_name.cmake"}")\n'
        'message("NAME=${PF_ARTIFACT_NAME}")\n'
    )
    result = subprocess.run(
        ["cmake", "-P", str(script)],
        env=dict(os.environ, SOURCE_DATE_EPOCH=epoch, TZ=timezone),
        capture_output=True, text=True, check=True,
    )
    assert f"NAME=pico_forge_{label}_{date}" in result.stderr


def test_loader_uses_manifest_not_stale_images_and_fails_without_it(tmp_path):
    build = tmp_path / "build with spaces"
    build.mkdir()
    elf = build / "pico_forge_rp2350_250_20261018.elf"
    elf.touch()
    (build / "pico_forge_rp2350_150_20261017.elf").touch()
    probe_log = tmp_path / "probe.log"
    probe = tmp_path / "openocd"
    probe.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$PROBE_LOG"\n')
    probe.chmod(0o755)
    command = [
        "sh", str(ROOT / "tools/firmware/load.sh"), "--board", "pico2", "--skip-build",
        "--build-dir", str(build), "--openocd-exe", str(probe),
    ]
    env = dict(os.environ, PROBE_LOG=str(probe_log))
    result = subprocess.run(command, env=env, text=True, capture_output=True)
    assert result.returncode != 0
    assert "Firmware ELF path missing" in result.stderr
    assert not probe_log.exists()
    (build / "pico_forge_elf.txt").write_text(f"{elf}\n")
    subprocess.run(command, env=env, text=True, capture_output=True, check=True)
    escaped_elf = str(elf).replace(" ", "\\ ")
    assert f"program {escaped_elf} verify reset exit" in probe_log.read_text()
    elf.unlink()
    result = subprocess.run(command, env=env, text=True, capture_output=True)
    assert result.returncode != 0
    assert "ELF file not found" in result.stderr
