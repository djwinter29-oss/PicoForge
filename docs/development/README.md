# Development

[Documentation](../README.md)

Use these workflows from a source checkout. Installation and everyday board operation are in the
[user guides](../guides/README.md).

## Choose the Change

| Change | Workflow and owner |
| --- | --- |
| Build firmware or run its C tests | [Firmware development and testing](firmware.md) |
| Check a physical board, card, USB connection, radio or dashboard | [Hardware validation](hardware-validation.md) |
| Change board, transport, optional modules, or tuning flags | [Build configuration](../reference/build-configuration.md) |
| Change Python/.NET, their shared frontend, or native APIs | [Host tools development](host-tools.md) |
| Change the independent Direct dashboard or its bridge | [Direct dashboard development](direct-dashboard.md) |
| Add or change CLI commands | [Console integration](console-integration.md) |
| Change radio execution, provisioning, or TCP authorization | [Wireless integration](wireless-integration.md) |
| Decide where a test belongs or supply artifact-test inputs | [Test ownership](../../tests/README.md) |
| Set up Python tests or refresh dependencies | [Python test environment](#python-test-environment) |
| Edit or reorganize documentation | [Documentation changes](#documentation-changes) |
| Tag, package, or publish a release | [Release and publishing](releases.md) |
| Prepare a contribution | [Contributing](../../CONTRIBUTING.md) |

The [architecture](../reference/architecture.md#layer-responsibilities) defines code boundaries. Keep board
assignments in board configuration and reuse platform/driver interfaces rather than adding cross-layer dependencies.

## Python Test Environment

The shared environment lives in the repository-root `.venv`; its setup and dependency profiles are in
[`tools/test_env/`](../../tools/test_env). Install only the profiles needed for your work:

```sh
python3 tools/test_env/setup.py project host browser coverage
source .venv/bin/activate
```

On Windows, use `python` and activate with `.venv\Scripts\Activate.ps1` in PowerShell.
Profiles can be installed together or added later: `project` provides pytest, `host` installs the editable Python
host and Pyright, `browser` provides Playwright, and `coverage` provides gcovr. Browser engines are installed
separately as described in the dashboard test instructions. Node.js, .NET, Ruby, GCC and firmware toolchains remain
separate prerequisites.

Setup upgrades selected dependencies to the latest versions compatible with the selected Python interpreter.
They are deliberately unpinned, so installs at different times can differ or introduce compatibility failures.
Run all Python-based tests and test tools in this environment, activating it in each new shell before running commands.
The host and repository validation wrappers use it by default; CI uses the same profiles. Use a separate environment
only for explicitly isolated checks such as installed-wheel validation. Rerun setup with the same Python major/minor
version. `--venv-dir PATH` and the wrappers' `PYTHON` override are available for deliberate alternate environments.

## Documentation Changes

Give each procedure or contract one home. Link to it from other pages. Repeat short safety warnings at the point
of action, not complete procedures.

- Keep the project overview in the root README and navigation in the [documentation home](../README.md).
- Put operating steps in user guides, contributor workflows in development and exact contracts in reference.
  Component READMEs cover installation and everyday use; test READMEs cover suite placement and fixture rules.
- Keep dated evidence separate from current instructions. Preserve each record's revision, configuration and limits.
- Use descriptive lowercase hyphenated filenames. Link new pages from their section index and back to it.
  When moving a page, update relative links and inbound anchors.

From the repository root:

```sh
python3 tools/test_env/setup.py project
source .venv/bin/activate
python3 -m pytest tests/contracts/test_documentation_links.py
```

These checks cover local links, heading anchors, section return links, and discovery from the documentation home.
Pure documentation changes do not require firmware builds or board tests.
