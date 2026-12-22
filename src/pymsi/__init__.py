from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version

try:
    __version__ = _pkg_version("pymsi")
except PackageNotFoundError:
    __version__ = ""

from pymsi.analysis import *  # noqa: F401,F403
from pymsi.msi import *  # noqa: F403
from pymsi.package import Package  # noqa: F401
