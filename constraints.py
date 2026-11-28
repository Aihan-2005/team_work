"""Domains and consistency checks for the crossword solver."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence

from input_handler import Slot

# crossing = (index in this slot, other slot id, index in other slot)
Crossing = tuple[int, int, int]


class ConstraintEngine:
    def __init__(self, slots: Sequence[Slot], words: Iterable[str]) -> None:
        self.slots = list(slots)
        self.slot_ids = [slot.id for slot in self.slots]
        if len(set(self.slot_ids)) != len(self.slot_ids):
            raise ValueError("Slot IDs must be unique.")

        # Vocabulary: unique, uppercase, no empty lines.
        self.vocabulary = sorted({w.strip().upper() for w in words if w.strip()})

        # Initial domain of each slot: all words with the same length.
        by_length: dict[int, list[str]] = defaultdict(list)
        for word in self.vocabulary:
            by_length[len(word)].append(word)
        self.domains: dict[int, list[str]] = {
            slot.id: list(by_length[slot.length]) for slot in self.slots
        }
        self._domain_sets = {sid: set(d) for sid, d in self.domains.items()}

        # Crossings: for every slot, where it meets other slots.
        owners: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
        for slot in self.slots:
            for index, cell in enumerate(slot.cells):
                owners[cell].append((slot.id, index))

        self.crossings: dict[int, list[Crossing]] = {sid: [] for sid in self.slot_ids}
        for cell_owners in owners.values():
            for sid, index in cell_owners:
                for other_sid, other_index in cell_owners:
                    if other_sid != sid:
                        self.crossings[sid].append((index, other_sid, other_index))

        self.neighbors: dict[int, list[int]] = {
            sid: sorted({other for _, other, _ in items})
            for sid, items in self.crossings.items()
        }

    def copy_domains(self) -> dict[int, list[str]]:
        """Fresh copy of the initial domains (for solvers that modify them)."""
        return {sid: list(words) for sid, words in self.domains.items()}

    def check_consistency(
        self, slot_id: int, word: str, assignments: Mapping[int, str]
    ) -> bool:
        """Can `word` be placed in `slot_id`, given the current assignments?

        Assumes `assignments` is already consistent, so only the new word is
        checked: it must be in the slot's domain, not already used, and match
        the letters of every already-assigned crossing slot.
        """
        if word not in self._domain_sets[slot_id]:
            return False

        for other_id, other_word in assignments.items():
            if other_id != slot_id and other_word == word:
                return False

        for index, other_id, other_index in self.crossings[slot_id]:
            other_word = assignments.get(other_id)
            if other_word is not None and other_word[other_index] != word[index]:
                return False
        return True

    def compatible_words(
        self, slot_id: int, assignments: Mapping[int, str]
    ) -> list[str]:
        """Words from the slot's domain that fit the current assignments."""
        return [
            word
            for word in self.domains[slot_id]
            if self.check_consistency(slot_id, word, assignments)
        ]

    def is_partial_assignment_consistent(self, assignments: Mapping[int, str]) -> bool:
        """Full validation of any partial assignment (useful for tests)."""
        if len(set(assignments.values())) != len(assignments):
            return False
        for slot_id, word in assignments.items():
            if slot_id not in self._domain_sets or word not in self._domain_sets[slot_id]:
                return False
            for index, other_id, other_index in self.crossings[slot_id]:
                other_word = assignments.get(other_id)
                if other_word is not None and other_word[other_index] != word[index]:
                    return False
        return True

    def is_complete_assignment_consistent(self, assignments: Mapping[int, str]) -> bool:
        return len(assignments) == len(self.slots) and self.is_partial_assignment_consistent(
            assignments
        )


__all__ = ["ConstraintEngine"]
