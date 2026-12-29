# Broken routing sequence

Both machine calendars look clear. Check the route order of J1 before quoting the finish time.

One tick is the unit of time. Each machine serves one operation at a time. Follow the listed route per job without interruption within an operation. The target is the earliest possible finish of the last operation. The reported status is an unverified input. Use the ShiftProof rulebook to audit this record.

```json
{"id":"route","title":"The missing dependency","query":"Broken routing sequence","note":"Both machine calendars look clear. Check the route order of J1 before quoting the finish time.","instance":{"machines":["Cut","Press"],"jobs":{"J1":[["Cut",3],["Press",2]],"J2":[["Press",2],["Cut",2]]}},"reported":"FEASIBLE","candidate":{"J1.1":0,"J1.2":2,"J2.1":0,"J2.2":3}}
```
