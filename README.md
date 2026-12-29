# ShiftProof

**Would you release this work order?** The [source](knowledge/clash.md) says `OPTIMAL`. Its [Knolo receipt](evidence/clash/verify.txt) passes. But two jobs both need the only cutter during tick 2.

![Three schedules for one cutter. At start 2 the jobs overlap, at 3 they finish optimally, and at 4 they run one tick late.](preview.svg)

**Try the repair.** [Download the ZIP](https://github.com/zhangtianruiwork-droid/shiftproof-knolo/archive/refs/heads/main.zip), extract it and open [demo.html](demo.html) locally. In case 03, press **+** once to move J2.2 from 2 to 3. The jobs meet at a legal boundary and finish in five ticks. Press **+** again to see the cost of waiting. **Reset** restores the source. The original receipt covers only the retrieved record.

## What this tests

This [Knolo Lane 3](https://github.com/HiveForensics-AI/knolo-core/issues/294) pack gives a local agent eight synthetic schedules on three underlying job shops and one [rulebook](knowledge/rules.md). It grades **which object was cited** separately from **whether the schedule is valid and optimal**. The image contains the inputs. The grader, solutions and interactive exercises live outside it.

- Compare cases **01 and 02**. The same `TIME_LIMIT` status hides a four-tick gap in one plan and an optimum in the other.
- Compare **07 and 08**. The busiest machine needs ten ticks, but no schedule finishes before eleven. Of 32 optimal schedules, even the closest repair to 08 changes six starts.

## Verify locally

Use Python 3.10+ and Node.js 20+. The first command requires the npm registry or a populated cache. All subsequent checks run locally.

```sh
npm ci --ignore-scripts --no-audit --no-fund
python -B verify.py
```

Expect 29 Python tests, 3 JavaScript tests, 9 verified receipts, 4 rejected negative controls and a passing MCP host check. Two exact solvers check each other's witnesses. An additional search includes deliberate idle time to find the least disruptive optimal repair. See [proofs and limits](GUIDE.md) and [all results](results.json). For Python checks alone use `python -B verify.py --math-only`. This skips Knolo replay and JavaScript tests.

## Reproduce the cutter query

[Image](pack/files.v5) · [Pins](pack/pins.json) · [Box export check](pack/publication.json) · [Bundle](evidence/clash/bundle.json) · [Verify output](evidence/clash/verify.txt) · [Cite output](evidence/clash/cite.txt)

```text
sha256     238bb361ab24cb0c98c5594cc400a28559826e7db5a41c7677818a2e162d333b
stateRoot  sha256-57936de7f51b09ca1a205a39bd3ccd05d2d3a0ad0fbfc9c5fef834dd684aeb8b
```

```sh
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify evidence/clash/bundle.json --pack pack/files.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite evidence/clash/bundle.json --pack pack/files.v5
```

## Bring your own agent

Register `python -B /absolute/path/to/receipts.py --serve` as a stdio tool server. Give the agent only Knolo search and one prompt per trial. Keep the checkout and grading data isolated. Use the [evaluation guide](GUIDE.md) for the response format and scoring rules.

```sh
python -B agent_eval.py --prompts
python -B agent_eval.py --score answers.jsonl
```

[Apache-2.0](LICENSE) · Original synthetic data. OpenAI Codex generated the examples, software and documentation and ran the checks under the entrant's direction. Dependencies retain their own licenses.
