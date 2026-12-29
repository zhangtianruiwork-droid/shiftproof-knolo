"""Run the ShiftProof checks from a clean checkout."""
import argparse
from pathlib import Path
import subprocess
import sys


def check_host():
    import receipts as r
    print("\n> Checking the agent host entry point over stdio", flush=True)
    names = ("rules", "clash")
    texts = {key: (r.SOURCE / (key + ".md")).read_text(encoding="utf-8") for key in names}
    pin = r.read(r.ROOT / "pack" / "pins.json")
    hits = r.search(None, texts, pin,
                    command_override=[sys.executable, "-B", "receipts.py", "--serve"])
    for key, (_, hit) in hits.items():
        bundle = r.read(r.ROOT / "evidence" / key / "bundle.json")
        expected = bundle["receipt"]["queryResult"]["hits"][0]["objectId"]
        r.require(hit["objectId"] == expected, f"{key}: wrong object in host smoke test")
    print("Host returned both expected objects from the pinned image.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--math-only", action="store_true",
                        help="Use Python only. Skip Knolo receipt replay and negative controls.")
    args = parser.parse_args()
    steps = [["-m", "unittest", "discover", "-s", "tests", "-v"], ["review.py"]]
    if not args.math_only:
        steps.extend([["receipts.py"], ["negative_controls.py"]])
    for step in steps:
        print("\n> python -B", *step, flush=True)
        subprocess.run([sys.executable, "-B", *step], check=True, cwd=Path(__file__).resolve().parent)
    if not args.math_only:
        subprocess.run(["node", "--test", "tests/demo.test.mjs"], check=True,
                       cwd=Path(__file__).resolve().parent)
        check_host()
    print("PASS (math and display only, Knolo replay skipped)" if args.math_only else
          "PASS (unit tests, two independent solvers, display, Knolo replay and negative controls)")


if __name__ == "__main__":
    main()
