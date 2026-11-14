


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



    slot_a: SlotId
    index_a: int
    slot_b: SlotId
    index_b: int
    cell: Cell


@dataclass(frozen=True, slots=True)
class _SlotInfo:
    id: SlotId
    cells: tuple[Cell, ...]
    direction: str

    @property
    def length(self) -> int:
        return len(self.cells)


def _get_field(source: Any, names: tuple[str, ...], default: Any = None) -> Any:

    for name in names:
        if isinstance(source, Mapping) and name in source:
            return source[name]
        if hasattr(source, name):
            return getattr(source, name)
    return default


def _normalise_direction(value: Any) -> str | None:
    if value is None:
        return None


    value = getattr(value, "value", value)
    token = str(value).strip().lower().replace("_", "").replace("-", "")
    token = token.replace(" ", "")

    if token in {"a", "h", "across", "horizontal"}:
        return "across"
    if token in {"d", "v", "down", "vertical"}:
        return "down"
    raise ValueError(
        f"Unsupported slot direction {value!r}; use 'across' or 'down'."
    )


def _normalise_cell(cell: Any) -> Cell:

    if isinstance(cell, Mapping):
        row = cell.get("row")
        col = cell.get("col", cell.get("column"))
    elif isinstance(cell, (tuple, list)) and len(cell) == 2:
        row, col = cell
    else:
        row = getattr(cell, "row", None)
        col = getattr(cell, "col", getattr(cell, "column", None))

    if (
        not isinstance(row, int)
        or isinstance(row, bool)
        or not isinstance(col, int)
        or isinstance(col, bool)
    ):
        raise ValueError(
            f"Invalid cell {cell!r}; each cell must contain integer row and column."
        )
    if row < 0 or col < 0:
        raise ValueError(f"Cell coordinates must be non-negative: {cell!r}.")
    return row, col


def _normalise_slot(slot: Any, position: int) -> _SlotInfo:

    slot_id = _get_field(slot, ("id", "slot_id"), default=None)
    if slot_id is None:
        slot_id = position

    try:
        hash(slot_id)
    except TypeError as exc:
        raise ValueError(f"Slot ID must be hashable: {slot_id!r}.") from exc

    raw_direction = _get_field(slot, ("direction", "orientation"), default=None)
    direction = _normalise_direction(raw_direction)
    raw_cells = _get_field(slot, ("cells", "ordered_cells", "coordinates"), default=None)

    if raw_cells is not None:
        try:
            cells = tuple(_normalise_cell(cell) for cell in raw_cells)
        except TypeError as exc:
            raise ValueError(f"Slot {slot_id!r} has invalid or non-iterable cells.") from exc

        if len(cells) < 2:
            raise ValueError(
                f"Slot {slot_id!r} has {len(cells)} cell(s); a slot must contain at least two cells."
            )
        if len(set(cells)) != len(cells):
            raise ValueError(f"Slot {slot_id!r} contains a duplicate cell.")

        same_row = all(row == cells[0][0] for row, _ in cells)
        same_col = all(col == cells[0][1] for _, col in cells)
        across_ordered = same_row and all(
            cells[i + 1][1] == cells[i][1] + 1 for i in range(len(cells) - 1)
        )
        down_ordered = same_col and all(
            cells[i + 1][0] == cells[i][0] + 1 for i in range(len(cells) - 1)
        )

        if across_ordered:
            inferred_direction = "across"
        elif down_ordered:
            inferred_direction = "down"
        else:
            raise ValueError(
                f"Slot {slot_id!r} cells must be contiguous and ordered horizontally "
                "left-to-right or vertically top-to-bottom."
            )

        if direction is not None and direction != inferred_direction:
            raise ValueError(
                f"Slot {slot_id!r} direction is {direction!r}, but its cells are "
                f"ordered as {inferred_direction!r}."
            )
        direction = inferred_direction

        declared_length = _get_field(slot, ("length",), default=None)
        if declared_length is not None and declared_length != len(cells):
            raise ValueError(
                f"Slot {slot_id!r} declares length {declared_length}, "
                f"but has {len(cells)} cells."
            )
    else:

        start = _get_field(slot, ("start", "start_cell"), default=None)
        start_row = _get_field(slot, ("start_row", "row"), default=None)
        start_col = _get_field(slot, ("start_col", "col", "column"), default=None)
        if start is not None:
            start_row, start_col = _normalise_cell(start)

        length = _get_field(slot, ("length",), default=None)
        if direction is None:
            raise ValueError(
                f"Slot {slot_id!r} needs cells or a valid direction."
            )
        if (
            not isinstance(start_row, int)
            or isinstance(start_row, bool)
            or not isinstance(start_col, int)
            or isinstance(start_col, bool)
            or start_row < 0
            or start_col < 0
        ):
            raise ValueError(f"Slot {slot_id!r} has an invalid start coordinate.")
        if not isinstance(length, int) or isinstance(length, bool) or length < 2:
            raise ValueError(
                f"Slot {slot_id!r} length must be an integer of at least 2."
            )

        if direction == "across":
            cells = tuple((start_row, start_col + offset) for offset in range(length))
        else:
            cells = tuple((start_row + offset, start_col) for offset in range(length))

    return _SlotInfo(id=slot_id, cells=cells, direction=direction or "unknown")


def _normalise_slots(slots: Iterable[Any]) -> tuple[_SlotInfo, ...]:
    if isinstance(slots, (str, bytes)):
        raise TypeError("slots must be an iterable of slot objects, not a string.")

    try:
        slot_items = tuple(slots)
    except TypeError as exc:
        raise TypeError("slots must be an iterable of slot objects.") from exc

    infos = tuple(_normalise_slot(slot, index) for index, slot in enumerate(slot_items))
    seen_ids: set[SlotId] = set()
    for info in infos:
        if info.id in seen_ids:
            raise ValueError(f"Duplicate slot ID: {info.id!r}.")
        seen_ids.add(info.id)
    return infos


def normalize_vocabulary(words: Iterable[str]) -> tuple[str, ...]:


    if isinstance(words, str):
        raw_words: Iterable[str] = words.splitlines()
    else:
        raw_words = words

    unique_words: set[str] = set()
    for raw_word in raw_words:
        if not isinstance(raw_word, str):
            raise TypeError(
                f"Vocabulary entries must be strings, got {type(raw_word).__name__}."
            )
        word = raw_word.strip().upper()
        if not word:
            continue
        if any(character.isspace() for character in word):
            raise ValueError(
                f"Vocabulary entry {raw_word!r} contains internal whitespace."
            )
        unique_words.add(word)

    return tuple(sorted(unique_words))


def _make_crossings(infos: tuple[_SlotInfo, ...]) -> tuple[Crossing, ...]:

    cell_owners: dict[Cell, list[tuple[SlotId, int]]] = defaultdict(list)
    for info in infos:
        for character_index, cell in enumerate(info.cells):
            cell_owners[cell].append((info.id, character_index))

    crossings: list[Crossing] = []
    for cell, owners in cell_owners.items():
        for (slot_a, index_a), (slot_b, index_b) in combinations(owners, 2):
            crossings.append(
                Crossing(
                    slot_a=slot_a,
                    index_a=index_a,
                    slot_b=slot_b,
                    index_b=index_b,
                    cell=cell,
                )
            )
    return tuple(crossings)


def build_domains(slots: Iterable[Any], words: Iterable[str]) -> dict[SlotId, list[str]]:


    infos = _normalise_slots(slots)
    vocabulary = normalize_vocabulary(words)
    return {
        info.id: [word for word in vocabulary if len(word) == info.length]
        for info in infos
    }


def build_crossings(slots: Iterable[Any]) -> tuple[Crossing, ...]:

    return _make_crossings(_normalise_slots(slots))


class ConstraintEngine:



    def __init__(self, slots: Iterable[Any], words: Iterable[str]) -> None:
        self._slots = _normalise_slots(slots)
        self._slot_by_id = {info.id: info for info in self._slots}
        self._vocabulary = normalize_vocabulary(words)
        self._vocabulary_set = frozenset(self._vocabulary)

        self._domains: dict[SlotId, tuple[str, ...]] = {
            info.id: tuple(
                word for word in self._vocabulary if len(word) == info.length
            )
            for info in self._slots
        }
        self._crossings = _make_crossings(self._slots)

        crossings_by_slot: dict[SlotId, list[Crossing]] = {
            info.id: [] for info in self._slots
        }
        for crossing in self._crossings:
            crossings_by_slot[crossing.slot_a].append(crossing)
            crossings_by_slot[crossing.slot_b].append(crossing)
        self._crossings_by_slot = {
            slot_id: tuple(items) for slot_id, items in crossings_by_slot.items()
        }

    @property
    def slot_ids(self) -> tuple[SlotId, ...]:

        return tuple(info.id for info in self._slots)

    @property
    def vocabulary(self) -> tuple[str, ...]:

        return self._vocabulary

    @property
    def domains(self) -> dict[SlotId, list[str]]:

        return {slot_id: list(domain) for slot_id, domain in self._domains.items()}

    @property
    def crossings(self) -> tuple[Crossing, ...]:

        return self._crossings

    def domain_for(self, slot: Any) -> list[str]:

        slot_id = self._resolve_slot_id(slot)
        return list(self._domains[slot_id])

    def crossings_for(self, slot: Any) -> tuple[Crossing, ...]:

        slot_id = self._resolve_slot_id(slot)
        return self._crossings_by_slot[slot_id]

    def _resolve_slot_id(self, slot_or_id: Any) -> SlotId:

        try:
            if slot_or_id in self._slot_by_id:
                return slot_or_id
        except TypeError:

            pass

        possible_id = _get_field(slot_or_id, ("id", "slot_id"), default=_MISSING)
        if possible_id is not _MISSING:
            try:
                if possible_id in self._slot_by_id:
                    return possible_id
            except TypeError:
                pass

        raise KeyError(f"Unknown slot or slot ID: {slot_or_id!r}.")

    def _normalise_assignments(
        self, assignments: Mapping[Any, str]
    ) -> dict[SlotId, str]:
        if not isinstance(assignments, Mapping):
            raise TypeError("assignments must be a mapping of slot IDs to words.")

        normalized: dict[SlotId, str] = {}
        for raw_slot, raw_word in assignments.items():
            slot_id = self._resolve_slot_id(raw_slot)
            if slot_id in normalized:
                raise ValueError(f"Slot {slot_id!r} was assigned more than once.")
            if not isinstance(raw_word, str):
                raise TypeError(f"Assigned word for slot {slot_id!r} must be a string.")
            normalized[slot_id] = raw_word.strip().upper()
        return normalized

    def _is_normalized_assignment_consistent(
        self, assignments: Mapping[SlotId, str]
    ) -> bool:

        used_words: set[str] = set()


        for slot_id, word in assignments.items():
            info = self._slot_by_id.get(slot_id)
            if info is None:
                return False
            if not word or word not in self._vocabulary_set:
                return False
            if len(word) != info.length:
                return False
            if word in used_words:
                return False
            used_words.add(word)


        for crossing in self._crossings:
            word_a = assignments.get(crossing.slot_a)
            word_b = assignments.get(crossing.slot_b)
            if word_a is None or word_b is None:
                continue
            if word_a[crossing.index_a] != word_b[crossing.index_b]:
                return False

        return True

    def is_partial_assignment_consistent(
        self, assignments: Mapping[Any, str]
    ) -> bool:


        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False
        return self._is_normalized_assignment_consistent(normalized)

    def check_consistency(
        self, slot: Any, word: str, assignments: Mapping[SlotId, str]
    ) -> bool:

 
        slot_id = self._resolve_slot_id(slot)


        if word not in self._domain_sets[slot_id]:
            return False


        current_word = assignments.get(slot_id)
        if current_word is not None and current_word != word:
            return False


        for other_slot_id, other_word in assignments.items():
            if other_slot_id != slot_id and other_word == word:
                return False


        for crossing in self._crossings_by_slot[slot_id]:
            if crossing.slot_a == slot_id:
                other_id, my_index, other_index = (
                    crossing.slot_b, crossing.index_a, crossing.index_b
                )
            else:
                other_id, my_index, other_index = (
                    crossing.slot_a, crossing.index_b, crossing.index_a
                )
            other_word = assignments.get(other_id)
            if other_word is not None and word[my_index] != other_word[other_index]:
                return False

        return True

    def compatible_words(
        self, slot: Any, assignments: Mapping[Any, str]
    ) -> list[str]:

        slot_id = self._resolve_slot_id(slot)
        return [
            candidate
            for candidate in self._domains[slot_id]
            if self.check_consistency(slot_id, candidate, assignments)
        ]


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
