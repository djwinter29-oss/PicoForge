# Firmware Development and Testing

[Documentation](../README.md) / [Development](README.md)

Use this guide to [build an image](#build-firmware), [run C unit tests](#firmware-unit-tests) or
[validate the repository](#repository-validation). For physical USB, storage and radio checks, use
[hardware validation](hardware-validation.md). For layer boundaries, see the [architecture](../reference/architecture.md).

[CMakeLists.txt](../../firmware/CMakeLists.txt) selects the firmware targets and transport.
[cmake/](../../firmware/cmake) holds version validation, artifact naming and the flash settings-sector guard.

## Prerequisites

- Git with submodule support
- CMake, Ninja (recommended), and the Arm GNU toolchain (`arm-none-eabi-gcc`)
- Python 3.10+ with `venv` support for coverage tooling and repository tests
- Ruby 3+, GCC, and matching `gcov` for Ceedling tests
- The Pico SDK and FreeRTOS submodules pinned by the repository

For a new checkout:

```sh
git clone https://github.com/djwinter29-oss/PicoForge.git
cd PicoForge
```

Initialize the required submodules from the repository root:

```sh
git submodule update --init --recursive
```

## Build Firmware

Use the project wrapper from the repository root. It selects the pinned SDK and FreeRTOS submodules by default and
creates a separate build directory for the selected board and storage transport:

```sh
tools/firmware/build.sh --board pico --sdcard-transport SDIO_PIO
tools/firmware/build.sh --board pico2 --sdcard-transport SPI
```

Supported build-wrapper board values are `pico`, `pico_w`, `pico2`, and `pico2_w`; transports are `SDIO_PIO` and `SPI`.
Use a different `--build-dir` when comparing configurations. The default image uses the SDK stock clock.
A successful cross-build does not qualify
physical USB, GPIO, card timing, or storage reliability.

Look in `build/firmware-<board>-<transport>/` for the dated image. Stock-clock Pico 2 builds produce
`pico_forge_rp2350_150_<YYYYMMDD>.uf2`; Pico builds use `pico_forge_rp2040_125_<YYYYMMDD>.uf2`.
[Flash the board](../getting-started.md#2-flash-the-board), then select clock and SD-speed profiles in
[dashboard settings](../reference/settings.md#host-dashboard-settings), not through build options.

Enable or disable optional modules with `--benchmark ON|OFF` and `--wireless ON|OFF` (both default ON). For module
effects, transport/port dependencies and configuration-specific checks, use the
[build configuration reference](../reference/build-configuration.md).

## Firmware Unit Tests

Ceedling tests exercise host-testable C modules with Unity, CMock, and scoped SDK/RTOS fakes. Initialize the Embedded
CLI submodule and let the wrapper install/check the configured test tools:

```sh
git submodule update --init firmware/third_party/embedded-cli
tools/validation/setup-ceedling-testing.sh check
tools/validation/setup-ceedling-testing.sh test:all
```

Run one focused test by its file basename, without `.c`:

```sh
tools/validation/setup-ceedling-testing.sh test:test_sd_protocol
```

The Embedded CLI checkout is required even for configuration validation; the wrapper does not fetch it.
The wrapper installs the coverage profile in the [shared test environment](README.md#python-test-environment).
For direct `ceedling` commands,
add your user gem `bin` directory to `PATH` and run from the repository root.

For HTML and Cobertura coverage under `build/ceedling/artifacts/gcov/gcovr/`:

```sh
tools/validation/coverage-firmware.sh
```

Coverage requires at least one unit test.

Tests belong under `firmware/tests/`, mirroring the production source subtree. Keep test ownership with the module or
application service whose behavior is under test. The firmware test guide documents naming, fixtures, coverage, and
the boundary between host fakes and real hardware behavior.

## Repository Validation

Repository contracts cover cross-project configuration and build artifacts; they are distinct from firmware unit
tests. Use the [repository contract instructions](../../tests/README.md#repository-contracts) for prerequisites
and the standalone command.

The local validation wrapper runs shell checks, repository contracts, Ceedling checks and tests, SDIO PIO
timing models, the `pico`/`pico2` × SDIO/SPI FreeRTOS build matrix, and MSC artifact checks.
PR/release workflows additionally build `pico_w` and `pico2_w`; see the [release guide](releases.md).

```sh
tools/validation/validate.sh
```

Use `tools/validation/validate.sh --help` for options to restrict a board or skip a validation phase. PIO timing models
need `pioasm` from an SDIO_PIO build. The
[test ownership index](../../tests/README.md) lists inputs and limits for each test class.
