# Q22–23 · Transfer and evidence expansion

Protocol frozen before embedding or scoring. Base PR #342 cfc95b60363e. The source inventory and marginal field counts were inspected to choose a domain with enough examples. This is a new ontology task with existing Q20/Q21 code.

## Source and split

Use OpenStreetMap iD tagging schema 3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8. The unit is a feature preset, never a person or a mapped instance. Use one-level English named, searchable, nonreplacement presets with compiled primary fields in amenity, barrier, highway, landuse, leisure, man_made and natural. Exclude unresolved names and deduplicate names globally ignoring case and whitespace. Sort by SHA-256 of "34222/" plus path key. Within each family use the first eight as references, next six as development, remaining as test. The naturally imbalanced test keeps all qualifying rows. Report macro recall as a sensitivity. Templates and naming conventions may recur across splits.

Embed only display names and 16 primary-field prompts through Cloudflare Workers AI BGE-M3 CLS. No path, tags, family, description or test answers in the embeddings. Archive the input order, source license, rule dictionary and exact float32 bytes. A yes means a field is offered by the preset. Absence is verified from a closed list. It says nothing about the physical world.

## Q22 · Equal information, equal stopping

Use Q20 unchanged on the independent bank. Compare its two lowest and two highest signed weights to all 1,820 four-field panels searched on development only. Choose highest correct count, then fewest Q21 checks, then lexicographic index. Keep the same record-specific score weights, two-candidate shortlist and largest absolute weight stopping in both arms. The common panel fixes field identities, not their order. Also show literal fixed order and no checks. Count one per disclosed binary group. No model refitting on test.

Claim joint superiority only with higher test accuracy and lower mean cost, one-sided paired exact discordance test and paired randomization of costs both p < .05. Report repairs, harms, full-panel agreement, and shuffled whole-answer control. Report development selection and shortlist ceiling. Both tests must pass.

## Q23 · Reopen before accepting a certificate

At the Q21 handoff use only initial scores and disclosed answers. Form an auxiliary distribution over all seven families with log native normalized RBF scores multiplied by 20 and Bernoulli likelihoods for the observed fields. Estimate each rate with add-one smoothing on reference plus development only. Request review when the certified family's mass is below 0.5. This fixed rule needs no test quota. Do not interpret model mass as calibrated confidence.

On flagged rows acquire two new binary coordinates from geometry and optional editor fields outside the original 16. At each step maximize expected entropy reduction under the seven-class distribution and update it on yes or no. Return its argmax. Keep unflagged decisions unchanged. Compare flag error enrichment, wrong-to-right and right-to-wrong, rescues outside the original pair, incremental cost, reopening alone, a fixed two-question reserve selected by development-class information, and equal-count random flags. Also test expanding every row. Apply the identical review to the fixed four comparator.

Primary expansion claim requires error enrichment and positive paired gain over the directional rule. Attribute value to new coordinates only if gains also beat reopening alone and a whole-row shuffled reserve null rerunning both choices. Require one-sided p < .05 for each gate. Use 9,999 seeded randomizations with plus-one correction. All auxiliary contrasts are descriptive. No guarantee beyond this schema or claim of optimal human effort. Replay, per-record decisions, checks and DATAFLOW updates follow.
