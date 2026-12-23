# Report ID 20: Control Command & Result

[Documentation](../README.md) / [Reference](README.md) / [USB HID](usb-hid.md)

Use [SET](#set-request) to submit a command and [GET](#get-result) to read its result.
Offsets start after the report ID. See [HID framing](usb-hid.md#report-ids) for host API differences.
Check the [wireless rules](#wireless-command-rules) before staging credentials and the
[storage safeguards](usb-hid.md#confirmed-save-and-reboot-while-shared) before changing ownership.
If a timeout leaves the outcome uncertain, do not automatically replay the command.

Feature report `20` carries all commands, including wireless credential staging, Wi-Fi test and scan, and the
TCP CLI proof. SET submits one typed operation; GET returns the latest operation result and its data. USB SET and
GET payloads are exactly 68 bytes (69 bytes including the report ID). Bluetooth uses a separate form, defined in
the [Bluetooth LE protocol](bluetooth.md#control-characteristic).

## SET Request

| Offset | Size | Field | Meaning |
| -----: | ---: | ----- | ------- |
| 0 | 1 | `version` | Command layout version, `1`. |
| 1 | 1 | `transaction_id` | Host-chosen nonzero ID; echoed by GET. |
| 2 | 1 | `opcode` | Operation from the table below. |
| 3 | 1 | `flags` | Opcode-specific; all unspecified bits zero. |
| 4 | 64 | `arguments` | Opcode-specific arguments; unused bytes zero. |
| **Total** | **68** | | **69 bytes including report ID.** |

| Opcode | Operation | Flags | Arguments |
| ---: | --- | --- | --- |
| `1` | Set LED | `0` | Byte 0: `0` off or `1` on; bytes 1-63 zero. |
| `2` | Reboot | Bit 0 must confirm; other bits zero. | All zero. |
| `3` | MSC control | Bit 0 confirms force-return data-loss risk only; other bits zero. | Byte 0 action: `0` normal disable, `1` enable, `2` force return; bytes 1-63 zero. |
| `4` | Storage benchmark | `0` | Byte 0 action: `0` cancel, `1` start; bytes 1-4 little-endian MiB size; bytes 5-63 zero. |
| `5` | Save settings and reboot | Bit 0 confirms forced-save host-cache data-loss risk; bit 1 commits staged wireless credentials; other bits zero. | Bytes 0-1 system-clock MHz; byte 2 SD-card profile (`0` Standard, `1` High-Speed); byte 3 switches (bit 0 Wi-Fi, bit 1 BLE, bit 2 TCP CLI); bytes 4-63 zero. |
| `6` | Stage Wi-Fi SSID | `0` | Byte 0 length; bytes 1-32 SSID bytes (1-32 bytes); remaining bytes zero. Length `0` stages clearing the Wi-Fi network and password. |
| `7` | Stage Wi-Fi password | `0` | Byte 0 length; bytes 1-63 printable ASCII password; remaining bytes zero. Length `0` selects an open network; otherwise valid lengths are 8-63 bytes. A 64-character hexadecimal raw PSK is not supported. |
| `8` | Stage Control key | `0` | Byte 0 length; bytes 1-32 raw key (exactly 32 bytes); remaining bytes zero. Length `0` stages clearing the key. |
| `9` | Test Wi-Fi | `0` | All zero. |
| `10` | Cancel test and discard staged values | `0` | All zero. |
| `11` | Start Wi-Fi scan | `0` | All zero. |
| `12` | Read Wi-Fi scan entry | `0` | Byte 0 index; bytes 1-2 scan generation, little-endian; bytes 3-63 zero. |
| `13` | TCP CLI proof | `0` | Bytes 0-15: 16-byte challenge nonce; bytes 16-63 zero. |
| Other | Unassigned | - | Reject as unsupported. |

LED Off/On are idempotent. Reboot requires explicit confirmation and discards staged wireless values and their
expiry marker; hosts should warn before reboot when Report `12` indicates staged values or an expiry marker.
MSC action `0` is the normal disable request;
the host application is responsible for safely ejecting first, and the device checks its SCSI eject indication
(unless media removal is confirmed), removal prevention, and device sync without claiming host-cache durability.
Action `2` is force return without a safe-eject guarantee and requires explicit data-loss confirmation. Benchmark
start accepts 1-1024 MiB; cancel requires zero size. System-clock values are `0`, `150`, `200`, or `250` MHz;
SD-card profile values are `0` Standard and `1` High-Speed.

## Wireless Command Rules

Wireless operations are available only when Report `1` capability bit 7 is set. Otherwise opcodes `6`-`13` return
Unsupported/error `4`. Credential staging, test, scan, and TCP CLI proof are USB-only.

Opcodes `6`-`8` stage values in RAM; they do not write flash or reboot. Op `5` flag bit 1 explicitly commits staged
wireless values in the same verified flash save as board settings. If unexpired staged wireless values exist and
bit 1 is clear, op `5` is Invalid with detail `27` rather than silently discarding them during reboot. If bit 1 is
set after staged values expire, op `5` is Invalid with the staged-values-expired detail. If bit 1 is set with no
staged values and no expiry marker, it is Invalid with the no-staged-values detail. If only an expiry marker remains
and bit 1 is clear, the save may proceed; a successful save clears the marker and schedules reboot. Refresh Reports
`2` and `12` after reconnection. Staged secrets are wiped after a successful commit, by op `10`, on reboot, or after
their ten-minute lifetime. Expiry retains only a non-secret marker until the next USB staging command, USB op `10`,
a successful save without wireless commit, or reboot.

Testing never combines a newly staged SSID with the saved password. If a staged SSID differs from the saved SSID, a
password must also be staged (length zero explicitly means an open network) before testing or committing. Staging
an empty SSID to forget the network is exempt from this rule. A saved password may be used only when the target SSID
is byte-for-byte equal to the saved SSID; a password-only update uses the saved SSID. Testing an unchanged saved
pair without staging a candidate is not a provisioning test and returns Invalid with the no-staged-values detail.
Staging during a test returns Busy with the test-active detail. Staging during a scan is allowed and does not
affect the scan. A successful test is valid only for that exact credential pair; staging either field again
invalidates the test.

Staged values expire ten minutes after the last staging command. Successful testing restarts the ten-minute save
window. Restaging after a successful test invalidates that test and restarts the staged-value lifetime; a new
successful test starts a new save window. Expiry wipes candidate secrets, invalidates the test result for commit,
disconnects an active candidate test link, and returns Wi-Fi to the saved network when enabled. The expired state
is reported in Report `12`'s `staged_state` byte; op `5` and op `9` report expired values with the
staged-values-expired detail. Saving without testing is allowed.

Op `10` cancels an active test, discards staged values and any expiry marker, and returns to the saved network when
Wi-Fi is enabled. While a scan is active, op `10` discards staged values but leaves the scan running. Op `11`
completes when a scan is accepted, not when it finishes; Feature `12` publishes scan state. A scan is limited to 18
strongest unique networks and fails if it does not finish within ten seconds. An accepted new scan clears the prior
list and advances the 16-bit scan generation. A scan while another scan or test is active returns Busy; a test
while a scan is active returns Busy. Committing staged wireless values while a test or scan is active returns Busy.
These operations use the test-active or scan-active detail as applicable.
Op `12` requires both an index and the generation returned by Feature `12`; it returns Busy until the scan completes,
and Invalid for a mismatched generation or index outside the completed list. Scan security bits are privacy
bit 0, WPA bit 1, and RSN bit 2. RSN denotes a WPA2/WPA3-family advertisement, not verified WPA3 support; enterprise
modes are not distinguished. Scan results contain no credentials.

Op `13` requires a saved Control key; without one it returns Invalid with the no-Control-key-saved detail. It
returns only the first 16 bytes of the HMAC-SHA256 proof for the fixed TCP CLI admission request. It never exposes
the Control key or signs arbitrary data. The proof result is retained for up to ten seconds or until another USB
SET with a valid envelope updates the USB result slot. GET does not consume it, so USB transport retries are safe.
The TCP CLI challenge is one-use and rejects
replay. See the
[wireless integration](../development/wireless-integration.md) for proof domains and security rationale.

## GET Result

GET returns the latest operation without executing it again or consuming its result. The result layout is fixed
for every opcode; unused result bytes are zero.

| Offset | Size | Field | Meaning |
| -----: | ---: | ----- | ------- |
| 0 | 1 | `version` | Command layout version, `1`. |
| 1 | 1 | `transaction_id` | ID associated with the latest accepted result; `0` before any request. |
| 2 | 1 | `opcode` | Operation associated with the result; `0` if none. |
| 3 | 1 | `status` | Result state below. |
| 4 | 1 | `error_reason` | Error enum below; zero when none. |
| 5 | 63 | `result_data` | Opcode-specific result data, including optional detail for Invalid, Busy, and Failed. |
| **Total** | **68** | | **69 bytes including report ID.** |

For Invalid, Busy, or Failed results, `result_data[0]` carries a detail value when one is defined; otherwise it is
zero. Bytes 1-62 are zero for these results. For successful opcode `5`, result data bytes 0-1 contain the verified
clock MHz (little-endian), byte 2 the SD-card profile, byte 3 the saved switch mask (Wi-Fi, BLE, TCP CLI in bits
0-2), and byte 4 the wireless commit mask (bit 0 SSID, bit 1 password, bit 2 Control key);
bytes 5-62 are zero. The commit mask is zero when no wireless values were committed. For successful opcode `12`,
result data bytes 0-1 contain the scan generation, byte 2 the requested index, byte 3 the SSID length, bytes 4-35
the zero-padded SSID bytes, byte 36 signed RSSI, and byte 37 security bits; bytes 38-62 are zero. For successful
opcode `13`, result data bytes 0-15 contain the proof; bytes 16-62 are zero. All other successful result data is zero.

### Status and error codes

Status values: `0` Idle, `1` Pending, `2` Completed, `3` Invalid, `4` Unsupported, `5` Busy, `6` Failed.
Error values: `0` none; `1` malformed opcode-specific flags or unused arguments; `2` missing confirmation;
`3` invalid operation argument or setting; `4` unavailable capability; `5` busy; `6` operation failed;
`7` unsupported opcode.

The detail byte has one global namespace: `1`-`15` are benchmark/storage, `16`-`31` wireless, and `32`-`255`
reserved for future use. Report `11`'s `benchmark_error` retains its existing values `1`-`10`. In Feature `20`,
details `8` and `9` are Report `11`-only, `11`-`15` and `29`-`31` are reserved, and wireless details `16`-`28`
are assigned below. Each value has the same meaning wherever it is used; the applicability column limits valid
Feature `20` results. Details are zero for Idle, Pending, Completed, and Unsupported results.

| Detail | Meaning | Feature `20` use |
| ---: | --- | --- |
| `1` | Conflicting work. | Busy/error `5`: opcode `4`, or storage conflicts on `2`, `3`, `5`. |
| `2` | USB/MSC owns storage. | Busy/error `5`: opcode `4`, or storage conflicts on `2`, `3`, `5`. |
| `3` | Invalid benchmark size. | Invalid/error `3`: opcode `4`. |
| `4` | Card unavailable. | Failed/error `6`: opcode `4`. |
| `5` | Insufficient space. | Failed/error `6`: opcode `4`. |
| `6` | Benchmark test file already exists. | Failed/error `6`: opcode `4`. |
| `7` | Preflight filesystem I/O failure. | Failed/error `6`: opcode `4`. |
| `8` | Benchmark verification failure. | Report `11` only; not used in Feature `20`. |
| `9` | Benchmark cleanup failure. | Report `11` only; not used in Feature `20`. |
| `10` | Filesystem not mounted. | Failed/error `6`: opcode `4`. |
| `11`-`15` | Reserved in Feature `20`; Report `11` values remain unassigned. | - |
| `16` | SSID length invalid. | Invalid/error `3`: opcode `6`. |
| `17` | Password length or character invalid. | Invalid/error `3`: opcode `7`. |
| `18` | Control-key length invalid. | Invalid/error `3`: opcode `8`. |
| `19` | Credential pair incomplete or unsafe. | Invalid/error `3`: opcodes `5`, `9`. |
| `20` | Staged values expired. | Invalid/error `3`: opcodes `5`, `9`. |
| `21` | No staged values eligible for this operation. | Invalid/error `3`: opcodes `5`, `9`. |
| `22` | Scan generation is stale. | Invalid/error `3`: opcode `12`. |
| `23` | Scan index is out of range. | Invalid/error `3`: opcode `12`. |
| `24` | No Control key is saved. | Invalid/error `3`: opcode `13`. |
| `25` | A Wi-Fi test is active. | Busy/error `5`: wireless commit on `5`, or opcodes `6`-`9`, `11`. |
| `26` | A Wi-Fi scan is active. | Busy/error `5`: wireless commit on `5`, or opcodes `9`, `11`, `12`. |
| `27` | Unexpired wireless values are staged but the commit flag is clear. | Invalid/error `3`: opcode `5`. |
| `28` | Unexpired USB-staged wireless values block a Bluetooth save or reboot. | Busy/error `5`: [Bluetooth](bluetooth.md#validation-order) opcodes `2`, `5`. |
| `29`-`31` | Reserved. | - |
| `32`-`255` | Reserved. | - |

Status/error combinations are restricted as follows:

| Status | Allowed error | Meaning |
| --- | --- | --- |
| `0` Idle | `0` | No result: opcode and transaction ID are zero. |
| `1` Pending | `0` | A recognized request is being processed. |
| `2` Completed | `0` | Operation completed, or an asynchronous operation was accepted and queued. |
| `3` Invalid | `1`, `2`, `3` | Request has a recognized opcode and transaction ID but invalid flags, arguments, or missing confirmation. |
| `4` Unsupported | `4`, `7` | Operation is not available under current capabilities, or opcode is unassigned. |
| `5` Busy | `5` | Operation cannot start while a conflicting operation owns required resources; detail may refine the cause. |
| `6` Failed | `6` | Operation processing began but could not complete, including a benchmark start preflight failure. |

| Opcode | Allowed statuses |
| --- | --- |
| `1` | Pending, Completed, Invalid (`1`/`3`), Failed |
| `2` | Pending, Completed, Invalid (`1`/`2`), Busy, Failed |
| `3` | Pending, Completed, Invalid (`1`/`2`/`3`), Busy, Failed |
| `4` | Pending, Completed, Invalid (`1`/`3`), Unsupported (`4`), Busy, Failed |
| `5` | Pending, Completed, Invalid (`1`/`3`), Unsupported (`4`), Busy, Failed |
| `6`-`8`, `12` | Completed, Invalid (`1`/`3`), Unsupported (`4`), Busy, Failed |
| `9`, `11` | Pending, Completed, Invalid (`1`/`3`), Unsupported (`4`), Busy, Failed |
| `10` | Completed, Invalid (`1`/`3`), Unsupported (`4`), Failed |
| `13` | Completed, Invalid (`1`/`3`), Unsupported (`4`), Failed |

### Validation order

When multiple rejection conditions apply, the first matching class below determines the result. One exception is
that additional USB SETs during an in-flight forced save are ignored after envelope validation. Bluetooth applies
the same ordering to its control form; see its [validation order](bluetooth.md#validation-order).

1. Invalid transport envelope: reject the SET without changing that transport's result slot.
2. Unsupported capability or opcode: Unsupported (`4` or `7`).
3. Malformed flags or arguments: Invalid (`1` or `3`).
4. Missing confirmation: Invalid (`2`).
5. Resource conflict: Busy (`5`).
6. Stateful operation precondition: Invalid (`3`) with detail `19`-`24` or `27`, or detail `0` when none is defined.
   This includes staged-wireless state, scan-generation/index validation, and the saved-Control-key requirement.
7. Operation failure: Failed (`6`).

Within class 3, validate request bytes without consulting device state. Class 6 depends on live or saved device
state. Resource conflicts are checked first, so Busy takes priority over a state-dependent Invalid result. Except
for ignored USB SETs during an in-flight forced save, every request with a valid envelope updates that transport's
result slot with the result determined by this ordering.

Opcode `4` returns Unsupported (`4`) when Report `1` bit 5 is clear. Opcode
`3` is supported whenever either selected-transport bit 3 or 4 is set and must not return Unsupported on the basis
of a separate MSC capability. Wireless opcodes `6`-`13` return Unsupported (`4`) when capability bit 7 is clear.
Unassigned opcodes return Unsupported (`7`). The opcode-status table describes USB Feature `20`.
For opcode `4`, Invalid/error `3` returns benchmark detail `3` (invalid size); Busy/error `5` returns detail `1`
(conflicting work) or `2` (MSC ownership). Failed/error `6` returns preflight detail `4` (card unavailable), `5`
(insufficient space), `6` (test file exists), `7` (preflight file-check I/O), or `10` (filesystem not mounted).
These preflight failures occur after command processing begins but before the test is accepted; they are not queued
and do not replace the retained test result. Once preflight succeeds and the test is accepted, the command result is
Completed/error `0` (or Pending/error `0` while acceptance is being processed), and Report `11` publishes Queued and
owns subsequent progress and terminal state.
Storage-related Busy/error `5` for opcodes `2`, `3`, and `5` uses detail `1` for conflicting work and detail `2`
for MSC ownership. Opcode `5` uses wireless details `25` and `26` for active Wi-Fi tests and scans.

A SET with an invalid payload length, version, or zero transaction ID is rejected without changing that transport's
last result; the host must treat the SET failure as authoritative and must not wait for a matching GET result. Other
invalid requests with a valid envelope update that transport's result slot with the matching transaction ID and
Invalid status. Unknown status or error values and disallowed status/error/opcode combinations are protocol errors.

For opcode `5`, `Completed` means the settings and any explicitly included staged wireless values passed readback
verification and reset was scheduled. Feature `2` is the authoritative read path for saved switches and profiles;
the result confirms the exact values written. Opcode `3` completion means the MSC operation was accepted/queued;
report `10` owns its state. Opcode `4` completion means the benchmark was accepted/queued; report `11` owns its
progress and terminal status. Opcode `9` and `11` completion means a Wi-Fi test or scan was accepted; Feature `12`
owns its progress and terminal status. For standalone reboot, completion means reset was scheduled, not that the
host observed a successful reboot.

An accepted opcode `3` transition waits for the matching Feature `20` result GET before applying ownership changes.
If the host does not read the result, the transition proceeds after a bounded 500 ms grace period. This allows the
host to observe acceptance without making ownership depend indefinitely on a GET. CDC, HID and MSC stay connected;
only the MSC medium availability changes.

USB Feature `20` has its own result slot and transaction-ID sequence; the
[Bluetooth control characteristic](bluetooth.md#control-characteristic) keeps separate ones, and neither replaces
the other's result. Each transport must serialize its own
requests: do not submit another command there until the prior command's result is terminal and any associated
asynchronous lifecycle is understood. Resource conflicts are arbitrated across transports and return Busy as defined
for the operation. A later accepted operation replaces the result in its own transport's slot. Hosts advance
transaction IDs through `1`-`255` independently per transport, never reusing an ID while an earlier request using it
could still be outstanding or confused with the current result, and match both transaction ID and opcode in that
transport's GET/result. IDs do not provide multi-client locking or deduplication. A timeout/disconnect makes outcome
uncertain; do not automatically replay reboot, save, or force-return requests, and do not send another command on
that transport while an earlier request's outcome remains uncertain. GET is non-destructive and never extends or
restarts a pending operation.
