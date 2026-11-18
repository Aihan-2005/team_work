


from __future__ import annotations

import argparse
from typing import Any

try:
    from solver import solve
except ModuleNotFoundError as exc: 
    
    if exc.name != "solver":
        raise
    solve = None 
    

def _render_grid(value: Any) -> str:

    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return "\n".join("".join(row) if not isinstance(row, str) else row for row in value)
    return str(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a crossword from structure and vocabulary files."
    )
    parser.add_argument("structure", help="Path to the structure text file")
    parser.add_argument("words", help="Path to the vocabulary text file")
    args = parser.parse_args(argv)

    if solve is None:
        parser.exit(
            2,
            "Error: solver.py does not yet expose solve(structure_path, words_path). "
            "Integrate Part 3 before running the complete application.\n",
        )

    result = solve(args.structure, args.words)
    if not isinstance(result, dict):
        raise TypeError("solver.solve() must return a dictionary of result fields.")

    grid_text = _render_grid(result.get("grid", "No solution"))
    solved = bool(result.get("solved", grid_text != "No solution"))

    print(grid_text)
    print(f"Elapsed search time: {float(result.get('elapsed', 0.0)):.6f} seconds")
    print(f"Candidate assignments tried: {int(result.get('tried', 0))}")

    if "slots" in result:
        print(f"Slots: {len(result['slots'])}")
    if "word_count" in result:
        print(f"Words: {int(result['word_count'])}")

    print(f"Status: {'Solved' if solved else 'No solution'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
