# Crossword constraint solver

A Python command-line solver for filling a crossword grid from a vocabulary file. It finds across and down slots, builds candidate lists and uses backtracking to fill the grid while enforcing agreement at crossings.

## Solve the included example

From the repository root, with Python 3.10 or later:

```sh
python main.py data/structure0.txt data/words0.txt
```

The example has four slots and ten candidate words. Its solved grid is:

```text
#SIX#
#E##F
#V##I
#E##V
#NINE
```

The CLI also prints elapsed search time, candidate assignments tried and a final status. In the [sample grids](data), `_` marks an open cell and `#` marks a block. Vocabulary files contain one word per line.

## Implementation and tests

| File | Role |
| --- | --- |
| [input_handler.py](input_handler.py) | Reads input and identifies slot coordinates and directions |
| [solver.py](solver.py) | Orders candidates and searches for a consistent fill |
| [constraints.py](constraints.py) | Provides domain and crossing constraints for testing and reuse |
| [main.py](main.py) | Accepts input paths and formats the result |

Run `python -m unittest test_constraints` for the constraint tests. The [project report](report.pdf) and [team members](team_members.md) accompany the implementation.
