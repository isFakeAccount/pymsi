# Contributing to pymsi

Thank you for considering contributing to our project! We appreciate your help.

## Reporting Issues

1. If you find a bug or have a feature request, please [open a new issue](https://github.com/nightlark/pymsi/issues) and provide detailed information about the problem.
2. If you find security issues or vulnerabilities, please [report here](https://github.com/nightlark/pymsi/security)

## Making Contributions

We welcome contributions from the community. To contribute to this project, follow these steps:

1. Fork the repository on GitHub.
2. Clone your forked repository to your local machine.

All contributions to pymsi are made under the MIT license (MIT).

### For Developers:

1. Clone pymsi

```bash
git clone git@github.com:nightlark/pymsi.git
cd pymsi
```

2. Install the dependencies with [Poetry](https://python-poetry.org) (it creates and manages the virtual environment for you):

```bash
poetry install --all-groups -E test
```

This installs the project itself, the `lint` dependency group (ruff, docstrfmt), the `static` dependency group (mypy, pyright), and the `test` extra (pytest).

Alternatively, create a virtual environment with Python >= 3.11 and use pip:

```bash
python -m venv venv
source venv/bin/activate  # on Windows: venv\Scripts\activate
pip install -e ".[test,dev]"
pip install ruff mypy docstrfmt pyright  # optional: lint and type-check tools
```

3. Run the tests:

```bash
poetry run pytest
```

or, if you installed with pip:

```bash
pytest
```

### Linting, Formatting, and Type Checking

Before opening a pull request, make sure all of the checks below pass:

```bash
poetry run ruff check .                # lint
poetry run ruff format .               # format
poetry run docstrfmt src/pymsi tests   # docstring formatting (reST style)
poetry run mypy                        # type checking
poetry run pyright                     # second, stricter type checker
```

Notes:

- Configuration for ruff, mypy, docstrfmt, and pytest lives in `pyproject.toml`.
- Vendored code under `src/pymsi/thirdparty` is excluded from linting, formatting, and type checking.
- Docstrings use reStructuredText (Sphinx) conventions: `:param:`, `:returns:`, and `:raises:` fields.

### Differential Tests (optional)

`tests/test_lessmsi_differential.py` runs pymsi and [LessMsi](https://github.com/activescott/lessmsi) — two independent MSI parsers — over the same packages and compares their output: table listings, row counts and primary keys for every table, the `ProductVersion` property, and byte-for-byte extraction results. A disagreement points at a bug in one of the two implementations.

The test MSIs are described by `tests/msi_fixtures.json`, a curated subset of the Visual Studio installer manifest. By default they are downloaded (sha256-verified) into a local cache at `tests/.msi_cache`, with each external `.cab` placed next to its `.msi` so extraction works. The cache is reused across runs.

The tests require the `lessmsi` CLI on your `PATH` (on Windows: `winget install activescott.lessmsi`). They skip automatically when it is missing or the fixtures cannot be downloaded, so the rest of the suite stays green without the tooling.

Tunables:

- `PYMSI_MSI_CACHE`: change the download cache directory (default: `tests/.msi_cache`).
- `PYMSI_DIFFERENTIAL_SAMPLES`: limit the run to the first N fixtures (default: all).
- `PYMSI_TEST_MSI_DIR`: use your own directory of `.msi` files instead of downloading; external cabinets must sit next to their `.msi`.

```bash
# Download the fixture set and compare (network required on first run)
poetry run pytest tests/test_lessmsi_differential.py

# Or point at a local corpus of MSIs
$env:PYMSI_TEST_MSI_DIR = "C:\path\to\msis"; poetry run pytest tests/test_lessmsi_differential.py
```

A dedicated CI pipeline runs these tests on `windows-latest`, including a weekly scheduled run (see `.github/workflows/differential.yml`).

## Code of Conduct

All participants in the pymsi community are expected to follow our [Code of Conduct](https://www.contributor-covenant.org/version/2/1/code_of_conduct.html).
