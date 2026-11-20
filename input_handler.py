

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

    cleaned = [row.strip() for row in rows] 



    while cleaned and cleaned[-1] == "":
        cleaned.pop()

    if not cleaned:
        raise ValueError("Structure file is empty.")
    if any(row == "" for row in cleaned):
        raise ValueError("Structure contains an empty row; every grid row must contain '#' or '_'.")

    allowed = {"_", "#"}
    for row_index, row in enumerate(cleaned): #O(|rows|*|columns|)
        invalid = sorted(set(row) - allowed)
        if invalid:
            chars = ", ".join(repr(char) for char in invalid)
            raise ValueError(
                f"Invalid character(s) in structure row {row_index}: {chars}. "
                "Only '_' (open) and '#' (blocked) are allowed."
            )

    width = max(len(row) for row in cleaned) #O(|rows|)
    if width == 0:
        raise ValueError("Structure rows cannot be empty.")


    return [row.ljust(width, "#") for row in cleaned] #this function is overwriting the first part.py handler


def read_structure(path: str | PathLike[str]) -> Grid:


    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            rows = file.readlines()
    except OSError as exc:
        raise OSError(f"Could not read structure file {path!s}: {exc}") from exc


    rows = [line.rstrip("\r\n") for line in rows] #this is O(|rows|) extra work and can be deleted
    return _normalise_structure_rows(rows)


def read_words(path: str | PathLike[str]) -> list[str]:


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

    if row < 0 or col < 0 or row >= len(grid):
        return False
    return col < len(grid[row]) and grid[row][col] == "_"


def _collect_run(
    grid: Sequence[str], start_row: int, start_col: int, dr: int, dc: int
) -> tuple[Cell, ...]:

    cells: list[Cell] = []
    row, col = start_row, start_col
    while is_open(grid, row, col):
        cells.append((row, col)) 
        row += dr
        col += dc
    return tuple(cells)

#this funciton's space complexity for an open run in worst case can be tremendously improved by just returning the first and last cell index meaning ((r0,l0), (rend,lend))


def find_slots(grid: Sequence[str]) -> list[Slot]:


    if not grid:
        raise ValueError("Cannot find slots in an empty grid.")

    width = len(grid[0])
    if width == 0:
        raise ValueError("Grid rows cannot be empty.")
    if any(len(row) != width for row in grid): #this will be fixed after ljust in grid normalization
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


            if col == 0 or not is_open(grid, row, col - 1):
                cells = _collect_run(grid, row, col, 0, 1)
                if len(cells) >= 2:
                    discovered.append((row, col, "A", cells))


            if row == 0 or not is_open(grid, row - 1, col):
                cells = _collect_run(grid, row, col, 1, 0)
                if len(cells) >= 2:
                    discovered.append((row, col, "D", cells))
    #this does an open run for a cell whom either is a start of a run or is at grid ends 
    direction_order = {"A": 0, "D": 1}
    discovered.sort(key=lambda item: (item[0], item[1], direction_order[item[2]]))
    # the traversal of the grid in line 150 is done lexiographically and in the for loop body we go over across first then the down part hence the upper code is a no-op
    # but since pythons sort for an already sorted list is O(|length of list|) hence it is negligible.
    return [
        Slot(number=index, row=row, col=col, direction=direction, cells=cells)
        for index, (row, col, direction, cells) in enumerate(discovered)
    ]


def load_problem(
    structure_path: str | PathLike[str], words_path: str | PathLike[str]
) -> tuple[Grid, list[str], list[Slot]]:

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
