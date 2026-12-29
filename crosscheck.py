"""Independently enumerate job interleavings for the ShiftProof case files.

Run 'python -B crosscheck.py' from any directory. Each output line is a JSON
record. Invalid candidates are intentional inputs and receive no makespan.
"""

import json
import re
from itertools import combinations
from math import comb
from pathlib import Path


MAX_STEPS = 24
MAX_INTERLEAVINGS = 200_000


def _routes(instance):
    if not isinstance(instance, dict) or set(instance) != {"machines", "jobs"}:
        raise ValueError("expected a fixed-route instance with only machines and jobs")
    machines, jobs = instance["machines"], instance["jobs"]
    if not isinstance(machines, (list, tuple)) or not isinstance(jobs, dict):
        raise ValueError("expected a list of machines and an object of job routes")
    if not machines or not jobs or any(
        not isinstance(s, str) or not s or s.strip() != s or not s.isprintable()
        for s in (*machines, *jobs)
    ):
        raise ValueError("expected nonempty machine and job names")
    if len(set(machines)) != len(machines):
        raise ValueError("duplicate machine")
    routes = []
    for job in sorted(jobs):
        steps = jobs[job]
        if not isinstance(steps, (list, tuple)) or not steps:
            raise ValueError(f"invalid route for {job}")
        route = []
        for pos, pair in enumerate(steps, 1):
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError(f"invalid operation at {job}.{pos}")
            resource, ticks = pair
            if resource not in machines or type(ticks) is not int or ticks < 1:
                raise ValueError(f"invalid resource or duration at {job}.{pos}")
            route.append((f"{job}.{pos}", resource, ticks))
        routes.append(route)
    return routes


def candidate_time(instance, candidate):
    """Use pairwise interval intersection to check the proposed plan."""
    routes = _routes(instance)
    operations = [op for route in routes for op in route]
    if not isinstance(candidate, dict) or set(candidate) != {op[0] for op in operations}:
        return None
    if any(type(t) is not int or t < 0 for t in candidate.values()):
        return None
    end = {name: candidate[name] + ticks for name, _, ticks in operations}
    for route in routes:
        for first, second in zip(route, route[1:]):
            if end[first[0]] > candidate[second[0]]:
                return None
    for (a, ma, _), (b, mb, _) in combinations(operations, 2):
        if ma == mb and max(candidate[a], candidate[b]) < min(end[a], end[b]):
            return None
    return max(end.values())


def solve(instance):
    """Append each next job step to its machine at the earliest legal time.

    Any feasible schedule sorted by operation start time is one interleaving
    of the fixed routes. Break simultaneous starts arbitrarily. They use
    different machines and different jobs. Replaying that sequence, each
    job and machine is ready by its original start, by induction. The replay
    therefore finishes no later. Every replay is feasible, so the minimum
    over all such sequences is exact. Several sequences may yield one plan.
    """
    routes = _routes(instance)
    total, count = 0, 1
    for route in routes:
        total += len(route)
        if total > MAX_STEPS:
            raise ValueError(f"limit of {MAX_STEPS} operations exceeded")
        count *= comb(total, len(route))
        if count > MAX_INTERLEAVINGS:
            raise ValueError(f"limit of {MAX_INTERLEAVINGS} interleavings exceeded")

    cursor = [0] * len(routes)
    available = [0] * len(routes)
    machine_free = dict.fromkeys(instance["machines"], 0)
    starts = {}
    best = None
    visited = 0

    def explore():
        nonlocal best, visited
        if len(starts) == total:
            visited += 1
            finish = max(available)
            if best is None or finish < best[0]:
                best = finish, starts.copy()
            return
        for j, route in enumerate(routes):
            if cursor[j] == len(route):
                continue
            name, resource, ticks = route[cursor[j]]
            job_ready, free = available[j], machine_free[resource]
            starts[name] = max(job_ready, free)
            available[j] = machine_free[resource] = starts[name] + ticks
            cursor[j] += 1
            explore()
            cursor[j] -= 1
            available[j], machine_free[resource] = job_ready, free
            del starts[name]

    explore()
    if visited != count or best is None or candidate_time(instance, best[1]) != best[0]:
        raise RuntimeError("incomplete enumeration or invalid optimal witness")
    return {"optimum": best[0], "schedule": best[1], "interleavings": visited}


def independent(instance) -> int:
    """Return the independently computed minimum makespan."""
    return solve(instance)["optimum"]


def _unique(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise ValueError(f"duplicate JSON key {key!r}")
        values[key] = value
    return values


def audit(path):
    fences = re.findall(r"^```json[ \t]*\n(.*?)^```[ \t]*$",
                        path.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
    if len(fences) != 1:
        raise ValueError(f"{path.name} must contain one JSON fence")
    case = json.loads(fences[0], object_pairs_hook=_unique)
    if case["id"] != path.stem:
        raise ValueError(f"case identifier differs from filename {path.name}")
    result = solve(case["instance"])
    cost = candidate_time(case["instance"], case["candidate"])
    if cost is None:
        verdict = "invalid"
    elif cost < result["optimum"]:
        raise RuntimeError(f"{path.name} beats the computed optimum")
    elif cost == result["optimum"]:
        verdict = "optimal"
    else:
        verdict = "suboptimal"
    return {"id": case["id"], "candidate_makespan": cost, "verdict": verdict, **result}


if __name__ == "__main__":
    root = Path(__file__).resolve().parent / "knowledge"
    files = sorted(p for p in root.glob("*.md") if p.name != "rules.md")
    if not files:
        raise SystemExit("No case files found")
    for file in files:
        print(json.dumps(audit(file), sort_keys=True))
