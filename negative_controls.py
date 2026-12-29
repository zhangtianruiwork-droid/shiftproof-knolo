"""Optional offline negative controls for the ShiftProof evidence.

Run with python -B negative_controls.py after npm ci. Only scratch copies
under .local are changed. Both reference cases must pass before any mutation.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
import receipts as r


def expect_rejection(label, reason, check):
    try:
        check()
    except ValueError as error:
        if str(error) != reason:
            raise RuntimeError(f"{label} failed for an unexpected reason: {error}") from error
        print(f"PASS  {label} -> {reason}")
    else:
        raise RuntimeError(f"{label} was incorrectly accepted")


def exercise(work):
    out, pin, sources = r.build(work)
    pack = r.ROOT / "pack"
    r.require(r.read(pack / "pins.json") == pin, "Baseline image pins differ")
    for name in ("files.v5", "policy.json"):
        r.require((out / name).read_bytes() == (pack / name).read_bytes(),
                  f"Baseline {name} differs")

    # A genuine twin receipt is valid on the same image as rush. It still
    # cannot support the rush query. Verify both donors before swapping.
    evidence = work / "copies"
    selected = {case: sources[case] for case in ("rush", "twin")}
    hits = r.search(out, selected, pin)

    def replay(case="rush"):
        r.check_receipt(case, hits[case], out, pack, pin, evidence, record=False)

    for case in selected:
        (evidence / case).mkdir(parents=True)
        for name in ("bundle.json", "verify.txt", "cite.txt"):
            source = r.ROOT / "evidence" / case / name
            (evidence / case / name).write_bytes(source.read_bytes())
        replay(case)

    # Change only the expected text. The same heading must still retrieve
    # the original document before the full-text comparison rejects it.
    original = selected["rush"]
    r.require(original.count('"TIME_LIMIT"') == 1, "Unexpected rush fixture")
    changed = original.replace('"TIME_LIMIT"', '"OPTIMAL"')
    expect_rejection("edited source", "rush: source, locator or full retrieved text differs",
                     lambda: r.search(out, {"rush": changed}, pin))

    for name, label, reason in (
        ("bundle.json", "other case's bundle", "rush: receipt is for a different query"),
        ("cite.txt", "other case's citation", "rush: unexpected cite.txt"),
    ):
        target = evidence / "rush" / name
        saved = target.read_bytes()
        foreign = (evidence / "twin" / name).read_bytes()
        r.require(saved != foreign, f"Identical {name} fixtures")
        target.write_bytes(foreign)
        expect_rejection(label, reason, replay)
        target.write_bytes(saved)

    # Keep the query and image intact. A one-millisecond change to a recorded
    # duration alone must cause the pinned CLI to reject the record digest.
    tampered = evidence / "rush" / "bundle.json"
    obj = r.read(tampered)
    obj["receipt"]["durationMs"] += 1
    r.dump(tampered, obj)
    result = subprocess.run(
        r.command("cli", "receipt", "verify", tampered, "--pack", pack / "files.v5"),
        cwd=r.ROOT, capture_output=True, timeout=60,
    )
    expected = b"knolo: Receipt bundle record digest mismatch."
    r.require(result.returncode == 1 and not result.stdout and result.stderr.strip() == expected,
              f"Expected digest rejection, got exit {result.returncode}, "
              f"stdout {result.stdout!r}, stderr {result.stderr!r}")
    print("PASS  edited duration -> receipt bundle record digest mismatch (CLI exit 1)")


def main():
    r.LOCAL.mkdir(exist_ok=True)
    r.require(r.LOCAL.resolve() == r.LOCAL, "Expected a local scratch directory")
    with tempfile.TemporaryDirectory(prefix="controls-", dir=r.LOCAL) as tmp:
        exercise(Path(tmp))
    print("4/4 negative controls rejected for the expected reasons.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit(f"Negative control failed: {exc}")
