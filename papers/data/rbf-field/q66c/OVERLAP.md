# Q66c controlled trial exposure

The 5,120 controlled reports test recombinations of known vocabulary. The count fit shares **60 of 64 participant pairs** with the trial. Across the identifiable upstream training sets **all 64 pairs** recur. The trial cannot establish generalization to new participants, verbs or dyads. The 160 vocabulary probes and source-language studies have separate populations.

## Reproduce

From the repository root, with the public replay dependencies installed, hydrate the pinned public inputs once. The audit itself only reads local files. It verifies the Q65e archive and historical JSON panels, reconstructs label sets and replays published differences and delivery choices. No new embeddings or model fitting are required.

```sh
python tools/rbf-field/replay_split.py
python -B tools/rbf-field/q66c_overlap.py | diff -u papers/data/rbf-field/q66c/overlap.json -
python -B -m pytest -q tools/rbf-field/test_q66c_overlap.py
```

[Machine-readable results](overlap.json) give distinct key counts, intersections and zero-based trial indices. Each comparison uses target labels when available. An ordered pair keeps sender and recipient separate. A dyad ignores order. Facts match sender, recipient, predicate, quantity, item and negation exactly, ignoring dates, voice and background. Text equality is literal. A surface template replaces controlled names, items, verb forms, decimals and controlled number words with slot markers and lowercases remaining words. It retains punctuation, negation and order. These templates are descriptive proxies and do not determine grammatical equivalence.

## Which stages saw what?

Every row below shares all 16 names and six verbs with the trial. Columns count distinct shared keys. Training sets overlap and the rows cannot be added.

| Public training exposure | Dyads / 64 | Facts / 512 | Texts / 5,120 | Templates / 36 |
| --- | ---: | ---: | ---: | ---: |
| Q55 router, event class | 34 | 4 | 0 | 4 |
| Q55b roles and candidate generator | 34 | 10 | 1 | 4 |
| Q56 direction including Q55b | 34 | 11 | 1 | 4 |
| Q64b sign | 16 | 0 | 0 | 0 |
| Q65 field scores | 64 | 0 | 0 | 0 |
| Q65b specialist | 64 | 0 | 0 | 0 |
| Q65d paired contrasts | 24 | 0 | 0 | 0 |
| Q65e construction and target scores | 62 | 0 | 0 | 0 |
| Q66b dates | 52 | 0 | 0 | 8 |
| Q66c new quartets alone | 0 | 0 | 0 | 12 |
| Q66c full count fit | 60 | 0 | 0 | 16 |
| Measured primary union | 64 | 11 | 1 | 20 |
| Optional inventory gate, separate | 62 | 0 | 0 | 20 |

- Q55 event references and variants feed the router. Q55b corrects inflections and adds examples. Q56 adds matched transfers. The six-field comparison measures exposure even for heads trained on fewer labels. The router also used 2,699 historical prose and 4,802 caption rows whose full text sets were unavailable here. Encoder pretraining exposure is unknown. The union is a lower bound.
- Q65e reuses earlier scores. The audit reconstructs the Q64b sign examples and edits, checks Q65's 19,200 Q62–Q64b labels against the fit hashes, restricts the specialist to clean rows and checks the seven Q65c/d training panels. Candidate enumeration itself adds no learned rows.
- The count fit combines 3,584 new examples, 1,536 Q66b dates and 1,632 Q65e primary rows. Five folds group by dyad for out-of-fold count predictions during switch training. The final count head uses all 6,752. Of 6,747 routed examples, 2,304 disagreements trained the switch. The receipt gives class counts, but no individual row membership. The dyad split does not isolate earlier trained heads.
- The optional inventory gate uses Q66b train, trial and open examples plus Q66c pilot queries. All 5,376 texts contribute to text comparisons. The 128 missing fact labels contribute no semantic keys.
- All 1,632 Q65e primary preservation texts and facts entered count training. Day removal changes 384 strings, leaving 1,248 exact text hits and 1,632 fact hits. These are in-sample regression checks.

## Sensitivity of returned complete facts

The exact repeat at index 3153 was “10 books were shown to Milo by Ravi.” The 11 repeated facts cover 110 reports across nine dyads. After checking the four full returned totals against the published scores, the audit removed those reports and then, separately, every affected dyad. Each cell shows original count choice → event count choice with the same selector.

| Exclusion | Remaining | Wide menu | Nine options |
| --- | ---: | ---: | ---: |
| Repeated facts | 5,010 | 2,970 → 3,863 | 3,021 → 3,938 |
| Affected dyads | 4,400 | 2,585 → 3,364 | 2,627 → 3,428 |

The descriptive gain survives these exclusions. Both arms still use upstream models with participant-pair exposure. This post hoc check changes neither the registered decision nor the need for a prospective split covering every fitted stage.
