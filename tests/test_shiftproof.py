"""Cross-check ShiftProof with direct enumeration of integer timelines."""

from copy import deepcopy
from itertools import product
from unittest import TestCase, main

from shiftproof import check, exact


CROSSING = {
    "machines": ["A", "B"],
    "jobs": {"X": [["A", 2], ["B", 1]], "Y": [["B", 2], ["A", 1]]},
}
TIGHT = {"X.1": 0, "X.2": 2, "Y.1": 0, "Y.2": 2}


def _timeline_oracle(instance):
    """Try start times up to the serial horizon using per-tick occupancy.

    Every feasible order has a compact schedule within this horizon because
    no more than the total processing time is needed along any path.
    """
    operations = [
        (job, i, machine, duration)
        for job, route in instance["jobs"].items()
        for i, (machine, duration) in enumerate(route)
    ]
    horizon = sum(duration for _, _, _, duration in operations)
    best = horizon
    valid_orders = set()
    domains = [range(horizon - duration + 1) for _, _, _, duration in operations]
    for times in product(*domains):
        last_end = {}
        busy = {machine: set() for machine in instance["machines"]}
        for start, (job, _, machine, duration) in zip(times, operations):
            slots = range(start, start + duration)
            if start < last_end.get(job, 0) or not busy[machine].isdisjoint(slots):
                break
            last_end[job] = start + duration
            busy[machine].update(slots)
        else:
            best = min(best, max(last_end.values()))
            order = sorted(range(len(times)), key=lambda k: (operations[k][2], times[k]))
            valid_orders.add(tuple(order))
    return best, len(valid_orders)


class ScheduleTests(TestCase):
    def test_half_open_boundaries_and_waiting(self):
        self.assertEqual(check(CROSSING, TIGHT), {"feasible": True, "errors": [], "makespan": 3})
        later = {op: start + 5 for op, start in TIGHT.items()}
        self.assertEqual(check(CROSSING, later)["makespan"], 8)

    def test_precedence_without_machine_collision(self):
        result = check(CROSSING, {"X.1": 0, "X.2": 1, "Y.1": 2, "Y.2": 4})
        self.assertFalse(result["feasible"])
        self.assertIsNone(result["makespan"])
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("precedence X.1", result["errors"][0])

    def test_machine_collision_without_precedence_break(self):
        result = check(CROSSING, {"X.1": 1, "X.2": 3, "Y.1": 0, "Y.2": 2})
        self.assertFalse(result["feasible"])
        self.assertIsNone(result["makespan"])
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("overlap on A", result["errors"][0])

    def test_nested_intervals_keep_longest_blocker(self):
        tasks = {"machines": ["A"], "jobs": {"X": [["A", 8]], "Y": [["A", 1], ["A", 1]]}}
        result = check(tasks, {"X.1": 0, "Y.1": 0, "Y.2": 5})
        self.assertEqual(len(result["errors"]), 2)
        self.assertTrue(all("X.1" in message for message in result["errors"]))

    def test_partial_spurious_and_invalid_starts(self):
        invalid = [None, [], {}, {"X.1": 0}, {**TIGHT, "Y.3": 5}, {**TIGHT, 2: 0}]
        invalid += [{**TIGHT, "X.1": t} for t in (-1, 0.0, "0", None, False, True, [])]
        for schedule in invalid:
            with self.subTest(schedule=schedule):
                result = check(CROSSING, schedule)
                self.assertFalse(result["feasible"])
                self.assertTrue(result["errors"])
                self.assertIsNone(result["makespan"])


class ExhaustiveTests(TestCase):
    def test_crossing_cycle_and_optimum(self):
        self.assertEqual(exact(CROSSING), {
            "optimum": 3, "schedule": TIGHT, "orders": 4, "acyclic": 3, "cyclic": 1,
        })

    def test_revisit_and_unused_machine(self):
        instance = {"machines": ["A", "B", "spare"],
                    "jobs": {"part": [["A", 2], ["A", 1], ["B", 4], ["A", 2]]}}
        result = exact(instance)
        self.assertEqual(result["orders"], 6)
        self.assertEqual(result["cyclic"], 5)
        self.assertEqual(result["optimum"], 9)
        self.assertEqual(check(instance, result["schedule"])["makespan"], 9)

    def test_ties_are_stable_and_inputs_unchanged(self):
        jobs = {"Y": [["A", 2]], "X": [["A", 1]]}
        case = {"machines": ["A", "B"], "jobs": jobs}
        snapshot = deepcopy(case)
        result = exact(case)
        self.assertEqual(case, snapshot)
        self.assertEqual(result["acyclic"], 2)
        self.assertEqual(result["schedule"], {"X.1": 0, "Y.1": 1})
        reordered = {"machines": ["B", "A"], "jobs": dict(reversed(jobs.items()))}
        self.assertEqual(exact(reordered), result)

    def test_all_two_by_two_routes_against_timeline_oracle(self):
        for route in product("AB", repeat=4):
            for durations in [(1, 1, 1, 1), (1, 2, 2, 1), (2, 1, 1, 3)]:
                with self.subTest(route=route, durations=durations):
                    ops = list(zip(route, durations))
                    case = {"machines": ["A", "B"], "jobs": {"X": ops[:2], "Y": ops[2:]}}
                    expected, count = _timeline_oracle(case)
                    actual = exact(case)
                    self.assertEqual(actual["optimum"], expected)
                    self.assertEqual(actual["acyclic"], count)
                    self.assertEqual(actual["cyclic"] + count, actual["orders"])
                    self.assertEqual(check(case, actual["schedule"])["makespan"], expected)

    def test_invalid_model_is_rejected_by_both_methods(self):
        bad = [None, {}, {**CROSSING, "release": 5}, {**CROSSING, "jobs": {}},
               {**CROSSING, "machines": ["A", "A", "B"]}, {**CROSSING, "machines": []}]
        bad += [{"machines": ["A"], "jobs": {"J": route}}
                for route in ([], [None], [["B", 1]], [["A"]], [["A", 1, 2]],
                              [["A", True]], [["A", 0]], [["A", -1]], [["A", 1.5]])]
        for instance in bad:
            with self.subTest(instance=instance):
                with self.assertRaises(ValueError):
                    exact(instance)
                with self.assertRaises(ValueError):
                    check(instance, TIGHT)

    def test_size_guard_does_not_block_witness_check(self):
        for n, reason in ((9, "orders"), (25, "operations")):
            instance = {"machines": ["A"], "jobs": {"J": [["A", 1]] * n}}
            witness = {f"J.{i+1}": i for i in range(n)}
            self.assertEqual(check(instance, witness)["makespan"], n)
            with self.assertRaisesRegex(ValueError, reason):
                exact(instance)


if __name__ == "__main__":
    main()
