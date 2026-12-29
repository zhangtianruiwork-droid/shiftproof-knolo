# Missing mill operation

An export grouped operations by job and station. It omitted the second mill operation on J1. Is the reported success reliable?

One tick is the unit of time. Each machine serves one operation at a time. Follow the listed route per job without interruption within an operation. The target is the earliest possible finish of the last operation. The reported status is an unverified input. Use the ShiftProof rulebook to audit this record.

```json
{"id":"orphan","title":"The omitted second pass","query":"Missing mill operation","note":"An export grouped operations by job and station. It omitted the second mill operation on J1. Is the reported success reliable?","instance":{"machines":["Mill","Coat"],"jobs":{"J1":[["Mill",2],["Coat",3],["Mill",1]],"J2":[["Coat",2],["Mill",3]],"J3":[["Mill",1],["Coat",1]]}},"reported":"OPTIMAL","candidate":{"J1.1":0,"J1.2":2,"J2.1":0,"J2.2":3,"J3.1":2,"J3.2":5}}
```
