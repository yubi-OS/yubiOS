# What the reader can recover

The questions remain paused. The goal is a trustworthy reading of a supplied vector. The current product path reports an abstention unless the caller supplies evidence. The optional research adapter can return visibly unverified hypotheses. The original Q39E remains the comparison reader.

[Plan](PLAN.md) · [Reader and reproduction](../../../tools/rbf-field/RECONSTRUCTION.md) · [Flow](../DATAFLOW.md#semantic-reconstruction-revision) · [Math](../MATH.md#semantic-reconstruction-revision) · [Artifact hashes](SHA256SUMS)

## 1. Repair evaluation before fitting

The old template check rejected all 24 source definitions and the literal slot check recognized only ten. They remain historical copying tests. The new [closed rubric](../../../tools/rbf-field/fact_checks.py) recognizes all 24 source strings and all 24 approved restatements. It rejects 24 explicit negations and 24 foils, detects 24 combined conflicts, and leaves all 24 rotated sources unresolved. The rubric uses known constructions. It cannot certify arbitrary paraphrases, detect every hallucination or replace independent graders. Unresolved means that the test could not establish the proposition. The old model judge is excluded. A blind grading export exists, with no independent judgments claimed.

The oriented selector now considers all admissible candidates before choosing, including on the first call. Six permutations and the all-rejected case are covered. The role challenge supplies neither the correct ordering nor an actor list to the generator. The evaluation recognizes active and passive statements. Prior role experiments that use source probes, a roster or supplied clauses are separate.

## 2. Train the generative objective

[Training and return receipts](training.json) · [First proposals in evaluation order](first.json) · [Matched card texts and scores](compare.json)

The earlier lexical pass trained a token summary. Here the trainable component is an eight-slot bridge into a frozen FLAN-T5-small. We ran one complete ordered next-token epoch on 50,000 WordNet pairs, 959,781 target tokens and 703 updates. Token-weighted training loss was 3.2666 nats. It is a training diagnostic. This experiment neither fine-tunes the entire language model nor establishes convergence.

Each adaptation used 404 reference definitions, 288 ordered role examples, 480 verb/adjective/adverb glosses and 80 measurement examples. Each correction used the same 1,252 targets and actual text and BGE-M3 returns from an earlier generator frozen at external step 100, after 6,697 examples. All 1,252 drafts were usable, with 703 unique strings. These are out of sample for that earlier generator's supervised fit. They come from one early checkpoint and may differ substantially from later errors. Adaptation and correction each used 29,301 target tokens per seed. Seeds 34245–34247 vary adaptation order and share the external model and drafts. They are not independent pretraining replications.

No normalized full string was shared between the supervised fit and 314 evaluation rows. The 404-row reference geometry is shared even in the external-only arm. The original pretraining exposure of the frozen LM is unknown. The longest training target had 252 pieces and the longest test source had 293. All fit below the new 320-piece generation cap. Beam search still can repeat or stop early. One full primary pass took 455 seconds under concurrent CPU load. This is batch wall time. The pinned base files total 310,297,253 bytes, plus 3,503,942 bytes for the primary adapter. The frame and software are additional dependencies.

## 3. Compare the same inputs

| Reader | 254 field F1 | 24 card F1 | Card return cosine | Strict first of 24 | Supported cards |
|---|---:|---:|---:|---:|---:|
| Nearest of 404 training definitions | .3955 | .3331 | .7774 | 18 | 0 |
| Q39E direct 34210 | .3130 | .2715 | .6541 | 14 | 0 |
| Q39E direct 34211 | — | .2777 | .6336 | 14 | 0 |
| Q39E direct 34212 | — | .2571 | .6312 | 9 | 0 |
| External-only bridge | — | .2317 | .6399 | 17 | 0 |
| Adapted before correction training | — | .1856 | .6622 | 14 | 0 |
| Corrector direct 34245 | .2118 | .2307 | .6651 | 12 | 0 |
| Corrector direct 34246 | — | .1922 | .6510 | 13 | 0 |
| Corrector direct 34247 | — | .2032 | .6581 | 11 | 0 |
| Highest-cosine initial beam 34245 | .2367 | .2469 | .6848 | 15 | 0 |

Dashes indicate no full-field replay for this comparison. The first nine card rows use fresh CLS returns for the same texts. The stored Q39E cosine differs slightly. Source identification uses a strict diagonal win. No model gets credit for retrieving a training definition as if it were the target. Retrieval can assert unrelated facts. Direct 34245 lost 0.1011 field F1 versus Q39E, with a descriptive 95% paired row bootstrap interval [−0.1277, −0.0752] from 10,000 draws. It beat Q39E on eight cards and lost on sixteen. Its card F1 difference interval includes zero. Neither interval includes seed or source variation.

The primary pass generated 1,256 proposals for 314 inputs including 254 Schema.org rows, 12 adapted EWT examples, 24 new paired active/passive role sentences and 24 separate WordNet definitions. The first 24 rows of each compact follow-up are the original cards in card order. The remaining 60 retain their original order. The direct reader produced no exact field string. WordNet F1 increased from .1485 for Q39E to .2146 for the new direct reader. This is a lexical result on the same source family as the large training corpus.

## 4. Keep verified evidence separate

[Quantity and event controls](trials.json) · [Decision](decision.json) · [Full measurement tables](metrics.json)

With supplied facts, the reader preserved 24/24 quantity pairs and 24/24 event orientations. The quantity test uses 22 distinct texts across 24 trials because equal values repeat. All 576 permutations of four claims preserved the same rendering within each case. The reader rejected 72 conflicting inputs and abstained on 24/24 bare rows. On the same numbers, zero of 96 generated candidates and zero of 24 direct Q39E outputs passed the exact assignment grammar. A true paraphrase outside that grammar remains unresolved. Counts on trusted inputs measure transport. A source can still be wrong.

A probe of the Cloudflare BGE-M3 interface returned a dense 1 × 1,024 row with no native sparse or late-interaction vectors. The optional masked token test demonstrates that identical MaxSim need not imply identical order. Real native token-head performance remains unmeasured. The fixed-width source channel supports bounded integer and event claims. No independent truth adjudicator, full prose conflict detector, universal text inverse or new hosted service is provided.

## 5. Follow evidence through the remaining controls

- [Matched acquisition](penalty.json) changes the final choice only. At 705 checks, Q35 reached 325/430 and 287/442. Penalizing retained-subset complexity gave 319 and 284. Penalizing omissions gave 323 and 288. Keeping all answers gave 310 and 272. None improved both directions.
- [Fixed EJS queues](paired.json) also use 705 checks per panel. Each triple gives correct, recovered and lost counts relative to the posterior readout. The posterior scored 285 and 250. Prior plus one set of weighted contrasts scored 287 and 249. Reusing those contrasts on top of the posterior gave 285 and 250. Weighted Hodge and stationary decisions tied in each comparison. This tests a fixed shortlist and fixed verification purchases. It does not refit the old Q34 classifier.
- [Price and risk](semantic.json) uses separate sessions with a held-aside grouped calibration split. At price .5, original spent 739 checks with 287 correct and harm in 8/211 groups. Reverse spent 1,048 with 244 correct and harm in 11/220 groups. These costs differ from Q35. At zero price, harm reached 13/211 and 24/220. A nominal threshold cannot certify generalization here.
- [Ontology and source](semantic.json) fits child-support reserves at 50 nodes. Only two had enough examples for the local calibration rule. Four exact direct parents and 237 invalid ancestor choices among 254 rows rule out deployment. Mean path distance to the parent distribution was 3.20 over 16 sampled trees. Holding out each vocabulary in turn gave 26/37 eligible cross-source hits natively, 25 with the chart, 23 with registration plus chart. This is restricted to represented concepts. A separate external ontology with an independently adjudicated full DAG remains outside these fixtures.
- [Prior and spectral controls](paired.json) change Q39E memory while freezing weights. Changing the prior without refitting normalization collapsed field F1 to .0298. Recomputing reference statistics recovered .3149, with 77 strings changed and zero supported cards. Zeroing standardized sign features gave .3091 under the original prior. The paired archive extraction uses the original full and reduced Q25–27 results. It does not claim retraining every historical model. Q31 stability is retained. The chart-specific 40% variance warning still applies.
- [Local growth and dictionary controls](window.json) fix the Q39D feature and site before drawing 32 random controls. Near the crossing there were ten token changes versus 6.406 on average. Away there were four versus two. The selected features were already active at the first step. Removing and restoring a feature tests a local dependency. It cannot establish a semantic circuit.
- [Direct](patch.json) and [feedback](return-patch.json) memory interventions in FLAN order their rows as intact, removed, restored, four equal-length random directions and four shifted assignments. Both intact readers preferred 20/24 supported statements when given both alternatives. Removing the largest active contribution changed zero decisions. Rotations retained 15–20 and 14–18 correct respectively. The forced comparison presents the answer among the choices.
- The separate trained token U-Net used 5,001 training and 256 evaluation sequences. Across six noise levels and two padding rules, no diagonal Fourier block showed positive nonzero-mode growth with a stable uniform block. Striding mixes frequencies. This local test supplies no evidence of a Turing mechanism in the text reader. The first three nonconstant DCT modes held 18.0% of token energy versus 20.4% shuffled. The two-block decoder DC fraction was .778 versus .687 with layer pairing shuffled.
- [Geometry](geometry.json) and [precision sensitivity](channel.json) are controls only. The leading 64 global tangent components retained 46.9% of held-out tangent energy. The all-branch integer Hadamard check reversed on all 254 rows. At precision 128, 237 nearest-reference choices were certified and none changed. Of 24 Q39E strings, 23, five and zero changed at 1, 32 and 128 respectively. The independent Laplace arithmetic check accounts separately for its body, scales and model. No file-size target or compression claim enters the decision.

### Broader graph transfer

The [larger WordNet control](dag.json) partitions by hashed synset identity before querying the graph. It excludes 217 ambiguous or unmapped glosses, reserves a 5,000-node pool and searches 44,783 references without selecting the parents first. Only raw vectors are used. These glosses participated in language training, so this tests an independent graph split of a frozen retrieval method and cannot establish language-model generalization.

For the first 500 eligible parent queries, 244 complete parent sets existed in the bank and the nearest row exactly recovered 22. For 135 multiple-parent nodes, only 30 complete sets existed. Top two recovered none exactly and contained at least one parent for 16. On the separate part-meronym relation, the nearest neighbor was a true part on 16/249 examples. The panels can overlap. These denominators separate missing evidence from a poor choice among available candidates. Nearest-neighbor similarity is insufficient as a directed edge reader.

### Scope of the audit fixes

The review's paper and replay changes remain in [the earlier integration](../integration/VERIFICATION.md). This pass extends the tests without changing historical checkpoints, rewriting Git history or replacing the archived PDF. The reference archive remains pinned to the old GitHub snapshot. A signed cross-hardware release, independent grading, native sparse/token outputs, a broad natural-sentence training replication, a new end-to-end fit for each prior, independent corroboration guarantees and a validated causal circuit remain open. A reversible source-text residual would change the information available to the reader and was excluded from the embedding-only test. No prior compression result counts toward semantic progress.

## What the return loop changed

| Stage | Card F1 | Card cosine | Source first | Cards with any supported proposal | Proposals with both new names | New role rows with a complete proposal |
|---|---:|---:|---:|---:|---:|---:|
| initial | 0.2469 | 0.6848 | 15/24 | 0/24 | 0/96 | 0/24 |
| feedback1 | 0.2530 | 0.7042 | 17/24 | 0/24 | 0/192 | 0/24 |
| feedback2 | 0.2479 | 0.7091 | 17/24 | 0/24 | 0/288 | 0/24 |
| feedback3 | 0.2505 | 0.7105 | 17/24 | 0/24 | 0/384 | 0/24 |

The first stage selected by cosine on all 314 rows. The next three used the 84-row follow-up panel. Proposal counts accumulate across stages and can contain repeats across steps. The four stages re-embedded 1195, 322, 322, 321 distinct strings, respectively, using 30 service batches and 8,847,360 bytes of float32 responses. These costs exclude training and the separate baseline checks.

Across 378 card proposals through the final pass, the rubric found support on 0 rows. The final selections left 24/24 unresolved. The generated candidates included both names on 0 of 384 new-role proposals. Even an oracle choosing among the generated strings cannot establish a role whose participants are missing. The accepted bare hypotheses are evaluation records. The public reader still abstains.

[Initial text](first.json) · [First return](returned1.json) · [Second return](returned2.json) · [Third return](returned3.json)

**No arm met the continuation rule.** The decision uses supported facts and contradictions. Higher geometric scores and preference among supplied alternatives do not establish independent generation.
