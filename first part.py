
"""Baseline crossword solver for AI Homework 2 (Python 3 standard library only)."""
import argparse
import time
from dataclasses import dataclass

@dataclass(frozen=True)
class Slot:
    number: int
    row: int
    col: int
    direction: str  # A = across, D = down
    cells: tuple

    @property
    def length(self):
        return len(self.cells)

def read_structure(path):
    with open(path, encoding="utf-8") as f:
        rows = [line.rstrip("\r\n") for line in f]
    if not rows:
        raise ValueError("Structure file is empty")
    width = max(map(len, rows))
    return [row.ljust(width, "#") for row in rows]

def read_words(path):
    with open(path, encoding="utf-8") as f:
        return sorted({line.strip().upper() for line in f if line.strip()})

def is_open(grid, r, c):
    return 0 <= r < len(grid) and 0 <= c < len(grid[0]) and grid[r][c] == "_"
