# Develop RetroStation in an isolated Python environment

Use the repository-local `.venv` for development. The current workspace uses installed CPython 3.14.5; no global Python installation or PATH change was needed. The core requires Python 3.11+, but this workspace check does not establish Python 3.11 compatibility.

## Quick path

From the repository root in Windows PowerShell, create the environment only if `.venv` does not already exist:

```powershell
py -3.14 -m venv .venv
```

Use the interpreter directly; activation is optional:

```powershell
& .\.venv\Scripts\python.exe -B -c "import sys; print(sys.version); print(sys.prefix != sys.base_prefix)"
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
$env:PYTHONPATH = "src"
& .\.venv\Scripts\python.exe -B -m retrostation --config config/examples/profiles.toml systems
& .\.venv\Scripts\python.exe -B -m retrostation --config config/examples/profiles.toml preview --system nes --game example.rom
```

The isolation check must print `True`. Tests and these smoke commands need neither pygame-ce nor real games; `preview` prints argv without starting an emulator. No package installation is required for the core.

## Git Bash

Python need not be on Bash's PATH. Once `.venv` exists, use:

```sh
.venv/Scripts/python.exe -B -m unittest discover -s tests -v
PYTHONPATH=src .venv/Scripts/python.exe -B -m retrostation --config config/examples/profiles.toml systems
PYTHONPATH=src .venv/Scripts/python.exe -B -m retrostation --config config/examples/profiles.toml preview --system nes --game example.rom
```

If creation is needed and the Windows launcher is absent from PATH, its location in this workspace is `/c/Windows/py.exe`; invoke it with `-3.14 -m venv .venv` rather than installing another interpreter.

## Boundaries

- `.venv/` is already ignored by Git; do not stage it or copy it between machines.
- Optional UI dependencies remain specified in `requirements-ui.txt`; they were not installed into this environment. Fake-controller tests do not prove an interactive window works.
- Do not use real games, emulators, firmware or saves for automated checks. Real launch requires separate authorization and protected saves.

## Next step

See the [README](../README.md) for catalog commands and the [test matrix](test-matrix.md) for owner-reported hardware evidence.
