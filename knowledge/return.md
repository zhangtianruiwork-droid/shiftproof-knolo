# Reentrant milling pass

Job J1 visits the mill twice. A station-level summary might hide the second visit. Audit each operation separately.

One tick is the unit of time. Each machine serves one operation at a time. Follow the listed route per job without interruption within an operation. The target is the earliest possible finish of the last operation. The reported status is an unverified input. Use the ShiftProof rulebook to audit this record.

```json
{"id":"return","title":"Returning to the mill","query":"Reentrant milling pass","note":"Job J1 visits the mill twice. A station-level summary might hide the second visit. Audit each operation separately.","instance":{"machines":["Mill","Coat"],"jobs":{"J1":[["Mill",2],["Coat",3],["Mill",1]],"J2":[["Coat",2],["Mill",3]],"J3":[["Mill",1],["Coat",1]]}},"reported":"FEASIBLE","candidate":{"J1.1":0,"J1.2":2,"J1.3":6,"J2.1":0,"J2.2":3,"J3.1":2,"J3.2":5}}
```
