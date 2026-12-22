from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pymsi.msi.component import Component
    from pymsi.msi.remove_file import RemoveFile
    from pymsi.msi.shortcut import Shortcut

_logger = logging.getLogger(__name__)


# https://learn.microsoft.com/en-us/windows/win32/msi/directory-table
class Directory:
    def __init__(self, row: dict[str, Any]) -> None:
        self.id: str = row["Directory"]
        self._parent: str = row["Directory_Parent"]
        self.name: str = row["DefaultDir"]

        # DefaultDir can be in target:source format
        # Target is the actual install location, but files could be overlapped
        # If we decide to install all files
        if ":" in self.name:
            _logger.debug(
                "Directory %r has a target/source name: %s. "
                "The directory structure may not be accurate.",
                self.id,
                self.name,
            )
            target_dir, source_dir = self.name.split(":", 1)
            self.name = source_dir

        # Localize name
        if "|" in self.name:
            self.name = self.name.split("|", 1)[0]

        self.parent: Directory | None = None
        self.children: dict[str, Directory] = {}
        self.components: dict[str, Component] = {}
        self.shortcuts: dict[str, Shortcut] = {}
        self.remove_files: dict[str, RemoveFile] = {}

    def _add_child(self, child: Directory) -> None:
        self.children[child.id] = child

    def _add_component(self, component: Component) -> None:
        self.components[component.id] = component

    def _add_shortcut(self, shortcut: Shortcut) -> None:
        self.shortcuts[shortcut.id] = shortcut

    def _add_remove_file(self, remove_file: RemoveFile) -> None:
        self.remove_files[remove_file.id] = remove_file

    def _populate(self, directory_map: dict[str, Directory]) -> None:
        if self._parent and self._parent != self.id:
            if self._parent not in directory_map:
                _logger.warning(
                    "Parent directory '%s' not found for directory '%s'.",
                    self._parent,
                    self.id,
                )
                directory_map[self._parent] = Directory(
                    {"Directory": self._parent, "Directory_Parent": "TARGETDIR", "DefaultDir": "."}
                )

            self.parent = directory_map[self._parent]
            self.parent._add_child(self)
        else:
            self.parent = None

    def pretty_print(self, indent: int = 0) -> None:
        print(" " * indent + f"Directory: {self.name} ({self.id})")
        for component in self.components.values():
            component.pretty_print(indent + 4)
        for shortcut in self.shortcuts.values():
            shortcut.pretty_print(indent + 4)
        for remove_file in self.remove_files.values():
            remove_file.pretty_print(indent + 4)
        if len(self.children) > 0:
            print(" " * (indent + 2) + "Children:")
            for child in self.children.values():
                child.pretty_print(indent + 4)
