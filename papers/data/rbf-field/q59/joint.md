# Q59 · How many records must the reader open?

[Q59 protocol](PLAN.md) · [Solver](../../../../tools/rbf-field/q59_joint.py) · [Tests](../../../../tools/rbf-field/test_q59_joint.py) · [Exact results](joint.json)

**The shortest proof can be cheaper than finding it.** In this finite catalogue every coupled answer has a certificate of at most five records. Even an optimal adaptive policy needs all six on 4,212 of 11,664 bundles.

## What the reader knows

The question asks whether Vian sent exactly three bowls to Petra on Wednesday morning at North. The reader knows the grammar, slot types, count and fixed participants. Three sealed reports each assert an exact total of three in either direction at North, South or an unspecified one of the two. The second report uses passive voice. Three further slots contain the North rule, the South rule and a distractor about lamps in unknown order. Each rule independently limits actual shipments, describes plans or quotes an occurrence limit. Only an actual limit binds.

The 216 report triples and 54 policy decks give 11,664 equally weighted bundles. Each fetch reveals one full sentence and costs one, even for the distractor or a repeated report. The policy sees no unopened contents. This is an exact calculation over a known finite support. The assumptions include a complete manifest and a known grouping of potentially relevant reports. Search across a larger corpus, unlisted missing records, time variation, parsing unfamiliar prose and the CPU cost of building the decision table are outside this measure. The counts are dependent design cells.

## Exactly what the answer certifies

The offline compiler uses the Q58 source ledger to enumerate all feasible joint site assignments. Each report can refer to one occurrence contributing to its directed total. Different sites or directions distinguish occurrences. A shared site with an actual limit forces matching reports together. Without a limit, up to three contributing occurrences can realize all partitions of three matching reports. For each surviving assignment, retain each compatible partition together with each possible truth value for the question. Empty means conflict. A second solver independently enumerates zero to three occurrences per directed site and the three reports’ possible witnesses. Both solvers agreed on every bundle. All positive totals in this fragment can be set to three since the only exact value of interest is three and unrequired totals can be zero.

A partition such as `011` groups reports two and three. Of 11,664 bundles, 1,152 had no assignment, 2,556 admitted one partition and 7,956 admitted several. The question alone was supported 4,518 times, contradicted 1,098 times and unknown 4,896 times, with the same 1,152 conflicts.

- **Pairwise ambiguity.** With a forward report at each site and a third forward report of unspecified site, two actual limits permit `010` or `011`. Perfect pairwise statuses also permit `012`. Across the design, pairwise reconstruction admitted an extra partition on 156 bundles.
- **Claim conditional on grouping.** Use a forward North report, a reverse South report and a reverse report of unspecified site. Let North have a plan and South an actual limit. The reverse at North is unknown. With `011` it can be true or false. With `012` it must be true because the third report must be at North. Combining claim and partition possibilities independently admitted impossible pairs on 384 bundles. This additional control tests what is lost after computing both projections.

## Acquiring a certificate

A target is certified when its full answer is the same under every completion of the unopened slots. A certified “unknown” or a set of several possible partitions is a successful answer. A changing answer requires more evidence or deferral. The oracle scans subsets in increasing size with the complete bundle visible. It reports a lower bound. At a nonterminal observation, the adaptive policy minimizes total future reads over compatible bundles. For each available slot it adds one read per compatible bundle to the sum of the optimal costs after each possible observation. Ties choose the lowest slot index. A second recursion maximizes the number of certified answers separately at each budget and attained the same coverage curve here.

| Target | Mean oracle | Mean adaptive | Mean facts first | At four reads, oracle | At four, adaptive | At four, facts first |
|---|---:|---:|---:|---:|---:|---:|
| Claim verdict | 3.511 | 4.281 | 4.355 | 11,016 | 6,660 | 6,372 |
| Feasible partitions | 3.961 | 4.856 | 4.893 | 11,040 | 4,656 | 4,512 |
| Both answers separately | 4.077 | 4.995 | 5.032 | 9,690 | 3,846 | 3,702 |
| Feasible partition and truth pairs | 4.122 | 5.043 | 5.080 | 9,156 | 3,564 | 3,420 |

All policies stop on certification. An example with three identical forward North reports needs only those reports and an actual North bound. If the first policy card concerns South, discovering that North bound can cost a fifth read. In contrast, seeing two opposite North reports can make looking for a North bound more useful than opening a third report. The extra assumption that the North slot location is already known would change these costs.

When all but one slot were observed, the coupled answer required deferral on 33,696 of 34,992 missing-report masks and 13,068 of 34,992 missing-policy masks. All other answers matched the complete target. Separately, reversing the first report as if it were trustworthy changed 4,008 verdicts and 10,512 partition sets. It excluded 774 of 9,414 previously possible claims by contradiction or conflict. This deliberate intervention tests vulnerability to an incorrect premise. It gives no estimate of a decoder’s error rate.

## Reproduce

From the checkout root, run the following offline. The first command regenerates the measurements. The second verifies the exact receipt, malformed input handling, independent world enumeration, acquisition traces and example minimum certificates using difference sets.

```bash
python -B tools/rbf-field/q59_joint.py
python -B -m unittest discover -s tools/rbf-field -p 'test_q59_joint.py'
```
