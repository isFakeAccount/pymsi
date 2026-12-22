from __future__ import annotations

from typing import Any

from pymsi.thirdparty.refinery.cab import Cabinet


# https://learn.microsoft.com/en-us/windows/win32/msi/media-table
class Media:
    def __init__(self, row: dict[str, Any]) -> None:
        self.id: int = row["DiskId"]
        self.last_sequence: int = row["LastSequence"]
        self.disk_prompt: str | None = row["DiskPrompt"]
        self._cabinet: str | None = row["Cabinet"]
        self.volume_label: str | None = row["VolumeLabel"]
        self.source: str | None = row["Source"]
        self.cabinet: Cabinet | None = None

    def _populate(self, archive: bytes | None) -> None:
        if archive is None:
            self.cabinet = None
            return
        self.cabinet = Cabinet(memoryview(archive))
        self.cabinet.process()

    def pretty_print(self, indent: int = 0) -> None:
        print(" " * indent + f"Media: {self.id}")
        print(" " * (indent + 2) + f"Last Sequence: {self.last_sequence}")
        if self.disk_prompt:
            print(" " * (indent + 2) + f"Disk Prompt: {self.disk_prompt}")
        if self._cabinet:
            print(" " * (indent + 2) + f"Cabinet: {self._cabinet}")
        if self.volume_label:
            print(" " * (indent + 2) + f"Volume Label: {self.volume_label}")
        if self.source:
            print(" " * (indent + 2) + f"Source: {self.source}")
