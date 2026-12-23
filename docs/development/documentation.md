# Documentation Ownership

[Documentation](../README.md) / [Development](README.md)

Pick the page that answers the reader's question. **Edit the rule or procedure there, not everywhere the feature
is mentioned.** Ownership here is by topic, not by person or by source directory.

## Choose a home

| Reader's question | Where the answer belongs | Keep out |
| --- | --- | --- |
| What does PicoForge do? | [Project overview](../../README.md) | Setup sequences and a second documentation index |
| How do I get my first working board? | [Getting started](../getting-started.md), through the first live reading | Full installation, build and troubleshooting instructions |
| How do I install or connect this client? | Its component README, linked from [Dashboards](../guides/README.md#dashboards) | Shared board procedures and developer test commands |
| How do I perform a task safely? | The relevant [user guide](../guides/README.md) | Wire fields, internal state machines and qualification results |
| What does the system guarantee? | The contract named in [Technical reference](../reference/README.md) | Walkthroughs and copies of adjacent contracts |
| How do I change, test or release it? | The workflow in [Development](README.md) | Copies of environment setup or past run results |
| Where does this test belong? | [Test ownership](../../tests/README.md) for suite boundaries and inputs; [firmware tests](../../firmware/tests/README.md) for C fixtures | Another build or CI matrix |
| What was actually verified? | [Evidence](../evidence/README.md) for limitations and dated records | Instructions for the next run; those belong in [hardware validation](hardware-validation.md) |

## When topics overlap

- **Dashboard changes:** put shared navigation in [dashboard controls](../guides/README.md#dashboard-controls).
  Keep client-specific exceptions in the client README. A button rename does not change the HTTP or HID contract.
- **Settings:** the [settings reference](../reference/settings.md) owns persistence and save safety. The
  [host API](../reference/host-api.md) owns HTTP fields and status codes. The [HID reference](../reference/usb-hid.md)
  owns report layouts and delegates command payloads to [Report 20](../reference/hid-control.md).
- **Storage:** distinguish [user handoff steps](../guides/storage.md), [ownership transitions](../reference/architecture.md#storage-ownership-lifecycle)
  and [driver behavior](../reference/sdcard/README.md). A new measurement belongs in evidence, not in a guarantee.
- **Builds and tests:** document option defaults in [build configuration](../reference/build-configuration.md),
  local commands in the relevant workflow, and CI coverage in [releases](releases.md). Refer to a
  [test environment profile](README.md#python-test-environment) by name rather than repeating setup commands.

## Review a change

1. Search for the old term, command or value. Replace duplicate explanations with a link and a short reason to
   follow it. Keep immediate warnings about data loss, credentials or electrical hazards at the point of action.
2. Change another page only if its own instructions, contract or link would become incorrect. Keep historical
   results tied to their original revision. If two contracts really changed, update both.
3. Prefer an existing section. For a new page, use a lowercase hyphenated name, link it from its section index
   and link back. Prefer page links unless a specific section is essential; check inbound links before renaming.
4. Run the [documentation checks](README.md#documentation-changes). They verify navigation, not factual accuracy;
   compare changed claims with the implementation or the recorded run.
