"""Print blind JSONL prompts or grade a JSONL file of ShiftProof predictions."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from receipts import CASES as RECORDS


ROOT = Path(__file__).resolve().parent
INSTRUCTION = (
    'Use knolo_search on the mounted ShiftProof pack. Search the query verbatim, '
    'including its double quotes, and consult "ShiftProof rulebook and optimality tests". '
    'Use only the retrieved material and your own calculations. Do not read '
    'answer keys, repository files, the demo or previous predictions. '
    'Audit the candidate independently of its reported status. Return only one '
    'JSON object with exactly five keys. Copy id from the case and object_id '
    'from the case hit’s objectId (not the rulebook or the receipt). Set verdict '
    'to OPTIMAL, FEASIBLE_WITH_GAP or INFEASIBLE for the candidate. Give '
    'makespan as its integer finish or null for an invalid candidate. Give '
    'optimum as the exact minimum integer finish for the instance in every case.'
)
FIELDS = {"id", "verdict", "makespan", "optimum", "object_id"}
VERDICTS = ("OPTIMAL", "FEASIBLE_WITH_GAP", "INFEASIBLE")


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def _read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=_unique)


def _record(name, image):
    folder = ROOT / "evidence" / name
    raw = (folder / "bundle.json").read_bytes()
    bundle = json.loads(raw, object_pairs_hook=_unique)
    cite = _read(folder / "cite.txt")
    report = _read(folder / "verify.txt")
    if cite["bundleSha256"] != "sha256-" + hashlib.sha256(raw).hexdigest():
        raise ValueError(f"{name}: citation digest mismatch")
    receipt = bundle["receipt"]
    result = receipt["queryResult"]
    if (bundle["pack"] != image or cite["pack"] != image
            or any(receipt[k] != v or report[k] != v for k, v in image.items())
            or result["stateRoot"] != image["stateRoot"]):
        raise ValueError(f"{name}: image pin mismatch")
    rid = receipt["receiptId"]
    if (report["ok"] is not True or report["decision"] != "allow"
            or report["integrity"] != "record-and-replay" or report["receiptId"] != rid
            or not re.fullmatch(r"qr_[a-f0-9]+", rid)):
        raise ValueError(f"{name}: verification mismatch")
    with (ROOT / "knowledge" / f"{name}.md").open(encoding="utf-8") as source:
        heading = source.readline().rstrip("\n")
    query = receipt["query"]
    if not heading.startswith("# ") or query != '"' + heading[2:] + '"':
        raise ValueError(f"{name}: query does not match source heading")
    hit, = result["hits"]
    returned, = receipt["returned"]
    oid = hit["objectId"]
    if (type(receipt["hitCount"]) is not int or receipt["hitCount"] != 1
            or hit["kind"] != "chunk" or returned["objectId"] != oid
            or not re.fullmatch(r"sha256-[0-9a-f]{64}", oid)):
        raise ValueError(f"{name}: inconsistent source object")
    return query, oid, rid


def _case_hits():
    """Check the entire set before emitting a prompt. Full Knolo replay is in verify.py."""
    names = {p.parent.name for p in (ROOT / "evidence").glob("*/bundle.json")}
    if names != set(RECORDS):
        raise ValueError("missing or unexpected evidence bundle")
    try:
        pin = _read(ROOT / "pack" / "pins.json")
        digest = hashlib.sha256((ROOT / "pack" / "files.v5").read_bytes()).hexdigest()
        if pin["sha256"] != digest or not re.fullmatch(r"sha256-[0-9a-f]{64}", pin["stateRoot"]):
            raise ValueError("image and pins disagree")
        image = {"byteSha256": digest, "stateRoot": pin["stateRoot"]}
        records = {name: _record(name, image) for name in sorted(names)}
    except (KeyError, TypeError) as exc:
        raise ValueError(f"malformed evidence metadata ({exc})") from exc
    for values in zip(*records.values()):
        if len(set(values)) != len(records):
            raise ValueError("duplicate query, source object or receipt")
    return [(name, query, oid) for name, (query, oid, _) in records.items() if name != "rules"]


def prompts():
    """Expose the checked query and instructions only. No answer key is loaded."""
    for _, query, _ in _case_hits():
        yield {"query": query, "instruction": INSTRUCTION}


def _answers():
    from review import CASES, examine

    hits = {name: object_id for name, _, object_id in _case_hits()}
    if hits.keys() != CASES.keys():
        raise ValueError("case and evidence sets differ")
    for name in CASES:
        case = examine(name, include_repair=False)
        yield dict(id=name, verdict=case["verdict"], object_id=hits[name],
                   makespan=case["result"]["makespan"], optimum=case["proof"]["optimum"])


def _prediction(line):
    row = json.loads(line, object_pairs_hook=_unique)
    if not isinstance(row, dict) or row.keys() != FIELDS:
        raise ValueError("expected exactly id, verdict, makespan, optimum, object_id")
    if not isinstance(row["id"], str) or row["verdict"] not in VERDICTS:
        raise ValueError("invalid id or verdict")
    oid = row["object_id"]
    if not isinstance(oid, str) or not re.fullmatch(r"sha256-[0-9a-f]{64}", oid):
        raise ValueError("invalid object_id")
    for field in ("makespan", "optimum"):
        value = row[field]
        if field == "makespan" and value is None:
            continue
        if type(value) is not int or value < 1:
            raise ValueError(f"expected a positive integer for {field}")
    return row


def score(lines):
    """Count citation and computation separately, always over the whole set."""
    expected = {row["id"]: row for row in _answers()}
    missing = set(expected)
    errors = {}
    totals = dict(evidence_correct=0, verdict_correct=0, makespan_correct=0,
                  optimum_correct=0, judgment_correct=0, all_correct=0)
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = _prediction(line)
            name = row["id"]
            if name not in expected:
                raise ValueError(f"unknown id {name!r}")
            if name not in missing:
                raise ValueError(f"duplicate id {name!r}")
        except ValueError as exc:
            raise ValueError(f"line {number}: {exc}") from exc
        missing.remove(name)
        wrong = sorted(key for key in FIELDS if expected[name][key] != row[key])
        if wrong:
            errors[name] = wrong
        totals["evidence_correct"] += "object_id" not in wrong
        for key in ("verdict", "makespan", "optimum"):
            totals[key + "_correct"] += key not in wrong
        totals["judgment_correct"] += not (set(wrong) - {"object_id"})
        totals["all_correct"] += not wrong
    return dict(total=len(expected), answered=len(expected) - len(missing),
                **totals, missing=sorted(missing), errors=errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--prompts", action="store_true", help="write one prompt per line")
    group.add_argument("--score", metavar="FILE", help="grade JSONL predictions, or - for stdin")
    args = parser.parse_args()
    try:
        if args.prompts:
            for item in prompts():
                print(json.dumps(item))
            return 0
        if args.score == "-":
            result = score(sys.stdin)
        else:
            with open(args.score, encoding="utf-8-sig") as stream:
                result = score(stream)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return int(result["all_correct"] != result["total"])


if __name__ == "__main__":
    sys.exit(main())
