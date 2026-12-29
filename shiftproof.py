"""Offline checks for fixed-route, nonpreemptive job shops with unit-capacity machines.

Time starts at zero. Operations occupy [start, start + duration). A schedule
maps each job's one-based operation ID (e.g. J1.2) to an integer start time.
The objective is the time at which the last operation finishes.
"""

from collections import deque
from dataclasses import dataclass
from itertools import pairwise, permutations, product
from math import factorial, prod


MAX_OPERATIONS = 24
MAX_ORDERS = 100_000


@dataclass
class _Problem:
    duration: dict[str, int]
    by_machine: dict[str, list[str]]
    precedence: list[tuple[str, str]]


def _name(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip() and value.isprintable()


def _read(instance: dict) -> _Problem:
    # Refuse unmodelled constraints rather than certify a different problem.
    if not isinstance(instance, dict) or set(instance) != {"machines", "jobs"}:
        raise ValueError("instance must have exactly the keys 'machines' and 'jobs'")
    machines, jobs = instance["machines"], instance["jobs"]
    if not isinstance(machines, (list, tuple)) or not machines or not all(map(_name, machines)):
        raise ValueError("machines must be a nonempty list of valid names")
    if len(set(machines)) != len(machines):
        raise ValueError("machine names must be unique")
    if not isinstance(jobs, dict) or not jobs or not all(map(_name, jobs)):
        raise ValueError("jobs must be a nonempty object keyed by valid names")

    problem = _Problem({}, {machine: [] for machine in sorted(machines)}, [])
    for job in sorted(jobs):
        route = jobs[job]
        if not isinstance(route, (list, tuple)) or not route:
            raise ValueError(f"{job}: expected a nonempty route")
        ids = []
        for index, step in enumerate(route, start=1):
            op = f"{job}.{index}"
            if not isinstance(step, (list, tuple)) or len(step) != 2:
                raise ValueError(f"{op}: expected [machine, duration]")
            machine, duration = step
            if not _name(machine) or machine not in problem.by_machine:
                raise ValueError(f"{op}: unknown machine")
            if type(duration) is not int or duration <= 0:
                raise ValueError(f"{op}: duration must be a positive integer")
            problem.duration[op] = duration
            problem.by_machine[machine].append(op)
            ids.append(op)
        problem.precedence.extend(pairwise(ids))
    return problem


def check(instance: dict, schedule: dict) -> dict:
    """Check a witness without running a solver. Invalid instances raise ValueError.

    A bad or incomplete schedule has no makespan. This prevents partial work
    from being compared with a complete schedule as if it were a faster plan.
    """
    problem = _read(instance)
    errors = []
    if not isinstance(schedule, dict):
        return {"feasible": False, "errors": ["schedule must be an object"], "makespan": None}

    finish = {}
    for op, duration in problem.duration.items():
        if op not in schedule:
            errors.append(f"missing operation {op}")
        elif type(schedule[op]) is not int or schedule[op] < 0:
            errors.append(f"start for {op} must be a nonnegative integer")
        else:
            finish[op] = schedule[op] + duration
    for op in sorted(schedule.keys() - problem.duration.keys(), key=repr):
        errors.append(f"unknown operation {op!r}")

    for left, right in problem.precedence:
        if left in finish and right in finish and finish[left] > schedule[right]:
            errors.append(f"precedence {left} ends at {finish[left]} after "
                          f"{right} starts at {schedule[right]}")

    for machine, ids in problem.by_machine.items():
        active = None
        for op in sorted((op for op in ids if op in finish), key=schedule.get):
            if active is not None and schedule[op] < finish[active]:
                errors.append(f"overlap on {machine} at {schedule[op]} between {active} and {op}")
            if active is None or finish[op] > finish[active]:
                active = op

    return {"feasible": not errors, "errors": errors,
            "makespan": None if errors else max(finish.values())}


def _earliest(problem: _Problem, queues: tuple) -> tuple[int, dict] | None:
    """Combine the fixed route arcs and the immediate machine-order arcs."""
    successors = {op: [] for op in problem.duration}
    degree = dict.fromkeys(problem.duration, 0)
    for left, right in problem.precedence:
        successors[left].append(right)
        degree[right] += 1
    for queue in queues:
        for left, right in pairwise(queue):
            if right not in successors[left]:  # consecutive visits to the same machine
                successors[left].append(right)
                degree[right] += 1

    ready = deque(op for op in degree if degree[op] == 0)
    start = dict.fromkeys(degree, 0)
    visited = makespan = 0
    while ready:
        op = ready.popleft()
        visited += 1
        end = start[op] + problem.duration[op]
        makespan = max(makespan, end)
        for nxt in successors[op]:
            start[nxt] = max(start[nxt], end)
            degree[nxt] -= 1
            if degree[nxt] == 0:
                ready.append(nxt)
    if visited != len(start):
        return None
    return makespan, start


def exact(instance: dict) -> dict:
    """Exhaust every combination of machine orders for a tiny instance.

    Positive processing times force a strict order on each machine in any
    feasible plan. A directed cycle would require a start to be later than
    itself. For each acyclic order the longest path to each start is both a
    lower bound and attainable, so extra waiting cannot improve that order.
    Counts include cyclic combinations. Orders are distinct even when two
    orders attain the same objective. Oversized instances raise ValueError.
    """
    problem = _read(instance)
    if len(problem.duration) > MAX_OPERATIONS:
        raise ValueError(f"exact supports at most {MAX_OPERATIONS} operations")
    machines = [ops for ops in problem.by_machine.values() if ops]
    orders = prod(factorial(len(ops)) for ops in machines)
    if orders > MAX_ORDERS:
        raise ValueError(f"exact would require {orders} orders, limit {MAX_ORDERS}")

    best = None
    acyclic = 0
    for queues in product(*(permutations(ops) for ops in machines)):
        result = _earliest(problem, queues)
        if result is not None:
            acyclic += 1
            if best is None or result[0] < best[0]:
                best = result
    if best is None:  # A serial execution in job order always exists.
        raise RuntimeError("no acyclic order found for a valid instance")
    return {"optimum": best[0], "schedule": best[1], "orders": orders,
            "acyclic": acyclic, "cyclic": orders - acyclic}
