from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pymsi.msi.component import Component
    from pymsi.msi.directory import Directory


# https://learn.microsoft.com/en-us/windows/win32/msi/removefile-table
class RemoveFile:
    def __init__(self, row: dict[str, Any]) -> None:
        self.id: str = row["FileKey"]
        self._component: str = row["Component_"]
        self.name: str | None = row["FileName"]
        # DirProperty points to either a Directory, an AppSearch row, or "any other property that represents a full path."
        self._dirproperty: str = row["DirProperty"]
        self.install_mode: int = row["InstallMode"]

    def _populate(
        self, component_map: dict[str, Component], directory_map: dict[str, Directory]
    ) -> None:
        self.component = component_map[self._component]
        self.component._add_remove_file(self)

        self.directory = directory_map.get(self._dirproperty)
        if self.directory is not None:
            self.directory._add_remove_file(self)

    def pretty_print(self, indent: int = 0) -> None:
        print(" " * indent + f"RemoveFile: {self.name} ({self.id})")
        print(
            " " * (indent + 2) + f"Component: {self.component.id} ({self.component.directory.name})"
        )
        if self.directory:
            print(" " * (indent + 2) + f"Directory: {self.directory.name} ({self.directory.id})")
        print(" " * (indent + 2) + f"Install Mode: {self.install_mode}")
