"""Command-line entry point for the crossword solver."""

from __future__ import annotations

import argparse
from typing import Any

from solver import solve


def _render_grid(value: Any) -> str:
    """Convert either a string grid or a sequence of rows to display text."""
    if isinstance(value, str):
        return value

    if isinstance(value, (list, tuple)):
        return "\n".join(
            "".join(row) if not isinstance(row, str) else row
            for row in value
        )

    return str(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a crossword from structure and vocabulary files."
    )
    parser.add_argument("structure", help="Path to the structure text file")
    parser.add_argument("words", help="Path to the vocabulary text file")
    args = parser.parse_args(argv)

    try:
        result = solve(args.structure, args.words)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Error: {exc}\n")

    if not isinstance(result, dict):
        raise TypeError("solver.solve() must return a dictionary of result fields.")

    grid_text = _render_grid(result.get("grid", "No solution"))
    solved = bool(result.get("solved", False))

    print(grid_text)
    print(f"Elapsed search time: {float(result.get('elapsed', 0.0)):.6f} seconds")
    print(f"Candidate assignments tried: {int(result.get('tried', 0))}")
    print(f"Slots: {len(result.get('slots', []))}")
    print(f"Words: {int(result.get('word_count', 0))}")
    print(f"Status: {'Solved' if solved else 'No solution'}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
