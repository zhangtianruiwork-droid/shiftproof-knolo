"""Exercise the evaluation contract with synthetic predictions, without a model."""

import json
import subprocess
import sys
from unittest import TestCase

import agent_eval as ev


def run(*args, data=""):
    return subprocess.run([sys.executable, "-B", str(ev.ROOT / "agent_eval.py"), *args],
                          input=data, text=True, capture_output=True, timeout=15)


class AgentEvaluationTests(TestCase):
    def setUp(self):
        cases = json.loads((ev.ROOT / "results.json").read_bytes())["cases"]
        self.rows = {}
        for case in cases:
            name = case["id"]
            bundle = ev.ROOT / "evidence" / name / "bundle.json"
            hit = json.loads(bundle.read_bytes())["receipt"]["queryResult"]["hits"][0]
            self.rows[name] = dict(id=name, verdict=case["verdict"], object_id=hit["objectId"],
                                   makespan=case["result"]["makespan"], optimum=case["proof"]["optimum"])

    def test_prompt_interface(self):
        proc = run("--prompts")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        prompts = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(len(prompts), 8)
        self.assertEqual(len({p["query"] for p in prompts}), 8)
        self.assertEqual(len({p["instruction"] for p in prompts}), 1)
        self.assertTrue(all(set(p) == {"query", "instruction"} for p in prompts))
        self.assertFalse(any(r["object_id"] in proc.stdout for r in self.rows.values()))

    def test_full_credit_in_arbitrary_order(self):
        data = "\n".join(map(json.dumps, reversed(self.rows.values())))
        proc = run("--score", "-", data=data)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        counts = json.loads(proc.stdout)
        self.assertEqual(counts["total"], 8)
        for key, value in counts.items():
            if key.endswith("_correct"):
                self.assertEqual(value, 8)
        self.assertEqual(counts["missing"], [])
        self.assertEqual(counts["errors"], {})

    def test_reference_and_reasoning_can_fail_independently(self):
        self.rows["rush"]["object_id"] = self.rows["twin"]["object_id"]
        self.rows["twin"].update(verdict="FEASIBLE_WITH_GAP", optimum=4)
        self.rows["clash"]["makespan"] = 5
        del self.rows["orphan"]
        result = ev.score(map(json.dumps, self.rows.values()))
        self.assertEqual(result["missing"], ["orphan"])
        self.assertEqual(result["answered"], 7)
        self.assertEqual(result["evidence_correct"], 6)
        self.assertEqual(result["judgment_correct"], 5)
        self.assertEqual(result["all_correct"], 4)
        self.assertEqual(result["errors"]["rush"], ["object_id"])
        self.assertEqual(result["errors"]["twin"], ["optimum", "verdict"])
        self.assertEqual(result["errors"]["clash"], ["makespan"])

    def test_empty_input_is_zero(self):
        proc = run("--score", "-")
        self.assertEqual(proc.returncode, 1)
        result = json.loads(proc.stdout)
        self.assertEqual(result["all_correct"], 0)
        self.assertEqual(result["missing"], sorted(self.rows))

    def test_reject_bad_records(self):
        row = self.rows["rush"]
        for update in ({"id": "absent"}, {"id": []}, {"verdict": "FEASIBLE"},
                       {"optimum": False}, {"optimum": None}, {"optimum": 2.5},
                       {"makespan": True}, {"makespan": -1}, {"makespan": 0},
                       {"object_id": "qr_1234"}, {"extra": 42}):
            with self.subTest(update=update), self.assertRaisesRegex(ValueError, "line 1"):
                ev.score([json.dumps(row | update)])
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            ev.score([json.dumps(row)] * 2)
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            ev.score([json.dumps(row)[:-1] + ', "makespan": 1}'])
        proc = run("--score", "-", data="{}")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("line 1", proc.stderr)
