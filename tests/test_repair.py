import unittest

from repair import nearest
from shiftproof import check


class RepairTests(unittest.TestCase):
    model = {"machines": ["Cut", "Press"],
             "jobs": {"J1": [["Cut", 3], ["Press", 2]], "J2": [["Press", 2], ["Cut", 2]]}}

    def test_one_start_changes_everything(self):
        original = {"J1.1": 0, "J1.2": 3, "J2.1": 0, "J2.2": 2}
        repaired = nearest(self.model, original, 5)
        self.assertEqual((repaired["edits"], repaired["displacement"]), (1, 1))
        self.assertEqual(repaired["schedule"], {**original, "J2.2": 3})
        self.assertEqual(repaired["optimal_plans"], 2)
        outcomes = [check(self.model, {**original, "J2.2": t})["makespan"] for t in (2, 3, 4)]
        self.assertEqual(outcomes, [None, 5, 6])

    def test_waiting_is_sometimes_the_best_repair(self):
        model = {"machines": ["a", "b"], "jobs": {"A": [["a", 4]], "B": [["b", 1]]}}
        result = nearest(model, {"B.1": 3}, 4)
        self.assertEqual(result["optimal_plans"], 4)
        self.assertEqual(result["schedule"], {"A.1": 0, "B.1": 3})
        self.assertEqual((result["edits"], result["displacement"]), (1, 0))
        self.assertEqual(nearest(model, {"B.1": 7}, 4)["schedule"]["B.1"], 3)

    def test_reject_incorrect_horizon_and_excessive_search(self):
        for horizon in (True, 4, 6, 10000):
            with self.assertRaises(ValueError):
                nearest(self.model, {}, horizon)
        for starts in ({"J1.1": True}, {"J5.3": 2}, {"J1.2": -1}):
            with self.assertRaises(ValueError):
                nearest(self.model, starts, 5)
