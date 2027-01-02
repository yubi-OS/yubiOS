# Q65e source decisions on the synthetic fallback

[The 400 reports](README.md) exercise source parsing and assertion scope. [The runner](../../../../../tools/rbf-field/q67_source.py) refits the unchanged Q65e source reader on its original 2,416 training records. No complete text matched the generated panel. The reader sees only one text at a time. It returns a list of decisions, all preserved in [reader.json](reader.json). A decision must both assert and supply a frame to enter the event count. Labels enter the scorer after inference.

For each document intersect the multisets of actor, recipient, verb, count, item and negative flag. Duplicate predictions consume distinct matching events. A separate check appends the event day, distinguishing an unresolved relative date from no date. These endpoints cover the stated fields only. Source span identity, warrants, vector selection and delivery require their own tests.

| Measure | Frozen Q65e | Post hoc receipt control |
|---|---:|---:|
| Six-field events matched | 200/300 | 220/300 |
| Omitted events | 100 | 80 |
| Extra six-field assertions | 0 | 0 |
| Exact multiset on reports with asserted targets | 178/260 | 198/260 |
| Exact multiset including empty answers | 318/400 | 338/400 |
| Matches including day | 160/300 | 180/300 |
| Exact reports including day on asserted targets | 138/260 | 158/260 |
| Reports with a false assertion on unlicensed cases | 0/140 | 0/140 |

**The 100 omissions** comprise 38 of 40 coordinated items, 2 of 40 reciprocal transfers and 20 each for new names, new predicates and receipts. Both partial reciprocal answers and both partial coordinated answers involve the second count of 12, outside the original 2–11 inventory. The developer can inspect these cases in rows ending in `09-reciprocal` and `09-coordinated`.

**Zero false assertions has a narrow meaning.** Both arms returned no spans on 20 explicit absences and 20 missing-evidence reports. The remaining 100 unlicensed reports produced deferrals, including both incompatible claims in each conflict. Silence does not identify an explicit absence. Neither arm supplied a day for any of the 20 dated and 20 relative-day events. Only ten relative denials had a separate temporal context pointer. Treating a dated denial as a timeless negative could change its meaning.

**The optional control** fills only an empty trace for a complete positive sentence of the form “Aria received 5 books from Iris.” It requires distinct known people, a known plural item, a supported count and a terminal period. The frame records Iris as the origin and Aria as recipient and retains the verb `receive`. It makes no inference of dispatch. Exactly the 20 receipt documents changed. This rule was designed after inspecting the errors. It demonstrates a coverage gap on these templates and remains outside the default and the vector decoder. In each saved decision, an absent `posthoc` key means the trace was unchanged.

## Replay

The two raw input files from the [public audit](README.md#reproduce) were also retrieved in full. Both Git blob checks and a byte-for-byte comparison of the resulting public receipt passed. Those two corpora remain separate from the synthetic experiment.

The controlled instance below uses the SkylakeX OpenBLAS kernel on compatible hardware. The Haswell and SkylakeX fits produced identical source traces. Their weight hashes differ, so the offline tests compare all decisions, counts and training metadata across profiles. Only the matching profile should be used for the byte comparison.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B -m pytest -q tools/rbf-field/test_q67_source.py tools/rbf-field/test_q67_prose.py
work=$(mktemp -d)
OPENBLAS_CORETYPE=SkylakeX python -B tools/rbf-field/q67_source.py > "$work/reader.json"
cmp "$work/reader.json" papers/data/rbf-field/q67/prose/reader.json
```
