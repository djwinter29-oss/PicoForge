# SD-Card Initialization and Transfers

[Documentation](../../README.md) / [Reference](../README.md) / [SD-card driver](README.md)

Follow the SPI and SDIO-PIO paths through [initialization](#initialization-workflow),
[reads](#read-workflow) and [writes](#write-workflow). For pin ownership and wire timing, see
[physical links](physical-links.md).

## Initialization Workflow

Both transports begin identification at 400 kHz and determine whether sector
arguments are SDHC/SDXC block addresses. Only the SPI backend retains SDSC
byte-addressing compatibility.

```mermaid
flowchart TD
    Start[Board configuration] --> Validate[Validate pins, clock, and configuration lock]
    Validate --> Transport{Selected transport}
    Transport -->|SDIO-PIO| Claim[Claim two PIO state machines and one DMA channel]
    Claim --> Idle[Reset host and release CMD/DAT; 80 clocks at no more than 400 kHz]
    Idle --> NativeReset[CMD0 and validated CMD8 R7; SDHC/SDXC only]
    NativeReset --> NativeReady[CMD55 plus ACMD41 until ready]
    NativeReady --> Identify[CMD2 CID, CMD3 RCA, CMD9 CSD]
    Identify --> Select[CMD7 select and wait for DAT0 ready]
    Select --> Width[CMD13 ready TRAN; CRC-checked SCR; ACMD6 four-bit mode]
    Width --> Speed[Set 25 MHz target; CMD13 and CRC-checked LBA 0]
    Speed --> Policy{Saved High-Speed profile and transport can exceed 25 MHz}
    Policy -->|No| Ready[Initialized card and telemetry]
    Policy -->|Yes| Switch[CMD6 check and switch; validate group 1 support and selection]
    Switch -->|Unavailable but card operational| Ready
    Switch -->|Confirmed| Fast[Set at most 50 MHz; CMD13 and CRC-checked LBA 0]
    Fast -->|Valid| Ready
    Fast -->|Invalid| Fallback[One 25 MHz fallback; switch back to Default Speed and validate]
    Fallback -->|Valid| Ready
    Transport -->|SPI| Setup[Configure SPI mode 0 and GPIO-controlled CS]
    Setup --> Clocks[Send 80 idle clocks with CS released]
    Clocks --> SPIReset[CMD0 and CMD8]
    SPIReset --> SPICrc[CMD59 enable CRC checking; R1 must be idle]
    SPICrc --> SPIReady[CMD55 plus ACMD41 until ready]
    SPIReady --> OCR[CMD58 OCR and address mode; CMD16 if needed]
    OCR --> SPIIdentify[CMD9 CSD, CMD10 CID]
    SPIIdentify --> SPISwitch[Above 25 MHz: CMD6 check and switch if supported]
    SPISwitch --> SPISpeed[Set card-limited SPI baud rate, at most 50 MHz]
    SPISpeed --> Ready
```

Any command, resource, or validation failure returns an initialization error;
there are no repeated clock-step retries. SPI initialization sends CMD59 with CRC_ON_OFF=1 after a valid CMD8 classification and
before ACMD41 (SD Physical Layer Simplified Specification 3.01, 7.2.2). The card is still idle, so R1 must be exactly
IDLE (`0x01`); ready (`0x00`), any other R1, or an absent or short response fails with init stage `CRC_ENABLE`, because
write payloads carry CRC16 that the card must then check. Native mode requires SCR-advertised four-bit
support; there is no one-bit sector-I/O fallback. SPI accepts its supported
ready/idle responses and checks OCR power-up and voltage compatibility.

### SPI Transfer Clock

SPI initialization sends only HCS in ACMD41 for a version-2 card (zero for a legacy card); the native-mode voltage
window occupies reserved bits in the SPI argument. The saved storage profile requests 25 or 50 MHz. An API clock request
of zero still selects 25 MHz for compatibility, and explicit requests at or below 25 MHz do not attempt CMD6.

After reading CSD/CID, the driver limits Default Speed to the lesser of CSD `TRAN_SPEED`, 25 MHz, and the request.
For requests above 25 MHz, CSD command class 10 enables CMD6 capability checking at the initialization clock.
Only a CRC-checked status advertising group-1 function 1, not busy, permits the switch command. The clock is raised
only after a CRC-checked switch status confirms function 1 and not busy. Missing capability, an explicitly illegal
check command, or a switch retaining function 0 leaves the card at its Default-Speed limit. Transport, CRC, unexpected
R1, invalid selection, and switch-busy failures return initialization failure rather than assume a safe mode.
SPI initialization stage 10 identifies CMD6 failures; existing stage numbers are unchanged.

The SDK chooses the highest realizable SPI rate not exceeding the selected ceiling, using `clk_peri` and an even
prescaler multiplied by an integer post-divider. With `clk_peri` equal to SYSCLK, a 50 MHz ceiling yields 37.5 MHz at
150 MHz, exactly 50 MHz at 200 MHz, and 41.67 MHz at 250 MHz. These are divider calculations. HID and
`storage get status` report the actual configured rate, not the requested ceiling.
Class 10 is a write-performance class, not a guarantee of 50 MHz SPI support. Runtime I/O errors do not lower clocks
or replay uncertain writes.

### Native Transfer Clock

Native initialization requires a valid CMD8 R7, OCR ready/CCS and a compatible
3.3 V voltage window, CSD structure 1, nonzero RCA, and ready TRAN state.
Legacy/SDSC cards are rejected, sectors are always 512 bytes with direct block
addressing, and CMD16 is never sent. CID/CSD CRC7 and SCR data CRC16 are checked.
The host switches its bus-width state only after ACMD6 succeeds.

Initialization uses at most 400 kHz and 80 released-line clocks before CMD0,
then validates a 25 MHz transfer target before optional High-Speed negotiation. CMD13 and a CRC-checked read of LBA 0 are
required before initialization succeeds. There is no large startup sector scan
or runtime clock reduction. The target media are Class 10 or newer
cards; speed class is a usage requirement, not a guarantee of electrical
compatibility or application throughput, and is not detected/enforced by this
driver. CSD must advertise a default transfer rate of at least 25 MHz.

The saved storage profile supplies the target for both SDIO and SPI. A 25 MHz target never negotiates High Speed.
For a 50 MHz target at or below 100 MHz SYSCLK, where SYSCLK / 4 cannot exceed 25 MHz, the driver stays at Default
Speed and records the host limit. Above 100 MHz it requests 50 MHz and the transport clamps to its PIO ceiling (SYSCLK / 4):
at most 37.5 MHz at 150 MHz CPU and up to 50 MHz at 250 MHz CPU. Actual operation depends on the board, card, wiring,
and clock; see the [release guide](../../development/releases.md).
Otherwise it sends CMD6 check `0x00fffff1` and switch `0x80fffff1`, checks
group-1 support, busy status and selected function. After DAT0 is ready, it leaves
CLK running at the old rate for 1 ms before targeting up to 50 MHz. This bounded
settling interval was required by the lab card; other cards may have different timing margins.
CMD13 and CRC-checked LBA 0 validate the faster bus. A failure permits
exactly one 25 MHz attempt, including a CMD6 switch back to Default-Speed
timing and repeat validation; failure of that attempt aborts initialization.
Unsupported/rejected High Speed is nonfatal only while card operation can be
confirmed. Runtime read/write errors never trigger speed negotiation or replay.

Use the saved Default profile for Default-Speed operation or High-Speed to request negotiation.
Neither profile changes voltage or makes an out-of-spec clock supported. Historical measurements are in the
[test records](../../evidence/records/README.md).

The Default-Speed clock divider is a whole number of system cycles, rounded up so the bus never exceeds 25 MHz. At 150 and
250 MHz SYSCLK, the transfer bus is exactly 25 MHz; at 125 MHz it is
20.833 MHz. High-Speed dividers are even and limited to 3.0 so the cycle-locked TX and shortened RX programs stay valid;
the [clock planning table](physical-links.md#clock-planning) lists each rule. This deterministic divider
rounding is not adaptive speed selection.
Use SDK-supported clock settings and check effective-clock telemetry; an accepted divider does not change MCU or
card operating limits.
Failures are reported rather than hidden by lower-speed reinitialization.
Set SYSCLK before initialization; do not change it during a transfer. An idle
clock change requires card reinitialization so the host can recalculate timing.

Public block-operation result values and HID report layouts remain unchanged.
The native host records a detailed error and an initialization/runtime phase
alongside always-on error counters; these remain internal driver state.
Initialization has one failure exit that aborts host I/O and releases the bus.
Runtime failures likewise invalidate the card and abort the host; failed reads
and writes are never replayed. The startup 50-to-25 MHz fallback is the only automatic
transfer-speed fallback.

## Read Workflow

```mermaid
flowchart TD
    Request[Read request] --> Check[Check owner, readiness, buffer, and range]
    Check --> Mode{Transport}
    Mode -->|SDIO-PIO| Close[Close any pending CMD25 write stream]
    Close --> Batch{Multi-block receive available}
    Batch -->|Yes| CMD18[CMD18 and DMA batches of at most 64 sectors]
    CMD18 --> Decode[Decode completed 520-byte wire images while DMA receives later blocks]
    Decode --> CRC[Check four lane CRC16s and issue CMD12 stop]
    CRC --> NativeOK{Read outcome}
    NativeOK -->|Yes| Done[Return result]
    NativeOK -->|Valid bulk rejection and clean stop| Single[Disable batching for session and retry via CMD17]
    NativeOK -->|CRC, timeout, uncertain response, or stop failure| Error[Invalidate card and return error]
    Batch -->|No| Single
    Single --> Retry{CRC-checked read successful}
    Retry -->|Yes| Done
    Retry -->|No| Error
    Mode -->|SPI| SPIRead[CMD18 for multi-sector requests or CMD17 for one sector]
    SPIRead --> SPICRC[Wait for data token, read payload, check serial CRC16]
    SPICRC --> SPIStop[CMD12 and busy wait after CMD18; release CS]
    SPIStop --> Done
```

The native host falls back to CMD17 only after a valid bulk rejection and a
successful stop. CRC errors, timeouts, missing/malformed responses, and failed
stops return an I/O error without latching batching off or changing the clock.
The card is invalidated after a failed read; a later initialization request
starts again at 400 kHz and returns to the same fixed target. The failed read
is not replayed. SPI holds CS across a CMD18 transaction, stops with CMD12,
discards CMD12's stuff byte, and waits for ready before release. An explicit
illegal-command response permits single-sector fallback; other failures are
not replayed. In SPI, a single-block command that returns a non-zero R1 keeps
initialization because the card is known to be in command mode. A lost R1 or
any failed read data phase (token timeout/error, short read, or CRC mismatch)
invalidates initialization because the card's transfer state cannot be proven
restored. Recovery is reinitialization; failed reads are not retried.

For CMD18, a response timeout or malformed response does not prove the command
was never sent. Every validated multi-block read attempt cleans up RX/DMA and
attempts CMD12, including those response failures. A failed stop retains an
unresolved read flag; the host rejects new reads and non-stop commands.
Card-layer recovery first closes that state successfully before identification
or retry. Exhausted stop recovery leaves initialization invalid and subsequent
I/O blocked. A confirmed removal may abandon this state without a card command.

The PIO programs have no timeouts of their own: the command, data, and busy
waits are bounded by the host (100 ms for a command response, 1 s for data
transfer and for DAT0 busy release), after which the state machines are
restarted. A command that gets no response costs 100 ms; this affects only
initialization and failure paths. Native mode rejects unsupported CMD8; a silent legacy card is
rejected: the host's boolean completion result cannot distinguish silence from a
partial frame, so neither timeout nor CRC/framing failure is accepted as compatibility.
A
command that completes before a delayed poll is not reported as a timeout.
In-PIO timeouts are not used because the command (20) and receive (12) programs
use all 32 PIO instructions. Receive start detection qualifies DAT0 at the same
settled edge used for payload rather than treating any asynchronous low level as
the start bit. The [physical transport reference](physical-links.md#physical-link)
defines Default-Speed and High-Speed sampling phases. Command responses retain
falling-edge sampling and framing/CRC validation; see the historical
[Class 4 read-only check](../../evidence/records/sdcard-bringup-observations.md#class-4-read-only-bring-up-2026-10-15).

## Write Workflow

A failed native single-sector write invalidates readiness, even if restoring the
host's command programs succeeds. CMD24 response loss, interrupted payload, and
DAT0 timeout cannot prove the card completed the write. Sync and subsequent
transfers return `NOT_READY` until explicit reinitialization; no payload is
replayed automatically. This conservatively also invalidates ordinary rejection.

CMD24 and CMD25 share TX DMA control-bit setup. CMD25 constructs those invariant
bits once per call; payload DMA addresses/counts and completion/abort handling
remain per sector. This reduces setup work but has no measured throughput claim.
Successful native CMD25 streams remain open across consecutive facade writes.
The [same-card A/B benchmark](../../evidence/records/2026-10-15-cmd25-persistence.md)
measured 40.93% higher median write throughput with persistence, so this is
unconditional behavior rather than a build option. Non-contiguous operations,
synchronization, failures, removal, and reinitialization retain checked stream
recovery.

```mermaid
flowchart TD
    Request[Write request] --> Check[Check owner, readiness, buffer, and range]
    Check --> Mode{Transport}
    Mode -->|SDIO-PIO| Continue{Next sector of an open CMD25 stream}
    Continue -->|Yes| Stream[Continue CMD25 without closing]
    Continue -->|No| Close[Close old stream if present]
    Close --> Count{More than one sector}
    Count -->|Yes| Open[Issue CMD25 and switch PIO to clock plus TX programs]
    Open --> Stream
    Stream --> Encode[Alternate two wire images; encode next block during current DMA and busy wait]
    Encode --> Accept[Check card data-response token and DAT0 busy release]
    Accept --> Pending[Return success with stream open at next sector]
    Pending --> Sync[Sync, read, noncontiguous write, or reinit closes stream]
    Sync --> Stop[Restore command mode and send CMD12 at unchanged clock]
    Count -->|No| Single[CMD24, one DMA wire image, response and busy wait]
    Single --> Restore[Restore command and RX programs]
    Mode -->|SPI| SPIWrite[CMD25 for multi-sector requests or CMD24 for one sector; hold CS]
    SPIWrite --> Serial[Send payload and CRC16; check response and wait until ready]
    Restore --> Done[Return result]
    Serial --> SPIStop[After CMD25 send stop token and wait for ready; release CS]
    SPIStop --> Done
    Stop --> Done
```

DMA byte-swaps 32-bit words so each 520-byte native wire image reaches the PIO
in transmission order. PIO sends data/CRC nibbles, captures the write-response
token, and waits for card busy release. Multi-block writes overlap CPU encoding
of the next image with transmission/programming of the current sector, but use
only one DMA channel. Failed writes are not automatically replayed. Stop-command
recovery is not a guarantee against data loss on power failure.

Every failed native multi-block write returns an error without replay,
invalidates initialization and aborts the host, even if stream cleanup succeeds.
Unresolved CMD25 state is retained for checked recovery during explicit
reinitialization. Successful cleanup does not mean the failed write was atomic
or that no data reached the card. Earlier accepted blocks, and possibly the
failing block, may already be programmed. CMD12 terminates the stream; it is not the first point
at which blocks can reach media. Every failed native CMD24 write invalidates
initialization, including ordinary card rejection, even if command-mode
restoration succeeds; explicit reinitialization is required. In SPI, a
single-block write that returns a non-zero R1 keeps initialization because the
card is known to be in command mode; a lost R1 invalidates it. Failed writes
follow the rules above and are not retried. Failed host restoration explicitly
invalidates readiness, including after a single-block write; sync cannot report
success. `pf_sd_sdio_host_recover()` resolves both pending
streams and host restoration failure. Its false result retains either unresolved
stream state or the explicit unusable-host flag. Reinitialization retries restoration
before identification, without replaying the uncertain write. Single-sector and
CMD6 reads share RX setup/cleanup and response checks; SCR keeps its one-bit CRC
and command sequence.

Raw card-detect absence immediately invalidates readiness and blocks transfers,
sync, and initialization, while preserving unresolved protocol state. A bounce
back requires reinitialization to close that state before CMD0. Only the serialized
storage worker's debounced removal notification abandons streams and restores host
mode without sending CMD12 to the absent card. This notification precedes unmount.
The worker continues presence debounce under USB ownership, but never initializes
or mounts while USB owns the card. MSC disable permits release before host eject
only when the worker has confirmed absence and raw detect still reports absence;
removal prevention still blocks release. Present media still requires eject and
successful sync. Ownership return requests reinitialization, and debounced
reinsertion permits the firmware worker to initialize and mount again.

SPI multi-block writes use the 0xFC block token and 0xFD stop token. They are
closed within each call, not kept open across calls. Illegal-command fallback
is allowed only before sending payload; partial writes and failed stop/busy
waits return errors without replay. A failed stop invalidates initialization.
