# User Guides

[Documentation](../README.md)

Already running firmware? Pick the operation below. For your first board, start with
[Getting Started](../getting-started.md).

## Dashboards

| Dashboard | Choose it when... | Install and connect |
| --- | --- | --- |
| Direct | You use desktop Chrome/Edge and want USB or provisioned BLE access without a host app | [Direct guide](../../host/direct/README.md) |
| Python | You want a local USB HID dashboard or command-line diagnostics | [Python guide](../../host/python/README.md) |
| .NET | You want a self-contained native USB HID host | [.NET guide](../../host/dotnet/PicoForge/README.md) |

Run only one dashboard/HID monitor per board. To use a serial terminal instead, open the
[USB CDC console](console.md#terminal).

### Linux HID permissions

If USB access is denied, close competing monitors. From the root of a trusted source checkout, run the
[permission setup script](../../tools/host/hid-permissions-setup.sh) to install or update the system udev rules.
It may prompt for sudo.

```sh
tools/host/hid-permissions-setup.sh
```

Reconnect the board and restart the dashboard. Browser permission alone cannot override OS permissions.

### Dashboard controls

Check the board model, serial number and advancing uptime before sending commands. Available actions depend on
firmware capabilities, fresh status and the connection type. If a command times out, follow the recovery prompt
instead of repeating the write.

- **Device information** opens **Boot configuration** (Python/.NET) or **Board configuration** (Direct).
  Review pin assignments here. **Save&Reboot** writes the selected startup settings to flash;
  [check the risks before saving while USB storage is shared](../reference/settings.md#forced-save-and-reboot).
- **Live diagnostics** shows runtime readings. **Reboot Board** restarts with saved settings, not unsaved edits.
  A connected Wi-Fi address can open the [TCP console](console.md#wi-fi-tcp-terminal) on supported hosts.
- **Storage** opens the benchmark. Closing it does not stop an active test. The USB drive button changes card
  ownership; **Return to Pico** is not an OS eject. Follow the [safe handoff procedure](storage.md#share-the-card-with-your-computer).

## Board Operations

| Task | Guide |
| --- | --- |
| Connect an SD breakout, a monitor UART or a debug probe | [Hardware setup](hardware.md) |
| Read files, share the card over USB, or safely remove it | [SD-card storage](storage.md) |
| Use CDC/TCP commands, format media, or recover faulted MSC | [Console](console.md) |
| Provision Wi-Fi and a Control key, then connect over BLE | [Wireless](wireless.md) |
| Run a storage benchmark and interpret its results | [SD-card benchmark](sdcard-benchmark.md) |
| Understand next-boot clock, storage-speed, and radio settings | [Boot settings](../reference/settings.md#host-dashboard-settings) |

For code changes or test commands, use [Development](../development/README.md). For byte layouts and internal
interfaces, use [Technical Reference](../reference/README.md).
