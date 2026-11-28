"""Read crossword files and find all across/down slots."""

from dataclasses import dataclass
from os import PathLike
from typing import Sequence

Cell = tuple[int, int]
Grid = list[str]


@dataclass(frozen=True)
class Slot:
    """A continuous horizontal or vertical group of open cells."""

    number: int
    row: int
    col: int
    direction: str
    cells: tuple[Cell, ...]

    def __post_init__(self) -> None:
        if self.number < 0:
            raise ValueError("Slot number cannot be negative.")
        if self.direction not in {"A", "D"}:
            raise ValueError("Slot direction must be 'A' or 'D'.")
        if len(self.cells) < 2:
            raise ValueError("A slot must contain at least two cells.")

    @property
    def id(self) -> int:
        # ConstraintEngine uses this alias to identify a slot.
        return self.number

    @property
    def length(self) -> int:
        return len(self.cells)


def read_structure(path: str | PathLike[str]) -> Grid:
    """Read a grid: '_' is open and '#' is blocked."""
    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            rows = [line.strip() for line in file]
    except OSError as exc:
        raise OSError(f"Cannot read structure file {path!s}: {exc}") from exc

    while rows and not rows[-1]:
        rows.pop()

    if not rows:
        raise ValueError("Structure file is empty.")
    if any(not row for row in rows):
        raise ValueError("Structure contains an empty row.")

    for row_number, row in enumerate(rows, start=1):
        invalid = set(row) - {"_", "#"}
        if invalid:
            raise ValueError(
                f"Invalid character(s) in row {row_number}: {sorted(invalid)!r}"
            )

    width = max(len(row) for row in rows)
    return [row.ljust(width, "#") for row in rows]


def read_words(path: str | PathLike[str]) -> list[str]:
    """Read a unique, sorted, uppercase word list."""
    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            words = {line.strip().upper() for line in file if line.strip()}
    except OSError as exc:
        raise OSError(f"Cannot read words file {path!s}: {exc}") from exc

    return sorted(words)


def is_open(grid: Sequence[str], row: int, col: int) -> bool:
    return (
        0 <= row < len(grid)
        and 0 <= col < len(grid[row])
        and grid[row][col] == "_"
    )


def _collect_cells(
    grid: Sequence[str], row: int, col: int, direction: str
) -> tuple[Cell, ...]:
    cells: list[Cell] = []

    while is_open(grid, row, col):
        cells.append((row, col))
        if direction == "A":
            col += 1
        else:
            row += 1
