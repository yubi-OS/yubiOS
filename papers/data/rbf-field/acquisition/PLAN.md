# Q19 · Can we spend an evidence budget where recognition improves?

Freeze before acquiring new vectors. Reuse the Q18 challenge. The original 220 results and the 93 shared errors are already known. This is a paired follow-up on that bank, not an independent replication. No retuning or use of the 93 as an acquisition queue.

## Evidence and cost

Take the first source block of each Q18 property set from the same pinned Schema.org 30.1 example collection. Allow only top-level string values of name, headline and description in that order. Strip markup, URLs, contact details and leading street numbers, normalize whitespace and take at most 240 characters. Never supply @type, ancestry, example ID, evaluation labels, model-generated text or reference definitions. Use a binary availability flag for a nonempty response, without showing content to the selector. Log field provenance and hashes. An unavailable response keeps the original reading. Each requested record costs one unit regardless of length.

Freeze 44 requests (one fifth of 220) among available records. Embed all available evidence independently through Cloudflare BGE-M3 CLS so we can evaluate counterfactual queues. Report total acquisition separately from the simulated budget. Primary action is equal-weight spherical fusion, normalize(unit(original) + unit(evidence)), then reapply the unchanged native Q17 RBF on 404 references. Keep native for unrequested rows. Report lensed readout on the same queries, evidence alone, and full availability as secondary controls.

## Selection without outcomes

Use both Q18 charts. In each chart compare a query with the winning family's reference mean in each kernel feature space. Define residual as one minus cosine to that mean, with zero alignment for a degenerate mean or query. Geometry uses the normalized Q17 ×4 RBF. Spectra use the three degree-averaged Walsh kernels on eight reference-median bits and the two degree-three Legendre kernels on PC 1–3 and PC 4–6. Average within each block across kernels and charts. The primary priority is the equal-weight mean of geometry and spectral percentile ranks within the available pool. Use average ranks and source order to break final ties. Compare geometry alone, spectra alone, low native margin, low Q18 maximum full-model support, and uniform random selection from exactly the same pool. Never rank by evaluation labels or by the new vectors.

## Outcomes and gates

Count repairs minus harms across all 220, and recoveries among the original 93 shared misses. Separate missing, unrequested, and requested but still wrong. Report primary gain against the exact finite-population random-budget distribution, and compare paired outcomes against native-gap selection on the same rows. Require positive net gain, a one-sided random-budget tail below 0.05 and a positive advantage over the gap with two-sided paired exact p below 0.05 before recommending the selector. Show the exact paired test against unchanged native too. Secondary checks include a 999-draw shuffled-evidence control (seed 34219), budgets 11, 22, 66, 88 and all available, and the best attainable net gain using outcome knowledge. Shared subjects and repeated evidence constrain inference. No automatic application to source labels.
