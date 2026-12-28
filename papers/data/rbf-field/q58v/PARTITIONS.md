# Q58 validation · Joint event partitions

Freeze six controlled designs with eight participant pairs each. Use Sunday, 13–20 clasps, shuffled sentences, both voices, positive counts and an actual at-most-one shipment statement per relevant slot. The Sunday morning cases have North and South. The two-shift cases add afternoon at both locations. Every slot already has a named positive report. The remaining reports repeat that directed total and can refer to any indicated slot.

| Design | Occupied slots | Extra reports |
| --- | ---: | --- |
| Triad | 2 | One missing site |
| Quad | 2 | Two missing sites |
| Two shifts, one | 4 | One with unknown site and shift |
| Two shifts, two | 4 | Two with unknown site and shift |
| Crossed | 4 | One morning, one North |
| Specified control | 2 | One North, one South |

The independent reference takes the Cartesian product of allowed anchor choices. Each choice identifies one event partition because all slots are occupied and licensed. Compare that set with the partitions extracted from feasible Q58 trials. The reader sees shuffled lines and a single query. Restore mention order for scoring only. Check the exact forward and reverse claims at every slot, replay and query independence. Count the full set once per block on the first query and the binary relations once on the last.

Give the comparison arm perfect same, distinct and ambiguous labels for every pair. Enumerate all set partitions consistent with those labels, with and without the independently known upper bound on the number of events. Compare missed and extra partitions. Ask whether every extra mention must join an existing event and whether the event count is fixed. These are derived decisions from the allowed sets. The ordinary directional questions go only to the source reader. The six patterns are the experimental units for structural generalization. The eight variants exercise parsing and order.

Input SHA-256 from `q58v_partitions.seal()` is `f8e2650c0adc68f3229e34847d78bee7252b06edfaa7424c5ada7a9a0da6d0e3`. Replay with `python tools/rbf-field/q58v_partitions.py partitions.json` from the repository root.
