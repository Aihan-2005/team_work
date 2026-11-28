"""Input loading and slot detection for the crossword project.

This module is the reviewed replacement for the teammate's first-part file.
It uses only the Python standard library.

Public API:
    read_structure(path) -> list[str]
    read_words(path) -> list[str]
    is_open(grid, row, col) -> bool
    find_slots(grid) -> list[Slot]
    load_problem(structure_path, words_path) -> (grid, words, slots)

Slot compatibility:
    - ``number`` is kept for the Part 3 solver shown in the uploaded file.
    - ``id`` and ``slot_id`` are aliases for Part 2's ConstraintEngine.
    - ``direction`` is ``"A"`` (across) or ``"D"`` (down).
    - ``cells`` are ordered coordinates, left-to-right or top-to-bottom.
"""

from __future__ import annotations

from dataclasses import dataclass
from os import PathLike
from typing import Iterable, Sequence


Cell = tuple[int, int]
Grid = list[str]


@dataclass(frozen=True, slots=True)
class Slot:
    """A contiguous horizontal or vertical sequence of open grid cells."""

    number: int
    row: int
    col: int
    direction: str  # "A" = across, "D" = down
    cells: tuple[Cell, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.number, int) or isinstance(self.number, bool) or self.number < 0:
            raise ValueError("Slot number must be a non-negative integer.")
        if self.direction not in {"A", "D"}:
            raise ValueError("Slot direction must be 'A' (across) or 'D' (down).")
        if len(self.cells) < 2:
            raise ValueError("A crossword slot must contain at least two cells.")

    @property
    def length(self) -> int:
        return len(self.cells)

    @property
    def id(self) -> int:
        """Alias used by Part 2's ConstraintEngine."""
        return self.number

    @property
    def slot_id(self) -> int:
        """Alternative alias for integrations that use ``slot_id``."""
        return self.number


def _normalise_structure_rows(rows: Iterable[str]) -> Grid:
    """Validate rows and pad shorter rows with blocked cells (``#``)."""
    cleaned = [row.strip() for row in rows]

    # Ignore extra blank lines at the very end of a text file, but reject
    # blank rows inside the actual grid rather than silently changing it.
    while cleaned and cleaned[-1] == "":
        cleaned.pop()

    if not cleaned:
        raise ValueError("Structure file is empty.")
    if any(row == "" for row in cleaned):
        raise ValueError("Structure contains an empty row; every grid row must contain '#' or '_'.")

    allowed = {"_", "#"}
    for row_index, row in enumerate(cleaned):
        invalid = sorted(set(row) - allowed)
        if invalid:
            chars = ", ".join(repr(char) for char in invalid)
            raise ValueError(
                f"Invalid character(s) in structure row {row_index}: {chars}. "
                "Only '_' (open) and '#' (blocked) are allowed."
            )

    width = max(len(row) for row in cleaned)
    if width == 0:
        raise ValueError("Structure rows cannot be empty.")

    # Preserve the original teammate's behaviour: ragged rows are padded
    # on the right with blocked cells so the grid becomes rectangular.
    return [row.ljust(width, "#") for row in cleaned]


def read_structure(path: str | PathLike[str]) -> Grid:
    """Read a crossword structure file and return a rectangular grid.

    The file must contain only '_' and '#'. Short rows are right-padded with
    '#', matching the behaviour in the submitted first-part code.
    """
    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            rows = file.readlines()
    except OSError as exc:
        raise OSError(f"Could not read structure file {path!s}: {exc}") from exc

    # Remove line terminators only; _normalise_structure_rows handles spaces.
    rows = [line.rstrip("\r\n") for line in rows]
    return _normalise_structure_rows(rows)


def read_words(path: str | PathLike[str]) -> list[str]:
    """Read, trim, uppercase, deduplicate, and alphabetically sort words.

    Blank lines are ignored. The original spelling/character content is
    otherwise preserved after uppercasing, so this function does not impose
    an unstated ASCII-only vocabulary restriction.
    """
    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            words = {
                line.strip().upper()
                for line in file
                if line.strip()
            }
    except OSError as exc:
        raise OSError(f"Could not read words file {path!s}: {exc}") from exc

    return sorted(words)


def is_open(grid: Sequence[str], row: int, col: int) -> bool:
    """Return True exactly when (row, col) is inside the grid and contains '_'."""
    if row < 0 or col < 0 or row >= len(grid):
        return False
    return col < len(grid[row]) and grid[row][col] == "_"


def _collect_run(
    grid: Sequence[str], start_row: int, start_col: int, dr: int, dc: int
) -> tuple[Cell, ...]:
    """Collect a maximal contiguous run of open cells from a start position."""
    cells: list[Cell] = []
    row, col = start_row, start_col
    while is_open(grid, row, col):
        cells.append((row, col))
        row += dr
        col += dc
    return tuple(cells)


def find_slots(grid: Sequence[str]) -> list[Slot]:
    """Find all across/down slots of length >= 2 in deterministic order.

    A cell starts an across slot when it is open and the cell immediately to
    its left is blocked or outside the grid. The analogous rule applies to
    down slots. Single-cell runs are deliberately ignored.

    Results are sorted by:
        1. start row,
        2. start column,
        3. across before down.

    Slot numbers are assigned from zero after sorting, making them stable and
    compatible with both the uploaded Part 3 fragment (``slot.number``) and
    Part 2 (``slot.id``).
    """
    if not grid:
        raise ValueError("Cannot find slots in an empty grid.")

    width = len(grid[0])
    if width == 0:
        raise ValueError("Grid rows cannot be empty.")
    if any(len(row) != width for row in grid):
        raise ValueError("Grid must be rectangular. Call read_structure() first.")
    for row_index, row in enumerate(grid):
        invalid = sorted(set(row) - {"_", "#"})
        if invalid:
            raise ValueError(f"Invalid character(s) in grid row {row_index}: {invalid!r}.")

    discovered: list[tuple[int, int, str, tuple[Cell, ...]]] = []
    height = len(grid)

    for row in range(height):
        for col in range(width):
            if not is_open(grid, row, col):
                continue

            # Across start: open cell with a blocked/boundary cell on its left.
            if col == 0 or not is_open(grid, row, col - 1):
                cells = _collect_run(grid, row, col, 0, 1)
                if len(cells) >= 2:
                    discovered.append((row, col, "A", cells))

            # Down start: open cell with a blocked/boundary cell above it.
            if row == 0 or not is_open(grid, row - 1, col):
                cells = _collect_run(grid, row, col, 1, 0)
                if len(cells) >= 2:
                    discovered.append((row, col, "D", cells))

    direction_order = {"A": 0, "D": 1}
    discovered.sort(key=lambda item: (item[0], item[1], direction_order[item[2]]))

    return [
        Slot(number=index, row=row, col=col, direction=direction, cells=cells)
        for index, (row, col, direction, cells) in enumerate(discovered)
    ]


def load_problem(
    structure_path: str | PathLike[str], words_path: str | PathLike[str]
) -> tuple[Grid, list[str], list[Slot]]:
    """Convenience function returning ``(grid, words, slots)``."""
    grid = read_structure(structure_path)
    words = read_words(words_path)
    slots = find_slots(grid)
    return grid, words, slots


__all__ = [
    "Cell",
    "Grid",
    "Slot",
    "read_structure",
    "read_words",
    "is_open",
    "find_slots",
    "load_problem",
]
