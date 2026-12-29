"""The JSONL interface must reject a broken benchmark before emitting any rows."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import agent_eval as ev


def read(path):
    return json.loads(path.read_bytes())


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ev.ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in ("knowledge", "pack", "evidence"):
            shutil.copytree(ev.ROOT / folder, self.root / folder)
        override = patch.object(ev, "ROOT", self.root)
        override.start()
        self.addCleanup(override.stop)
        self.rush = self.root / "evidence" / "rush"
        self.twin = self.root / "evidence" / "twin"

    def reject(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            next(ev.prompts())
        with self.assertRaisesRegex(ValueError, reason):
            ev.score([])

    def test_missing_last_case_or_rulebook(self):
        for name in ("twin", "rules"):
            with self.subTest(name=name):
                path = self.root / "evidence" / name / "bundle.json"
                original = path.read_bytes()
                path.unlink()
                self.reject("missing or unexpected")
                path.write_bytes(original)

    def test_changed_image(self):
        image = self.root / "pack" / "files.v5"
        image.write_bytes(image.read_bytes() + b"x")
        self.reject("image and pins disagree")

    def test_mismatched_citation(self):
        shutil.copyfile(self.twin / "cite.txt", self.rush / "cite.txt")
        self.reject("citation digest")

    def test_wrong_pin_in_report(self):
        path = self.rush / "verify.txt"
        report = read(path)
        report["stateRoot"] = "sha256-" + "0" * 64
        path.write_bytes(json.dumps(report).encode())
        self.reject("image pin mismatch")

    def test_wrong_case_with_valid_reports(self):
        for filename in ("bundle.json", "verify.txt", "cite.txt"):
            shutil.copyfile(self.twin / filename, self.rush / filename)
        self.reject("source heading")

    def test_duplicate_source_even_if_digest_matches(self):
        path = self.rush / "bundle.json"
        bundle = read(path)
        other = read(self.twin / "bundle.json")["receipt"]
        oid = other["queryResult"]["hits"][0]["objectId"]
        bundle["receipt"]["queryResult"]["hits"][0]["objectId"] = oid
        bundle["receipt"]["returned"][0]["objectId"] = oid
        path.write_bytes(json.dumps(bundle).encode())
        cite = read(self.rush / "cite.txt")
        cite["bundleSha256"] = "sha256-" + hashlib.sha256(path.read_bytes()).hexdigest()
        (self.rush / "cite.txt").write_bytes(json.dumps(cite).encode())
        self.reject("duplicate query, source object or receipt")
