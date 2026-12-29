"""Check the recorded case set and render the offline reviewer when requested."""
import argparse
from collections import Counter
import json
from pathlib import Path

import crosscheck
import shiftproof
from repair import nearest

ROOT = Path(__file__).resolve().parent
# Hand-checked expectations. These are checks on the calculations, never solver inputs.
# Input label, candidate time, optimum, first violation (if any).
CASES = {
    "rush":   ("TIME_LIMIT", 9, 5, ""),
    "twin":   ("TIME_LIMIT", 5, 5, ""),
    "clash":  ("OPTIMAL", None, 5, "overlap on Cut"),
    "route":  ("FEASIBLE", None, 5, "precedence J1.1"),
    "return": ("FEASIBLE", 7, 7, ""),
    "orphan": ("OPTIMAL", None, 7, "missing operation J1.3"),
    "batch":  ("OPTIMAL", 11, 11, ""),
    "late":   ("OPTIMAL", 13, 11, ""),
}
LABELS = {"invalid": "INFEASIBLE", "optimal": "OPTIMAL", "suboptimal": "FEASIBLE_WITH_GAP"}


def require(test, message):
    if not test:
        raise ValueError(message)


def load_bound(instance):
    loads = Counter()
    longest = 0
    for route in instance["jobs"].values():
        longest = max(longest, sum(duration for _, duration in route))
        for machine, duration in route:
            loads[machine] += duration
    return max(longest, max(loads.values()))


def examine(name, *, include_repair=True):
    path = ROOT / "knowledge" / (name + ".md")
    other = crosscheck.audit(path)
    fence = chr(96) * 3
    source = path.read_text(encoding="utf-8")
    case = json.loads(source.split(fence + "json")[1].split(fence)[0])
    model = case["instance"]
    check = shiftproof.check(model, case["candidate"])
    proof = shiftproof.exact(model)
    time, optimum = check["makespan"], proof["optimum"]
    label, expected_time, expected_best, issue = CASES[name]
    require((case["reported"], time, optimum) == (label, expected_time, expected_best),
            f"{name}: regression in input or objective")
    require(check["feasible"] == (time is not None) == (not check["errors"]),
            f"{name}: inconsistent validation")
    require((not issue and not check["errors"]) or
            (issue and len(check["errors"]) == 1 and check["errors"][0].startswith(issue)),
            f"{name}: unexpected diagnosis")
    verdict = "INFEASIBLE" if time is None else ("OPTIMAL" if time == optimum else "FEASIBLE_WITH_GAP")
    require((other["candidate_makespan"], other["optimum"], LABELS[other["verdict"]])
            == (time, optimum, verdict), f"{name}: two audits disagree")
    require(crosscheck.candidate_time(model, proof["schedule"]) == optimum and
            shiftproof.check(model, other["schedule"])["makespan"] == optimum,
            f"{name}: invalid witness in cross-validation")
    bound = load_bound(model)
    require(bound <= optimum and (name != "batch" or bound == 10), f"{name}: load bound")
    require(proof["orders"] == proof["acyclic"] + proof["cyclic"], f"{name}: order count")
    repair = None
    if include_repair:
        repair = nearest(model, case["candidate"], optimum)
        require(crosscheck.candidate_time(model, repair["schedule"]) == optimum and
                (repair["edits"] == 0) == (time == optimum), f"{name}: repair mismatch")
    folder = ROOT / "evidence" / name
    receipt = json.loads((folder / "bundle.json").read_bytes())["receipt"]
    report = json.loads((folder / "verify.txt").read_bytes())
    require(receipt["query"] == '"' + case["query"] + '"' and
            source.startswith("# " + case["query"] + "\n") and
            receipt["receiptId"] == report["receiptId"] and report["ok"] is True,
            f"{name}: display metadata mismatch")
    return {**case, "query": receipt["query"], "receipt": receipt["receiptId"],
            "result": check, "proof": proof, "verdict": verdict, "load_bound": bound,
            "repair": repair,
            "gap_ticks": None if time is None else time - optimum, "second_search": other}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Replace results.json and demo.html")
    render = parser.parse_args().render
    data = [examine(name) for name in CASES]
    by_id = {row["id"]: row for row in data}
    for a, b in [("rush", "twin"), ("rush", "clash"), ("rush", "route"),
                 ("return", "orphan"), ("batch", "late")]:
        require(by_id[a]["instance"] == by_id[b]["instance"], f"{a}/{b}: broken comparison")
    for c in data:
        print(f'{c["id"]:7} {c["reported"]:10} -> {c["verdict"]:17} '
              f'finish={str(c["result"]["makespan"]):4} bound={c["load_bound"]} '
              f'opt={c["proof"]["optimum"]}')
    summary = {"verdicts": dict(Counter(c["verdict"] for c in data)),
               "machine_orders": sum(c["proof"]["orders"] for c in data),
               "job_interleavings": sum(c["second_search"]["interleavings"] for c in data)}
    print(json.dumps(summary))
    template = (ROOT / "demo_template.html").read_text(encoding="utf-8")
    marker = "__SHIFT_DATA__"
    require(template.count(marker) == 1, "Expected one data placeholder")
    inline = json.dumps(data, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    outputs = {"results.json": json.dumps({"summary": summary, "cases": data},
                                          indent=2, allow_nan=False) + "\n",
               "demo.html": template.replace(marker, inline)}
    for name, text in outputs.items():
        path = ROOT / name
        encoded = text.encode("utf-8")
        if render:
            path.write_bytes(encoded)
        require(path.read_bytes() == encoded, f"{name} is stale or modified")
    print("Case checks and both derived files agree. Run verify.py for Knolo integrity.")


if __name__ == "__main__":
    main()
