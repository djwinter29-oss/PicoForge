# Host Contracts and Lifecycle

[Documentation](../README.md) / [Reference](README.md)

The Python and .NET hosts serve the same dashboard. Start with the [HTTP API](#shared-api-contract), then
check [command cancellation](#command-ownership-and-cancellation) and [monitor ownership](#native-monitor-ownership).
For polling and recovery details, see [Python](#python-host-design) or [.NET](#net-host-lifecycle).
For test commands, see [host development](../development/host-tools.md#run-host-tests).

The [HID Report Reference](usb-hid.md) owns framing, validation, Input-report freshness, and
asynchronous-operation semantics. Wireless polling/expiry is host policy, described in the client lifecycle sections.
Keep shared UI behavior backend-neutral; browser-specific USB handling belongs in Direct.

## Shared API contract

[status-contract.json](../../host/web/tests/status-contract.json) defines required status fields, nested
`memory`/`board_configuration` fields, removed fields and removed routes; both native hosts test it.
`GET /api/boards` discovers boards; status and commands address one using `?board=<id>`.
`GET /api/status` supplies identity, settings, telemetry, storage, self-test and wireless observations.

| Route family | Contract owner |
|---|---|
| `GET /api/boards`, `GET /api/status` | This section. |
| `POST /api/settings` | [Settings API](#settings-api) |
| `POST /api/self-test` | [Self-test API](#self-test-api) |
| `POST /api/wireless`, `/api/wireless/scan`, `/api/wireless/test`, `/api/wireless/cancel`, `/api/control/resync` | [Wireless integration](../development/wireless-integration.md#provisioning-lifecycle). |

- `memory` owns `msc` and `filesystem_format`; `board_configuration` owns next-boot settings and boot-time `stored_*`
  values. The shared UI normalizes this shape for presentation. Python CLI `picoforge status` alone retains deprecated
  top-level `msc` for compatibility.
- `telemetry_stale`, `storage_stale` and `self_test_stale` apply on snapshot read and null expired sections, including
  before the first report. Wireless uses `wireless`/`wireless_error`; successful reads record monotonic receipt time.
- Endpoints validate malformed input before board lookup. HID clients guard capabilities and field lengths; Python's
  client also checks protocol ranges for CLI callers. Monitors own board-state admission.
- API bodies are capped at 4 KiB, console bodies at 2 KiB. Settings and Wi-Fi test bodies reject unknown fields;
  an open-network test password may be absent or empty, not null. Non-GET requests with foreign `Origin` return 403.

Every API error includes `{"error": "<message>"}`:

| Status | Meaning |
|---|---|
| 400 | Invalid input, before HID writes |
| 404 | Unknown board ID |
| 409 | State conflict, firmware refusal, quarantine, retirement or capacity conflict |
| 413 | Request exceeds the body limit |
| 503 | Transport failure, timeout, disconnect or malformed board data |
| 500 | Logged server fault; internal message is not exposed |

Wi-Fi transport failures use fixed per-endpoint uncertainty messages. Console connection errors include transport
detail and are logged as warnings. Expected configuration-read failures preserve identity/input diagnostics with
`settings_supported: false` and `settings_message`; configuration-dependent writes stop, while LED and read-only
Re-sync remain available. Unexpected parser/programming faults are internal errors, not degraded connected success.

### Settings API

Read `settings_supported` and `board_configuration` from `GET /api/status` (.NET also sends a nullable `settings`).
`POST /api/settings` requires `system_clock_mhz`, `sdcard_profile` and `radios`. It returns the values confirmed by
the device. Unsupported values are invalid input; unsupported firmware and busy storage are state conflicts.

The optional boolean `confirm_data_loss` defaults to `false`. Only explicit `true` requests the
[forced-save path](settings.md#forced-save-and-reboot) while MSC owns the card. It does not override other
storage or credential restrictions.

### Self-test API

Both native hosts accept `POST /api/self-test` and return HTTP 202 to acknowledge command delivery, not successful
completion:

```json
{"action":"start","size_mib":32}
```

```json
{"action":"cancel"}
```

Poll `GET /api/status` and its `self_test` object for the run's progress and outcome. Request rejection is reported
by the command response; execution failure uses `error` and `filesystem_result`. Wire-level preflight, retained
results, and error details are defined in the [HID reference](usb-hid.md#report-id-11-storage-benchmark-status).

## Command ownership and cancellation

One command owns a board at a time. API commands wait at most 2 s for ownership before returning 409; .NET also honors
request abortion while waiting. Polling waits without a limit. Native I/O already accepted is not interrupted by
request cancellation, and native calls must return before shutdown or software deadlines can finish.

Scans hold ownership for up to 15 s, connection tests up to 35 s. The browser allows 20 s and 40 s respectively.
During a running test, `POST /api/wireless/cancel` flags cancellation without waiting and immediately returns
`{"cancelled": true}`. The test sends opcode 10 on its next 0.5 s poll, or when returning if cancellation arrived after
the last poll, then reports HTTP 409 "Wi-Fi test cancelled". With no test running, cancel sends opcode 10 directly.
Acknowledging the cancellation request is not proof that firmware cleanup completed.

Uncertain writes retain their exact transaction reference across reconnects. Read-only Re-sync matches that reference
without replay. Known cancellation failure instead retains `wireless_cleanup_required`; unrelated writes and console
creation stay blocked until explicit cleanup succeeds. Unknown cancel delivery owns the cancel reference, not the
cancelled test generation. Cleanup and uncertainty prevent monitor retirement.

Mutation response keys are `msc` (storage), `settings`, `networks`, `test` and `cancelled`; Python additionally emits
`control_result`. LED/reboot acknowledgements and self-test HTTP 202 confirm delivery, with status supplying subsequent
observations. A historical `busy` result alone is not an active command gate.

## Native monitor ownership

Both registries serialize scans and publish complete discovery results. Duplicate identities are omitted with warnings
and quarantined immediately, including writes through retained references; unrelated boards remain usable and accepted
commands may finish. Only positive unique discovery clears retained identity quarantine, not absence or failed scans.
Read-only Re-sync does not clear quarantine.

Retirement first claims idle command ownership without waiting. Active commands postpone it; unresolved outcomes pin
the monitor. A claim rejects new commands, and the identity/capacity slot remains owned until cleanup completes.
Each registry retains at most 16 active, retiring or cleanup-failed entries. Shutdown joins existing cleanup instead
of starting overlapping disposal.

Every opened handle, including rejected reconnect candidates, has an owner before initialization/validation.
Native close failure is terminal: retain the failed owner, stop reconnects, report cleanup failure and require restart;
never retry close or open a replacement. Confirmed save/reboot effects are published through one result path, including
Re-sync, even if subsequent readback validation fails. No payload secrets belong in retained result metadata.

Console creation requires connected, fresh, error-free wireless status without cleanup pending. Only one active/opening
session is allowed. Setup has a 3 s timeout; authentication shares an 8 s budget including a 3 s challenge deadline,
USB proof and AUTH sending. Shutdown closes opening and active sockets and forbids late proof continuations from sending
AUTH or publishing sessions. An already accepted native proof may finish. Console long-polls wait up to 2 s without
blocking input; genuine polling failure closes the session.

## Python host design

Report codecs are pure functions grouped by report family; decoded models live in `picoforge.reports.models`, with
compatibility exports in `picoforge.hid.models`. Annotation-only imports do not initialize HID transport.
The HID client owns one handle and a reentrant transaction lock for reads, writes, wireless lifecycle and close.
Close waits for accepted I/O, closes once and rejects queued work. The monitor owns reconnects and snapshots;
routes validate/serialize without mutating internal snapshots. CLI entry points share one implementation.

Client installation/removal, connected/disconnected publication and LED result publication occur under command
ownership, so startup or older requests cannot overwrite newer accepted state. Serial boards absent from successful
discovery expire after 30 s; path-only boards after 5 s, subject to ownership/cleanup retention.

Input polling is 50 ms while browsers request status, slowing to 500 ms after 5 s without requests; the device lock
is released between batches. Wireless polling is 500 ms during scan/test, 2 s normally and 5 s while idle.
Wireless expires at 6 s without a successful refresh in both native hosts; failed reads do not extend freshness.
Console idle timers are cancelled on disconnect/shutdown; a concurrent console close returns 409, an idle poll succeeds.

Package version resolution uses installed `picoforge` metadata only when the imported package is inside that
distribution's root; otherwise it uses the source fallback `0.0.0-debug`. Release packaging stamps both values.

## .NET host lifecycle

The registry owns asynchronous disposal, including dynamically started and retired monitors. Monitoring starts
asynchronously on first access, so initial status may briefly wait for HID identity/configuration. Initial setup and
forced-save reconnect follow the [native ownership rules](#native-monitor-ownership); cleanup failure retains both the
owner and relevant initialization error rather than retrying.

Polling/freshness limits are named constants, not runtime tuning options:

| Report | Poll interval | Expires at |
|---|---|---|
| Input | 100 ms | Telemetry 750 ms; storage/self-test 1500 ms |
| Wireless | 500 ms during scan/test, otherwise 2 s | 6 s |

Wireless retains its last successful report for diagnostics, but failed/expired reads set `wireless_error` and prevent
new console sessions. Successful polling refreshes it. Configuration is read per connection, not retried every poll.
The executable and integration tests use the same `DashboardApplication` composition for headers, binding, limits,
error mapping, templates and routes. Fake-transport lifecycle tests and extracted-package smoke checks do not replace
[hardware qualification](../development/hardware-validation.md#qualify-the-net-host-with-hardware).
