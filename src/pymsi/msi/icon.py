from __future__ import annotations

from typing import Any


# https://learn.microsoft.com/en-us/windows/win32/msi/icon-table
class Icon:
    def __init__(self, row: dict[str, Any]) -> None:
        self.id: str = row["Name"]
        # Msi populates the external OBJECT stream when load_data=True.
        self.data: bytes | None = None

    def _populate(self, data: bytes) -> None:
        self.data = data
