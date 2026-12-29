# Overtime export audit

This export reports an optimum of 13 ticks. Would taking two extra ticks be unavoidable? Check the full order set before authorizing overtime.

One tick is the unit of time. Each machine serves one operation at a time. Follow the listed route per job without interruption within an operation. The target is the earliest possible finish of the last operation. The reported status is an unverified input. Use the ShiftProof rulebook to audit this record.

```json
{"id":"late","title":"The overtime claim","query":"Overtime export audit","note":"This export reports an optimum of 13 ticks. Would taking two extra ticks be unavoidable? Check the full order set before authorizing overtime.","instance":{"machines":["Cut","Press","Pack"],"jobs":{"J1":[["Cut",3],["Press",2],["Pack",2]],"J2":[["Cut",2],["Pack",1],["Press",4]],"J3":[["Press",4],["Pack",3]]}},"reported":"OPTIMAL","candidate":{"J1.1":0,"J1.2":3,"J1.3":5,"J2.1":3,"J2.2":7,"J2.3":9,"J3.1":5,"J3.2":9}}
```
