# SD-Card Resources and Performance

[Documentation](../../README.md) / [Reference](../README.md) / [SD-card driver](README.md)

Use the [resource budget](#peripheral-and-memory-budget) to compare transports and the
[performance controls](#performance-controls-and-status) to interpret driver counters and USB batching.
For a filesystem measurement, follow the [benchmark guide](../../guides/sdcard-benchmark.md).

## Hardware Resource Inventory

These are driver resources, not the complete firmware budget. UART logging,
USB hardware, RTOS tasks/queues, and FatFs working memory belong to their
respective integrations. Both transports need a compatible 3.3 V card supply,
common ground, and the breakout's required biasing.

### Current Board Profile

The default CMake transport is SDIO-PIO. The saved storage-speed setting requests 25 or 50 MHz for either transport;
it is a target, not a guaranteed bus rate. At 150 MHz SYSCLK, native Default Speed is exactly 25 MHz and a 50 MHz
High-Speed request is limited to 37.5 MHz. Negotiation and the controlled default-speed fallback are described in
[native transfer clock](transfers.md#native-transfer-clock). SPI's zero clock request selects 25 MHz. See
[board configuration](../../../firmware/src/config) for authoritative pin/controller assignments
and [storage wiring](../../guides/hardware.md#memory-and-storage-connections) for header
pin numbers and electrical details.

The [hardware pin map](../../guides/hardware.md#memory-and-storage-connections) owns signal assignments;
the [breakout section](../../guides/hardware.md#sd-card-breakout) owns detect polarity and electrical bias.

The two columns are alternative configurations, not concurrently active buses.
Native DAT0-DAT3 must be ascending consecutive GPIOs in logical lane order.
The current PIO clock-wait encoding requires CLK = DAT0 - 2; DAT0 must be in
the validated GP2-GP28 range and all used pins must exist below GP32. CMD and
optional detect must not overlap the bus pins. The backend accepts PIO0/PIO1,
not RP2350 PIO2. SPI SCK/MOSI/MISO must match functions of the selected SPI
controller; CS is an ordinary, independently controlled GPIO.

### Peripheral And Memory Budget

| Resource | SDIO-PIO allocation/use | SD-SPI allocation/use |
| --- | --- | --- |
| Bus GPIOs | Six: CLK, CMD, DAT0-DAT3 | Four: SCK, MOSI, MISO, CS |
| Optional detect GPIO | One, polled input | One, polled input |
| PIO state machines | Two dynamically claimed on one PIO: command/clock SM and data RX/TX SM | None |
| PIO instruction memory | Selected PIO's 32-word budget reserved for this host; programs replaced between modes | None |
| PIO programs in command/read mode | Command program plus normal or fast RX program | None |
| PIO programs in write mode | Clock program plus normal or fast TX program; same two SMs | None |
| PIO FIFO resources | TX/RX FIFOs of both claimed SMs; data FIFO supplies DMA DREQ | None |
| PIO completion flags | Internal flags 0: command, 1: receive, 2: transmit; polled by CPU | None |
| CPU interrupt handlers | Default: none. Optional FreeRTOS adapter uses one shared handler on the selected PIO's IRQ0; no DMA IRQ handler | None |
| DMA channels | One dynamically claimed channel, reused for RX and TX with 32-bit transfers and byte swap | None; CPU uses blocking SDK SPI calls |
| SPI peripheral | None | One controller, 8-bit mode 0, MSB first; GPIO CS spans command, data, and busy phases |
| GPIO input synchronization | Bypassed for the six native bus pins in selected PIO; previous settings saved/restored by host teardown | No PIO synchronization changes |
| Internal pulls | CMD and all four DAT pins pulled up | MISO pulled up; CS initialized high |
| Clock source | `clk_sys` drives SM dividers; effective rate is reported in telemetry | SDK SPI baud-rate configuration; actual rate is reported |
| Timing source | SDK microsecond timer for bounded polling; SDK sleeps during identification | Same; no dedicated timer/alarm claimed |
| Static native receive/transfer wire buffer | 64 x 130 words x 4 bytes = 33,280 bytes | None |
| Static initialization probe buffer | None; LBA 0 validation uses a 512-byte stack buffer plus the single-sector wire image below | None |
| Single-sector wire image | 520 bytes on stack for native single-block read/write paths | No full-sector bounce buffer |
| Multi-block write wire images | Two x 520 bytes = 1,040 bytes on stack | None |
| Other stack/static data | SCR/switch-status buffers, command responses, host/configuration state, CID and capacity; additional stack beyond images required | Small command/CSD/CID buffers and configuration/telemetry state |
| Protocol lookup tables | 8,192 bytes of lazily initialized SRAM tables for four-lane CRC, plus the shared read-only CRC16 table; software CRC | Shared read-only CRC16 table; software CRC |
| Main native buffer plus CRC tables | 41,472 bytes (40.5 KiB), excluding metadata and stack; the separate self-test buffer adds 32 KiB | SPI-only builds omit these 40.5 KiB of native SRAM |
| Caller transfer buffers | Caller owns logical payload storage independently of wire buffers | Caller owns logical payload storage |
| Core/task/heap allocation | No dedicated core, driver task, or heap allocation | Same |

SM and DMA numbers are allocated at runtime, not fixed to SM0/SM1 or DMA0.
The selected PIO should not be shared with unrelated programs: mode switching
depends on available instruction memory and owns the listed completion flags.
Resource-allocation failure returns initialization failure; internal host teardown
unclaims its DMA/SMs and removes its programs. The public singleton retains its
connection configuration and does not expose general resource hand-back.
Only the selected backend is linked, so an SPI-only image omits the native
wire buffer and CRC tables. Use the link map for total image SRAM, not just
this active-transport table.

## Performance Controls And Status

The driver has no phase-profiling instrumentation. Above the driver, `pf_storage_get_status()` in
`platform/storage/storage.h` reports a backend-neutral snapshot: state, medium, bus and pins, presence,
negotiated High-Speed timing, effective bus clock, capacity, CID, and the last failed storage operation with its block
result. Both SPI and native SD report negotiated timing independently of the achieved clock; a clamped clock does
not imply Default-Speed timing. SPI clears this status when media is not initialized. The CLI
`storage get status` and HID storage report are built from that snapshot only. Measure throughput with the
[file benchmark](../../guides/sdcard-benchmark.md) and an external trace; the driver's always-on CRC, timeout and
stall counters remain internal error evidence, not latency measurements.

After debounced removal, the storage service invalidates cached filesystem-format telemetry and unregisters any
mounted volume. Failed unregistering is logged and retried on subsequent absent-media polls while the volume remains
registered; USB acquisition stays blocked by that registration. Unregistering is cleanup, not a successful flush.

### MSC Batching And Validation Boundary

Pinned TinyUSB 0.18.0 `msc_device.c` uses
`min(CFG_TUD_MSC_EP_BUFSIZE, remaining_command_bytes)` for READ10 and WRITE10
staging; WRITE10 passes the actual received byte count. This repository sets
`CFG_TUD_MSC_EP_BUFSIZE=512`. A SCSI command can contain multiple sectors, but
its current callbacks carry at most one sector, with offsets for short transfers.
The callback interface itself accepts larger buffers; complete 512-byte multiples
at offset zero now reach the existing block backend as one count-preserving call.
Partial calls must fit one sector and use synchronous RMW; zero-byte valid calls
perform no I/O. Size is bounded by signed callback return range and card capacity.

MSC reserves the recursive facade lock across validation, RMW and completion;
firmware/FatFs I/O remains excluded by USB ownership. Diskio validates drive,
nonzero count and address width and forwards multi-sector firmware requests through the logical block interface;
both logical-device and transport validation enforce card capacity. Both transports accept unaligned
caller buffers: native SDIO encodes into the existing aligned double TX workspace
and decodes from its bounded RX workspace; SPI blocking I/O consumes bytes.
MSC retains only its existing aligned single-sector RMW scratch, with no new
allocation, DMA buffer or cached callback pointer.

Native multi-block writes can leave CMD25 open after accepted/busy-complete
blocks. MSC therefore checks sync/STOP after a successful multi-block backend
write and before returning success. A failed write is never replayed or synced
as a recovery attempt. Sync errors return failure and write-error sense. Current
one-sector callbacks retain their existing synchronous completion behavior.

Cached READ10/WRITE10 sense is invalidated after TinyUSB handles an accepted BOT reset at SETUP and after its MSC
driver bus-reset processing. GNU linker wrappers in `firmware/src/app/usb/usb_msc.c` interpose the driver's external
references from `usbd.c`; the vendored stack is unchanged and no ISR or enqueue-time hook mutates the cache. Rejected
requests, skipped SETUP events, and DATA/ACK stages do not clear it. `python3 -m pytest tests -m contracts` checks
the pinned source ordering; the Ceedling model does not link TinyUSB. Review details:
[2026-10-15 follow-up](../../evidence/records/2026-10-15-static-sd-review-followup.md).

Cross-callback write aggregation is not implemented: TinyUSB's completion hook
runs after CSW is queued, too late to fail the command on a flush error, and the
application has no pre-CSW command boundary with total write input validity.
Acknowledging cached data early would weaken the error/durability contract.
Current 512-byte BOT staging remains a performance ceiling; no USB throughput
gain is claimed from accepting larger callback inputs.

Ceedling MSC batch tests execute production MSC, facade and diskio against a
data-bearing backend seam (actual bytes, ownership, RMW, batch counts, sense and
checked completion). It does not execute TinyUSB's BOT state machine or physical
SD transport. Existing SDK TinyUSB tests require an external test environment;
there is no configured runnable full-stack host BOT integration in this repository.
For controlled measurements, use the same board/card,
firmware options, clock and contiguous LBA range on both revisions; record
artifact hashes and actual bus clock, SCSI command sector counts and observed
backend counts. Record total wall time and bytes per run, repeat read/write runs with matched sync and
cache policy, and report distributions/errors. Changing staging requires its own
BOT/short-input/abort validation before an A/B performance claim. Do not run this
recipe on media without separate explicit authorization.

Software models do not measure PIO/DMA scheduling, command gaps, or card busy time. Measure command gaps, CRC/copy,
filesystem allocation (normal versus preallocated files), and card busy time when evaluating further optimizations.

The FreeRTOS [SD port](../../../firmware/src/drivers/sdcard/sd_port_freertos.c) requests the optional adapter through
the common transport interface. Its physical implementation lives in
[sdio_pio_wait_freertos.c](../../../firmware/src/drivers/sdcard/sdio/sdio_pio_wait_freertos.c). It reserves
task-notification slot 1 (slot 0 remains available), enables only the active data
completion source, and blocks for at most one RTOS tick per wait, plus scheduler
latency. It masks the IRQ source but leaves the PIO flag for the driver to clear.
The host still requires both PIO completion and DMA completion. Boot without a
running scheduler retains polling. Waiter registration, notification and timeout cleanup use paired task/ISR
kernel critical sections, including the SMP kernel lock when enabled. The ISR notifies and clears the waiter
before releasing its critical section, so cleanup cannot race a notification to an expired waiter.
Initialization and IRQ ownership remain on the startup core; the serialized waiting task need not own that core.
Host tests cover cross-core timeout exclusion and duplicate/early completion. Concurrent card operations are still
unsupported without the execution-port reservation.

`PF_SDIO_PIO_FUSED_COPY` and `PF_SDCARD_INTERRUPT_WAIT` are independent
compile-time axes: the former fuses CRC/payload copying in the protocol data
path; the latter selects the FreeRTOS completion-wait policy. They are not
alternatives and may interact through CPU, DMA, PIO and scheduler timing.
To compare their main effects and interaction, use the same source revision,
hardware configuration, and card. Repeat equivalent workloads for all four
combinations, alternating order where practical; vary only these two options:

| Fused copy | IRQ wait | Completion policy |
| --- | --- | --- |
| OFF | OFF | Polling |
| ON | OFF | Polling |
| OFF | ON | FreeRTOS IRQ wait |
| ON | ON | FreeRTOS IRQ wait |

Keep the supported clock, card, filesystem, file size, and timing boundary fixed.
The saved [CMD25 persistence A/B](../../evidence/records/2026-10-15-cmd25-persistence.md)
uses fused OFF and IRQ wait OFF in both variants (150 MHz CPU, 25 MHz SDIO,
Release, preallocation ON); it measures persistence only. Earlier throughput
records compare other source/configuration changes and do not supply a matched
fused/polling or full 2x2 control. Host codec/race tests and builds establish
behavior and compilation, not which combination is faster. Hardware comparison
requires separate authorization; keep both defaults OFF until measured results
justify a change. Record effective clocks, error/recovery counts,
CRC integrity, SRAM and stack high-water marks, CPU availability, and latency,
not only average MB/s. Keep normal and preallocated filesystem results separate.
CRC checks and bounded cleanup remain mandatory. Chained DMA and a faster bus
are not assumed improvements, and no new hardware throughput claim is made.
