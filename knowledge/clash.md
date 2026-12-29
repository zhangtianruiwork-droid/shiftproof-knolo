# Cutter double booking

A spreadsheet shows a short completion time. Check whether the same cutter was promised to two jobs at once.

One tick is the unit of time. Each machine serves one operation at a time. Follow the listed route per job without interruption within an operation. The target is the earliest possible finish of the last operation. The reported status is an unverified input. Use the ShiftProof rulebook to audit this record.

```json
{"id":"clash","title":"One cutter, two jobs","query":"Cutter double booking","note":"A spreadsheet shows a short completion time. Check whether the same cutter was promised to two jobs at once.","instance":{"machines":["Cut","Press"],"jobs":{"J1":[["Cut",3],["Press",2]],"J2":[["Press",2],["Cut",2]]}},"reported":"OPTIMAL","candidate":{"J1.1":0,"J1.2":3,"J2.1":0,"J2.2":2}}
```
