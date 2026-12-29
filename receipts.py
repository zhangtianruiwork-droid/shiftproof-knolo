"""Build and check ShiftProof's nine local Knolo receipts. Python 3.10+, Node 20+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading


ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / ".local"
SOURCE = ROOT / "knowledge"
VERSIONS = {"box": "0.1.2", "cli": "6.2.11", "mcp": "0.2.4"}
CASES = ("batch", "clash", "late", "orphan", "return", "route", "rules", "rush", "twin")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    path.write_bytes((json.dumps(value, indent=2) + "\n").encode("utf-8"))


def command(package, *args):
    folder = ROOT / "node_modules" / "@knolo" / package
    cmd = "knolo" if package == "cli" else "knolo-" + package
    return ["node", str(folder / "bin" / (cmd + ".mjs")), *map(str, args)]


def run(package, *args):
    result = subprocess.run(command(package, *args), cwd=ROOT, capture_output=True, timeout=60)
    if result.returncode:
        detail = (result.stderr or result.stdout).decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Knolo {package} {args[0]} failed: {detail}")
    return result.stdout


def build(work):
    """Only index the declared Markdown files, never a developer's default roots."""
    expected = {f"{case}.md" for case in CASES}
    require(not SOURCE.is_symlink() and {p.name for p in SOURCE.iterdir()} == expected,
            "Unexpected knowledge tree")
    texts = {}
    for case in CASES:
        path = SOURCE / f"{case}.md"
        require(path.is_file() and not path.is_symlink(), f"{case}: expected local Markdown")
        texts[case] = path.read_bytes().decode("utf-8")
        require(texts[case].startswith("# ") and "\r" not in texts[case],
                f"{case}: expected a heading and LF endings")

    config = read(ROOT / "box.json")
    require(config["scopes"] == {
        "files": {"roots": ["./knowledge"]}, "skills": {"roots": []},
        "memory": {"roots": []}, "transcripts": {"roots": []}
    }, "Expected only the local knowledge files scope")
    # Box 0.1.2 resolves relative paths against the process working directory.
    out = work / "out"
    config.update(output=str(out), grokHome=str(work / "empty"))
    config["scopes"]["files"]["roots"] = [str(SOURCE)]
    dump(work / "box.json", config)
    run("box", "build", "--config", work / "box.json")
    index = read(out / "pins.json")
    require(set(index["scopes"]) == {"files"} and not index["skipped"], "Incomplete box build")
    pin = index["scopes"]["files"]
    require(pin["sha256"] == digest(out / "files.v5"), "Box image hash mismatch")
    require(re.fullmatch("sha256-[0-9a-f]{64}", pin["stateRoot"]), "Invalid state root")
    # Omit local timestamps, paths and audit settings from the portable pins.
    return out, {k: pin[k] for k in ("sha256", "stateRoot")}, texts


def check_export(work, out, pin):
    """Run Box's own pre-publication checks. Never ship its absolute paths."""
    target = work / "export"
    report = json.loads(run("box", "export", "--config", work / "box.json",
                            "--out", target, "--license", "Apache-2.0", "--scope", "files"))
    require(report["ok"] is True and report["license"] == "Apache-2.0" and
            report["findings"] == report["overrides"] == report["confirmations"] == [] and
            len(report["images"]) == 1, "Box export requires review")
    image = report["images"][0]
    public = target / "files.v5"
    require(image["scope"] == "files" and image["chunks"] == len(CASES) and
            image["bytes"] == public.stat().st_size and
            all(image[k] == v for k, v in pin.items()) and
            public.read_bytes() == (out / "files.v5").read_bytes(),
            "Unexpected scope, chunk count or image in Box export")
    return {"tool": "@knolo/box@" + VERSIONS["box"], "ok": True, "license": report["license"],
            "scope": image["scope"], "chunks": image["chunks"], "bytes": image["bytes"],
            **pin, "findings": [], "overrides": [], "confirmations": []}


def search(out, texts, pin, *, command_override=None):
    """Start a real MCP stdio session. Keep its complete local audit trail private."""
    cmd = command_override or command("mcp", "--config", out / "knolo-mcp.json")
    hits = {}
    with subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as server:
        timer = threading.Timer(60, server.kill)
        timer.start()

        def rpc(method, params, msg_id=None):
            request = {"jsonrpc": "2.0", "method": method, "params": params}
            if msg_id is not None:
                request["id"] = msg_id
            server.stdin.write(json.dumps(request).encode("utf-8") + b"\n")
            server.stdin.flush()
            if msg_id is None:
                return
            line = server.stdout.readline()
            require(line, f"MCP stopped during {method}")
            msg = json.loads(line)
            require(msg.get("id") == msg_id and "result" in msg, f"MCP protocol error: {msg}")
            result = msg["result"]
            require(not result.get("isError"), f"MCP tool error: {result}")
            return result

        try:
            rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                               "clientInfo": {"name": "shiftproof", "version": "1.0.0"}}, 1)
            rpc("notifications/initialized", {})
            for num, (case, text) in enumerate(texts.items(), 2):
                title = text.splitlines()[0].removeprefix("# ")
                query = f'"{title}"'
                result = rpc("tools/call", {"name": "knolo_search",
                             "arguments": {"query": query, "limit": 3}}, num)
                payload = result.get("structuredContent") or json.loads(result["content"][0]["text"])
                require(len(payload["hits"]) == 1, f"{case}: expected a unique phrase match")
                hit = payload["hits"][0]
                lines = len(text.split("\n"))
                header = f"source: knowledge/{case}.md\nlocator: lines 1-{lines}\n\n"
                require(hit["excerpt"] == header + text.rstrip("\n"),
                        f"{case}: source, locator or full retrieved text differs")
                require(hit["imageId"] == "files" and hit["stateRoot"] == pin["stateRoot"],
                        f"{case}: wrong mount")
                require(re.fullmatch(r"qr_[a-f0-9]+", hit["receiptId"]), f"{case}: bad receipt ID")
                hits[case] = query, hit
        finally:
            try:
                server.stdin.close()
                server.wait(timeout=10)
            finally:
                timer.cancel()
                if server.poll() is None:
                    server.kill()
    require(server.returncode == 0, "MCP server did not exit cleanly")
    return hits


def check_receipt(case, pair, out, pack, pin, evidence, record):
    query, hit = pair
    folder = evidence / case
    bundle = folder / "bundle.json"
    if record:
        folder.mkdir(parents=True)
        run("cli", "receipt", "export", hit["receiptId"], "--config",
            out / "knolo-mcp.json", "--out", bundle)
    saved = read(bundle)
    receipt = saved["receipt"]
    image = {"byteSha256": pin["sha256"], "stateRoot": pin["stateRoot"]}
    require(saved["pack"] == image and saved["policy"] == read(pack / "policy.json"),
            f"{case}: wrong image or policy")
    require(receipt["query"] == query and receipt["hitCount"] == 1,
            f"{case}: receipt is for a different query")
    require(receipt["queryResult"]["hits"][0]["objectId"] == hit["objectId"],
            f"{case}: cited object differs from fresh search")
    # IDs, timestamps and durations vary. Compare only stable search evidence.
    current = read(out / "audit" / (hit["receiptId"] + ".json"))
    for key in ("queryResult", "authorization", "returned", "imageId", "match"):
        require(receipt[key] == current[key], f"{case}: replay mismatch in {key}")
    reports = {}
    for action in ("verify", "cite"):
        raw = run("cli", "receipt", action, bundle, "--pack", pack / "files.v5")
        file = folder / (action + ".txt")
        if record:
            file.write_bytes(raw)
        require(file.read_bytes() == raw, f"{case}: unexpected {action}.txt")
        reports[action] = json.loads(raw)
    verify, cite = reports["verify"], reports["cite"]
    require(verify["ok"] is True and verify["decision"] == "allow"
            and verify["integrity"] == "record-and-replay"
            and verify["receiptId"] == receipt["receiptId"]
            and all(verify[k] == v for k, v in image.items()), f"{case}: verification failed")
    require(cite["pack"] == image and cite["bundleSha256"] == "sha256-" + digest(bundle),
            f"{case}: citation hash mismatch")
    print(f"  {case:7}  source = MCP = receipt, verify + cite OK  {receipt['receiptId']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true",
                      help="Generate and replace the portable pack and recorded evidence.")
    mode.add_argument("--serve", action="store_true",
                      help="Start the checked, read-only Knolo MCP server on stdio.")
    args = parser.parse_args()
    record = args.record
    for name, version in VERSIONS.items():
        metadata = ROOT / "node_modules" / "@knolo" / name / "package.json"
        require(metadata.exists() and read(metadata)["version"] == version,
                f"Expected @knolo/{name}@{version}. Run npm ci first.")
    LOCAL.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="receipts-", dir=LOCAL) as tmp:
        work = Path(tmp)
        out, pin, texts = build(work)
        target = work if record else ROOT
        pack, evidence = target / "pack", target / "evidence"
        if record:
            pack.mkdir()
            dump(pack / "pins.json", pin)
            for name in ("files.v5", "policy.json"):
                shutil.copyfile(out / name, pack / name)
        require(read(pack / "pins.json") == pin, "Rebuilt pins differ from the portable pack")
        for name in ("files.v5", "policy.json"):
            require((pack / name).read_bytes() == (out / name).read_bytes(),
                    f"Rebuild differs from {name}")
        if args.serve:
            # Only MCP frames may be written to stdout. Remove scratch logs on normal exit.
            subprocess.run(command("mcp", "--config", out / "knolo-mcp.json"),
                           cwd=ROOT, check=True)
            return
        report = check_export(work, out, pin)
        if record:
            dump(pack / "publication.json", report)
        require(read(pack / "publication.json") == report, "Box export summary differs")
        print("Box export  Apache-2.0, files only, 9 chunks, zero findings or overrides")
        print("V5 sha256    " + pin["sha256"])
        print("   stateRoot " + pin["stateRoot"])
        hits = search(out, texts, pin)
        for case in CASES:
            check_receipt(case, hits[case], out, pack, pin, evidence, record)
        # The MCP configuration includes local paths. It must never ship.
        files = sorted(f for base in (pack, evidence) for f in base.rglob("*") if f.is_file())
        require(len(files) == 4 + 3 * len(CASES), "Unexpected file in the portable evidence")
        for f in files:
            content = f.read_bytes()
            require(not re.search(rb"[A-Za-z]:[/\\]|/(?:Users|home|tmp|private|var|mnt)/", content)
                    and os.fsencode(ROOT) not in content, f"Local path in {f.name}")
        if record:
            for f in files:
                dest = ROOT / f.relative_to(work)
                dest.parent.mkdir(parents=True, exist_ok=True)
                f.replace(dest)
    print(f"{len(CASES)}/{len(CASES)} search receipts checked. Run the schedule audit separately.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit(f"Receipt check failed: {exc}")
