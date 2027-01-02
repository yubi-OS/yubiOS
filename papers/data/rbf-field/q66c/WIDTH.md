# OMN-255 · Does a small verb margin justify twenty extra offers?

**No consistent gain.** On the 5,120 Q66c reports the gate bought 65 more correct options than fixed nine but delivered 41 fewer complete facts. In the earlier 3,072-report Q66b panel the same rule added 90 complete deliveries over nine and fell 39 short of wide. Both panels were previously studied. This is a retrospective sensitivity check. The runtime default and historical results stay unchanged.

## First-pass width and final delivery

| Panel | Width | Expanded rows | Slots | Unique keys | Offered | Selected | Passive | Delivered |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q66c | 9 | 0 | 46,080 | 7,985 | 4,677 | 4,027 | 4,019 | 4,027 |
| Q66c | Selective | 1,313 | 72,340 | 11,426 | 4,742 | 3,986 | 3,978 | 3,986 |
| Q66c | 29 | 5,120 | 148,480 | 14,008 | 4,777 | 3,947 | 3,939 | 3,947 |
| Q66b | 9 | 0 | 27,648 | 4,274 | 2,401 | 2,044 | 2,038 | 2,044 |
| Q66b | Selective | 760 | 42,848 | 6,219 | 2,580 | 2,134 | 2,124 | 2,134 |
| Q66b | 29 | 3,072 | 89,088 | 8,870 | 2,826 | 2,173 | 2,163 | 2,173 |

Each comparison shares its quantity decision and its 9-offer prefix. Q66c uses the event switch. Q66b uses the original quantity menu on its separately worded synthetic reports. The latter also changes panel composition and upstream processing, so the difference cannot be attributed to wording alone. Both widths use the same Q65e wide return within each panel. Passive readback is a parallel check. Delivered means all six fields after re-embedding and decoding the selected caption, with no credit for a partial match. Width costs cover first-pass slots and distinct caption keys only. They exclude the fixed return path, reader compute and elapsed time.

The [Q66c budget recount](trial/budget.json) checks out. Narrowing changed 235 facts. It fixed **131** errors (126 verb alone, five sender and recipient) and lost **51** (46 verb alone, three sender and recipient, two both roles and verb). The two counts of 46 measure different things. Widening made the correct answer available on 100 additional rows and recovered 46 of them, plus five wins on existing support. **43** newly supported wins had only a wrong verb at nine.

The gate captured 20 of the 46 newly supported wins. Against nine it fixed 24 facts and broke 65, all 65 on the verb alone. Correct verb deliveries fell from 4,783 to 4,741, roles each rose from 4,632 to 4,635 and polarity fell from 5,119 to 5,117. Count and item stayed at 4,777 and 5,120. Field totals include rows with several errors. On Q66b the gate improved verb and polarity totals by 78 and 53 respectively. It repaired 106 facts and broke 16. Small verb gaps flag both opportunity and displacement risk.

## Decision rule and uncertainty

For the two active captions in zero-based positions 0 and 6, the code verifies that only the predicate changes. With signed offsets relative to the same stored native wide reference, compute

$$
d_i=(s_{i0}-r_i)-(s_{i6}-r_i)=s_{i0}-s_{i6}.
$$

Round the difference to 12 decimal places. For each unordered participant pair, calibrate the lower quartile of absolute differences on the same panel after excluding every menu that shares either name. Use the sorted value at zero-based index $\lfloor (m-1)/4 \rfloor$ among the $m$ eligible rows. Expand only when $|d_i|$ is strictly smaller. The gate takes only the resulting prefix gaps and participant pairs. Gold, wide scores, winner indices and delivery records never enter calibration or routing. Each panel has 64 disjoint-from-target calibration folds whose training sets overlap one another.

For $N$ reports and $K$ expansions, first-pass cost is $9N+20K$. Uniformly choosing $K$ rows without replacement would deliver an expected $D_9+(K/N)(D_{29}-D_9)$ facts by linearity. That yields 4,006.48 on Q66c and 2,075.91 on Q66b at matching slot costs. The selective rule trails that expectation by 20.48 facts on Q66c and leads by 58.09 on Q66b. Distinct key costs can differ.

| Paired delivered difference | Repairs / losses | Change in percentage points | Lower endpoint in points |
| --- | ---: | ---: | ---: |
| Q66c nine minus wide | 131 / 51 | +1.563 | −0.091 |
| Q66c selective minus nine | 24 / 65 | −0.801 | −1.836 |
| Q66c selective minus wide | 66 / 27 | +0.762 | −0.254 |
| Q66b selective minus nine | 106 / 16 | +2.930 | 0.000 |
| Q66b selective minus wide | 82 / 121 | −1.270 | −5.436 |

The original paired routines resample 64 whole dyad blocks 20,000 times, with 80 reports per block and seed 6632491 on Q66c and 48 reports per block and seed 6624342 on Q66b. Endpoints are the historical 0.05/12 quantiles conditional on fixed decisions. We treat floating-point residue below 1e-15 in the Q66b bound as zero. Overlapping calibration sets and reused reports limit these to descriptive checks. They give no prospective acceptance result. A future trial should freeze a predictor of **net** expansion value, accounting for displaced correct predicates as well as newly reachable answers, before obtaining fresh outcomes.

## Reproduce from stored evidence

From the repository root run

```sh
python tools/rbf-field/q66_width_audit.py
python -m pytest -q tools/rbf-field/test_q66_width_audit.py
```

The [audit](../../../../tools/rbf-field/q66_width_audit.py) compares its result to [width-audit.json](width-audit.json) by default. Pass `--write` only to regenerate the receipt. The file records input SHA-256 values, cutoffs and calibration sizes, zero-based expanded report indices, stage totals, field counts and paired changes. For a Q66c index use the last mapping entry of [orders.json](trial/orders.json) to locate the menu, wide position, nine position and row of [direct differences](trial/differences.npz). Check [delivery.json](trial/delivery.json) by the selected key. For the older panel use [vector-rows.json](../q66b/vector-rows.json) columns 7 and 9 (positions 2 and 3), the same row in the original table of [offer differences](../q66b/offer-differences.npz) and [returned.json](../q66b/returned.json) readback index 3 for both widths.
