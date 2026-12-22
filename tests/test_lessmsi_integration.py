"""Integration tests that compare pymsi against the LessMsi tool.

LessMsi (https://github.com/activescott/lessmsi) is an independent MSI
parser, so comparing its output against pymsi's gives a practical check of
table decoding, file extraction, and summary information on real-world
packages.

Requirements:

* The ``lessmsi`` CLI must be available on ``PATH``.
* A directory containing ``.msi`` fixtures must exist (override with the
  ``PYMSI_TEST_MSI_DIR`` environment variable; the number of samples picked
  from it can be tuned with ``PYMSI_INTEGRATION_SAMPLES``).

The tests skip automatically when either requirement is unmet, so the rest
of the suite stays green on machines without the fixtures.
"""

from __future__ import annotations

import csv
import hashlib
import io
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

import pymsi
from pymsi.__main__ import extract_root

DEFAULT_MSI_DIR = Path(
    r"C:\Users\tiny11vm\Projects\pyxwin\.pyxwin-cache\msvcrt\downloads\manifest_18\stable"
)
MSI_DIR = Path(os.environ.get("PYMSI_TEST_MSI_DIR", str(DEFAULT_MSI_DIR)))
SAMPLE_COUNT = int(os.environ.get("PYMSI_INTEGRATION_SAMPLES", "3"))

# Tables every sample MSI is expected to be interesting to check; tables that
# are absent from a given package are handled by the parity logic below.
TABLES = [
    "Component",
    "Directory",
    "Feature",
    "FeatureComponents",
    "File",
    "InstallExecuteSequence",
    "LaunchCondition",
    "Media",
    "Property",
    "Registry",
]

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        shutil.which("lessmsi") is None,
        reason="lessmsi CLI not found on PATH",
    ),
]


class LessMsiError(RuntimeError):
    """Raised when the lessmsi CLI reports a failure."""


@pytest.fixture(scope="module")
def sample_msis() -> list[Path]:
    """Return the smallest sample MSI files from the fixture directory."""
    if not MSI_DIR.is_dir():
        pytest.skip(f"MSI fixture directory not found: {MSI_DIR}")
    msis = sorted(MSI_DIR.rglob("*.msi"), key=lambda path: (path.stat().st_size, str(path)))
    if not msis:
        pytest.skip(f"no .msi files found under {MSI_DIR}")
    return msis[:SAMPLE_COUNT]


def run_lessmsi(*args: str) -> str:
    """Run the lessmsi CLI and return its stdout.

    :param args: Arguments to pass to ``lessmsi``.
    :returns: The captured standard output.
    :raises LessMsiError: If lessmsi reports an error.  Note that lessmsi
        writes errors to standard output rather than standard error.
    """
    proc = subprocess.run(["lessmsi", *args], capture_output=True, text=True, timeout=600)
    lines = proc.stdout.strip().splitlines()
    if lines and lines[0].startswith("Error:"):
        raise LessMsiError(proc.stdout.strip())
    return proc.stdout


def lessmsi_table_rows(msi: Path, table_name: str) -> list[dict[str, str]] | None:
    """Return lessmsi's CSV rows for a table.

    :param msi: Path to the MSI file to inspect.
    :param table_name: Name of the table to list.
    :returns: One dict per CSV row, or ``None`` when lessmsi cannot query the
        table at all (the table is absent from the package).
    """
    try:
        output = run_lessmsi("l", "-t", table_name, str(msi))
    except LessMsiError:
        return None
    return list(csv.DictReader(io.StringIO(output)))


def _file_multiset(root: Path) -> Counter[tuple[str, str]]:
    """Map every file under *root* to a ``(name, sha256)`` multiset."""
    result: Counter[tuple[str, str]] = Counter()
    for path in sorted(root.rglob("*")):
        if path.is_file():
            result[(path.name, hashlib.sha256(path.read_bytes()).hexdigest())] += 1
    return result


@pytest.mark.parametrize("table_name", TABLES)
def test_table_row_parity(sample_msis: list[Path], table_name: str) -> None:
    """pymsi should see the same rows as lessmsi for each table."""
    for msi_path in sample_msis:
        with pymsi.Package(msi_path) as package:
            less_rows = lessmsi_table_rows(msi_path, table_name)
            table = package.get(table_name)

            if less_rows is None:
                # lessmsi cannot query the table at all; pymsi must agree that
                # it holds no data.
                assert table is None or len(table) == 0, (
                    f"{msi_path.name}: lessmsi sees no {table_name} table, "
                    f"pymsi has {len(table)} rows"
                )
                continue

            assert table is not None, f"{msi_path.name}: lessmsi lists {table_name}, pymsi does not"
            assert len(table) == len(less_rows), (
                f"{msi_path.name}: {table_name} row count differs: "
                f"pymsi={len(table)} lessmsi={len(less_rows)}"
            )

            primary_key_indices = table.primary_key_indices()
            assert primary_key_indices, f"{msi_path.name}: {table_name} has no primary key"
            primary_key = table.columns[primary_key_indices[0]].name
            py_keys = sorted(str(row[primary_key]) for row in table.iter())
            less_keys = sorted(row.get(primary_key, "") for row in less_rows)
            assert py_keys == less_keys, (
                f"{msi_path.name}: {table_name} primary keys differ: "
                f"only-pymsi={set(py_keys) - set(less_keys)} "
                f"only-lessmsi={set(less_keys) - set(py_keys)}"
            )


def test_table_listing_parity(sample_msis: list[Path]) -> None:
    """The set of tables pymsi loads should match lessmsi's _Tables listing."""
    for msi_path in sample_msis:
        rows = lessmsi_table_rows(msi_path, "_Tables")
        assert rows is not None, f"{msi_path.name}: lessmsi cannot list _Tables"
        less_names = {row["Name"] for row in rows if row.get("Name")}

        with pymsi.Package(msi_path) as package:
            # pymsi additionally materializes the _Tables and _Columns schema
            # tables themselves.
            py_names = set(package.tables) - {"_Tables", "_Columns"}

        assert py_names == less_names, (
            f"{msi_path.name}: table listing differs: "
            f"only-pymsi={sorted(py_names - less_names)} "
            f"only-lessmsi={sorted(less_names - py_names)}"
        )


def test_product_version_parity(sample_msis: list[Path]) -> None:
    """pymsi should report the same ProductVersion as lessmsi."""
    for msi_path in sample_msis:
        less_version = run_lessmsi("v", str(msi_path)).strip() or None

        with pymsi.Package(msi_path) as package:
            py_version: str | None = None
            property_table = package.get("Property")
            if property_table is not None:
                for row in property_table.iter():
                    if row.get("Property") == "ProductVersion":
                        py_version = str(row.get("Value"))

        assert py_version == less_version, (
            f"{msi_path.name}: ProductVersion differs: pymsi={py_version!r} lessmsi={less_version!r}"
        )


def test_extraction_parity(sample_msis: list[Path], tmp_path: Path) -> None:
    """Files extracted by pymsi should match lessmsi's extraction byte for byte.

    The two tools lay files out differently (lessmsi uses LCID subfolders),
    so the comparison is over the multiset of file names and content hashes
    rather than directory structure.
    """
    for msi_path in sample_msis:
        less_out = tmp_path / msi_path.stem / "lessmsi"
        py_out = tmp_path / msi_path.stem / "pymsi"

        # lessmsi treats the second positional argument as a file filter
        # unless it ends with a directory separator.
        run_lessmsi("x", str(msi_path), str(less_out) + "\\")

        with pymsi.Package(msi_path) as package:
            msi = pymsi.Msi(package, load_data=True)
            extract_root(msi.root, py_out)

        less_files = _file_multiset(less_out)
        py_files = _file_multiset(py_out)
        assert py_files == less_files, (
            f"{msi_path.name}: extraction differs: "
            f"only-lessmsi={sorted(less_files - py_files)[:5]} "
            f"only-pymsi={sorted(py_files - less_files)[:5]}"
        )
