# SD-Card Driver Design

[Documentation](../../README.md) / [Reference](../README.md)

This document describes the SD memory-card driver for RP2040 and
RP2350. It is the reference for driver interfaces, transport workflows, and
resource ownership. Wiring and electrical requirements remain in the
[hardware guide](../../guides/hardware.md#memory-and-storage-connections); filesystem commands are in the
[console guide](../../guides/console.md), and mounting policy is owned by the
[storage lifecycle](../architecture.md#storage-ownership-lifecycle).

## Find a Driver Contract

| Need | Go to |
| --- | --- |
| Layers and interfaces | [Architecture](#architecture), [block-device boundary](#filesystem-block-device-boundary), [transport and port selection](#interfacing-with-the-driver) |
| Hardware interfaces | [SPI and SDIO-PIO physical links](physical-links.md) |
| Protocol workflows | [Initialization](transfers.md#initialization-workflow), [reads](transfers.md#read-workflow), [writes](transfers.md#write-workflow), [ownership](#ownership-workflow) |
| Resources and performance | [Hardware resources](resources-and-performance.md#hardware-resource-inventory), [status and MSC batching](resources-and-performance.md#performance-controls-and-status) |
| Test scope | [Validation limits](#validation-and-limits), [SD-card performance test](../../guides/sdcard-benchmark.md) |
| Review status | [SD remediation matrix](../../evidence/sd-review.md) |
| History and measurements | [Historical records](#historical-records) and [test records](../../evidence/records/README.md) |

## Architecture

One configured card is exposed through a transport-neutral, synchronous block
API. Native SDIO-PIO uses four data lanes; SD-SPI uses a Pico SDK SPI controller.
Here, SDIO means native SD memory-card signaling, not support for SDIO I/O cards.

Read the driver from the public facade down to the hardware. Each boundary has one job:

| Layer | Contract | Responsibility |
| --- | --- | --- |
| Storage integration | `platform/storage/storage.h` | Filesystem lifecycle and exclusive firmware/USB ownership; applications stop here. |
| Public SD facade | `sd.h` | Configuration, reservations, serialized block operations and diagnostics. |
| Selected card protocol | `sd_backend.h` | Card identification, addressing, transfers and recovery; calls require serialization. |
| Physical link | `sd_link.h`, `sdio/sd_link_sdio.h`, `spi/sd_link_spi.h` | Resource lifecycle, clocks and raw SPI or CMD/DAT operations; no card protocol. |
| Execution port | `sd_port.h` | Reservations and optional scheduler waits, independently selected from the transport. |

Board composition supplies a persistent physical context, saved speed and card detect; it is not another transfer
layer. CMake selects one complete transport path:

| Boundary | Native SDIO-PIO | SD-SPI |
| --- | --- | --- |
| Board binding (`sd_board_internal.h`) | `sdio/sd_board_sdio.c` | `spi/sd_board_spi.c` |
| Card protocol (`sd_backend.h`) | `sdio/sd_backend_sdio.c`, with `sdio/sd_sdio_host.c` for sequencing | `spi/sd_backend_spi.c` |
| Raw operations | `sdio/sd_link_sdio.h` | `spi/sd_link_spi.h` |
| Physical engine | `sdio/sdio_pio.c` and PIO programs | `spi/spi.c` |

The two columns are build alternatives, not runtime branches. Root files hold shared code and contracts, including
the common `sd_link.h` lifecycle contract and descriptor helpers. Each transport directory contains its
protocol implementation, board binding, diagnostics, raw-operation contract and physical engine:

```text
sdcard/
  sd.c / .h                   Serialized facade; public configuration, block operations and telemetry
  sd_backend.h                Shared internal protocol contract; one implementation linked
  sd_board.c / .h              Shared saved-speed and card-detect setup
  sd_board_internal.h          Internal board-binding contract
  sd_protocol.c / .h           Command/register helpers, native responses and data codecs
  sd_port.h                   Execution-environment contract
  sd_port_freertos.c           FreeRTOS reservations and optional waits
  sd_port_baremetal.c          Single-foreground-context integration
  sd_link.c / .h              Physical lifecycle contract, descriptor and presence helpers
  sdio/
    sd_link_sdio.h            Raw CMD/DAT contract implemented by sdio_pio.c
    sd_backend_sdio.c         Native implementation of sd_backend.h
    sd_board_sdio.c           Native implementation of sd_board_internal.h
    sd_sdio_internal.h        Native-specific diagnostics and constants
    sd_sdio_host.c / .h       Native command/data sequencing and streams
    sdio_pio.c / .h           Native SD PIO/DMA engine
    sdio_pio_pins.h           Native physical pin types
    sdio_pio.pio              Generated PIO programs
    sdio_pio_wait_freertos.c  Optional bounded PIO completion waits
  spi/
    sd_link_spi.h             Raw SPI contract implemented by spi.c
    sd_backend_spi.c          SPI implementation of sd_backend.h
    sd_board_spi.c            SPI implementation of sd_board_internal.h
    sd_spi_internal.h         SPI-specific diagnostics
    spi.c / .h                Pico SDK SPI controller engine
    spi_pins.h                SPI physical pin types
```

The native and SPI implementations use one protocol module but retain their distinct initialization,
response formats, data framing, and recovery sequences. Native requires modern SDHC/SDXC; SPI retains its existing
legacy/SDSC handling. Both implement the same `pf_sd_backend_*` functions declared only in
`sd_backend.h`; CMake links `sdio/sd_backend_sdio.c` or `spi/sd_backend_spi.c`, never both.
Implementation filenames carry a transport suffix while shared function names remain identical.
The transport-local `sd_sdio_internal.h` and `sd_spi_internal.h`
contain protocol-specific diagnostics and constants, not duplicate backend APIs. PIO and DMA implementation belongs
to the `sdio/sdio_pio.c` physical link engine, not the native protocol files.

Production filenames use the short `sd` prefix, including `sd_port_freertos.c` and `sd_port_baremetal.c`.
Facade functions/types use `pf_sd_*` and constants/header guards use `PF_SD_*`. Both card implementations export
`pf_sd_backend_*`. SDIO host/diagnostic interfaces use `pf_sd_sdio_*` / `PF_SD_SDIO_*`;
SPI-only diagnostics use `pf_sd_spi_*` / `PF_SD_SPI_*`.
Shared native-response and data-codec helpers retain `pf_sd_native_*` / `PF_SD_NATIVE_*`: these names describe
SD signaling and register formats, not a concrete transport implementation.
The `pf_sdio_pio_*` namespace belongs to the physical PIO transport, not the SD protocol.
`PF_SDIO_PIO_FUSED_COPY` remains a CMake option and sets the C definition `PF_SD_NATIVE_FUSED_COPY`.
High-Speed negotiation is controlled by the saved storage speed profile, not a build option.
Host tests retain their existing behavior-oriented names, including native-init and SPI protocol suites.

Header/implementation pairing follows ownership rather than requiring one C file per header:

| Declaration | Implementation owner |
| --- | --- |
| `sd.h` public operations | `sd.c`; `pf_sd_set_idle_hook()` lives with shared polling state in `sd_protocol.c`. |
| `sd_backend.h` | One CMake-selected `sd_backend_sdio.c` or `sd_backend_spi.c`. |
| `sd_board_internal.h` | One CMake-selected board binding, plus its inline GPIO encoding helper. |
| `sd_port.h` | One CMake-selected execution port. |
| `sd_link.h` | Descriptor helpers in `sd_link.c`; hardware lifecycle/timing in the selected physical engine. |
| Transport-local `sd_link_sdio.h` / `sd_link_spi.h` | `sdio_pio.c` / `spi.c`. |
| `sd_sdio_internal.h` / `sd_spi_internal.h` diagnostics | The corresponding selected protocol backend. |
| `sd_sdio_host.h` | `sd_sdio_host.c`, with small response-checking helpers inline in the header. |

### Serialization and Resource Lifecycle

The idle hook is configured before transfers and deliberately has no facade forwarding wrapper or locking.
It does not change transport selection, ownership or polling behavior.

The SDIO host is non-reentrant even with separate host structs: its 64-sector receive scratch buffer is shared.
All command/data, diagnostic and physical-engine access requires the SD reservation or equivalent single-context
serialization. The optional FreeRTOS adapter binds one PIO and one waiter, reserves notification slot 1, and keeps
its startup-core shared IRQ handler installed for firmware lifetime, including engine deinit/reinit.

### Failure and Configuration Boundaries

PIO instruction allocation uses the SDK's signed acquisition result directly, without redundant preliminary
space queries. Failed TX setup releases a partially acquired clock program and leaves command-mode restoration
required; loaded flags track only successful acquisitions. Resource failure never authorizes payload replay.
The concrete engine API remains available for board composition and engine tests; protocol code uses the
SDK-independent link contract rather than the concrete context.
Architecture checks enforce this boundary for both qualified and short concrete header names.
The SDIO diagnostic header depends directly on public SD types, not on the backend-operation contract.

Clock-planner rejection leaves the bus unchanged. A later RX-program allocation failure can occur after the divider
has changed: the engine becomes unhealthy and requires command-mode restoration or deinitialization. Restoration
uses the newly selected clock/timing mode; it is not transactional rollback to the previous clock.

Both backends use the same configuration shape, borrowing a `pf_sd_link_t` descriptor plus the protocol
transfer-clock target. The descriptor's mode is validated against the build-selected backend. Configuration contains
no GPIO, PIO/SPI controllers, DET settings, or concrete backend state.
See [pin allocation and runtime state](physical-links.md#pin-allocation-and-runtime-state)
for authoritative physical ownership and configuration details.
The execution port requests optional waits through `pf_sd_link_enable_wait`, without PIO/IRQ knowledge.
`pf_sd_port_init` returns `bool`; callers must handle failure when optional waits were requested. Application
startup reports this as a fatal setup error rather than silently ignoring a failed wait binding.

### Protocol Ownership

The native host owns negotiated bus width, stream state, and response diagnostics; CID and capacity are retained
directly in card information rather than duplicated in separate globals. Native transfer helpers take sector addresses
only, because native initialization rejects SDSC. Shared CRC, command, and register helpers are called directly.
Diagnostic and idle callbacks are bound once during host initialization, not on every wire operation.
SPI token handling stays local to its driver, which shares one CID/CSD register-read path. A failed SPI selection
invalidates the card and returns immediately without exchanging bytes, issuing commands, or attempting deselection.

### Physical Link

The [SD-card driver guide](physical-links.md#physical-link) owns the physical
engine layout, lifecycle, typed transfer interfaces, and shared-pin restrictions. This document covers the SD protocol
and its integration above those engines.

SD-SPI uses raw CS/byte operations; native SD uses raw CMD bytes and separately armed DAT DMA. The native host builds
command frames, selects 400 kHz and 80 startup clocks, supplies command/data deadlines, interprets responses and owns
stream recovery. Transport snapshots expose wire availability, actual/maximum clock and DAT0 level, not physical clock
ownership or packed response words. The existing packed-response diagnostic API is preserved by the SD host.

```mermaid
flowchart TD
    Board[Board profile and CMake-selected binding] --> Config[pf_sd_board_config]
    Config --> Gate[Storage service: lifecycle and firmware/USB ownership]
    App[Application storage worker and CLI] --> Gate
    App --> FatFs[FatFs via serialized storage-owner workflow]
    FatFs --> Disk[FatFs disk-I/O adapter]
    Disk --> Block[Logical block-device interface]
    Block --> Gate
    MSC[USB MSC callbacks] --> Gate
    Gate --> Card[Serialized SD facade]
    Card --> Selected{CMake links one sd_backend implementation}
    Selected --> Native[Native SD card lifecycle]
    Selected --> SPI[SPI card lifecycle]
    Native --> Host[SD command/data adapter and stream policy]
    Native --> Shared[sd_protocol: commands, registers, responses and CRC codecs]
    Host --> Shared
    SPI --> Shared
    Host --> NativeBus[sdcard/sdio: raw CMD/DAT, PIO and DMA]
    NativeBus --> PIO[PIO and DMA hardware]
    SPI --> SerialBus[sdcard/spi: raw CS and bytes]
    SerialBus --> Peripheral[SPI peripheral and GPIO CS]
    PIO --> Media[SD memory card]
    Peripheral --> Media
```

### Filesystem Block-Device Boundary

The driver layout above ends at raw sectors. Integration above it lives in these modules:

| Responsibility | Implementation |
| --- | --- |
| Worker, benchmark and CLI dispatch | [app/storage/](../../../firmware/src/app/storage), [cli_storage.c](../../../firmware/src/app/cli/cli_storage.c), [cli_fs.c](../../../firmware/src/app/cli/cli_fs.c) |
| Media lifecycle, automount/recovery, diagnostics and firmware/USB ownership | [storage.c](../../../firmware/src/platform/storage/storage.c), [storage.h](../../../firmware/src/platform/storage/storage.h) |
| Filesystem-independent sectors and geometry | [block_device.h](../../../firmware/src/platform/storage/block_device.h) |
| FatFs lifecycle / disk-I/O binding | [fatfs_volume.c](../../../firmware/src/platform/storage/fatfs_volume.c), [fatfs_disk.c](../../../firmware/src/platform/storage/fatfs_disk.c) |
| Upstream FatFs source, patches and license | [FatFs integration note](../../../firmware/third_party/fatfs/README.md) |

Application policy lives in [app/storage/](../../../firmware/src/app/storage): the sole storage-owner task handles USB
command sessions and runs the storage service's debounce/automount and recovery policy. The fixed-file benchmark lives
alongside it; command execution lives in [app/cli/](../../../firmware/src/app/cli). The worker accepts the CLI executor
as a callback, without depending on CLI headers. CMake builds the worker and benchmark as `pf_app_storage`,
which depends on reusable `pf_storage`, not the reverse.
The generic volume module owns FatFs mount/unmount state
and cached format telemetry (`platform/storage/fatfs_volume.c/.h`, `pf_fatfs_volume_*` APIs). It has no SD
dependency and does not include application headers or own media ownership, benchmark status, command replies or
queues.
The generic interface is `block_device.c/.h`. The FatFs disk adapter exposes `pf_fatfs_disk_bind()`.

FatFs disk I/O uses a borrowed `pf_block_device_t`, not SD commands or the physical link. Its operations provide
media metadata, sector reads, sector writes, and sync with device-independent results. Geometry includes sector
count, byte size, erase granularity, and write protection. Shared dispatch rejects incomplete descriptors, invalid
geometry, empty or overflowing batches, and out-of-range sectors before data transfer. Read-only media still permits
reads and sync. Backend errors propagate without retries, uncertain-write replay, or success-shaped substitutions.

The [FatFs binding](../../../firmware/src/platform/storage/fatfs_disk.h) selects drive zero explicitly. Its borrowed
descriptor, operation table, and context must outlive the binding. Bind only before mounting or after unmounting,
serialized with FatFs calls; there is no runtime device registry or automatic discovery. Unbound drives report
`STA_NOINIT`/`RES_NOTRDY`. The current fixed-sector FatFs configuration accepts only its configured sector size;
incompatible geometry is not mounted. Write protection maps to `STA_PROTECT` and `RES_WRPRT`.
The project-owned adapter and binding live together as `platform/storage/fatfs_disk.c/.h`. The upstream-named
`diskio.h` and library configuration `ffconf.h` remain in `integration/fatfs/`. The adapter implements FatFs's required
`disk_*` callbacks; those library-specific interfaces are not part of the generic block contract.

The storage service initializes SD and supplies its static block descriptor to `pf_fatfs_volume_mount()`. The volume
service has no SD dependency: it binds the caller's initialized logical device before `f_mount` and unbinds after
a successful unmount or failed mount cleanup. The borrowed descriptor, operation table, and context must remain
valid until unbound. A failed unmount retains the binding. The storage service is the only SD block device: it reads geometry under the
driver lock and wraps firmware I/O and sync with owner checks and retained diagnostics. The storage service binds
`pf_storage_firmware_device()`. Geometry remains
queryable while USB owns initialized media, matching the previous disk-I/O behavior, but firmware reads, writes, and
sync remain rejected by the storage service. Geometry validation does not replace the backend's checks at transfer time.
The interface adds no lock and does not hold a reservation across a filesystem transaction.
Geometry success indicates available metadata, not permission to perform I/O. FatFs checks sector compatibility
before generic transfer validation queries geometry again; this deliberate duplication is retained rather than
weakening either boundary without evidence of a performance problem.

Volume lifecycle calls and FatFs operations require caller serialization through the existing
storage-owner task/reservation. `pf_fatfs_volume_is_mounted()` is an atomic snapshot of the last completed registration
transition, not physical presence. Registration and filesystem-format telemetry are independent atomic snapshots;
reading either grants no media access and does not serialize check-and-act operations or a filesystem transaction.
The service manages one volume over a caller-supplied logical device, not a device registry or multi-volume manager.
The application requests lifecycle operations through the storage service rather than binding the SD driver itself.

SD telemetry, board configuration, media initialization, filesystem mounting/formatting, and USB ownership transitions
remain outside the generic contract. MSC uses the storage service's owner-specific block API; it must not use the firmware-owned
descriptor to bypass those transitions.

CMake selects SDIO-PIO or SD-SPI transport; both modes use the consolidated protocol library. Native protocol helpers
retain their `pf_sd_native_*` names; SPI also reuses its transport-independent CMD6 arguments and switch-status
decoders.
`PF_SDIO_PIO_FUSED_COPY` configures this library, where the data codec is compiled.
Per-function/data sections let the firmware linker discard unused protocol helpers and tables. SPI-only
builds omit native SDIO code, including its 33,280-byte receive buffer and 8 KiB
CRC tables. Filesystem mounting, formatting policy, and RTOS scheduling do not
belong in the reusable driver. The driver does not allocate its own task or
heap buffers.
In the FreeRTOS application, USB starts before card initialization. The selected
port is initialized and its optional wait adapter installed
before the storage worker is created; that worker owns the single card-init and
mount path. Background MSC transitions use a nonblocking card reservation and
defer while another task holds it; an idle MSC task does not acquire the card
mutex. HID memory reports are skipped while that reservation is unavailable
(GET_REPORT returns no report), rather than blocking USB on initialization or
recovery. Self-test starts reject a busy reservation without waiting. Actual
MSC data/sync callbacks remain synchronous and can still delay USB servicing
for the duration of host-requested card I/O.

## Interfacing With The Driver

### Transport Selection

The CMake cache variable `PF_SDCARD_TRANSPORT` selects `SDIO_PIO` (default) or
`SPI`; CMake selects the protocol implementation, physical engine and matching board binding source.
The common facade calls `sd_backend.h` functions directly. Shared board setup calls the internal board-binding
contract implemented by `sdio/sd_board_sdio.c` or `spi/sd_board_spi.c`. No production transport-selection macro or runtime
operation table is needed. The backend still reports its signaling mode so the facade rejects a mismatched descriptor.
Board data describes both transports' wiring, and the platform storage learns the selected bus from
`pf_sd_board_pins()`. Use `tools/firmware/build.sh --sdcard-transport SPI`
or `-DPF_SDCARD_TRANSPORT=SPI` for a direct CMake build. Board support fills
`pf_sd_config_t.transport` and `clock_hz`; pin assignments belong in
board support, not application code or reusable protocol helpers.

| Interface | Native SDIO-PIO | SD-SPI |
| --- | --- | --- |
| Physical interface | `transport` (`NATIVE_SD` mode) | `transport` (`SPI` mode) |
| Zero clock request | Fixed 25 MHz transfer target | 25 MHz |
| Requested clock bounds | 0 (default), 25 or 50 MHz; initialization at 400 kHz | 400 kHz to 50 MHz; CMD6 required above 25 MHz |

Native SD locks a valid configuration before attempting physical setup. SPI locks it only after physical setup
succeeds, so a failed SPI physical acquisition does not prevent a different configuration on retry. Once locked,
settings survive card-identification failures and removal; repeating initialization with identical settings retries
card identification.

The facade's `backend_configured` flag only records a valid backend initialization attempt and permits later backend
dispatch. It does not establish configuration locking or media readiness; the selected backend performs those checks.
There is no public
runtime transport-switch or card-deinitialization API. Switching a card from SPI
back to native mode can require removing card power, not just resetting the MCU.

### Execution-Environment Ports

`PF_SDCARD_PORT=FREERTOS|BAREMETAL` explicitly selects exactly one port,
independently of the transport. The default is `FREERTOS`, preserving the current
application. There is one shared facade, protocol implementation, and selected
transport backend, not separate RTOS and bare-metal drivers. Only
[sd_port_freertos.c](../../../firmware/src/drivers/sdcard/sd_port_freertos.c) depends on
FreeRTOS; [sd_port_baremetal.c](../../../firmware/src/drivers/sdcard/sd_port_baremetal.c)
uses the Pico SDK backend without importing or linking the kernel. These are
execution-environment ports, not filesystem/application integration.

| Contract | `FREERTOS` | `BAREMETAL` |
| --- | --- | --- |
| Callers | Tasks with the scheduler running; no ISR callers | One foreground context; no ISR, callback reentry, or second-core callers |
| Facade reservations | Static recursive mutex; try-lock never waits for its owner | No-ops; try-lock always succeeds because concurrency is forbidden |
| Native data waits | Polling by default; optional bounded notification waits | Polling only |
| Interrupt masking | Only short mutex/IRQ setup critical sections, not card transfers | No interrupt masking by the port |

Call `pf_sd_port_init(&config)` once before card access or starting any
card-using worker. It installs optional native FreeRTOS waits; it does not
initialize or access the card and is a no-op in bare metal. It can run before the
scheduler starts; subsequent facade operations in the FreeRTOS port require the
scheduler to be running. The existing USB startup performs this step before
creating the storage worker. Bare-metal startup must provide the board-approved
configuration and call `pf_sd_init()` itself. The bare-metal target omits the application board binding and
its saved speed settings.

Driver diagnostics, the synchronous block API, checked sync, and persistent
native CMD25 behavior are identical in both ports. Firmware/USB ownership belongs to platform storage, not the port.
Bare metal does not make a
write self-contained: explicitly sync before handing off the card or shutting
down. A no-op reservation is not multicore protection. Interrupts can run during
I/O, but their handlers must not call the driver.

The USB/storage-worker application remains FreeRTOS-only. Selecting `BAREMETAL`
in this repository builds the driver and
[pf_sdcard_baremetal_smoke](../../../firmware/tests/ports/sdcard_baremetal_smoke.c),
not a replacement USB, storage-worker, or filesystem application. The smoke
executable links the production driver and checks unconfigured API paths without
initializing hardware or touching media.

```sh
# Standard FreeRTOS application.
tools/firmware/build.sh --board pico2 --sdcard-transport SDIO_PIO

# Developer-only driver link check; also supports pico and SPI.
cmake -S firmware -B build/driver-smoke-pico2-sdio \
  -DPICO_BOARD=pico2 -DPF_SDCARD_PORT=BAREMETAL -DPF_SDCARD_TRANSPORT=SDIO_PIO
cmake --build build/driver-smoke-pico2-sdio
```

The standard builder supports only FreeRTOS application images. Direct CMake builds may select
`-DPF_SDCARD_PORT=BAREMETAL` for the driver smoke target.
Invalid port names and bare metal with `PF_SDCARD_INTERRUPT_WAIT=ON` are rejected;
SPI also rejects that native-only option. There is no scheduler auto-detection
or fallback to an unsynchronized port. `load.sh` builds the FreeRTOS application;
it does not automatically select the bare-metal smoke target.

Ceedling tests run both bare-metal facade transports on the host, including
byte-preserving transfers, recursive reservations, sync, and ownership rejection.
See [firmware test guidance](../../../firmware/tests/README.md#host-behavior-regressions).
[test_sd_ports.py](../../../tests/artifacts/test_sd_ports.py) inspects cross-build artifacts.
`validate.sh` builds the four FreeRTOS board/transport combinations; it does not
build the bare-metal smoke targets. Use the direct CMake build above and pass its
directory to the artifact test as described in the [test ownership index](../../../tests/README.md#build-artifact-tests).

### Block API

Applications use `platform/storage/storage.h` rather than bypassing its ownership gate with raw driver calls.
`pf_storage_setup()` obtains the board configuration and initializes the execution port before task startup.
The sole storage worker drives initialization and mounting; the storage service binds its firmware-gated
`pf_storage_firmware_device()` to `pf_fatfs_volume_mount()`. USB uses the separate `pf_storage_msc_*` entry points.
Both boundaries return `pf_block_result_t` and keep SD types out of application code.

Below platform storage, the public driver exposes `pf_sd_init()`, `pf_sd_read_blocks()`, `pf_sd_write_blocks()`,
`pf_sd_sync()` and `pf_sd_get_info()`. These return SD-specific results and diagnostics. A standalone driver user
supplies board configuration and initializes the execution port before using this facade; it must also provide its own
filesystem serialization and media-ownership policy. Never mix raw-sector writes with a mounted filesystem.

The following rules describe this raw SD facade, not the generic logical-block API (which rejects empty batches):

- Blocks are always 512 bytes, with 32-bit sector addresses and capacity.
- Buffers are caller-owned and can have any alignment. Reserve at least
  `block_count * PF_SD_BLOCK_SIZE` bytes for the entire call.
- Nonempty requests require a non-NULL buffer, an in-capacity sector range, and
  a byte length representable by `size_t`. Zero-block calls are no-ops only
  after ownership/configuration/readiness checks.
- Facade calls are synchronous. The FreeRTOS port serializes them with a recursive
  mutex; bare metal requires the single-context contract above. Direct SPI/SDIO
  backend and protocol calls bypass port reservations and require external
  serialization, including lazy CRC-table initialization.
  The owner flag controls access eligibility; it does not reserve a sequence of calls.
- Reserve multi-call check/action sequences with `pf_sd_lock()` and
  `pf_sd_unlock()` where needed. Per-call locking does not serialize a
  FatFs transaction: `FF_FS_REENTRANT` is disabled, and all FatFs operations
  must remain in the storage-owner workflow with its busy/ownership reservation.
- Use `pf_block_sync()` on the firmware-gated device in storage integration, or `pf_storage_msc_sync()` for USB.
  The raw driver operation is `pf_sd_sync()`.
  A successful SDIO multi-block write can
  leave a CMD25 stream open; sync ends the stream and checks stop completion.
- On read failure, buffer contents may be partially updated or invalid. A failed
  write can have committed some sectors; do not blindly replay it.
- Native card data-response rejection records `PF_SD_DETAIL_DATA_CRC` for a CRC-error token, incrementing the data
  CRC counter; other rejected tokens record `PF_SD_DETAIL_CARD_STATUS`. Cleanup retains the original failure
  diagnostic even if command-mode restoration or CMD12 also fails.
- `pf_sd_get_info()` reports presence, initialization, effective clock,
  capacity, and CID. Without card detect, presence is not independently known.
- `pf_storage_get_status()` retains the most recent failed storage operation
  and its block result. A later successful call does not erase it; a later
  failure replaces it.
- `pf_sd_set_idle_hook()` installs an optional short callback for long
  polling waits. Configure it before transfers; it is not synchronized and does
  not make all SDK calls nonblocking.

Result codes distinguish invalid arguments, locked configuration, unconfigured
backend, unready media, initialization failure, and I/O failure. Ownership rejection belongs to platform storage.
Neither initialization nor recovery formats media or writes card sectors.
Native initialization diagnostics distinguish SCR failures: stage 24 is CMD55
prefix/response validation, 25 is ACMD51 response validation, 26 is SCR data
completion, 27 is SCR CRC validation, and 28 is unsupported SCR bus width.
Stage 17 remains the generic SCR setup failure; existing stage numbers are
unchanged.

## Ownership Workflow

Application ownership and the default-mounted lifecycle are owned by the
[storage architecture](../architecture.md#storage-ownership-lifecycle). The raw
driver provides serialized card operations, not filesystem or USB ownership
policy. Application filesystem and MSC I/O must use
`platform/storage/storage.h`; telemetry may query the serialized raw driver.
Backend calls bypass task serialization. See the [HID reference](../usb-hid.md)
for USB ownership transitions and the [console recovery procedure](../../guides/console.md#faulted-msc-recovery)
for faulted-media handling.

## Validation And Limits

Host checks cover shared protocol arithmetic, native wire encoding/CRC, SPI
tokens, native initialization/recovery/transfer routing, DMA batch decoding,
and PIO timing models. C behavior regressions live in the mirrored
[firmware tests](../../../firmware/tests), with runner commands and placement described
in [test guidance](../../../firmware/tests/README.md#host-behavior-regressions).
[test_sdio_pio_timing.py](../../../tests/pio/test_sdio_pio_timing.py) remains
a separate assembled-instruction model.
The Ceedling USB responsiveness tests exercise production
memory-report/self-test-start functions with an unavailable
reservation. The serialization check verifies nonblocking reservations against
concurrent slow backend calls in both transports, and the automount check covers
explicit MSC fault recovery, rejection, and the no-automount latch. These are
host control-flow checks, not USB enumeration/scheduling or physical BOT tests.
Use the existing [test guidance](../../../firmware/tests/README.md) and
[project validation entry point](../../../tools/validation/validate.sh).

Electrical behavior and sustained transfer results depend on the card, board, wiring, and clock; see
[hardware setup](../../guides/hardware.md#sd-card-breakout), the
[SD-card performance test](../../guides/sdcard-benchmark.md), and [test records](../../evidence/records/README.md).
Read-only initialization does not exercise high-speed writes. Power-loss recovery, complete MSC lifecycles, and
sustained endurance involve behavior beyond card initialization. CSD v1/v2 capacity must fit the 32-bit block
contract; SDUC, 64-bit LBAs, asynchronous requests, and a one-bit native block backend are not
implemented.

For board-level SD checks and controlled measurements, see the
[firmware testing guide](../../development/hardware-validation.md#sd-card-transport-board-checks).

## Historical Records

Dated, configuration-specific observations and review follow-ups are kept out of this reference in
[test records](../../evidence/records/README.md); read each with its original firmware, card, and clock context.
Most relevant:

- [Earlier SDIO observations (undated)](../../evidence/records/earlier-sdio-qualification-undated.md): card/clock throughput
  table and why 50 MHz needs high-speed TX.
- [2026-10-16 fixed-25-MHz follow-up](../../evidence/records/2026-10-16-sdio-fixed-25mhz-followup.md): receive-integrity failures.
- [2026-10-15 static SD review follow-up](../../evidence/records/2026-10-15-static-sd-review-followup.md): MSC reset-sense review.
- [2026-10-18 speed matrix](../../evidence/records/2026-10-18-sdio-speed-matrix.md) and
  [repeat](../../evidence/records/2026-10-18-sdio-speed-matrix-repeat.md): latest controlled comparisons.
