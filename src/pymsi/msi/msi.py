from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar, cast

from pymsi import streamname
from pymsi.msi.component import Component
from pymsi.msi.directory import Directory
from pymsi.msi.file import File
from pymsi.msi.icon import Icon
from pymsi.msi.media import Media
from pymsi.msi.registry import Registry
from pymsi.msi.remove_file import RemoveFile
from pymsi.msi.shortcut import Shortcut
from pymsi.package import Package

T = TypeVar("T")


class Msi:
    def __init__(self, package: Package, load_data: bool = False, strict: bool = True) -> None:
        self.package = package
        self.warnings: list[str] = []

        self.components = self._load_map(Component, "Component")
        self.directories = self._load_map(Directory, "Directory")
        self.files = self._load_map(File, "File")
        self.icons = self._load_map(Icon, "Icon")
        self.registry_keys = self._load_map(Registry, "Registry")
        self.remove_files = self._load_map(RemoveFile, "RemoveFile")
        self.shortcuts = self._load_map(Shortcut, "Shortcut")
        self.medias = self._load_map(Media, "Media")

        if load_data:
            self._load_media()
            self._load_icons()

        self._populate_map(self.components, self.directories)
        self._populate_map(self.directories, self.directories)
        self._populate_map(self.files, self.components, self.medias)
        self._populate_map(self.registry_keys, self.components)
        self._populate_map(self.remove_files, self.components, self.directories)
        self._populate_map(self.shortcuts, self.directories, self.components, self.icons)

        self.roots = [
            directory
            for directory in self.directories.values()
            if directory._parent is None or directory.id == directory._parent
        ]
        self.root = self._load_root(strict)

    def _load_map(self, type_val: Callable[[dict[str, Any]], T], name: str) -> dict[str | int, T]:
        table = self.package.get(name)
        ret: dict[str | int, T] = {}
        if table is not None:
            for row in table.iter(True):
                val = type_val(row)
                ret[cast(Any, val).id] = val
        return ret

    @staticmethod
    def _populate_map(
        map: dict[str | int, Any] | None,
        *inputs: dict[str | int, Any],
    ) -> None:
        if map is None:
            return

        processed: set[str | int] = set()
        while True:
            before_count = len(map)
            for key in list(map.keys()):
                if key not in processed:
                    map[key]._populate(*inputs)
                    processed.add(key)
            if len(map) == before_count:
                break

    def _load_icons(self) -> None:
        table = self.package.get("Icon")
        if table is None:
            return

        for row in table:
            icon = self.icons[row["Name"]]
            data = self.package.get_row_datastream_bytes(table, row)
            if data is None:
                raise ValueError(f"Icon data stream for {icon.id!r} not found in the .msi file")
            icon._populate(data)

    def _load_media(self) -> None:
        ole = self.package.ole
        if ole is None:
            raise ValueError("Package OLE storage is not loaded")

        for media in self.medias.values():
            cabinet = media._cabinet
            if cabinet is None:
                media._populate(None)
            elif cabinet.startswith("#"):
                # Inside the .msi file
                stream_name = streamname.encode_unicode(cabinet[1:])
                if not ole.exists(stream_name):
                    raise ValueError(f"Media file '{cabinet[1:]}' not found in the .msi file")
                with ole.openstream(stream_name) as stream:
                    media._populate(stream.read())
            else:
                # External cabinet file
                if self.package.path is None:
                    raise ValueError(
                        "External media files require the package to be opened from a file path"
                    )
                path = (self.package.path.parent / cabinet).resolve(True)
                # Check for path traversal attempts
                if self.package.path.parent not in path.parents:
                    raise ValueError(
                        f"Media file path '{cabinet}' attempts to access parent directories"
                    )

                if not path.is_file():
                    raise ValueError(f"External media file '{cabinet}' not found")
                with path.open("rb") as f:
                    media._populate(f.read())

    def _load_root(self, strict: bool) -> Directory:
        if len(self.roots) != 1:
            # Raise error in strict mode
            if strict:
                for root in self.roots:
                    root.pretty_print()
                raise ValueError(
                    f"There should be exactly one root directory in the file tree. Found {len(self.roots)}."
                )

            # Pick TARGETDIR if it exists as the root
            for root in self.roots:
                if root.id == "TARGETDIR":
                    self.warnings.append(
                        f"Found {len(self.roots)} root directories. Defaulting to TARGETDIR."
                    )
                    return root

            # Otherwise, just pick the first one
            self.warnings.append(
                f"Found {len(self.roots)} root directories. Defaulting to the first one: {self.roots[0].id}"
            )

        return self.roots[0]

    def pretty_print(self) -> None:
        self.root.pretty_print()
        for media in self.medias.values():
            media.pretty_print()
