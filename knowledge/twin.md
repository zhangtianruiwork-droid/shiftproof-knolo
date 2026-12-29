# Twin station handoff

The time limit fired again, this time with a different incumbent. Test whether the handoff at tick 3 leaves a positive optimality gap.

One tick is the unit of time. Each machine serves one operation at a time. Follow the listed route per job without interruption within an operation. The target is the earliest possible finish of the last operation. The reported status is an unverified input. Use the ShiftProof rulebook to audit this record.

```json
{"id":"twin","title":"Same orders, less waiting","query":"Twin station handoff","note":"The time limit fired again, this time with a different incumbent. Test whether the handoff at tick 3 leaves a positive optimality gap.","instance":{"machines":["Cut","Press"],"jobs":{"J1":[["Cut",3],["Press",2]],"J2":[["Press",2],["Cut",2]]}},"reported":"TIME_LIMIT","candidate":{"J1.1":0,"J1.2":3,"J2.1":0,"J2.2":3}}
```
