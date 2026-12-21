# Q41 · Who did what to whom?

**Yes, within a roster and twelve actions.** On the primary synthetic panel a learned reader recovered 219/288 ordered triples from one pooled embedding and a candidate bank. The predeclared source-assisted reader recovered 264/288. It got both directions right on 132/144 pairs. On harder wording it got 82/96. Every prediction was made without the answer key or the companion observation. Agreement still admitted serious errors.

[Run the reader and build the interactive review](../../../../tools/rbf-field/RELATIONS.md) · [Plan](PLAN.md) · [Math](../MATH.md#semantic-roles) · [Scores](results.json) · [Primary decisions](predictions.json) · [Harder cases](transfer-predictions.json)

## What changed from Q40

Q40's cosine baseline chose between two directions given the action on 24 statements. Replaying the same vectors with the verb supplied reproduced 15/24 and six complete swaps. Q39D/E previously mapped both names to the same unknown token. Q41 retains their spellings outside that vocabulary. It learns action and orientation separately. It can use Q40's grammar to express a proposed triple. Neither a verified relation nor decoder retraining enters Q41.

The new task withholds which two roster names participate, which action applies and who acts. Nearest cosine sees one observation and all ordered active-voice candidates. The pooled ridge reader sees the same information. The source reader also sees the original sentence, binds its names, then embeds both assignments of two neutral markers. Their symmetric component supports action recognition. Their antisymmetric component carries direction. The primary reader also uses mention order and local words. Only the source methods have access to those spans. Simply identifying the pair gave exactly the pooled results on all three panels.

## Results

Each cell shows exact actor, verb and patient matches followed by the number of pairs with **both** directions correct. An abstention scores zero. The historical panel and additional wording test are separate from the primary comparison.

| Reader | Fresh 288 / 144 pairs | Harder 96 / 48 pairs | Historical 24 / 12 pairs |
|---|---:|---:|---:|
| Nearest candidate | 165 · 68 | 47 · 11 | 15 · 6 |
| Learned pooled | 219 · 82 | 60 · 16 | 20 · 9 |
| Source verb, first mention acts | 144 · 72 | 46 · 23 | 12 · 6 |
| Source markers alone | **288 · 144** | **84 · 42** | 22 · 11 |
| Source verb, order and wording kernel | 252 · 126 | 50 · 25 | 24 · 12 |
| **Primary combined source reader** | **264 · 132** | **82 · 41** | **24 · 12** |
| Shuffled orientation labels | 132 · 66 | 58 · 29 | 12 · 6 |
| Reversed orientation labels | 24 · 12 | 12 · 6 | 0 · 0 |
| Adaptive request | 263 · 131 | 81 · 37 | 23 · 11 |

All three main paths identified both names on every primary observation. Pooled and combined identified every primary verb. The primary difference therefore reflects direction. Combined corrected 111 nearest-candidate errors and lost 12 previously correct triples. The gain of 34.38 percentage points had a 95% verb-block bootstrap interval of +21.18 to +46.18 points. It recovered the actor on 132/144 actor-first and 132/144 actor-second statements. It exceeded both first-mention and shuffled complete-swap controls, passing the planned criterion. Symmetric features alone recovered 288/288 verbs through the predicate head but abstained on every ordered triple. No orientation comes from that invariant head.

The **same-input** comparison for pooled learning was 219 versus 165. Its correct actor counts were 108/144 and 111/144 across mention orders, versus 133 and 32 for cosine. Source access and the model both change in the primary comparison. The 288/288 alternative is a secondary result on only 24 phrasings, repeated across six pairs and both directions. Additional local features hurt on “went down the path after” and “welcomed a visiting guest named”. On the older gratitude example the combined reader fixed a marker-only error. These comparisons do not justify selecting a universal winner.

## A correct swap can reverse the wrong relationship

After scoring the primary panel, we [locked a second challenge](TRANSFER.md) with 48 [fresh phrasings](transfer.tsv) and similar names such as Eva and Evan. Each wording occurs in both directions for one pair only. No weights changed. Combined and marker-only reversed their answers on **48/48 pairs**. Just 41 and 42 of those pairs, respectively, were correct. Combined recovered both names in 96/96, the action in 94/96 and the actor in 82/96. It recovered 36/48 first-mentioned actors and 46/48 second-mentioned actors.

For example, “Anne covered the invoice submitted by Anna” should yield “Anne pays Anna.” Both source models instead produced “Anna pays Anne.” On the reverse sentence both models switched in the wrong direction again. In another case the reader mistook a weekend guest for a host extending an invitation.

An exploratory deferral rule kept 264/288 primary proposals without error and 22/24 historical proposals without error. On harder sentences it kept 94/96 with **12 wrong**. The two models share a verb head and marker features. Agreement cannot verify truth. The CLI defers on disagreement and marks even agreed suggestions for review. The full table above scores the raw readers before that rule.

## When to request the source

The single-step policy sees only pooled score features before deciding. Its reference price is 0.05 correct decisions per source request. A request includes two marker encodings. The withheld source bundle is distinct from an O*NET field.

| Panel | No source | Adaptive | Requests | Repairs / harms vs pooled | Random at same count, expected | Always request |
|---|---:|---:|---:|---:|---:|---:|
| Primary | 219 | 263 | 247/288 | 50 / 6 | 257.59 | 264 |
| Harder | 60 | 81 | 86/96 | 25 / 4 | 79.71 | 82 |
| Historical | 20 | 23 | 20/24 | 3 / 0 | 23.33 | 24 |

The primary adaptive policy saved 41 requests and surrendered one correct triple against always asking. Its utility was 250.65 versus 249.60. On harder wording utility fell to 76.70 versus 77.20, and on historical cases 22.00 versus 22.80. The policy needs independent validation. This is a one-step request or stop decision. The comparison covers identity alone, paired marker evidence and the combination with local cues. It does not solve multistep general acquisition or change the Q35 recognition benchmark.

## Evidence and limits

* [Reference, development and primary patterns](patterns.tsv) use 12 known verbs. Reference training uses 288 statements, two pairs and 72 distinct masked patterns after deduplication. Development uses 96 statements and 24 forms with different names. Primary uses six fresh names and six actual pairs among 15 possible. The roster yields 360 ordered candidates. Name assignment is external to the decoder vocabulary. No unrestricted name extraction or open-vocabulary inversion is established.
* The [initial plan](https://github.com/yubi-OS/yubiOS/commit/53e4f649400e183be1438db0ae3a33faa91b3eb2) preceded the [first prediction lock](https://github.com/yubi-OS/yubiOS/commit/76f3c5747f0f595ec9ad9d7b2d7f4bf9fa51b519). The [transfer lock](https://github.com/yubi-OS/yubiOS/commit/e341e31fa8a54456dbf14912e392885469f03654) preceded its outcome join. Authors constructed labels and templates. These are procedural separations, not external blinding. The interval resamples 12 verbs, conditional on this fit and constructed language, with 9,999 draws and seed 34241.
* The archived Cloudflare Workers AI @cf/baai/bge-m3 banks hold 2,136 new float32 rows including candidate and marker rows. Q40 reuses the [archived challenge](../grounded/challenge-receipt.json). Each query accesses its own two substitutions by exact key. A shared cache avoids embedding repeated strings. The marker templates are constructed from the source at inference, with no access to the reverse observation. Reversing slot order is an algebraic check. Reverse examples in the corpus test semantic correctness.
* [Checksums](SHA256SUMS) and [offline replay](../../../../tools/rbf-field/RELATIONS.md) cover inputs, locked outputs, controls and scores. The review is generated in the RBF workflow. This is an advisory research path with no hosted changes. Next test independently written statements, unseen verbs, more than two names, negation and unsupported cases with calibrated abstention.
