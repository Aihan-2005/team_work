"""Simple input helpers for Part 1 of the crossword assignment."""

from dataclasses import dataclass
from os import PathLike
from typing import Sequence


@dataclass(frozen=True)
class Slot:
    number: int
    row: int
    col: int
    direction: str  # "A" = across, "D" = down
    cells: tuple[tuple[int, int], ...]

    @property
    def length(self) -> int:
        return len(self.cells)


def read_structure(path: str | PathLike[str]) -> list[str]:
    """Read the crossword structure and pad short rows with blocked cells."""
    with open(path, "r", encoding="utf-8-sig") as file:
        rows = [line.rstrip("\r\n") for line in file]

    if not rows:
        raise ValueError("Structure file is empty.")

    if any(set(row) - {"_", "#"} for row in rows):
        raise ValueError("Structure may contain only '_' and '#'.")

    width = max(len(row) for row in rows)
    if width == 0:
        raise ValueError("Structure rows cannot be empty.")

    return [row.ljust(width, "#") for row in rows]


def read_words(path: str | PathLike[str]) -> list[str]:
    """Read words, remove duplicates, and return them in uppercase."""
    with open(path, "r", encoding="utf-8-sig") as file:
        return sorted({line.strip().upper() for line in file if line.strip()})


def is_open(grid: Sequence[str], row: int, col: int) -> bool:
    """Check whether a cell exists and is open."""
    return (
        0 <= row < len(grid)
        and 0 <= col < len(grid[row])
        and grid[row][col] == "_"
    )
