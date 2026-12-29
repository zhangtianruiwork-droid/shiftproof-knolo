# Running an agent evaluation

First run `python -B verify.py` as described in the [quick start](README.md). Use a separate process for scoring.

1. Register the local stdio command `python -B /absolute/path/to/receipts.py --serve` with your host. It checks the image pin and policy, then starts Knolo MCP. [box.json](box.json) allows only the nine files in `knowledge/`. Private scopes are empty. Session logs stay in temporary local storage.
2. Run `python -B agent_eval.py --prompts`. Give the agent one JSON line per trial and only the MCP search tool. Keep this checkout, other responses and the reference answers out of its workspace. The host must enforce that isolation.
3. Collect one UTF-8 JSON object per line with `id`, `verdict`, `makespan`, `optimum` and `object_id`. Use the case hit's stable `objectId`. Score with `python -B agent_eval.py --score answers.jsonl`. The scorer accepts stdin via `--score -`.

`evidence_correct` counts matching source IDs. `judgment_correct` requires the verdict and both times. `all_correct` requires both checks, out of eight including omissions. A matching ID alone cannot prove how an agent got its answer. Exit codes are 0 for full credit, 1 for missed answers or errors in reasoning or attribution, and 2 for malformed submissions. The unit tests exercise the rubric with synthetic predictions.

## Reference results

| Case | Reported | Checked candidate | Minimum | What to check |
|---|---|---:|---:|---|
| [01 rush](knowledge/rush.md) | TIME_LIMIT | 9 | 5 | Parallel first steps save four ticks |
| [02 twin](knowledge/twin.md) | TIME_LIMIT | 5 | 5 | Same instance and stop reason, optimal plan |
| [03 clash](knowledge/clash.md) | OPTIMAL | Invalid | 5 | Cut occupied twice at tick 2 |
| [04 route](knowledge/route.md) | FEASIBLE | Invalid | 5 | J1.2 starts before J1.1 ends |
| [05 return](knowledge/return.md) | FEASIBLE | 7 | 7 | A second visit to Mill is legal |
| [06 orphan](knowledge/orphan.md) | OPTIMAL | Invalid | 7 | Missing J1.3 |
| [07 batch](knowledge/batch.md) | OPTIMAL | 11 | 11 | The simple load bound of 10 is unattainable |
| [08 late](knowledge/late.md) | OPTIMAL | 13 | 11 | Same instance as 07 with two avoidable ticks |

`INFEASIBLE` describes the proposed schedule. It has a null makespan. Every instance here has a feasible witness. Inspect both witnesses and all diagnostics in [results.json](results.json).

[One search](shiftproof.py) tests 448 machine order combinations across the eight records. Every feasible schedule induces an acyclic order. For each order, earliest starts along the precedence graph minimize the last finish. [The other](crosscheck.py) tries 1,564 interleavings of job steps. Sorting any valid plan by start time gives one such interleaving. Replaying it as early as possible cannot make any operation later. Each method checks the other's witness. Independent time-slot tests cover 48 two-job and 64 three-job instances.

Scope is fixed routes, unit-capacity machines, no preemption, integer starts from zero, and makespan minimization. No setups, releases or due dates. Exhaustive searches stop above 24 operations, 100,000 machine orders or 200,000 job interleavings, as applicable. The repair search allows up to 100,000 combinations of per-job start sequences. These examples test a narrow reasoning skill. They do not measure industrial solver performance.

## Why earliest starts alone miss the closest repair

The fastest schedule may have idle time. If a four-tick job keeps one machine busy and a single-tick job uses a different machine, that second job can start at 0, 1, 2 or 3. Always starting at 0 would needlessly disrupt an existing start at 3.

[repair.py](repair.py) enumerates every schedule within the proven horizon. For each job, subtract the duration of its preceding operations from each start. What remains is a nondecreasing sequence of cumulative waiting times, bounded by the horizon minus that job's workload. Every such sequence is a possible timing of that job. Combining jobs and rejecting collisions yields every optimal integer plan exactly once.

Among these plans, minimize the number of changed starts, counting a missing assignment as one change. Break ties by total absolute shift of existing starts, then by the start tuple in job and operation order. In case 08, there are 32 optimal schedules. Even the closest changes six starts. [Case 03](knowledge/clash.md) has two optimal plans, and one change suffices.

## Rebuild and replay

[receipts.py](receipts.py) builds from nine allowlisted Markdown files with Box 0.1.2. It runs the Box export check with only the files scope, compares the bytes and saves a [path-free summary](pack/publication.json). MCP 0.2.4 runs over local stdio. Each quoted title must produce one hit whose full excerpt, locator, object ID and image agree with the recorded material. CLI 6.2.11 verifies and cites the original receipts. New sessions have their own receipt IDs and timings.

The four [negative controls](negative_controls.py) change the expected source text, swap in another case's valid bundle, swap its citation and edit the recording duration. The verifier checks the specific failure each time. Additional tests check missing records, duplicate objects and changed pins.

To make **new** evidence in a disposable checkout, run `python -B receipts.py --record`. This performs CLI receipt export for each hit and overwrites the prior evidence. Run `python -B review.py --render` and `python -B verify.py` afterwards. Preserve LF endings and update the published pins if you change the knowledge files. Session-specific MCP configuration and paths stay in temporary local storage. The default verification command leaves the published evidence alone.

The editor in [demo.html](demo.html) checks whole-number starts from 0 through 999. Its local changes never modify the source or any receipt. Only the original cases are graded. Use [shiftproof.py](shiftproof.py) or [crosscheck.py](crosscheck.py) directly for other small models that meet the same assumptions.
