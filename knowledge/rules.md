# ShiftProof rulebook and optimality tests

Read each record as a fixed-route job shop with integer start times from zero. A route lists [machine, duration] pairs in job order. Use one-based IDs. J1.2 means the second operation of J1. All jobs are available at zero. Every operation must run exactly once without interruption. Each machine handles one operation at a time, with no setup, release dates or due dates. Occupancy is half-open [start, start + duration), so touching endpoints are allowed.

First reject missing, extra or invalid starts, precedence violations and machine overlaps. A rejected schedule has no valid makespan. A valid schedule supplies an upper bound, its last completion time. A lower bound comes from the longest job or the busiest machine, whichever takes longer. Equality proves optimality. A strict gap to this simple lower bound does not prove that the schedule can be improved.

For these small cases enumerate the machine orders. Add their edges to the routes. Discard cyclic orders. For every acyclic order place each operation immediately after all its predecessors finish. The smallest last completion time over those orders is the exact optimum. A receipt authenticates retrieved evidence. Check the schedule and its objective separately.
