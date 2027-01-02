# Controlled records · protocol details

This is a positive control with simulated sources, not a new source of measured Q41 evidence. All performance is conditional on the stated channel design. Use the original Q41 pooled reader with the true two-name set given and no actor or verb supplied. Keep the pooled verb unchanged. Code actor 0 as alphabetically earlier, 1 as later. One local account bit R is fair and redrawn independently for each event.

* Witness W reports the actor with an independent 26% error rate.
* Registry D reports R with an independent 4% error rate.
* Event record E reports actor XOR R with an independent 3% error rate.

W is independent of (D,E) conditional on the actor. D and E are dependent as a pair conditional on that actor. Neither alone can identify the actor. Linking them through their common event gives a noisy orientation vote. A second import of the same witness must add zero weight. Use a separate control that naively counts it twice. No model sees R or the injected error probabilities. The solver knows the block structure and parity representation, fits the witness and linked reliability from 32 replicates on 96 development cases and uses add-one smoothing. Estimate pooled actor accuracy in quartiles of absolute development direction margin, smoothed by one count per outcome and floored at half. Precompute stopping decisions for all possible observed histories. Resolve exact ties toward the original actor, and stop on a utility tie.

Use NumPy default_rng with seeds 4200 (development), 4201 (primary), 4202 (transfer) and 4203 (historical). Score 32 replicates per statement. Shift the event record one statement within each replicate for the broken-link control. Measure both exact triples and orientation. A conflict means the witness and linked vote disagree when both are purchased. Flag a soft exclusion when posterior mass for the rejected direction is at most 0.05. Count how often this excludes the true direction. No noisy channel can logically rule out a direction. The price and decision objective are fixed in [PLAN.md](PLAN.md).
