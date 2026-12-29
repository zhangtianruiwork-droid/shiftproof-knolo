"""Independent small-state oracle and counterexamples for schedule auditing."""

from itertools import product
from unittest import TestCase

import crosscheck
import shiftproof


def _first_finish(jobs):
    """Breadth-first search over completed ticks per job, one clock tick per layer.

    A step already in progress must keep its machine. At boundaries a job can
    wait, even if the machine is idle. A layer never needs an all-idle action
    because there are no release dates. Only used for tiny integer durations.
    """
    timelines = [
        [(machine, offset > 0) for machine, length in route for offset in range(length)]
        for route in jobs.values()
    ]
    goal = tuple(map(len, timelines))
    layer = {(0,) * len(goal)}
    seen = set(layer)
    elapsed = 0
    while layer:
        if goal in layer:
            return elapsed
        following = set()
        for state in layer:
            choices = []
            for route, done in zip(timelines, state):
                if done == len(route):
                    choices.append((None,))
                else:
                    machine, continuing = route[done]
                    choices.append((machine,) if continuing else (machine, None))
            for action in product(*choices):
                used = [machine for machine in action if machine is not None]
                if len(used) != len(set(used)):
                    continue
                nxt = tuple(t + (machine is not None) for t, machine in zip(state, action))
                if nxt not in seen:
                    seen.add(nxt)
                    following.add(nxt)
        layer = following
        elapsed += 1
    raise AssertionError("Even serial job execution should be feasible")


class RobustnessTests(TestCase):
    def test_three_job_routes_against_progress_oracle(self):
        # All 2**6 assignments include re-entry, bottlenecks and idle machines.
        for assignment in product("AB", repeat=6):
            with self.subTest(machines=assignment):
                ops = list(zip(assignment, (3, 1, 1, 2, 2, 1)))
                jobs = {"x": ops[:2], "y": ops[2:4], "z": ops[4:]}
                model = {"machines": ["A", "B"], "jobs": jobs}
                expected = _first_finish(jobs)
                first = shiftproof.exact(model)
                second = crosscheck.solve(model)
                self.assertEqual(first["optimum"], expected)
                self.assertEqual(second["optimum"], expected)
                self.assertEqual(second["interleavings"], 90)
                self.assertEqual(crosscheck.candidate_time(model, first["schedule"]), expected)
                self.assertEqual(shiftproof.check(model, second["schedule"])["makespan"], expected)

    def test_touching_and_one_tick_overlap_at_large_times(self):
        boundary = 2**53 + 1
        model = {"machines": ["M"], "jobs": {"A": [["M", boundary]], "B": [["M", 1]]}}
        for offset, finish in ((-1, None), (0, boundary + 1), (1, boundary + 2)):
            plan = {"A.1": 0, "B.1": boundary + offset}
            self.assertEqual(shiftproof.check(model, plan)["makespan"], finish)
            self.assertEqual(crosscheck.candidate_time(model, plan), finish)
        self.assertEqual(shiftproof.exact(model)["optimum"], boundary + 1)
        self.assertEqual(crosscheck.independent(model), boundary + 1)

    def test_reverse_routes_and_reflect_an_optimal_schedule(self):
        jobs = {"a.1": [("M", 2), ("N", 3), ("M", 1)],
                "a": [("N", 2), ("M", 4)], "b": [("N", 1)]}
        model = {"machines": ["M", "N"], "jobs": jobs}
        reverse = {"machines": ["N", "M"], "jobs": {k: v[::-1] for k, v in jobs.items()}}
        proof = shiftproof.exact(model)
        end = proof["optimum"]
        reflected = {}
        for job, steps in jobs.items():
            for i, (_, length) in enumerate(steps):
                start = proof["schedule"][f"{job}.{i + 1}"]
                reflected[f"{job}.{len(steps) - i}"] = end - start - length
        self.assertEqual(shiftproof.check(reverse, reflected)["makespan"], end)
        self.assertEqual(crosscheck.candidate_time(reverse, reflected), end)
        self.assertEqual(crosscheck.independent(reverse), end)
        self.assertEqual(shiftproof.exact(reverse)["acyclic"], proof["acyclic"])

    def test_independent_search_caps_leave_validation_available(self):
        # Nine one-operation jobs on separate machines need only one machine
        # order, but 9! interleavings exceed the second search's budget.
        machines = list("ABCDEFGHI")
        jobs = {m: [(m, 1)] for m in machines}
        model = {"machines": machines, "jobs": jobs}
        witness = shiftproof.exact(model)["schedule"]
        self.assertEqual(crosscheck.candidate_time(model, witness), 1)
        with self.assertRaisesRegex(ValueError, "interleavings"):
            crosscheck.solve(model)
        long_job = {"machines": ["A"], "jobs": {"x": [("A", 1)] * 25}}
        with self.assertRaisesRegex(ValueError, "operations"):
            crosscheck.solve(long_job)
