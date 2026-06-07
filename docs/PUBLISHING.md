# Publishing the Python SDK to PyPI

The SDK lives in `drashta/` and is configured in `pyproject.toml`.

## Prerequisites

```bash
pip install build twine
```

Create a [PyPI](https://pypi.org) account and (recommended) an API token.

## Build

From repo root:

```bash
python -m build
```

Artifacts land in `dist/` (`drashta-0.1.0.tar.gz` and `.whl`).

## Upload (test PyPI first)

```bash
twine upload --repository testpypi dist/*
pip install --index-url https://test.pypi.org/simple/ drashta
```

Production:

```bash
twine upload dist/*
pip install drashta
```

## Before first public release

1. **License** — `pyproject.toml` currently says `Proprietary`. Pick a public license (e.g. MIT) if you want open installs.
2. **Version** — bump `[project].version` for each release.
3. **Default endpoint** — `Emitter` defaults to `https://ingest.drashta.dev/v1/events`. Self-hosted users pass `endpoint=` from `terraform output ingest_endpoint`.
4. **README** — PyPI uses root `README.md`; ensure quickstart mentions `dra_live_…` keys from the portal.

## Local install (no PyPI)

```bash
pip install -e ".[dev]"
pytest
```
