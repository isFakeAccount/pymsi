"""Tests that library diagnostics go through logging instead of print()."""

from __future__ import annotations

import logging

from pymsi.msi.directory import Directory


def test_target_source_directory_name_logs_debug(caplog, capsys):
    caplog.set_level(logging.DEBUG, logger="pymsi.msi.directory")
    directory = Directory(
        {
            "Directory": "ProgramFiles",
            "Directory_Parent": "TARGETDIR",
            "DefaultDir": "ProgramFiles:ProgramFiles",
        }
    )
    assert directory.name == "ProgramFiles"
    assert any(
        record.levelno == logging.DEBUG and "target/source" in record.getMessage()
        for record in caplog.records
    )
    assert capsys.readouterr().out == ""


def test_missing_parent_directory_logs_warning(caplog, capsys):
    caplog.set_level(logging.DEBUG, logger="pymsi.msi.directory")
    directory = Directory(
        {"Directory": "Orphan", "Directory_Parent": "GhostDir", "DefaultDir": "."}
    )
    directory._populate({})
    assert directory.parent is not None
    assert directory.parent.id == "GhostDir"
    assert any(
        record.levelno == logging.WARNING and "GhostDir" in record.getMessage()
        for record in caplog.records
    )
    assert capsys.readouterr().out == ""
