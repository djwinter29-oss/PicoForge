# Test and Review Records

[Documentation](../../README.md) / [Evidence](../README.md)

These records describe specific configurations. Some early observations are undated. Do not apply a result to
current firmware or other cards unless the record explicitly covers them. For current behavior and outstanding
issues, see the [SD-card driver design](../../reference/sdcard/README.md) and [SD remediation matrix](../sd-review.md).

Commands and artifact paths inside a record belong to its original revision. Use the
[development workflows](../../development/README.md) for current commands.

## SD-Card Measurements

Start with the paired speed matrices for a controlled comparison. Use the earlier runs to trace individual faults.

| Record | Scope |
| --- | --- |
| [2026-10-18 SDIO speed matrix](2026-10-18-sdio-speed-matrix.md) | Controlled hardware matrix |
| [2026-10-18 speed matrix repeat](2026-10-18-sdio-speed-matrix-repeat.md) | Repeat measurement |
| [2026-10-16 fixed-25-MHz follow-up](2026-10-16-sdio-fixed-25mhz-followup.md) | Hardware investigation (failed) |
| [2026-10-15 CMD25 persistence](2026-10-15-cmd25-persistence.md) ([data](2026-10-15-cmd25-persistence.json)) | Same-card A/B measurement |
| [2026-10-14 SDIO 150 MHz CRC](2026-10-14-sdio-150mhz-crc.md) | Hardware investigation |
| [2026-10-13 SDIO read throughput](2026-10-13-sdio-read-throughput.md) ([data](2026-10-13-sdio-read-throughput.json)) | Hardware measurements |
| [2026-10-13 SDIO 25 MHz](2026-10-13-sdio-25mhz.md) | Hardware measurements |
| [Earlier SDIO observations (undated)](earlier-sdio-qualification-undated.md) | Hardware measurements, pre-2026-10-13 |
| [SD-card bring-up observations](sdcard-bringup-observations.md) | Historical SPI/SDIO investigations extracted from the transport reference |
| [Benchmark observations](benchmark-observations.md) | Historical filesystem measurements extracted from the operating guide |

## Software Reviews and Interface Observations

| Record | Scope |
| --- | --- |
| [2026-10-15 MSC independent audit](2026-10-15-sd-msc-independent-audit.md) | Source audit |
| [2026-10-15 static SD review follow-up](2026-10-15-static-sd-review-followup.md) | Source review (no hardware) |
| [Static review remediation](static-review-remediation.md) | Historical software checks, not current validation instructions |
| [SD review remediation](sd-review-remediation.md) | Undated source-review dispositions and working-diff validation for identified baselines |
| [Dashboard capture](dashboard-capture.md) | Interface observation, not hardware qualification |
