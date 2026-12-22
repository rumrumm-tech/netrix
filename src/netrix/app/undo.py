"""Undo/redo stack of applied commands."""

from __future__ import annotations

from dataclasses import dataclass

from netrix.app.commands import Command
from netrix.core.model.patch import Patch


@dataclass(frozen=True)
class Entry:
    command: Command
    forward: Patch
    backward: Patch


class UndoStack:
    """Linear history. ``clean_index`` marks the state that was last saved."""

    def __init__(self, limit: int = 500) -> None:
        self._entries: list[Entry] = []
        self._index = 0  # number of applied entries
        self._clean: int | None = 0
        self.limit = limit

    def push(self, entry: Entry) -> None:
        del self._entries[self._index:]
        if self._clean is not None and self._clean > self._index:
            self._clean = None  # the saved state can no longer be reached
        self._entries.append(entry)
        self._index += 1
        overflow = len(self._entries) - self.limit
        if overflow > 0:
            del self._entries[:overflow]
            self._index -= overflow
            self._clean = None if self._clean is None or self._clean < overflow \
                else self._clean - overflow

    def take_undo(self) -> Entry | None:
        if self._index == 0:
            return None
        self._index -= 1
        return self._entries[self._index]

    def take_redo(self) -> Entry | None:
        if self._index == len(self._entries):
            return None
        entry = self._entries[self._index]
        self._index += 1
        return entry

    @property
    def can_undo(self) -> bool:
        return self._index > 0

    @property
    def can_redo(self) -> bool:
        return self._index < len(self._entries)

    @property
    def undo_code(self) -> str | None:
        return self._entries[self._index - 1].command.code if self.can_undo else None

    @property
    def redo_code(self) -> str | None:
        return self._entries[self._index].command.code if self.can_redo else None

    def mark_clean(self) -> None:
        self._clean = self._index

    def mark_dirty(self) -> None:
        """No reachable state is the saved one (recovered work)."""
        self._clean = None

    @property
    def is_clean(self) -> bool:
        return self._clean == self._index

    def clear(self) -> None:
        self._entries.clear()
        self._index = 0
        self._clean = 0
