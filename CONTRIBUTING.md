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

### Integration Tests (optional)

`tests/test_lessmsi_integration.py` compares pymsi's output against the [LessMsi](https://github.com/activescott/lessmsi) tool (table contents, product version, and extracted files). These tests are skipped automatically unless the `lessmsi` CLI is on your `PATH` and a directory of `.msi` fixtures is available.

To run them, set `PYMSI_TEST_MSI_DIR` to a folder containing `.msi` files, and optionally `PYMSI_INTEGRATION_SAMPLES` to control how many of the smallest files are used:

```bash
PYMSI_TEST_MSI_DIR="C:\path\to\msis" poetry run pytest tests/test_lessmsi_integration.py
```

## Code of Conduct

All participants in the pymsi community are expected to follow our [Code of Conduct](https://www.contributor-covenant.org/version/2/1/code_of_conduct.html).
