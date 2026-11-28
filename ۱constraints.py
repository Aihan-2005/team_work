"""Simplified crossword domains and consistency engine.

This module is a drop-in API alternative to the project's constraints.py.
It accepts the project's input_handler.Slot objects as well as dictionaries
and simple Slot objects with explicit cell coordinates.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Hashable

Cell = tuple[int, int]
SlotId = Hashable
_MISSING = object()


@dataclass(frozen=True, slots=True)
class Slot:
    """A slot described by its ID, ordered cells, and direction."""

    id: SlotId
    cells: tuple[Cell, ...]
    direction: str

    @property
    def length(self) -> int:
        return len(self.cells)

    @property
    def start_row(self) -> int:
        return self.cells[0][0]

    @property
    def start_col(self) -> int:
        return self.cells[0][1]


@dataclass(frozen=True, slots=True)
class Crossing:
    """The shared cell and letter positions of two intersecting slots."""

    slot_a: SlotId
    index_a: int
    slot_b: SlotId
    index_b: int
    cell: Cell


@dataclass(frozen=True, slots=True)
class _SlotInfo:
    """Internal, consistent representation of any supported Slot input."""

    id: SlotId
    cells: tuple[Cell, ...]
    direction: str

    @property
    def length(self) -> int:
        return len(self.cells)


def _field(obj: Any, *names: str, default: Any = None) -> Any:
    """Read the first available field from either a dict or an object."""
    for name in names:
        value = obj.get(name, _MISSING) if isinstance(obj, Mapping) else getattr(obj, name, _MISSING)
        if value is not _MISSING and value is not None:
            return value
    return default


def _direction(value: Any) -> str | None:
    if value is None:
        return None

    value = getattr(value, "value", value)
    token = "".join(str(value).strip().lower().replace("_", "").replace("-", "").split())

    if token in {"a", "h", "across", "horizontal"}:
        return "across"
    if token in {"d", "v", "down", "vertical"}:
        return "down"
    raise ValueError(f"Unsupported slot direction {value!r}; use 'across' or 'down'.")


def _cell(value: Any) -> Cell:
    """Convert a cell represented as a pair, mapping, or object to (row, col)."""
    if isinstance(value, Mapping):
        row = value.get("row")
        col = value.get("col", value.get("column"))
    elif isinstance(value, (tuple, list)) and len(value) == 2:
        row, col = value
    else:
        row = getattr(value, "row", None)
        col = getattr(value, "col", getattr(value, "column", None))

    if (
        not isinstance(row, int) or isinstance(row, bool)
        or not isinstance(col, int) or isinstance(col, bool)
        or row < 0 or col < 0
    ):
        raise ValueError(f"Invalid cell {value!r}; expected non-negative integer row and column.")
    return row, col


def _normalise_slot(source: Any, position: int) -> _SlotInfo:
    slot_id = _field(source, "id", "slot_id", "number", default=position)
    try:
        hash(slot_id)
    except TypeError as exc:
        raise ValueError(f"Slot ID must be hashable: {slot_id!r}.") from exc

    direction = _direction(_field(source, "direction", "orientation"))
    raw_cells = _field(source, "cells", "ordered_cells", "coordinates")

    if raw_cells is None:
        start = _field(source, "start", "start_cell")
        if start is not None:
            row, col = _cell(start)
        else:
            row = _field(source, "start_row", "row")
            col = _field(source, "start_col", "col", "column")

        length = _field(source, "length")
        if direction is None:
            raise ValueError(f"Slot {slot_id!r} needs cells or a valid direction.")
        if (
            not isinstance(row, int) or isinstance(row, bool) or row < 0
            or not isinstance(col, int) or isinstance(col, bool) or col < 0
        ):
            raise ValueError(f"Slot {slot_id!r} has an invalid start coordinate.")
        if not isinstance(length, int) or isinstance(length, bool) or length < 2:
            raise ValueError(f"Slot {slot_id!r} length must be an integer of at least 2.")

        if direction == "across":
            cells = tuple((row, col + offset) for offset in range(length))
        else:
            cells = tuple((row + offset, col) for offset in range(length))
    else:
        if isinstance(raw_cells, (str, bytes)):
            raise ValueError(f"Slot {slot_id!r} cells must be coordinate pairs.")
        try:
            cells = tuple(_cell(item) for item in raw_cells)
        except TypeError as exc:
            raise ValueError(f"Slot {slot_id!r} has invalid or non-iterable cells.") from exc

        if len(cells) < 2:
            raise ValueError(
                f"Slot {slot_id!r} has {len(cells)} cell(s); a slot must contain at least two cells."
            )
        if len(set(cells)) != len(cells):
            raise ValueError(f"Slot {slot_id!r} contains a duplicate cell.")

        same_row = all(r == cells[0][0] for r, _ in cells)
        same_col = all(c == cells[0][1] for _, c in cells)
        across = same_row and all(
            cells[i + 1][1] == cells[i][1] + 1 for i in range(len(cells) - 1)
        )
        down = same_col and all(
            cells[i + 1][0] == cells[i][0] + 1 for i in range(len(cells) - 1)
        )

        if across:
            inferred = "across"
        elif down:
            inferred = "down"
        else:
            raise ValueError(
                f"Slot {slot_id!r} cells must be contiguous and ordered "
                "horizontally left-to-right or vertically top-to-bottom."
            )

        if direction is not None and direction != inferred:
            raise ValueError(
                f"Slot {slot_id!r} direction is {direction!r}, "
                f"but its cells are ordered as {inferred!r}."
            )
        direction = inferred

        declared_length = _field(source, "length")
        if declared_length is not None and declared_length != len(cells):
            raise ValueError(
                f"Slot {slot_id!r} declares length {declared_length}, "
                f"but has {len(cells)} cells."
            )

    return _SlotInfo(slot_id, cells, direction or "unknown")


def _normalise_slots(slots: Iterable[Any]) -> tuple[_SlotInfo, ...]:
    if isinstance(slots, (str, bytes)):
        raise TypeError("slots must be an iterable of slot objects, not a string.")
    try:
        items = tuple(slots)
    except TypeError as exc:
        raise TypeError("slots must be an iterable of slot objects.") from exc

    infos = tuple(_normalise_slot(item, index) for index, item in enumerate(items))
    seen: set[SlotId] = set()
    for info in infos:
        if info.id in seen:
            raise ValueError(f"Duplicate slot ID: {info.id!r}.")
        seen.add(info.id)
    return infos


def normalize_vocabulary(words: Iterable[str]) -> tuple[str, ...]:
    """Return unique, sorted uppercase words; reject malformed entries."""
    source = words.splitlines() if isinstance(words, str) else words
    result: set[str] = set()

    for raw in source:
        if not isinstance(raw, str):
            raise TypeError(f"Vocabulary entries must be strings, got {type(raw).__name__}.")
        word = raw.strip().upper()
        if not word:
            continue
        if any(char.isspace() for char in word):
            raise ValueError(f"Vocabulary entry {raw!r} contains internal whitespace.")
        result.add(word)

    return tuple(sorted(result))


def _make_crossings(slots: tuple[_SlotInfo, ...]) -> tuple[Crossing, ...]:
    cells: dict[Cell, list[tuple[SlotId, int]]] = defaultdict(list)
    for slot in slots:
        for index, cell in enumerate(slot.cells):
            cells[cell].append((slot.id, index))

    result = []
    for cell, owners in cells.items():
        for (slot_a, index_a), (slot_b, index_b) in combinations(owners, 2):
            result.append(Crossing(slot_a, index_a, slot_b, index_b, cell))
    return tuple(result)


def build_domains(slots: Iterable[Any], words: Iterable[str]) -> dict[SlotId, list[str]]:
    """Build a length-filtered word list for each slot."""
    infos = _normalise_slots(slots)
    by_length: dict[int, list[str]] = defaultdict(list)
    for word in normalize_vocabulary(words):
        by_length[len(word)].append(word)
    return {slot.id: list(by_length[slot.length]) for slot in infos}


def build_crossings(slots: Iterable[Any]) -> tuple[Crossing, ...]:
    """Find all pairs of slots that share a cell."""
    return _make_crossings(_normalise_slots(slots))


class ConstraintEngine:
    """Create word domains and validate crossword assignments."""

    def __init__(self, slots: Iterable[Any], words: Iterable[str]) -> None:
        self._slots = _normalise_slots(slots)
        self._slot_by_id = {slot.id: slot for slot in self._slots}
        self._vocabulary = normalize_vocabulary(words)
        self._vocabulary_set = set(self._vocabulary)

        by_length: dict[int, tuple[str, ...]] = {}
        for length in {slot.length for slot in self._slots}:
            by_length[length] = tuple(word for word in self._vocabulary if len(word) == length)

        self._domains = {
            slot.id: by_length[slot.length] for slot in self._slots
        }
        self._domain_sets = {
            slot_id: set(domain) for slot_id, domain in self._domains.items()
        }

        self._crossings = _make_crossings(self._slots)
        crossings_by_slot = {slot.id: [] for slot in self._slots}
        neighbors = {slot.id: set() for slot in self._slots}

        for crossing in self._crossings:
            crossings_by_slot[crossing.slot_a].append(crossing)
            crossings_by_slot[crossing.slot_b].append(crossing)
            neighbors[crossing.slot_a].add(crossing.slot_b)
            neighbors[crossing.slot_b].add(crossing.slot_a)

        self._crossings_by_slot = {
            slot_id: tuple(items) for slot_id, items in crossings_by_slot.items()
        }
        order = {slot.id: index for index, slot in enumerate(self._slots)}
        self._neighbors = {
            slot_id: tuple(sorted(items, key=order.get))
            for slot_id, items in neighbors.items()
        }

    @property
    def slot_ids(self) -> tuple[SlotId, ...]:
        return tuple(slot.id for slot in self._slots)

    @property
    def vocabulary(self) -> tuple[str, ...]:
        return self._vocabulary

    @property
    def domains(self) -> dict[SlotId, list[str]]:
        return {slot_id: list(words) for slot_id, words in self._domains.items()}

    @property
    def crossings(self) -> tuple[Crossing, ...]:
        return self._crossings

    def _slot_id(self, slot_or_id: Any) -> SlotId:
        try:
            if slot_or_id in self._slot_by_id:
                return slot_or_id
        except TypeError:
            pass

        possible_id = _field(slot_or_id, "id", "slot_id", "number", default=_MISSING)
        try:
            if possible_id is not _MISSING and possible_id in self._slot_by_id:
                return possible_id
        except TypeError:
            pass
        raise KeyError(f"Unknown slot or slot ID: {slot_or_id!r}.")

    def domain_for(self, slot: Any) -> list[str]:
        return list(self._domains[self._slot_id(slot)])

    def crossings_for(self, slot: Any) -> tuple[Crossing, ...]:
        return self._crossings_by_slot[self._slot_id(slot)]

    def neighbors_for(self, slot: Any) -> tuple[SlotId, ...]:
        return self._neighbors[self._slot_id(slot)]

    def _normalise_assignments(self, assignments: Mapping[Any, str]) -> dict[SlotId, str]:
        if not isinstance(assignments, Mapping):
            raise TypeError("assignments must be a mapping of slot IDs to words.")

        result: dict[SlotId, str] = {}
        for raw_slot, raw_word in assignments.items():
            slot_id = self._slot_id(raw_slot)
            if slot_id in result:
                raise ValueError(f"Slot {slot_id!r} was assigned more than once.")
            if not isinstance(raw_word, str):
                raise TypeError(f"Assigned word for slot {slot_id!r} must be a string.")
            result[slot_id] = raw_word.strip().upper()
        return result

    def _consistent(self, assignments: Mapping[SlotId, str]) -> bool:
        used: set[str] = set()

        for slot_id, word in assignments.items():
            if slot_id not in self._slot_by_id:
                return False
            if word not in self._domain_sets[slot_id] or word in used:
                return False
            used.add(word)

        for crossing in self._crossings:
            word_a = assignments.get(crossing.slot_a)
            word_b = assignments.get(crossing.slot_b)
            if word_a is not None and word_b is not None:
                if word_a[crossing.index_a] != word_b[crossing.index_b]:
                    return False
        return True

    def is_partial_assignment_consistent(self, assignments: Mapping[Any, str]) -> bool:
        try:
            return self._consistent(self._normalise_assignments(assignments))
        except (KeyError, TypeError, ValueError):
            return False

    def is_complete_assignment_consistent(self, assignments: Mapping[Any, str]) -> bool:
        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False
        return len(normalized) == len(self._slots) and self._consistent(normalized)

    def check_consistency(self, slot: Any, word: str, assignments: Mapping[Any, str]) -> bool:
        slot_id = self._slot_id(slot)
        if not isinstance(word, str):
            return False

        candidate = word.strip().upper()
        if candidate not in self._domain_sets[slot_id]:
            return False

        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False

        existing = normalized.get(slot_id)
        if existing is not None and existing != candidate:
            return False
        normalized[slot_id] = candidate
        return self._consistent(normalized)

    def compatible_words(self, slot: Any, assignments: Mapping[Any, str]) -> list[str]:
        slot_id = self._slot_id(slot)
        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return []

        if not self._consistent(normalized):
            return []

        existing = normalized.get(slot_id)
        candidates = [existing] if existing is not None else self._domains[slot_id]
        compatible = []

        for candidate in candidates:
            trial = dict(normalized)
            trial[slot_id] = candidate
            if self._consistent(trial):
                compatible.append(candidate)

        return compatible


__all__ = [
    "Cell",
    "SlotId",
    "Slot",
    "Crossing",
    "ConstraintEngine",
    "normalize_vocabulary",
    "build_domains",
    "build_crossings",
]
