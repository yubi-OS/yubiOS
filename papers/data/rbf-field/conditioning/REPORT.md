# Q39 · What survived decoding?

**Verified blocks (E) gave the closest text embeddings. Masked blocks alone (D) were fastest. No decoder reliably recovered defining facts.** For example, E scored 0.860 on WinAction but described participation in a competition. Victory was missing. This is a reason to keep the original source authoritative even when the score is high.

[Download the offline comparison](review.html) · [Run inference](../../../../tools/rbf-field/CONDITION.md) · [Locked plan](PLAN.md) · [Equations](../MATH.md#persistent-decoding) · [All terms](terms.csv) · [Scores](results.json)

## Paired decoder comparison

The Q13 bank provides 404 reference definitions and 254 held-out definitions. The 1,024-channel powered fit is the primary comparison. All arms use seed 34210, 50 epochs, batch size 32, a 256-token budget and two width-48 layers with four heads. A trains via the unchanged decoder.py. Its 254 generations exactly matched [the original Q13 ambient predictions](../width/width-ambient.json). B and C were the first comparisons. D uses four masked positions. E uses the trained D proposer plus C for semantic and language scoring. E needs both checkpoints.

| Arm | Parameters used | Source cosine | Change vs A and corrected interval | Token F1 | Family /254 | Pattern /254 | Different reference copies |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · Prefix | 587,457 | 0.6448 | reference | 0.2791 | 116 | 46 | 10 |
| B · Persistent memory | 587,457 | 0.6557 | +0.0110 [−0.0033, +0.0252] | 0.2979 | 117 | 50 | 11 |
| C · Six views | 495,873 | 0.6545 | +0.0097 [−0.0048, +0.0247] | 0.2783 | 115 | 53 | 15 |
| D · Masked blocks | 495,921 | 0.6540 | +0.0092 [−0.0060, +0.0248] | 0.3032 | 124 | 63 | 3 |
| E · Verified blocks | 991,794 | **0.6717** | **+0.0269 [+0.0134, +0.0411]** | **0.3130** | 123 | 62 | 9 |

The mean cosine uses normalized BGE-M3 vectors before any readout transformation. A fresh Cloudflare pass covered 2,952 distinct-within-run strings across ten runs. The ordered returns and hashes are archived. Family and exact 16/64 landmark-pair matches use the Q12 powered readout. A missing family vote counts as incorrect. The original Q13 48-PC control scored 0.6603 and 126 families. The comparison above keeps the full ambient input throughout. [Earlier width sweep](../DECODER-WIDTH.md)

The intervals use 10,000 paired term resamples (seed 34239) with percentile endpoints 0.625% and 99.375% per contrast, a Bonferroni adjustment for four tests. They describe uncertainty across terms conditional on these fits. A single seed and an extensively studied ontology cannot establish transfer. E improved 154 individual cosines and worsened 100. Only E cleared the planned cosine bound, with no loss of aggregate family or complete-fact counts. The factual floor was zero. Use E for similarity experiments and D for low latency. Neither qualifies as a faithful source replacement. The native E fit reached 126 families with the powered readout. No architecture wins every measure.

## Q10 through Q13 · Conditioning and return

| Arm | First 32 direct / shifted | First 32 profile / shifted | Native fit cosine, all 254 | Powered minus native, marginal 95% interval | Powered packing |
|---|---|---|---:|---|---:|
| A | .648 / .484 | .616 / .485 | .6373 | +.0074 [−.0028, +.0176] | 215 |
| B | .652 / .502 | .599 / .491 | .6627 | −.0070 [−.0180, +.0041] | 196 |
| C | .662 / .483 | .599 / .492 | .6582 | −.0037 [−.0151, +.0075] | 194 |
| D | .652 / .465 | .602 / .461 | .6362 | +.0178 [+.0072, +.0287] | 188 |
| E | .671 / .474 | .628 / .469 | .6548 | +.0169 [+.0069, +.0270] | 188 |

The shifted control cyclically moves returns by one position within the 32. The 64 readings retain signal but reduce cosine in every primary arm. For Q11 we reuse the paired lens contrast at ambient width for one seed. The historical three-seed PCA experiment remains separate. For C through E the native control fits the derived channels in the native chart with the second position also carrying the native vector. All projections are learned independently. These are whole-architecture comparisons. No individual view can be credited with the gain. Packing uses Q12's fixed median native reference chord in field order.

## Q14 through Q16 · What counts as a correct statement?

No direct generation reproduced its held-out definition exactly, including after alphanumeric normalization. A through E retained at least one term-name component longer than two characters for 66, 52, 49, 67 and 70 terms respectively. This weak lexical cue can match generic words. It cannot establish entity identity.

The [fixed 24-term rubric](../ratios-review/fact-rubric.tsv) tests the distinguishing relation and its qualifiers. A inherits its archived grades after checking the texts. B through E were reviewed with arm labels hidden and order varied by term. One model-assisted reviewer assigned partial credit for surviving relevant fragments and required the full relation for complete credit. There was no second rater. A/B/C/D/E received 8/8/13/13/14 partial grades and **zero complete grades each**. [Audit decisions](facts.json)

The independent Q14 signed balance and Q15 chart inversion each recovered 70 of 70 workbook signs. The maximum relative ratio error after inversion was below 2.4e-13. Neither numeric test requires generating language.

| Powered fit, direct text | Q15 paired assignments /3, powered chart | Q16 sides /6, native chart | Q16 sides /6, powered chart | Q16 complete swaps /3, powered chart |
|---|---:|---:|---:|---:|
| A | 0 | 4 | 2 | 0 |
| B | 2 | 5 | 4 | 1 |
| C | 1 | 4 | 3 | 0 |
| D | 1 | 2 | 3 | 0 |
| E | 0 | 3 | 3 | 0 |

Q15 assignment is given both partners and strength. Q16 receives one query and uses signed log mass from three anchors per side, gamma 10. Equality is scored separately. B's five correct sides on native readout occurred under two of eight reference-label assignments including the observed one. No returned string in either probe set passed the original explicit comparison parser. A sign inferred by a readout is different from a sentence stating the relation. [Both charts, profile path, equality biases and all label flips](orientation.json)

## Speed on one CPU thread

Five warmed runs used the same first 32 queries, batch size one, rotating the order of the five arms. The timed section includes feature calculation, generation, checking and detokenization. It excludes weight loading, training, display and network calls. The reference environment used PyTorch 2.8.0+cpu on a virtual AMD EPYC CPU. Use the [raw times](timing.json) and rerun on the intended hardware.

| Arm | Median ms / query | Tokens emitted in 32 queries | Tokens / second | Median total time ratio A / arm |
|---|---:|---:|---:|---:|
| A | 8.38 | 820 | 1,469 | 1.00× |
| B | 7.53 | 684 | 1,233 | 1.01× |
| C | 7.83 | 567 | 1,238 | 1.22× |
| D | **3.90** | 900 | **3,771** | **2.29×** |
| E | 9.74 | 952 | 1,012 | 0.60× |

D's five total time ratios ranged from 2.23× to 2.47×. Output lengths differ. E reranks in parallel but incurs a second model pass per block. These are reconstructed descriptions, with different outputs and no target LLM. The >6× figure from [DFlash](https://proceedings.mlr.press/v306/chen26bv.html) concerns speculative acceleration of a target model on other workloads.

## Provenance

The reference and held-out texts come from the pinned [Schema.org 30.1 bank](../width/bge-m3-bank.zip). Source definitions and their adaptations are under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Workers AI @cf/baai/bge-m3 provided the original embeddings and the fresh returns. The workbook and both reciprocal prompt banks are the original Q14–Q16 fixtures. No additional source facts, prompt identities, or externally supplied words enter the tested generations. The model has no access to field labels or source terms during generation. Training auxiliaries use reference labels and text.
