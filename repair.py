"""Find the least disruptive plan among the fastest plans of a small job shop."""
from itertools import combinations_with_replacement, product
from math import comb, prod

from shiftproof import check, MAX_OPERATIONS


def nearest(instance, candidate, horizon):
    """Enumerate all starts finishing by a proven makespan, including idle time.

    For a job, each start equals its duration prefix plus accumulated waiting.
    Waiting is a weakly increasing integer sequence in [0, horizon - job load].
    This gives a bijection even for optimal schedules with deliberate slack.
    Minimize changed assignments, then movement of known starts, then start tuple.
    """
    if type(horizon) is not int or horizon <= 0:
        raise ValueError("expected a positive integer horizon")
    check(instance, candidate)  # validate the model even for an invalid plan
    routes, names, counts = [], [], []
    for job, route in sorted(instance["jobs"].items()):
        elapsed, prefix = 0, []
        for i, (_, duration) in enumerate(route, 1):
            names.append(f"{job}.{i}")
            prefix.append(elapsed)
            elapsed += duration
        slack = horizon - elapsed
        if slack < 0:
            raise ValueError("horizon is shorter than a job")
        counts.append(comb(slack + len(route), len(route)))
        routes.append((prefix, slack))
    if len(names) > MAX_OPERATIONS or prod(counts) > 100_000:
        raise ValueError("repair enumeration too large")
    if (not isinstance(candidate, dict) or not set(candidate) <= set(names)
            or any(type(x) is not int or x < 0 for x in candidate.values())):
        raise ValueError("expected a partial or full map of nonnegative integer starts")

    def choices(prefix, slack):
        for wait in combinations_with_replacement(range(slack + 1), len(prefix)):
            yield tuple(t + w for t, w in zip(prefix, wait))

    best, count = None, 0
    for plan in product(*(choices(*route) for route in routes)):
        flat = tuple(t for starts in plan for t in starts)
        schedule = dict(zip(names, flat))
        result = check(instance, schedule)
        if not result["feasible"]:
            continue
        if result["makespan"] < horizon:
            raise ValueError("horizon exceeds the optimum")
        count += 1
        edits = sum(candidate.get(op) != t for op, t in schedule.items())
        distance = sum(abs(schedule[op] - t) for op, t in candidate.items())
        key = edits, distance, flat
        if best is None or key < best:
            best = key
    if best is None:
        raise ValueError("no feasible plan within horizon")
    edits, distance, starts = best
    return {"schedule": dict(zip(names, starts)), "edits": edits, "displacement": distance,
            "optimal_plans": count, "combinations": prod(counts)}
