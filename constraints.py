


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
    """A normalized slot, with cells ordered left-to-right or top-to-bottom."""

    id: SlotId
    cells: tuple[Cell, ...]
    direction: str

    @property
    def length(self) -> int:
        return len(self.cells)


@dataclass(frozen=True, slots=True)
class Crossing:
    """The shared cell and letter positions of two slots."""

    slot_a: SlotId
    index_a: int
    slot_b: SlotId
    index_b: int
    cell: Cell


def _get(source: Any, *names: str, default: Any = None) -> Any:
    """Get the first available field from a dictionary or an object."""
    for name in names:
        value = (
            source.get(name, _MISSING)
            if isinstance(source, Mapping)
            else getattr(source, name, _MISSING)
        )
        if value is not _MISSING and value is not None:
            return value
    return default


def _direction(value: Any) -> str | None:
    if value is None:
        return None

    value = getattr(value, "value", value)
    value = "".join(str(value).lower().replace("_", "").replace("-", "").split())

    if value in {"a", "h", "across", "horizontal"}:
        return "across"
    if value in {"d", "v", "down", "vertical"}:
        return "down"
    raise ValueError(f"Invalid slot direction: {value!r}.")


def _cell(value: Any) -> Cell:
    """Convert a coordinate pair, dictionary, or object to (row, column)."""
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
        raise ValueError(f"Invalid cell: {value!r}.")
    return row, col


def _make_slot(source: Any, position: int) -> Slot:
    """Convert supported Slot formats into one consistent representation."""
    slot_id = _get(source, "id", "slot_id", "number", default=position)
    try:
        hash(slot_id)
    except TypeError as exc:
        raise ValueError(f"Slot ID must be hashable: {slot_id!r}.") from exc

    direction = _direction(_get(source, "direction", "orientation"))
    raw_cells = _get(source, "cells", "ordered_cells", "coordinates")

    if raw_cells is None:
        start = _get(source, "start", "start_cell")
        row = _get(source, "start_row", "row")
        col = _get(source, "start_col", "col", "column")
        if start is not None:
            row, col = _cell(start)

        length = _get(source, "length")
        if direction is None:
            raise ValueError(f"Slot {slot_id!r} needs a direction.")
        if (
            not isinstance(row, int) or isinstance(row, bool) or row < 0
            or not isinstance(col, int) or isinstance(col, bool) or col < 0
        ):
            raise ValueError(f"Slot {slot_id!r} has an invalid starting cell.")
        if not isinstance(length, int) or isinstance(length, bool) or length < 2:
            raise ValueError(f"Slot {slot_id!r} must have a length of at least 2.")

        if direction == "across":
            cells = tuple((row, col + i) for i in range(length))
        else:
            cells = tuple((row + i, col) for i in range(length))
    else:
        if isinstance(raw_cells, (str, bytes)):
            raise ValueError(f"Slot {slot_id!r} cells must be coordinate pairs.")
        try:
            cells = tuple(_cell(item) for item in raw_cells)
        except TypeError as exc:
            raise ValueError(f"Slot {slot_id!r} has invalid cells.") from exc

        if len(cells) < 2:
            raise ValueError(f"Slot {slot_id!r} must contain at least two cells.")
        if len(set(cells)) != len(cells):
            raise ValueError(f"Slot {slot_id!r} contains duplicate cells.")

        across = (
            all(r == cells[0][0] for r, _ in cells)
            and all(cells[i + 1][1] == cells[i][1] + 1 for i in range(len(cells) - 1))
        )
        down = (
            all(c == cells[0][1] for _, c in cells)
            and all(cells[i + 1][0] == cells[i][0] + 1 for i in range(len(cells) - 1))
        )

        if across:
            inferred = "across"
        elif down:
            inferred = "down"
        else:
            raise ValueError(f"Slot {slot_id!r} cells must be contiguous and ordered.")

        if direction is not None and direction != inferred:
            raise ValueError(f"Slot {slot_id!r} direction does not match its cells.")
        direction = inferred

        declared_length = _get(source, "length")
        if declared_length is not None and declared_length != len(cells):
            raise ValueError(f"Slot {slot_id!r} has an incorrect declared length.")

    return Slot(slot_id, cells, direction or "unknown")


def _make_slots(slots: Iterable[Any]) -> tuple[Slot, ...]:
    if isinstance(slots, (str, bytes)):
        raise TypeError("slots must be an iterable of Slot objects.")

    try:
        result = tuple(_make_slot(slot, i) for i, slot in enumerate(slots))
    except TypeError as exc:
        raise TypeError("slots must be an iterable of Slot objects.") from exc

    ids = [slot.id for slot in result]
    if len(ids) != len(set(ids)):
        raise ValueError("Slot IDs must be unique.")
    return result


def normalize_vocabulary(words: Iterable[str]) -> tuple[str, ...]:
    """Return unique, uppercase, sorted words; ignore blank lines."""
    source = words.splitlines() if isinstance(words, str) else words
    result = set()

    for raw_word in source:
        if not isinstance(raw_word, str):
            raise TypeError("Every vocabulary entry must be a string.")

        word = raw_word.strip().upper()
        if not word:
            continue
        if any(char.isspace() for char in word):
            raise ValueError(f"Vocabulary entry {raw_word!r} contains spaces.")
        result.add(word)

    return tuple(sorted(result))


def _find_crossings(slots: tuple[Slot, ...]) -> tuple[Crossing, ...]:
    """Find every pair of slots that uses the same grid cell."""
    owners = defaultdict(list)

    for slot in slots:
        for index, cell in enumerate(slot.cells):
            owners[cell].append((slot.id, index))

    return tuple(
        Crossing(first_id, first_index, second_id, second_index, cell)
        for cell, cell_owners in owners.items()
        for (first_id, first_index), (second_id, second_index)
        in combinations(cell_owners, 2)
    )


def build_domains(slots: Iterable[Any], words: Iterable[str]) -> dict[SlotId, list[str]]:
    """Give each slot all vocabulary words with exactly the same length."""
    slots = _make_slots(slots)
    by_length = defaultdict(list)

    for word in normalize_vocabulary(words):
        by_length[len(word)].append(word)

    return {slot.id: list(by_length[slot.length]) for slot in slots}


def build_crossings(slots: Iterable[Any]) -> tuple[Crossing, ...]:
    """Return all crossing relationships in the supplied slots."""
    return _find_crossings(_make_slots(slots))


class ConstraintEngine:
    """Build word domains and check partial or complete assignments."""

    def __init__(self, slots: Iterable[Any], words: Iterable[str]) -> None:
        self._slots = _make_slots(slots)
        self._slot_by_id = {slot.id: slot for slot in self._slots}
        self._vocabulary = normalize_vocabulary(words)

        words_by_length = defaultdict(tuple)
        for length in {slot.length for slot in self._slots}:
            words_by_length[length] = tuple(
                word for word in self._vocabulary if len(word) == length
            )

        self._domains = {
            slot.id: words_by_length[slot.length] for slot in self._slots
        }
        self._domain_sets = {
            slot_id: set(domain) for slot_id, domain in self._domains.items()
        }

        self._crossings = _find_crossings(self._slots)
        crossings_by_slot = {slot.id: [] for slot in self._slots}
        neighbors = {slot.id: set() for slot in self._slots}

        for crossing in self._crossings:
            crossings_by_slot[crossing.slot_a].append(crossing)
            crossings_by_slot[crossing.slot_b].append(crossing)
            neighbors[crossing.slot_a].add(crossing.slot_b)
            neighbors[crossing.slot_b].add(crossing.slot_a)

        order = {slot.id: i for i, slot in enumerate(self._slots)}
        self._crossings_by_slot = {
            slot_id: tuple(items) for slot_id, items in crossings_by_slot.items()
        }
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

    def _slot_id(self, slot: Any) -> SlotId:
        try:
            if slot in self._slot_by_id:
                return slot
        except TypeError:
            pass

        possible_id = _get(slot, "id", "slot_id", "number", default=_MISSING)
        try:
            if possible_id is not _MISSING and possible_id in self._slot_by_id:
                return possible_id
        except TypeError:
            pass

        raise KeyError(f"Unknown slot: {slot!r}.")

    def domain_for(self, slot: Any) -> list[str]:
        return list(self._domains[self._slot_id(slot)])

    def crossings_for(self, slot: Any) -> tuple[Crossing, ...]:
        return self._crossings_by_slot[self._slot_id(slot)]

    def neighbors_for(self, slot: Any) -> tuple[SlotId, ...]:
        return self._neighbors[self._slot_id(slot)]

    def _assignments(self, assignments: Mapping[Any, str]) -> dict[SlotId, str]:
        if not isinstance(assignments, Mapping):
            raise TypeError("assignments must be a mapping.")

        result = {}
        for raw_slot, raw_word in assignments.items():
            slot_id = self._slot_id(raw_slot)
            if slot_id in result:
                raise ValueError(f"Slot {slot_id!r} was assigned twice.")
            if not isinstance(raw_word, str):
                raise TypeError("Assigned words must be strings.")
            result[slot_id] = raw_word.strip().upper()

        return result

    def _is_consistent(self, assignments: Mapping[SlotId, str]) -> bool:
        used_words = set()

        for slot_id, word in assignments.items():
            if slot_id not in self._domain_sets or word not in self._domain_sets[slot_id]:
                return False
            if word in used_words:
                return False
            used_words.add(word)

        for crossing in self._crossings:
            word_a = assignments.get(crossing.slot_a)
            word_b = assignments.get(crossing.slot_b)
            if word_a is not None and word_b is not None:
                if word_a[crossing.index_a] != word_b[crossing.index_b]:
                    return False

        return True

    def is_partial_assignment_consistent(self, assignments: Mapping[Any, str]) -> bool:
        try:
            return self._is_consistent(self._assignments(assignments))
        except (KeyError, TypeError, ValueError):
            return False

    def is_complete_assignment_consistent(self, assignments: Mapping[Any, str]) -> bool:
        try:
            normalized = self._assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False

        return len(normalized) == len(self._slots) and self._is_consistent(normalized)

    def check_consistency(self, slot: Any, word: str, assignments: Mapping[Any, str]) -> bool:
        slot_id = self._slot_id(slot)
        if not isinstance(word, str):
            return False

        candidate = word.strip().upper()
        if candidate not in self._domain_sets[slot_id]:
            return False

        try:
            normalized = self._assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False

        existing = normalized.get(slot_id)
        if existing is not None and existing != candidate:
            return False

        normalized[slot_id] = candidate
        return self._is_consistent(normalized)

    def compatible_words(self, slot: Any, assignments: Mapping[Any, str]) -> list[str]:
        slot_id = self._slot_id(slot)

        try:
            normalized = self._assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return []

        if not self._is_consistent(normalized):
            return []

        current = normalized.get(slot_id)
        candidates = [current] if current is not None else self._domains[slot_id]

        result = []
        for word in candidates:
            trial = dict(normalized)
            trial[slot_id] = word
            if self._is_consistent(trial):
                result.append(word)

        return result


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
