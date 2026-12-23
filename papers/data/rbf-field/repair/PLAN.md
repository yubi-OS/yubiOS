# Q26 · Predict a repair and a harm before asking

Protocol fixed on PR #342 at the Q25 head af3709d. Q25's information-only sequential lead was exploratory. The primary comparator here is that same ordering on a separate taxonomy.

## Population and split

Use O*NET 27.0 Work Activities from the [pinned mirror](https://github.com/hannahgtsui/Project-Econ-326/tree/17b799c9fdaca78af212a673e9d1421a3b39fb85/Econ326_Data/db_27_0_excel). Keep occupations with all 41 importance values and no recommended suppression. A question asks if an activity's importance is at least 3.0. Use every major group (first two SOC digits). Group related titles by the first five digits, ignoring punctuation. Within each major group, order these prefixes by SHA-256 of `Q26/` plus the prefix. Even positions starting at zero form the reference set, odd positions the evaluation set. Within references assign successive groups cyclically to four folds. Freeze order by hash of `row/` plus occupation code. Do not fit anything on evaluation records.

Only occupation titles go to Cloudflare Workers AI BGE-M3 CLS. Keep all 1,024 coordinates. The title alone initializes Q17's native normalized class kernel scores raised to power 20 as in Q23. No primary field disclosures. Estimate class answer rates with one pseudo-yes and one pseudo-no per class and activity. A paid binary answer updates class occupancy by Bayes' rule. The units are occupation descriptions and recorded activity ratings, never individual people.

## Forecast and lock

Use Q24's highest positive one-step gain as the offered field. Fit exclusively from four-fold out-of-group predictions on the reference half. For each title use its first state and, when available, the state after its first Q24 answer. At each state train on all remaining positive-gain offers weighted to sum to one per state. The outcomes are repair, harm and unchanged correctness. Fit a joint three-outcome softmax with unchanged as reference, standardized predictors and penalty 10 on slopes in the summed weighted loss. Rank by predicted repair probability minus harm probability. No tuning on evaluation.

Base predictors are raw gain, mutual information, step, probability of changing the winning class, and summaries of class occupancy. Add the Q25 native and powered geometric and spectral blocks. Compare a base fit and drop each block in turn. Freeze model, first questions and priorities before reading evaluation answers or scoring against gold. Use deterministic row order for priority ties at ten decimal places, field order for gain ties at twelve.

## Tests

Primary comparison buys exactly floor(eligible / 2) first answers for each policy. Rank the same positive Q24 offers by net forecast versus mutual information. Relative to the common free decision, count repairs minus harms. Require a positive paired advantage over information at one-sided p < .05 with whole five-digit groups sign-flipped, and a full queue that beats random eligible selection and whole-answer-row shuffling at the same cutoff. Use 9,999 draws with fixed seeds and plus-one p values. Report the paired effect interval from resampling groups, mean probability forecasts and separate Brier losses. A geometry and spectrum claim additionally requires improvement over the base fit. A component claim requires a corresponding ablation. No stopping threshold is tuned.

Secondary comparisons allow two sequential purchases per record and reprice after each answer, with the initial eligible count as the total budget. Also compare choosing the field and the record jointly on the first step, maximizing either predicted net or information over the same positive offers. Report harm-only and repair-only contributions and a matched repair-only ranking. Interpret secondary results as exploratory. Keep the reviewer advisory even if a test succeeds.

Update MATH.md for Q25 and Q26, the question index and the data flow. Supply offline replay, provenance, tests and per-record findings.
