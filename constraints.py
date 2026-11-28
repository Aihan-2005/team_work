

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
    """Read the first available non-None field from a mapping or object."""
    for name in names:
        if isinstance(source, Mapping):
            value = source.get(name, _MISSING)
        else:
            value = getattr(source, name, _MISSING)
        if value is not _MISSING and value is not None:
            return value
    return default


def _normalise_direction(value: Any) -> str | None:
    if value is None:
        return None

    value = getattr(value, "value", value)
    token = str(value).strip().lower().replace("_", "").replace("-", "")
    token = "".join(token.split())

    if token in {"a", "h", "across", "horizontal"}:
        return "across"
    if token in {"d", "v", "down", "vertical"}:
        return "down"
    raise ValueError(
        f"Unsupported slot direction {value!r}; use 'across' or 'down'."
    )


def _normalise_cell(cell: Any) -> Cell:
    """Convert a coordinate pair/object into a validated (row, column)."""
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
    """Accept the project's Slot class and common mapping/object variants."""
    slot_id = _get_field(slot, ("id", "slot_id", "number"), default=position)
    try:
        hash(slot_id)
    except TypeError as exc:
        raise ValueError(f"Slot ID must be hashable: {slot_id!r}.") from exc

    direction = _normalise_direction(
        _get_field(slot, ("direction", "orientation"), default=None)
    )
    raw_cells = _get_field(
        slot, ("cells", "ordered_cells", "coordinates"), default=None
    )

    if raw_cells is not None:
        if isinstance(raw_cells, (str, bytes)):
            raise ValueError(f"Slot {slot_id!r} cells must be coordinate pairs.")
        try:
            cells = tuple(_normalise_cell(cell) for cell in raw_cells)
        except TypeError as exc:
            raise ValueError(
                f"Slot {slot_id!r} has invalid or non-iterable cells."
            ) from exc

        if len(cells) < 2:
            raise ValueError(
                f"Slot {slot_id!r} has {len(cells)} cell(s); a slot must contain at least two cells."
            )
        if len(set(cells)) != len(cells):
            raise ValueError(f"Slot {slot_id!r} contains a duplicate cell.")

        same_row = all(row == cells[0][0] for row, _ in cells)
        same_col = all(col == cells[0][1] for _, col in cells)
        across_ordered = same_row and all(
            cells[i + 1][1] == cells[i][1] + 1
            for i in range(len(cells) - 1)
        )
        down_ordered = same_col and all(
            cells[i + 1][0] == cells[i][0] + 1
            for i in range(len(cells) - 1)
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
            raise ValueError(f"Slot {slot_id!r} needs cells or a valid direction.")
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
    """Normalize a vocabulary to unique, uppercase, sorted words.

    Empty lines are ignored. Internal whitespace is rejected because a single
    crossword entry must be one contiguous word.
    """
    raw_words: Iterable[str] = words.splitlines() if isinstance(words, str) else words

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
    """Build all pairwise constraints for slots sharing a cell."""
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


def build_domains(
    slots: Iterable[Any], words: Iterable[str]
) -> dict[SlotId, list[str]]:
    """Return each slot's candidate words, filtered by exact word length."""
    infos = _normalise_slots(slots)
    vocabulary = normalize_vocabulary(words)
    words_by_length: dict[int, list[str]] = defaultdict(list)
    for word in vocabulary:
        words_by_length[len(word)].append(word)
    return {info.id: list(words_by_length[info.length]) for info in infos}


def build_crossings(slots: Iterable[Any]) -> tuple[Crossing, ...]:
    """Return the crossing constraints between all supplied slots."""
    return _make_crossings(_normalise_slots(slots))


class ConstraintEngine:
    """Build domains and validate partial/complete crossword assignments.

    Assignment dictionaries map a slot ID (or a Slot object) to a word.
    Candidate words are normalized to uppercase before validation.
    A valid assignment must satisfy all of these conditions:

    * every assigned word belongs to the supplied vocabulary;
    * its length equals the corresponding slot length;
    * no word is used more than once;
    * letters agree at every crossing between assigned slots.
    """

    def __init__(self, slots: Iterable[Any], words: Iterable[str]) -> None:
        self._slots = _normalise_slots(slots)
        self._slot_by_id = {info.id: info for info in self._slots}
        self._vocabulary = normalize_vocabulary(words)
        self._vocabulary_set = frozenset(self._vocabulary)

        words_by_length: dict[int, tuple[str, ...]] = {}
        for length in {info.length for info in self._slots}:
            words_by_length[length] = tuple(
                word for word in self._vocabulary if len(word) == length
            )
        self._domains: dict[SlotId, tuple[str, ...]] = {
            info.id: words_by_length[info.length] for info in self._slots
        }
        # Used by constant-time candidate membership checks in check_consistency.
        self._domain_sets: dict[SlotId, frozenset[str]] = {
            slot_id: frozenset(domain) for slot_id, domain in self._domains.items()
        }

        self._crossings = _make_crossings(self._slots)
        crossings_by_slot: dict[SlotId, list[Crossing]] = {
            info.id: [] for info in self._slots
        }
        neighbors: dict[SlotId, set[SlotId]] = {
            info.id: set() for info in self._slots
        }
        for crossing in self._crossings:
            crossings_by_slot[crossing.slot_a].append(crossing)
            crossings_by_slot[crossing.slot_b].append(crossing)
            neighbors[crossing.slot_a].add(crossing.slot_b)
            neighbors[crossing.slot_b].add(crossing.slot_a)
        self._crossings_by_slot = {
            slot_id: tuple(items) for slot_id, items in crossings_by_slot.items()
        }
        self._slot_order = {info.id: index for index, info in enumerate(self._slots)}
        self._neighbors = {
            slot_id: tuple(sorted(items, key=lambda item: self._slot_order[item]))
            for slot_id, items in neighbors.items()
        }

    @property
    def slot_ids(self) -> tuple[SlotId, ...]:
        return tuple(info.id for info in self._slots)

    @property
    def vocabulary(self) -> tuple[str, ...]:
        return self._vocabulary

    @property
    def domains(self) -> dict[SlotId, list[str]]:
        """A defensive copy; callers cannot mutate the engine's base domains."""
        return {slot_id: list(domain) for slot_id, domain in self._domains.items()}

    @property
    def crossings(self) -> tuple[Crossing, ...]:
        return self._crossings

    def domain_for(self, slot: Any) -> list[str]:
        """Return a copy of the initial domain for one slot."""
        slot_id = self._resolve_slot_id(slot)
        return list(self._domains[slot_id])

    def crossings_for(self, slot: Any) -> tuple[Crossing, ...]:
        """Return all crossing constraints involving ``slot``."""
        slot_id = self._resolve_slot_id(slot)
        return self._crossings_by_slot[slot_id]

    def neighbors_for(self, slot: Any) -> tuple[SlotId, ...]:
        """Return slot IDs that share at least one cell with ``slot``."""
        slot_id = self._resolve_slot_id(slot)
        return self._neighbors[slot_id]

    def _resolve_slot_id(self, slot_or_id: Any) -> SlotId:
        try:
            if slot_or_id in self._slot_by_id:
                return slot_or_id
        except TypeError:
            pass

        possible_id = _get_field(
            slot_or_id, ("id", "slot_id", "number"), default=_MISSING
        )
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
                raise TypeError(
                    f"Assigned word for slot {slot_id!r} must be a string."
                )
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
            if word not in self._vocabulary_set:
                return False
            if word not in self._domain_sets[slot_id]:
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
        """Return whether all currently assigned slots are mutually consistent."""
        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False
        return self._is_normalized_assignment_consistent(normalized)

    def is_complete_assignment_consistent(
        self, assignments: Mapping[Any, str]
    ) -> bool:
        """Return True only when every slot is assigned and the result is valid."""
        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False
        return (
            len(normalized) == len(self._slots)
            and self._is_normalized_assignment_consistent(normalized)
        )

    def check_consistency(
        self, slot: Any, word: str, assignments: Mapping[Any, str]
    ) -> bool:
        """Check whether ``word`` can be assigned to ``slot`` right now.

        Existing assignments are validated as well, so an already-invalid
        partial state cannot accidentally be extended.
        """
        slot_id = self._resolve_slot_id(slot)
        if not isinstance(word, str):
            return False
        candidate = word.strip().upper()
        if candidate not in self._domain_sets[slot_id]:
            return False

        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return False

        current_word = normalized.get(slot_id)
        if current_word is not None and current_word != candidate:
            return False
        normalized[slot_id] = candidate
        return self._is_normalized_assignment_consistent(normalized)

    def compatible_words(
        self, slot: Any, assignments: Mapping[Any, str]
    ) -> list[str]:
        """Return domain values that can extend the supplied partial assignment."""
        slot_id = self._resolve_slot_id(slot)
        try:
            normalized = self._normalise_assignments(assignments)
        except (KeyError, TypeError, ValueError):
            return []
        if not self._is_normalized_assignment_consistent(normalized):
            return []

        current_word = normalized.get(slot_id)
        candidates = self._domains[slot_id]
        if current_word is not None:
            return [current_word] if self._is_candidate_consistent(
                slot_id, current_word, normalized
            ) else []
        return [
            candidate
            for candidate in candidates
            if self._is_candidate_consistent(slot_id, candidate, normalized)
        ]

    def _is_candidate_consistent(
        self,
        slot_id: SlotId,
        candidate: str,
        normalized_assignments: Mapping[SlotId, str],
    ) -> bool:
        if candidate not in self._domain_sets[slot_id]:
            return False
        extended = dict(normalized_assignments)
        current_word = extended.get(slot_id)
        if current_word is not None and current_word != candidate:
            return False
        extended[slot_id] = candidate
        return self._is_normalized_assignment_consistent(extended)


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
