# Host Tools Development

[Documentation](../README.md) / [Development](README.md)

Python and .NET serve the shared dashboard in `host/web/src`. Direct lives independently in `host/direct` and connects
over WebHID or Web Bluetooth. For installation and everyday use, see the [Python](../../host/python/README.md),
[.NET](../../host/dotnet/PicoForge/README.md), and [Direct](../../host/direct/README.md) host guides.

Run commands below from the repository root.

- [Check prerequisites](#prerequisites)
- [Choose where to edit](#shared-dashboard-changes)
- [Run hardware-free tests](#run-host-tests)
- [Check the shared API and command ownership](../reference/host-api.md)
- [Keep Direct independent](#direct-dashboard-independence)
- [Measure performance](#performance-baselines)
- Qualify hardware: [Python](hardware-validation.md#qualify-the-python-host-with-hardware) or [.NET](hardware-validation.md#qualify-the-net-host-with-hardware)

## Prerequisites

Install only the toolchain needed for your change:

| Work | Prerequisite |
|---|---|
| Python host and repository contracts | Python 3.10+ |
| .NET source host and tests | .NET 10 SDK |
| Shared and Direct frontend unit tests | Node.js 22+ with the built-in test runner |

Source launch instructions belong to the [Python](../../host/python/README.md#run-from-a-source-checkout),
[.NET](../../host/dotnet/PicoForge/README.md#run-from-source), and [Direct](../../host/direct/README.md#quick-start)
guides. Set `PYTHON`, `NODE`, or `DOTNET` for non-default executable paths when using the host-test wrapper.

## Shared Dashboard Changes

Edit `host/web/src` for Python/.NET UI changes, not generated `.NET wwwroot` files.

| Location | Responsibility |
|---|---|
| `host/web/src/` | Deployable HTML, CSS, JavaScript and favicon |
| `host/web/tests/js/`, `css/`, `integration/` | Module, stylesheet and mounted-app checks |
| `host/web/tests/browser/` | Browser runner, checks and measurements |
| `host/web/tests/support/` | Shared-dashboard-only DOM and API fixtures |
| `host/web/tests/types/`, `host/web/tsconfig.json` | Strict JavaScript and negative type contracts |
| `host/web/tests/status-contract.json` | Common native-host status contract |
| `host/python/`, `host/dotnet/PicoForge/` | Native transport, monitoring and local HTTP APIs |
| `host/direct/` | Independent dashboard, bridge and tests |

Public asset routes remain `/`, `/console`, `/favicon.svg`, `/css/...` and `/js/...`; `src` is not a URL prefix.
Python source runs use `host/web/src`, while wheels package assets under `picoforge/web`. .NET build/publish copies
only source assets into `wwwroot`. Neither host ships frontend tests or type-check configuration.

### UI state and safety

Keep these invariants when changing shared controls:

- Each board owns its command state, drafts, wireless staging and recovery obligations. Selection and command
  generations fence asynchronous replies, including delayed response bodies and failures. Rendering does not reset
  drafts or initialize a new lifecycle from cached status.
- One operation policy drives admission, blocking explanations and confirmation handlers. Confirm again if the
  reviewed proposal, credential action, generated key revision or tested-pair identity changes. Confirmation identity
  must not contain secret bytes. Recheck admission immediately before sending.
- Validate lifecycle facts before accepting status or mutation replies. Missing or mistyped facts fail closed while
  retaining the last snapshot, drafts and recovery state; only explicit `connected: false` proves disconnection.
  Malformed acknowledgements are unresolved delivery, not permission to replay. Optional diagnostics may degrade to
  `--` with a warning without discarding valid lifecycle facts; distinguish unavailable, false and unassigned values.
- Benchmark-capable boards need fresh benchmark and storage facts for dependent writes. A periodic 8-bit benchmark
  counter is not a command identity and cannot settle unknown delivery. After confirmed completion, establish a fresh
  status baseline and wait for a later changed counter before releasing the report fence.
- Keep saved wireless configuration separate from drafts and temporary candidate SSIDs. Accept clean remote updates;
  preserve dirty drafts and block conflicting Save. Discard clears wireless edits only, after any required staging
  cleanup, and waits for a new accepted baseline. Clock/storage drafts remain intact.
- Credential intent is explicit: preserve, replace or erase. Control values alone never authorize erasure. Replacement
  requires successful, unexpired testing; failed/replaced tests invalidate earlier approval. A tested Save returns
  the host-issued `test_id` and firmware `test_generation` with `use_tested_wifi: true`. Native hosts verify current
  ownership, generation and exact staged fields under the device lock. Status/Re-sync cannot create test ownership.
  This identity is not authentication or an atomic comparison against independent external HID writers.
- Unrelated saves omit credential fields and refuse foreign staged fields. Radio enable edits require saved or valid
  replacement credentials. Missing/stale wireless facts block radio edits, not otherwise-safe clock/storage saves.
  Firmware staging flags remain authoritative; local progress and expiry use monotonic elapsed time.
- Cleanup failures preserve staging ownership. Known refusal permits explicit cleanup retry; unknown cancellation
  delivery requires read-only Re-sync first. Re-sync never replays the original command. If no matching terminal result
  exists, require the documented reconnect flow for that same board; unrelated results or boards cannot release it.
- Confirmed save/reboot blocks later writes until an observed reboot cycle or reconnect, even if readback validation
  subsequently fails. Storage handoff and benchmark gates persist across stale/intermediate observations.
  USB sharing requires confirmation and safe eject; forced save uses the
  [explicit data-loss policy](../reference/settings.md#forced-save-and-reboot). Standalone reboot remains blocked
  while USB owns storage.

The console validates mutation acknowledgements and never replays input after an uncertain response. It coalesces
output into one animation frame, retains bounded per-line DOM nodes, preserves scroll position when reading history,
and cancels pending rendering on navigation. Keep native copy line breaks and keyboard focus behavior intact.

## Run Host Tests

### Choose the smallest check

For the complete hardware-free host wrapper:

```sh
python3 tools/test_env/setup.py host
source .venv/bin/activate
tools/validation/test-host.sh
```

For Windows activation and profile details, see the [shared test environment](README.md#python-test-environment).
The wrapper checks focused strict types, then Python, independent Direct/shared frontend and .NET
tests. For a focused change, choose the relevant command:

```sh
python3 -m unittest discover -s host/python/tests -v
python3 -m pyright --project host/python/pyproject.toml
node host/web/tests/run-tests.mjs
npx --yes --package typescript@5.9.3 tsc --project host/web/tsconfig.json
dotnet test host/dotnet/PicoForge.sln --configuration Release --nologo --filter "Category!=Performance"
```

Python and .NET tests cover protocol, API, lifecycle and ownership using fake transports, not physical USB devices.
Shared frontend tests cover mounted interactions and boundary validation; Direct owns a separate suite.
Prefer production-shaped replies and deterministic event/clock control over sleeps. Keep strict type contracts at
API, command-state and draft boundaries; runtime validation remains necessary at peer boundaries.

For Direct's unit, bridge, type, and browser checks, use [Direct development](direct-dashboard.md).
For cross-project checks and prerequisites, use the [repository contract instructions](../../tests/README.md#repository-contracts).
Documentation-only changes use the [documentation checks](README.md#documentation-changes).

### Shared browser checks

Install browser prerequisites when setting up this suite, then run:

```sh
python3 tools/test_env/setup.py host browser
source .venv/bin/activate
python3 -m playwright install --with-deps chromium firefox webkit
python3 host/web/tests/browser/run.py --browser chromium firefox webkit
```

The runner also needs Python host dependencies and the .NET 10 SDK. It builds .NET and serves the actual Python/.NET
templates, assets and response headers with mocked APIs; it sends no hardware requests. Chromium is the default;
requested missing engines fail explicitly. Linux CI runs both hosts through all three engines.

Coverage includes command/recovery gates, wireless draft and staging flows, confirmation renewal, diagnostic rendering,
native keyboard/focus interactions, reflow, clipboard refusal and console rendering/scroll behavior. CSS zoom and a
320-pixel viewport are automated layout checks, not native browser-zoom or screen-reader certification.
For a static-only manual check:

```sh
python3 -m http.server 8000 --directory host/web
# Open http://127.0.0.1:8000/tests/browser/index.html
```

Before release, record manual screen-reader checks on supported desktop platforms, native 200/400-percent browser zoom,
and physical provisioning/storage/reconnect checks. Record platform, reader/browser, board, firmware, steps and results.
Mocked browser tests do not complete these qualifications.

### Python wheel check

CI and release packaging use the installed-wheel check with an isolated interpreter:

```sh
python -m pip wheel --no-deps host/python --wheel-dir build/wheels
python -m venv build/wheel-check
build/wheel-check/bin/python -m pip install build/wheels/*.whl
build/wheel-check/bin/python -I tools/validation/check-python-wheel.py 0.0.0.dev0
```

Replace the expected version for stamped releases; on Windows use `Scripts` instead of `bin`. The check rejects source
imports, compares the full installed asset payload, serves routes without hardware, and exercises imports and CLI entry
points. .NET release smoke checks similarly run the extracted executable and compare its full dashboard payload.

## Direct dashboard independence

Direct is an independent product. It **must not share any code** with the Python/.NET dashboard: not HTML, CSS,
JavaScript, Python, renderers, controls, protocol codecs, transport adapters, the terminal bridge, assets, tests, or
test helpers. Do not introduce cross-dashboard imports, symlinks, shared component directories, build-time copying,
or copy-paste forks kept in sync with `host/web`, `host/python`, or `host/dotnet`. Similar behavior must be designed,
implemented, and maintained independently in Direct; behavioral changes do not require matching changes to the other.
The sole asset exception is the branding favicon: keep the two separately hosted `favicon.svg` files byte-identical,
without introducing build-time copying or a runtime dependency.

Direct code and its Python-standard-library bridge live in `host/direct`. The native hosts build/run without Direct;
Direct serves/tests without `host/web`, `host/python` or `host/dotnet`. Firmware HID/BLE specifications are shared
contracts, not shared implementations. CI may run both independent suites.
[Isolation contracts](../../tests/contracts/test_dashboard_isolation.py) check imports, packaging and byte-identical
copies other than the favicon; near-copies remain a review concern.

The [Direct development guide](direct-dashboard.md) owns its source map, polling/freshness policy, and checks.

## Performance Baselines

These are dated local observations, not hardware qualification or universal timing guarantees. Measure before changing
polling, snapshot copying or ownership boundaries; fewer wakeups alone do not establish lower CPU use.

### Python dashboard performance baseline

```sh
.venv/bin/python tools/validation/bench-python-dashboard.py
# Read-only physical-board mode; stop other dashboards first:
.venv/bin/python tools/validation/bench-python-dashboard.py --board --serial SERIAL
```

The hardware-free workload decodes representative reports and refreshes receipts so freshness filtering cannot remove
measured sections. Snapshot timing includes that refresh; Flask timing excludes network transport. The mocked worker
CPU sample requires a live, connected, error-free worker and measures idle 500 ms polling, not active 50 ms polling.
Board mode closes the monitor before exclusive wireless-read measurements.

| Path | Baseline: 2026-11-06, x86-64 Linux, hardware-free | Revisit when |
|---|---|---|
| Snapshot deep copy and receipt refresh | ~40 us/request | One request exceeds 1 ms |
| Flask `GET /api/status` | ~0.5 ms/request; typically 1/s/tab | Many tabs or noticeable latency |
| 500 ms idle poll | ~0.5 ms CPU/s/board with mocked HID | Idle CPU exceeds ~1%/board |

Time save, scan and connection-test lock holds on hardware before splitting ownership; preserve the
[write-safety contract](../reference/host-api.md#command-ownership-and-cancellation).

### .NET dashboard performance baseline

```sh
dotnet test host/dotnet/PicoForge.sln -c Release --filter Category=Performance --logger "console;verbosity=detailed"
```

`PerformanceTests` uses a mocked board, fixed clock, production JSON/composition and payload-shape assertions.
The default host suite excludes this category; its failure ceilings are deliberately generous.

| Path | Baseline: 2026-11-06, x86-64 Linux, Release | Revisit when |
|---|---|---|
| Freshness-filtered `DeviceMonitor.Snapshot` | 0.29 us/read | One read exceeds 50 us |
| Status JSON serialization | 19.0 us/status | One status exceeds 0.5 ms |
| Kestrel `GET /api/status` | 0.26 ms/request; typically 1/s/tab | Many tabs or noticeable latency |

HID commands occupy one thread-pool thread under the device lock for up to 35 s. This localhost-dashboard tradeoff
should change to dedicated I/O only if concurrent requests start queueing.

### Console rendering baseline

Run the [shared browser suite](#shared-browser-checks) to measure the actual console module/styles at 1,000 lines,
512 columns and 30 six-chunk bursts.

| Historical Chromium observation through both hosts | Incremental rendering | Earlier full-transcript rendering |
|---|---|---|
| Cursor text-construction p95 | ~0.1 ms | ~19–29 ms |
| Layout p95 | ~3–4.3 ms | ~80–156 ms |

Baseline retained as of 2026-11-26; the original run date/environment details were not recorded. These numbers are
context, not thresholds. The runner enforces one render/burst, at most 24 mutation records for a six-line burst,
retained row identity and scroll anchoring; all three engines check copied line separators.
