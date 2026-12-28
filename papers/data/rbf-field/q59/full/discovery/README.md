# Q59 · Paid rule discovery

The reader decides when it can stop buying evidence for a **joint** answer. Each compatible grouping of reports travels with its possible claim truth values. Buying noisy titles improved coverage at matched budgets in this controlled journal.

## Run and replay

From the repository root, use the Python environment for the RBF tools.

```sh
PYTHONPATH=tools/rbf-field python -m unittest test_q59d_reader
python tools/rbf-field/q59d_evaluate.py
```

The [evaluation](../../../../../../tools/rbf-field/q59d_evaluate.py) checks the saved fixtures before replacing [results](results.json) and the [example receipt](example-receipt.json). The [generator](../../../../../../tools/rbf-field/q59d_fixture.py) returns separate acquisition and scoring inputs. Its `build()` reproduces the frozen [design](design.json), [title calibration](calibration.json) and [example](example.json). The two digests per split bind the inputs and independently scored keys in generation order.

With `tools/rbf-field` on the Python path, the [runtime](../../../../../../tools/rbf-field/q59d_reader.py) exposes a store interface and a JSON-compatible convenience wrapper.

```python
import json
from q59d_fixture import ROOT
from q59d_reader import discover, replay, verify_proof

bundle = json.loads((ROOT / "example.json").read_text())
answer = discover(bundle, policy="value", budget=102)
assert answer["cost"] == 60 and answer["prediction"] == "unknown"
assert verify_proof(bundle, answer) and replay(bundle, answer)
```

The example admits both truth values under both `001` and `012`. In `001` the first two reports share an occurrence. In `012` they are distinct. The North notice describes plans. A South notice cannot change the answer after five paid retrievals, including one distractor. Four cited sentences suffice.

## Information boundary and costs

* The manifest declares two, three or four positive reports, one notice per site and three distractors in shuffled opaque locations. A trusted external inventory binds the query, address list and body digests. Report serials order mentions after retrieval. Occurrence IDs and labels remain hidden.
* 192 calibration and 384 evaluation bundles use disjoint participants, verbs and target objects. Grammatical templates, titles and distractor object types recur. Each report asserts an exact directed total of three units at North, South or one unresolved site. Repeated mentions may use the same witness. Only a current, asserted occurrence limit can exclude reciprocal events at its site. The test notices comprised 172 current limits, 195 plans, 198 quotations and 203 stale limits.
* Inventory costs 2 credits. Each requested title costs 1. Each attempted body costs 7 plus 3 for verification if returned. The reader reserves the full 10 before a request and stops on failure. These are modeled lookup costs. Training, computation, independent audit and downstream embedding are outside this account.
* The title model uses add-one class-conditional counts times the remaining number of cards of each type. Each estimate uses one title, ignoring dependence among remaining titles. Initial top-class accuracy was 2,392/3,072, including 533/768 correctly located site notices. A title makes no claim about authority or binding status.

## Stopping and priority

At a partial verified history, enumerate every completion of unresolved semantic slots. Each report has six possible site/direction combinations, each notice two possible effects. Deliver only when **every completion yields the same set of grouping–truth pairs**. The empty set certifies inconsistency. A null result defers. A certified unknown preserves multiple truth values.

For known slot locations the remaining expected reads are zero on a certificate and otherwise

```math
V(h)=1+\min_i \mathbb{E}_x V(h,i=x).
```

Use a uniform report prior and an independent one-quarter binding probability per site. For each hidden address, average the reductions in expected remaining reads over its estimated classes. An unlocated report receives the mean reduction across unread report slots. A distractor contributes zero. The highest score goes first. This is a heuristic for hidden locations. The optimal recursion assumes known semantic locations and ignores the information in other titles. Neither priors nor lookup scores prune logical possibilities.

The recursion reproduces the pilot's 4.225309 perfect-location reads under its one-third prior. Here, with one-quarter binding probability, exact perfect-location means are 2.756944, 4.200231 and 5.234568 body reads for two, three and four reports. Hindsight can also choose the shortest certificate after seeing the answers. That stronger bound charges inventory and cited bodies alone.

## Results

Cells count exact joint deliveries out of 384 at each credit limit. Mean cost includes all purchased items through certification.

| Priority | 42 | 52 | 62 | 72 | 82 | 102 | Mean credits |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed address order | 20 | 52 | 112 | 216 | 324 | 384 | 72.94 |
| Value without titles | 20 | 52 | 112 | 216 | 324 | 384 | 72.94 |
| Smallest title probability gap | 23 | 74 | 157 | 227 | 261 | 384 | 72.50 |
| Highest report probability | 63 | 137 | 224 | 312 | 356 | 384 | 61.43 |
| Expected value | 75 | 154 | 244 | 317 | 357 | 384 | 60.08 |
| Hindsight bound | 244 | 342 | 384 | 384 | 384 | 384 | 42.16 |

Expected value saved 12.86 credits against fixed order (95% interval 11.48–14.21) and 1.35 against report priority (0.63–2.14). Compared with report priority it was cheaper on 75 bundles and costlier on 40. At 62 credits the coverage advantage was 5.21 percentage points (1.56–8.85). At 72 credits that interval included zero. Intervals are pointwise paired percentiles from 20,000 bundle resamples stratified by report count, conditional on the frozen calibration and synthetic design.

The occurrence-count reference agreed with the partition solver on all 6,192 complete inputs. All delivered sets were exact at every tested budget. Full answers comprised 139 supported, 22 contradicted, 196 unknown and 27 inconsistent. The value policy paid 768 credits for inventories, 3,072 for titles, 13,461 for retrieval and 5,769 for verification.

## Failure checks and limits

The shortest proof among opened records passed independent replay without refill. Each of its 1,542 single-citation deletions across all bundles invalidated that proof. Failed retrieval and changed bodies on each of 1,692 requested premises deferred, as did 768 removals of a listed notice and 384 absent inventories. Failure reruns consumed 64,547 credits for missing bodies and 69,623 for altered bodies including verification.

The inventory has to be trustworthy. When the same party could replace an actual rule with a quotation **and** change its receipt, 88/172 joint sets and 56/172 verdicts changed. An omission already absent from the authoritative list remains outside the completeness guarantee. The store simulates a trusted, fixed-schema journal. The hashes check consistency. Open-corpus completeness, arbitrary English, and the authenticity of an upstream authority remain untested.
