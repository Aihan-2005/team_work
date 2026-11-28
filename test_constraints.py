import unittest
from dataclasses import dataclass

from constraints import (
    ConstraintEngine,
    Slot,
    build_crossings,
    build_domains,
    normalize_vocabulary,
)


@dataclass(frozen=True)
class LegacyInputHandlerSlot:
    """Shape of the Slot class used by the project's input_handler.py."""
    number: int
    row: int
    col: int
    direction: str
    cells: tuple

    @property
    def length(self):
        return len(self.cells)


class ConstraintEngineTests(unittest.TestCase):
    def setUp(self):
        self.slots = [
            Slot("A", ((0, 0), (0, 1), (0, 2)), "across"),
            Slot("D", ((0, 1), (1, 1), (2, 1)), "down"),
            Slot("I", ((5, 0), (5, 1), (5, 2)), "across"),
        ]
        self.words = ["CAT", "CAR", "APE", "DOG", "BAT", "TREE", "cat", "DOG", ""]
        self.engine = ConstraintEngine(self.slots, self.words)

    def test_vocabulary_is_cleaned_and_sorted(self):
        self.assertEqual(
            normalize_vocabulary([" cat ", "DOG", "", "CAT", "ape"]),
            ("APE", "CAT", "DOG"),
        )

    def test_domains_include_every_word_of_correct_length(self):
        expected = ["APE", "BAT", "CAR", "CAT", "DOG"]
        self.assertEqual(self.engine.domains["A"], expected)
        self.assertEqual(self.engine.domains["D"], expected)
        self.assertEqual(self.engine.domains["I"], expected)
        self.assertEqual(build_domains(self.slots, self.words), self.engine.domains)

    def test_crossing_indices_are_computed_from_cells(self):
        crossings = build_crossings(self.slots)
        self.assertEqual(len(crossings), 1)
        crossing = crossings[0]
        self.assertEqual(
            (crossing.slot_a, crossing.index_a, crossing.slot_b, crossing.index_b, crossing.cell),
            ("A", 1, "D", 0, (0, 1)),
        )

    def test_candidate_with_matching_crossing_is_consistent(self):
        self.assertTrue(self.engine.check_consistency("D", "APE", {"A": "CAT"}))

    def test_candidate_with_conflicting_crossing_is_rejected(self):
        self.assertFalse(self.engine.check_consistency("D", "DOG", {"A": "CAT"}))

    def test_same_word_is_rejected_even_without_a_crossing(self):
        self.assertFalse(self.engine.check_consistency("I", "CAT", {"A": "CAT"}))

    def test_wrong_length_is_rejected(self):
        self.assertFalse(self.engine.check_consistency("A", "TREE", {}))

    def test_word_outside_vocabulary_is_rejected(self):
        self.assertFalse(self.engine.check_consistency("A", "ZZZ", {}))

    def test_partial_assignment_checker_detects_crossing_conflict(self):
        self.assertFalse(self.engine.is_partial_assignment_consistent({"A": "CAT", "D": "DOG"}))
        self.assertTrue(self.engine.is_partial_assignment_consistent({"A": "CAT", "D": "APE"}))

    def test_partial_assignment_checker_detects_non_crossing_duplicate(self):
        self.assertFalse(self.engine.is_partial_assignment_consistent({"A": "CAT", "I": "CAT"}))

    def test_compatible_words_are_sorted_and_filtered(self):
        self.assertEqual(self.engine.compatible_words("D", {"A": "CAT"}), ["APE"])

    def test_slot_dictionary_interface_is_supported(self):
        slots = [
            {"id": "x", "direction": "horizontal", "cells": [(0, 0), (0, 1)]},
            {"id": "y", "direction": "vertical", "start_row": 0, "start_col": 1, "length": 2},
        ]
        engine = ConstraintEngine(slots, ["AB", "AC", "BD"])
        self.assertEqual(engine.slot_ids, ("x", "y"))
        self.assertEqual(len(engine.crossings), 1)
        self.assertTrue(engine.check_consistency("y", "BD", {"x": "AB"}))

    def test_invalid_non_contiguous_slot_is_rejected(self):
        with self.assertRaises(ValueError):
            ConstraintEngine([Slot("bad", ((0, 0), (0, 2)), "across")], ["AB", "AC"])

    def test_duplicate_slot_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            ConstraintEngine(
                [
                    Slot("same", ((0, 0), (0, 1)), "across"),
                    Slot("same", ((1, 0), (1, 1)), "across"),
                ],
                ["AB"],
            )

    def test_input_handler_number_field_is_supported(self):
        legacy = [
            LegacyInputHandlerSlot(0, 0, 0, "A", ((0, 0), (0, 1), (0, 2))),
            LegacyInputHandlerSlot(1, 0, 1, "D", ((0, 1), (1, 1), (2, 1))),
        ]
        engine = ConstraintEngine(legacy, ["CAT", "APE", "DOG"])
        self.assertEqual(engine.slot_ids, (0, 1))
        self.assertTrue(engine.check_consistency(legacy[1], "APE", {0: "CAT"}))
        self.assertEqual(engine.domain_for(legacy[0]), ["APE", "CAT", "DOG"])

    def test_lowercase_candidate_and_assignments_are_normalized(self):
        self.assertTrue(self.engine.check_consistency("D", "ape", {"A": "cat"}))

    def test_existing_inconsistent_assignments_are_rejected(self):
        self.assertFalse(self.engine.check_consistency("I", "BAT", {"A": "CAT", "D": "DOG"}))

    def test_complete_assignment_requires_every_slot(self):
        self.assertFalse(self.engine.is_complete_assignment_consistent({"A": "CAT", "D": "APE"}))
        self.assertTrue(self.engine.is_complete_assignment_consistent({"A": "CAT", "D": "APE", "I": "DOG"}))

    def test_domain_property_returns_a_copy(self):
        domains = self.engine.domains
        domains["A"].clear()
        self.assertEqual(self.engine.domain_for("A"), ["APE", "BAT", "CAR", "CAT", "DOG"])

    def test_neighbors_and_crossings_for_slot(self):
        self.assertEqual(self.engine.neighbors_for("A"), ("D",))
        self.assertEqual(len(self.engine.crossings_for("D")), 1)

    def test_invalid_vocabulary_entry_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_vocabulary(["TWO WORDS"])

    def test_invalid_assignment_returns_false(self):
        self.assertFalse(self.engine.is_partial_assignment_consistent({"unknown": "CAT"}))
        self.assertFalse(self.engine.compatible_words("A", {"unknown": "CAT"}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
