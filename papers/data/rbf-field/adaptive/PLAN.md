# Q29 · When is another answer worth buying?

Freeze before scoring. This is a follow-up on familiar O*NET® 27.0 titles. See [source and attribution](../reachability/LICENSE.md). Retain Q28's native title prior, 442 reference titles, 430 grouped test titles, 35 skills then 41 activities, IM ≥ 3, no replacement. A second run reverses the two sides, refitting everything. It checks sensitivity on the same corpus. Neither split is a new population.

## Decision and comparisons

At each step use the title vector and purchased bits only. Predict the most probable class. Stop on ties with buying. Price each answer at .005 units of correct classification, with a hard cap of 22 per title. This cap admits the longest minimum route in the 14 mixed-only opportunities. It does not give the policy that route.

- Compare stop immediately, one-step expected gain, exact two-step contingent lookahead and a longer search that also considers single-branch continuations toward rivals up to the remaining cap. Replan after each answer. Distinguish zero immediate gain from positive gain below price.
- Primary comparison is long search versus one-step, both with reference-estimated dependence between disjoint pairs of fields. Greedily match by absolute within-class residual correlation and shrink each smoothed two-way table halfway to independence. Compare with the unmodified independent Q28 law. Also run the dependent long policy at .001 and .02.
- Primary outcome is correct minus .005 times purchases on the original split. Report paired 95% percentile intervals by resampling five-digit occupation groups 9,999 times. Count repairs, harms, wrong-to-wrong changes, stops, spend, both-panel use, zero-gain starts and outcomes on the 14 cases. Describe uncertainty without treating this reused panel as confirmation.
- Compare at a common 860-answer pool using zero price and priority by largest current planned improvement, recomputed for the affected title. Stop if no positive offer remains. Include an unconditional two-field expected-gain baseline. Do not choose a price, rule or deployment threshold from evaluation scores.

Freeze the model and policy code before the evaluation join. In simulation only a question-indexed callback can reveal a test answer. Save decision sequences before joining labels and Q28 minima. Validate the two-step recursion by exhaustive small examples, check the reference-only fit and no repeats, and replay the archived initial winners and mixed witnesses. The 419 bound refers only to the original independent product rule. No deployment or automatic reassignment.
