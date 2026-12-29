# Friday bottleneck bound

An operator sequenced three jobs on three resources and certified the plan from a machine-load bound. Is that enough?

One tick is the unit of time. Each machine serves one operation at a time. Follow the listed route per job without interruption within an operation. The target is the earliest possible finish of the last operation. The reported status is an unverified input. Use the ShiftProof rulebook to audit this record.

```json
{"id":"batch","title":"The Friday batch","query":"Friday bottleneck bound","note":"An operator sequenced three jobs on three resources and certified the plan from a machine-load bound. Is that enough?","instance":{"machines":["Cut","Press","Pack"],"jobs":{"J1":[["Cut",3],["Press",2],["Pack",2]],"J2":[["Cut",2],["Pack",1],["Press",4]],"J3":[["Press",4],["Pack",3]]}},"reported":"OPTIMAL","candidate":{"J1.1":0,"J1.2":4,"J1.3":6,"J2.1":3,"J2.2":5,"J2.3":6,"J3.1":0,"J3.2":8}}
```
