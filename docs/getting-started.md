# Getting Started with PicoForge

[Documentation](README.md)

You need a supported Pico board and a USB data cable. You can verify board identity and live uptime without an
SD card or wireless setup. Already running PicoForge? [Connect a dashboard or console](#4-choose-a-dashboard-or-console).

## Before You Connect

- GPIO and SD-card signals are **3.3 V only**. Never apply 5 V or RS-232 levels directly; use a common ground.
- Mount only cards with data you have backed up. PicoForge does not format a card during automatic mounting.
- Do not access files from the computer and firmware simultaneously. Safely eject before disabling USB mass storage.
- Do not unplug or remove a card during writes or a self-test.
- High-speed SD-card operation depends on the board, card, breakout, wiring, and clock. A short successful test does
  not guarantee sustained reliability.
- Physical USB mass-storage workflows and power-loss recovery are not fully qualified. See the
  [test records](evidence/records/README.md) for the scope and limits of existing measurements.

## 1. Get or Build the Firmware

Match the image to your [board model](guides/hardware.md#board-and-build-selection). If you plan to use storage,
match `SPI` or `SDIO_PIO` to the [breakout wiring](guides/hardware.md#memory-and-storage-connections).
You cannot switch transports in the dashboard.

### Download and verify

Download the firmware package for your board and SD transport from
[Releases](https://github.com/djwinter29-oss/PicoForge/releases/latest). Download `SHA256SUMS.txt` from the same
release and verify the archive before extracting it. On Linux, with both files in the same directory:

```sh
sha256sum --check SHA256SUMS.txt --ignore-missing
```

The same check applies to downloaded host archives. If packages are not yet published, build from source.

### Build from source

If you need a custom build or no release is available, follow the
[firmware build instructions](development/firmware.md#prerequisites). Return here with the resulting `.uf2` file.

## 2. Flash the Board

1. Hold **BOOTSEL** while connecting the board to your computer over USB.
2. Copy the `.uf2` built for your board to the USB drive that appears.
3. The board restarts automatically.

## 3. Connect the Hardware

For monitoring only, leave the USB cable connected and continue to step 4.
For storage, **disconnect power before wiring** a compatible 3.3 V SD-card breakout. Follow the
[hardware setup guide](guides/hardware.md), verify the pinout, insert a backed-up card and reconnect USB.

## 4. Choose a Dashboard or Console

Open the hosted [Direct dashboard](https://djwinter29-oss.github.io/PicoForge/) in desktop Chrome or Edge.
Connect the board to the computer running the browser, choose **USB**, then **Select board**. W boards can also be
monitored over **Bluetooth** after USB provisioning. No host installation is needed. See the
[Direct dashboard guide](../host/direct/README.md) for local hosting and connection details.

For local Python/.NET apps and their prerequisites, [choose a dashboard](guides/README.md#dashboards).
For a serial terminal, open the PicoForge USB CDC port and enter `help`; use the
[console guide](guides/console.md#terminal), not the Debug Probe UART.

Use only one dashboard/HID monitor per board. If access fails, follow your chosen dashboard's permissions and
connection troubleshooting instructions.

Before using controls, confirm that the dashboard identifies the intended board/MCU and serial and shows advancing
uptime with fresh status. An absent SD card is expected when no storage hardware is connected.

## 5. Try SD-Card Storage

With a correctly wired card, firmware attempts to mount its existing FAT/exFAT filesystem automatically at startup,
without formatting it. Wait for fresh `mounted` status before file operations.

Continue with [SD-card storage](guides/storage.md) to read files, share the card with your computer, or remove it
safely. Benchmarking writes to the card; read the [benchmark procedure](guides/sdcard-benchmark.md) before starting.
