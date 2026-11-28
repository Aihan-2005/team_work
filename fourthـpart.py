"""Complete crossword solver (Part 4).

The solver uses the project's ConstraintEngine for domains, duplicate-word
prevention, and crossing checks. It applies MRV variable ordering and
forward checking by recalculating the remaining compatible words at each
search step.
"""

from __future__ import annotations

import argparse
from os import PathLike
from time import perf_counter
from typing import Any

from constraints import ConstraintEngine
from input_handler import load_problem


def _select_next_slot(
    engine: ConstraintEngine,
    slots: list[Any],
    assignments: dict[Any, str],
) -> tuple[Any | None, list[str] | None]:
    """Choose the unassigned slot with the smallest remaining domain (MRV).

    Ties are broken by choosing the slot with the most unassigned neighbours.
    The original slot order is the final deterministic tie-breaker.
    """
    selected_slot_id = None
    selected_candidates = None
    selected_key = None

    for position, slot in enumerate(slots):
        slot_id = slot.id
        if slot_id in assignments:
            continue

        candidates = engine.compatible_words(slot_id, assignments)
        if not candidates:
            return slot_id, []

        unassigned_neighbors = sum(
            neighbor not in assignments
            for neighbor in engine.neighbors_for(slot_id)
        )
        key = (len(candidates), -unassigned_neighbors, position)

        if selected_key is None or key < selected_key:
            selected_slot_id = slot_id
            selected_candidates = candidates
            selected_key = key

    return selected_slot_id, selected_candidates


def _backtrack(
    engine: ConstraintEngine,
    slots: list[Any],
    assignments: dict[Any, str],
    tried: list[int],
) -> bool:
    """Search for a complete consistent assignment using forward checking."""
    if len(assignments) == len(slots):
        return engine.is_complete_assignment_consistent(assignments)

    slot_id, candidates = _select_next_slot(engine, slots, assignments)
    if slot_id is None or not candidates:
        return False

    for word in candidates:
        tried[0] += 1
        assignments[slot_id] = word

        if _backtrack(engine, slots, assignments, tried):
            return True

        del assignments[slot_id]

    return False


def _render_grid(
    grid: list[str],
    slots: list[Any],
    assignments: dict[Any, str],
) -> str:
    """Fill the original grid with the assigned words and render it."""
    output = [list(row) for row in grid]

    for slot in slots:
        word = assignments[slot.id]
        for (row, col), letter in zip(slot.cells, word):
            output[row][col] = letter

    return "\n".join("".join(row) for row in output)


def solve(
    structure_path: str | PathLike[str],
    words_path: str | PathLike[str],
) -> dict[str, Any]:
    """Solve a crossword and return the result expected by main.py.

    The attempt counter is local to this call, so repeated calls do not
    accumulate statistics. Elapsed time measures the search, not file I/O.
    """
    grid, words, slots = load_problem(structure_path, words_path)
    engine = ConstraintEngine(slots, words)

    assignments: dict[Any, str] = {}
    tried = [0]

    started = perf_counter()
    solved = _backtrack(engine, slots, assignments, tried)
    elapsed = perf_counter() - started

    rendered_grid = (
        _render_grid(grid, slots, assignments) if solved else "No solution"
    )

    return {
        "solved": solved,
        "grid": rendered_grid,
        "elapsed": elapsed,
        "tried": tried[0],
        "slots": slots,
        "word_count": len(words),
        "domains": engine.domains,
        "crossings": engine.crossings,
        "assignment": assignments.copy(),
    }


def main(argv: list[str] | None = None) -> int:
    """Command-line interface for running the completed Part 4 solver."""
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

    print(result["grid"])
    print(f"Elapsed search time: {result['elapsed']:.6f} seconds")
    print(f"Candidate assignments tried: {result['tried']}")
    print(f"Slots: {len(result['slots'])}")
    print(f"Words: {result['word_count']}")
    print(f"Status: {'Solved' if result['solved'] else 'No solution'}")
    return 0


__all__ = ["solve", "main"]


if __name__ == "__main__":
    raise SystemExit(main())
