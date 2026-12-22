"""Differential tests that compare pymsi against the LessMsi tool.

In differential testing, two independent implementations are fed the same input and their outputs
compared; a disagreement points at a bug in one of them.  Here, pymsi and LessMsi
(https://github.com/activescott/lessmsi) -- independent MSI parsers -- are run over the same
packages and compared on table decoding, file extraction, and summary information.

##########
 Fixtures
##########

The MSIs under test are described by ``tests/msi_fixtures.json``, a curated subset of the Visual
Studio installer manifest. Each entry links the ``.msi`` payload plus any external cabinet
(``.cab``) payloads by URL and sha256. The ``sample_msis`` fixture downloads them into a local cache
(verifying sha256) and places each cabinet next to its MSI so extraction works; the cache is reused
across runs.

##########
 Skipping
##########

The whole module skips automatically when the ``lessmsi`` CLI is not on ``PATH`` or when the
fixtures cannot be downloaded (no network), so the rest of the suite stays green on machines without
the tooling.

##########
 Tunables
##########

- ``PYMSI_DIFFERENTIAL_SAMPLES``: run only the first N fixtures (default: all).
- ``PYMSI_MSI_CACHE``: directory used to cache downloads (default: ``tests/.msi_cache``).
- ``PYMSI_TEST_MSI_DIR``: use a local directory of ``.msi`` files instead of downloading the fixture
  set. External cabinets must sit next to their MSI for extraction to work.

"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import locale
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import pytest

import pymsi
from pymsi.__main__ import extract_root

FIXTURES_PATH = Path(__file__).parent / "msi_fixtures.json"
CACHE_DIR = Path(os.environ.get("PYMSI_MSI_CACHE", str(Path(__file__).parent / ".msi_cache")))
LOCAL_MSI_DIR = os.environ.get("PYMSI_TEST_MSI_DIR")
SAMPLE_LIMIT = int(os.environ.get("PYMSI_DIFFERENTIAL_SAMPLES", "0"))  # 0 = use all

requires_lessmsi = pytest.mark.skipif(
    shutil.which("lessmsi") is None,
    reason="lessmsi CLI not found on PATH",
)

pytestmark = [pytest.mark.differential]


class LessMsiError(RuntimeError):
    """Raised when the lessmsi CLI reports a failure."""


class LessMsiStreamColumnError(LessMsiError):
    """Raised when lessmsi cannot dump a table with binary stream columns.

    lessmsi renders table columns as CSV text and fails on tables that hold binary data (for example
    ``MsiDigitalSignature`` or ``Binary``); pymsi can still read those tables, so the comparison is
    skipped for them.

    """


def _sha256(path: Path) -> str:
    """Return the hex sha256 of *path*, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch(url: str, dest: Path, sha256: str) -> Path:
    """Download *url* to *dest*, verifying its sha256; reuse a valid cache.

    The sha256 is the authoritative integrity check because the download URLs are content-addressed.
    Any size recorded in the fixture manifest is informational only -- the source manifest has been
    observed to carry stale sizes for some payloads.

    :param url: Source URL.
    :param dest: Destination file path.
    :param sha256: Expected sha256 hex digest.

    :returns: The path to the downloaded (or cached) file.

    :raises RuntimeError: If the downloaded content does not match *sha256*.

    """
    if dest.is_file() and _sha256(dest) == sha256:
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    try:
        with urllib.request.urlopen(url, timeout=120) as resp, tmp.open("wb") as fh:
            shutil.copyfileobj(resp, fh)
    except urllib.error.HTTPError as exc:
        # Transient server-side problems should not fail the suite; a 404 means a
        # broken fixture, which is a real error worth surfacing.
        if exc.code in (429, 500, 502, 503, 504):
            pytest.skip(f"transient HTTP {exc.code} downloading {url}")
        raise RuntimeError(f"HTTP {exc.code} downloading {url}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        pytest.skip(f"network error downloading {url}: {exc}")

    actual = _sha256(tmp)
    if actual != sha256:
        actual_size = tmp.stat().st_size
        tmp.unlink(missing_ok=True)
        raise RuntimeError(
            f"sha256 mismatch for {url}: got {actual} ({actual_size} bytes), want {sha256}"
        )
    tmp.replace(dest)
    return dest


@pytest.fixture(scope="module")
def sample_msis() -> list[Path]:
    """Return the MSI paths under test.

    By default the fixture MSIs described by ``tests/msi_fixtures.json`` are downloaded (or reused
    from the local cache), with each cabinet placed next to its MSI so that external-media
    extraction works. When ``PYMSI_TEST_MSI_DIR`` is set, the ``.msi`` files in that directory are
    used instead.

    """
    if LOCAL_MSI_DIR:
        directory = Path(LOCAL_MSI_DIR)
        if not directory.is_dir():
            raise RuntimeError(f"PYMSI_TEST_MSI_DIR points to a missing directory: {directory}")
        msis = sorted(directory.rglob("*.msi"))
        if SAMPLE_LIMIT:
            msis = msis[:SAMPLE_LIMIT]
        if not msis:
            raise RuntimeError(f"no .msi files found under PYMSI_TEST_MSI_DIR: {directory}")
        return msis

    data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    entries = data["msis"]
    if SAMPLE_LIMIT:
        entries = entries[:SAMPLE_LIMIT]

    result: list[Path] = []
    for entry in entries:
        entry_dir = CACHE_DIR / entry["name"]
        msi_spec = entry["msi"]
        msi_path = _fetch(msi_spec["url"], entry_dir / msi_spec["fileName"], msi_spec["sha256"])
        for cab in entry["cabinets"]:
            _fetch(cab["url"], entry_dir / cab["fileName"], cab["sha256"])
        result.append(msi_path)
    return result


def _decode_lessmsi_output(raw: bytes) -> str:
    """Decode lessmsi's stdout, which is not necessarily valid in the host's locale encoding.

    lessmsi writes its CSV through the .NET console, so the byte encoding follows the environment
    rather than the package data: under a code page 437 console, non-ASCII text degrades to ``?``
    (pure ASCII), but on GitHub's Windows runners the same binary writes UTF-8 -- the Traditional
    Chinese in ``vcpp_crt``'s ``CustomAction.Target`` arrives as multi-byte sequences whose
    continuation bytes (``0x81``) are undefined in cp1252.  ``subprocess(text=True)`` decodes with
    the locale encoding inside the reader thread and dies on such bytes, which surfaces as a
    ``None`` stdout instead of the data.  Trying UTF-8 first keeps lossless output exact; the
    locale fallback with replacement guarantees a single hostile byte can never take the suite
    down.

    :param raw: Raw stdout bytes emitted by the lessmsi process.

    :returns: The decoded text.

    """
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode(locale.getpreferredencoding(False), errors="replace")


def run_lessmsi(*args: str) -> str:
    """Run the lessmsi CLI and return its stdout.

    :param args: Arguments to pass to ``lessmsi``.

    :returns: The captured standard output.

    :raises LessMsiError: If lessmsi reports an error. Note that lessmsi writes errors to standard
        output rather than standard error.

    """
    # Capture bytes instead of using ``text=True``: the latter decodes inside the subprocess
    # reader thread with the host locale encoding and crashes on bytes it cannot map (see
    # ``_decode_lessmsi_output``).  Decoding here keeps that failure mode out of the thread.
    proc = subprocess.run(["lessmsi", *args], capture_output=True, timeout=600)
    output = _decode_lessmsi_output(proc.stdout)
    lines = output.strip().splitlines()
    if lines and lines[0].startswith("Error:"):
        raise LessMsiError(output.strip())
    return output


def lessmsi_table_rows(msi: Path, table_name: str) -> list[dict[str, str]] | None:
    """Return lessmsi's CSV rows for a table.

    :param msi: Path to the MSI file to inspect.
    :param table_name: Name of the table to list.

    :returns: One dict per CSV row, or ``None`` when the table is absent from the package.

    :raises LessMsiStreamColumnError: If the table holds binary stream columns that lessmsi cannot
        render as CSV.
    :raises LessMsiError: If lessmsi fails for any other reason.

    """
    try:
        output = run_lessmsi("l", "-t", table_name, str(msi))
    except LessMsiError as exc:
        message = str(exc)
        if "Failed to create view" in message:
            return None
        if "failed to read stream" in message:
            raise LessMsiStreamColumnError(
                f"lessmsi cannot dump {table_name} from {msi.name}: {message}"
            ) from exc
        raise
    return list(csv.DictReader(io.StringIO(output)))


def _file_multiset(root: Path) -> Counter[tuple[str, str]]:
    """Map every file under *root* to a ``(name, sha256)`` multiset."""
    result: Counter[tuple[str, str]] = Counter()
    for path in sorted(root.rglob("*")):
        if path.is_file():
            result[(path.name, hashlib.sha256(path.read_bytes()).hexdigest())] += 1
    return result


def test_decode_lessmsi_output_survives_hostile_bytes() -> None:
    """The stdout decoder must never crash, whatever bytes lessmsi emits.

    lessmsi's console encoding follows the environment -- the host ANSI code page on some
    machines, UTF-8 on GitHub's Windows runners -- and cp1252 (the runner locale encoding)
    cannot map bytes like ``0x81`` that appear in UTF-8-encoded non-ASCII text.  A non-robust
    decode used to raise inside the subprocess reader thread and surface as
    ``AttributeError: 'NoneType' object has no attribute 'strip'``.  This regression guard runs
    with or without lessmsi installed.

    """
    # Pure ASCII: what lessmsi writes on machines that degrade non-ASCII text to '?'.
    assert _decode_lessmsi_output(b"Action,Type\r\nCA1,19\r\n") == "Action,Type\r\nCA1,19\r\n"

    # UTF-8 multi-byte text: what the Windows runners write.  U+8981 encodes to E8 A6 81, so this
    # exercises the 0x81 byte that cp1252 leaves undefined.
    text = "若要安裝這項產品"
    utf8 = text.encode("utf-8")
    assert b"\x81" in utf8
    assert _decode_lessmsi_output(utf8) == text

    # Bytes invalid in both UTF-8 and the locale encoding must not raise.
    assert isinstance(_decode_lessmsi_output(b"\x81\x8d\x8f\x90\x9d"), str)


@requires_lessmsi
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


@requires_lessmsi
def test_table_rows_and_keys_parity(sample_msis: list[Path]) -> None:
    """Every table should have the same row count and primary keys in both tools."""
    for msi_path in sample_msis:
        with pymsi.Package(msi_path) as package:
            table_names = sorted(name for name in package.tables if not name.startswith("_"))
            for table_name in table_names:
                try:
                    less_rows = lessmsi_table_rows(msi_path, table_name)
                except LessMsiStreamColumnError:
                    # lessmsi cannot dump tables with binary stream columns;
                    # just confirm pymsi still loads the table without errors.
                    package.get(table_name)
                    continue

                table = package.get(table_name)
                assert table is not None, f"{msi_path.name}: pymsi lost table {table_name}"

                if less_rows is None:
                    # lessmsi cannot create a view for the table, i.e. it is
                    # absent from the package; pymsi must agree.
                    assert len(table) == 0, (
                        f"{msi_path.name}: lessmsi sees no {table_name} table, "
                        f"pymsi has {len(table)} rows"
                    )
                    continue

                assert len(table) == len(less_rows), (
                    f"{msi_path.name}: {table_name} row count differs: "
                    f"pymsi={len(table)} lessmsi={len(less_rows)}"
                )

                primary_key_indices = table.primary_key_indices()
                if not primary_key_indices:
                    # No primary key to compare; row count was already checked.
                    continue
                primary_key = table.columns[primary_key_indices[0]].name
                py_keys = sorted(str(row[primary_key]) for row in table.iter())
                less_keys = sorted(row.get(primary_key, "") for row in less_rows)
                assert py_keys == less_keys, (
                    f"{msi_path.name}: {table_name} primary keys differ: "
                    f"only-pymsi={sorted(set(py_keys) - set(less_keys))[:5]} "
                    f"only-lessmsi={sorted(set(less_keys) - set(py_keys))[:5]}"
                )


@requires_lessmsi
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


@requires_lessmsi
def test_extraction_parity(sample_msis: list[Path], tmp_path: Path) -> None:
    """Files extracted by pymsi should match lessmsi's extraction byte for byte.

    The two tools lay files out differently (lessmsi uses LCID subfolders), so the comparison is
    over the multiset of file names and content hashes rather than directory structure.

    """
    for msi_path in sample_msis:
        less_out = tmp_path / msi_path.stem / "lessmsi"
        py_out = tmp_path / msi_path.stem / "pymsi"

        # lessmsi treats the second positional argument as a file filter unless
        # it ends with a directory separator.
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
