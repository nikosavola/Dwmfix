# Building DWMfix

## Running locally

```
pip install -r requirements.txt
python DWMfix.py
```

## Release builds

Release builds are produced automatically by CI and are not built manually.

To cut a release, push a tag matching `v*` (e.g. `v1.2.3`). The
`.github/workflows/release.yml` workflow then:

1. Builds a single-file `DWMfix.exe` on `windows-latest` using PyInstaller
   and the checked-in `DWMfix.spec`.
2. Zips it as `DWMfix.zip`.
3. Computes a `DWMfix.zip.sha256` checksum file.
4. Attaches both `DWMfix.zip` and `DWMfix.zip.sha256` as assets on the
   GitHub release corresponding to the pushed tag.

## Continuous integration

Every push and pull request runs `.github/workflows/ci.yml`, which lints the
code with [ruff](https://docs.astral.sh/ruff/) (config in `pyproject.toml`)
and runs the test suite under `tests/` with `pytest`.
