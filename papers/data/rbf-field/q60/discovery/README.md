# Q60 · Certifying answers after search loses a document

[Protocol](PLAN.md) · [Design](design.json) · [Results](results.json) · [Reader](../../../../../tools/rbf-field/q60d_reader.py) · [Evaluation](../../../../../tools/rbf-field/q60d_evaluate.py)

A missing rule can be irrelevant to the answer. In 95 of 192 journals the answer survived **either** status of the North rule. Only nine journals survived **every** possible value of the first report. The reader reached both information limits without treating a missing document as a negative assertion.

## Scope and trust

The [generator](../../../../../tools/rbf-field/q60d_fixture.py) constructs 192 distinct synthetic questions, 64 each with two, three and four reports. Participants and target objects are disjoint from the two Q59 discovery pools. Verbs and sentence forms recur. The seed was chosen for distinct query texts before scoring. Each underlying journal undergoes nine paired trials. The independent Q59 occurrence enumerator scores the original unmodified world. Its outcomes comprise 81 supported, 84 unknown, 10 contradicted and 17 inconsistent claims. Of these, 165 allow the claim to be true.

The journal has an exact report count, two sites, one slot per site's occurrence limit and three distractors. Each positive report asserts an exact directed total of three. A report can omit its site. The independent register binds the query and total report count and supplies opaque addresses and body receipts. Neither site assignments nor occurrence IDs are given. The register can omit a receipt. Missing a receipt leaves an unknown semantic value. The search provider can list unrelated addresses, omit records or replace text along with its own receipt. An archive can return another copy tied to the independently supplied receipt. This tests incomplete retrieval with a bounded set of semantic slots. It assumes an authoritative register for those fields. It cannot establish completeness of the open web.

The reader retains the [Q59 title model](../../q59/full/discovery/calibration.json) and expected-read ordering. Titles in this test follow their record category with probability 0.55, are generic with probability 0.20 and otherwise are drawn uniformly among the four category labels. Missing titles use the class prior. Titles rank lookups only. A directory check costs 2 credits, a title costs 1, a body attempt costs 7 and each returned body costs 3 to check. Archive lookup costs another 2 per attempted archive read. An index miss is visible through membership in the result list. No body read is charged until a fetch is attempted. The full possible charge is reserved before a request. The ledger includes failed attempts, rejected bodies and deferred answers. Outside the acquisition budget, the evaluator independently checks the proofs and runs perturbations.

## What can be certified?

An address can be used only after its body matches the external receipt and parses within the query scope. For each unread semantic slot retain every allowed value. A certificate requires the same set of grouping and claim truth pairs over every completion of all those slots. If one unobserved North notice is the only remaining slot, comparing both statuses suffices. A missing report has six possible values. The evaluator compares the independent occurrence solutions across those alternatives to obtain the information limits above.

The three policies below use the same external directory. Strict Q59 filters out unrelated addresses first and requires its complete inventory. Q60 subset uses only valid primary records. Q60 rescue may also read the archive if a record is omitted or its body fails validation. It pays for the archive even if the attempt fails. Every authenticated answer was exact at all five budgets. Each cell counts exact joint answers out of 192. Defer on the remainder.

| Trial | Q59 at 62 | Subset at 62 | Rescue at 62 | Q59 at 122 | Subset at 122 | Rescue at 122 | Mean rescue cost at 122 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Intact | 107 | 107 | 107 | 192 | 192 | 192 | 62.92 |
| Missing North notice | 0 | 73 | 103 | 0 | 95 | 192 | 64.28 |
| Missing first report | 0 | 6 | 113 | 0 | 9 | 192 | 63.72 |
| Replaced North notice | 36 | 57 | 74 | 42 | 95 | 192 | 72.29 |
| Reversed first report | 4 | 6 | 66 | 4 | 9 | 192 | 74.67 |
| Extra conflicting search hit | 107 | 107 | 107 | 192 | 192 | 192 | 62.92 |
| Missing North notice and archive down | 0 | 73 | 54 | 0 | 95 | 95 | 74.54 |
| North notice absent from search and register | 0 | 73 | 73 | 0 | 95 | 95 | 67.18 |
| Replaced North notice and no external authority | 0 | 0 | 0 | 0 | 0 | 0 | 2.00 |

At 62 credits the rescue gain over strict Q59 for a replaced notice was 19.79 percentage points (paired 95% interval 14.58–25.00). For a reversed report the gain was 32.29 points (26.56–38.02). These are unadjusted percentile intervals from 20,000 whole-journal resamples stratified by report count. Results at 42, 82 and 102 are also saved. With the archive down, recovery attempts consumed budget and lost 19 answers relative to the primary subset at 62 credits. The ranking heuristic does not model archive availability. Availability and conditional retrieval cost are appropriate targets for a future acquisition policy.

Across the nine conditions 1,342 rescue certificates replayed at 122 credits, including 594 archive citations. Each of the 5,146 proof-span edits and each of the 5,146 single-citation deletions invalidated its proof. The proof is shortest among checked records. This does not guarantee that the search paid the minimum possible cost.

## What the receipt cannot establish

The unsafe self59 control gives the provider's own receipt list to Q59 as if it came from an independent authority. At 122 credits a replaced North notice changed 97/192 joint answers, changed 68 verdicts and falsely excluded 49/165 possible claims. A reversed first report changed 173/192 joint answers but only 63 verdicts. That hid 110 errors under unchanged verdicts and falsely excluded 15/165 possible claims. Replacing the independent register with the provider's rewritten North-rule list also caused 49 false exclusions in Q60. Correctness depends on independently established authority.

A concrete trial can be reproduced with `q60d_fixture.make(2, 2)[0]["forged_rule"]`. Caro mailed three overalls to Juno. The same direction is reported twice. The question asks whether Juno mailed three to Caro. The search copy dates a North limit to Wednesday. The archive shows the statement actually concerns Tuesday. Paying 51 credits to check the records recovers both possible groupings and both truth values. Accepting the altered receipt instead leads to a false contradiction.

## Offline replay

From the repository root, run

```sh
d=papers/data/rbf-field/q60/discovery
python -B tools/rbf-field/q60d_reader.py "$d/example.json" --register "$d/example-register.json"
python -B tools/rbf-field/q60d_evaluate.py
python -B -m unittest discover -s tools/rbf-field -p 'test_q60d*.py'
```

The [example](example.json) and [trusted fixture register](example-register.json) produce this [receipt](example-receipt.json). In that example the joint answer is already fixed before reading the altered North notice. Omitting the register causes a deferral. The evaluator checks the frozen recipe and rewrites only the results and example receipt. For an external store use `q60d_reader.acquire` with a metered adapter. The included file-based harness simulates record-level purchases. Its register argument must be trusted by the caller. The evaluation-only self59 policy is deliberately excluded from the operational reader.
