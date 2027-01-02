# Q67e · Human-adjudicated predicates and argument roles

[Evaluation plan](PLAN.md) · [Local adapter](../../../../tools/rbf-field/q67e_propbank.py) · [Tests](../../../../tools/rbf-field/test_q67e_propbank.py)

## What the human judges settled

[Palmer, Gildea and Kingsbury (2005), pp. 85–86](https://aclanthology.org/J05-1004.pdf) describe two blind passes and human adjudication of role assignments and frameset choice. [LDC2004T14](https://catalog.ldc.upenn.edu/LDC2004T14) identifies the release as PropBank I. The distributed `propbank/README` defines the `gold` tag as double annotation followed by adjudication. The accompanying `NOTES.txt` confirms this for the release. Table 2 of the paper reports pre-adjudication role classification agreement of 0.98 and kappa of 0.96 for numbered arguments on nodes both annotators selected. These are corpus-wide statistics. The public archive supplies final decisions. It cannot reconstruct agreement or adjudication counts for this subset.

The evidence covers predicate senses, syntactic references to arguments and explicit modifier tags. A verb can refer to a hypothetical, a future plan, a figurative action or a reported proposition. Human labels here do not certify an asserted transfer, an exact numerical count, a date or narrator commitment. A missing argument tag supplies no evidence of denial. A missing negation tag is not a positive truth judgment.

## Sample and mapping

The adapter takes every `gold` record of the seven listed senses in the intersection with the [NLTK Treebank sample](https://www.nltk.org/howto/corpus). All 199 combined tree files enter the search. In the pinned ZIP this exceeds the file count stated in its older README. The selection spans 94 documents, 227 distinct sentences and 237 predicate anchors. One anchor carries two propositions with different recipients. The denominator therefore contains 238 propositions. None had a non-gold tag or unresolved core-role pointer. This is an SSM external sample selected by predicate, with no official held-out status claimed for other studies.

The role mapping follows the XML definition of each frameset in the archive. The first six verbs match the Q55 vocabulary. Receipt is a separate direction and vocabulary control.

| Frameset | ARG0 | ARG1 | ARG2 | Records | All three visible |
|---|---|---|---|---:|---:|
| give.01 | Giver | Thing given | Recipient | 60 | 45 |
| lend.01 | Lender | Thing lent | Borrower | 2 | 1 |
| mail.01 | Mailer | Letter | Destination | 2 | 1 |
| sell.01 | Seller | Thing sold | Buyer | 92 | 8 |
| send.01 | Sender | Thing sent | Destination | 15 | 7 |
| show.01 | Presenter | Thing shown | Viewer | 28 | 0 |
| receive.01 | Receiver | Thing received | Origin | 39 | 6 |
| **Total** | | | | **238** | **68** |

The projected actor and recipient follow ARG0 and ARG2 respectively, reversed for receipt. The item follows ARG1. The projection preserves the verb. A receipt cannot identify a dispatch method. The printed arguments for show or sell describe their own frames. The mapping alone does not establish a physical handover.

## Measurement

The reader sees the sentence once, with a single space between visible Penn tokens. No trigger, parse, argument, neighboring sentence or frame name enters inference. The scorer keeps empty tree terminals for addressing, removes them from visible text and resolves pointer heights from each terminal. A comma joins split constituents in order. Each visible member of a trace chain is an alternative. A labeled leading preposition may be removed. Other words, including quantity modifiers and determiners in noun phrases, stay in place. The local cross-check with the [NLTK PropBank reader](https://www.nltk.org/howto/propbank.html) version 3.9.2 matched all 238 sentence and primary anchor readings and all 530 nonempty core-role chain realizations. Distinct visible roles and chain realizations have different denominators.

A trace can cover a predicate while deferring. An eligible output must assert a frame whose half-open source span contains the primary verbal token and whose verb matches the lemma. A role hit requires exact case-folded, whitespace-normalized text. This strict comparison measures whether the frame carries the labeled phrase. It gives no credit for synonyms, pronoun resolution or shedding a modifier. A direction requires both endpoint phrases in one eligible output. A triple also requires the item in that output. The vocabulary counts test the same phrase criterion against the Q55 field inventories. Reports without output remain in the denominator.

These are per-proposition coverage counts. An output can cover more than one annotated proposition. They do not measure one-to-one event alignment, precision or assertion correctness. PropBank labels do not mark every other possible target under the SSM schema. Only explicit ARGM-NEG marks enter the negation recovery diagnostic. The 238 rows share sentences and documents. No independence or general population estimate follows.

## Reproduce the intake locally

The NLTK sample README specifies non-commercial use. Keep the text, identifiers and individual traces local. The two pinned [NLTK archives](https://github.com/nltk/nltk_data/tree/550b6625bcef1f2abff2ff770a5a0d272c9c6b2a/packages/corpora) are read directly from ZIP files. From the repository root, for permitted local research, use the following shell commands.

```bash
set -eu
wsj=$(mktemp -d)
base=https://raw.githubusercontent.com/nltk/nltk_data/550b6625bcef1f2abff2ff770a5a0d272c9c6b2a/packages/corpora
curl -fsSL "$base/propbank.zip" -o "$wsj/propbank.zip"
curl -fsSL "$base/treebank.zip" -o "$wsj/treebank.zip"
python -B tools/rbf-field/q67e_propbank.py "$wsj"
python -B -m pytest -q tools/rbf-field/test_q67e_propbank.py
```

The adapter verifies both SHA-256 digests before opening either archive. In the integrated replay, pass only the text values from `load(wsj)` to the source reader. Score the resulting list of traces in that order with `score(wsj, traces)`. The optional `--traces` argument accepts a local JSON array of such lists. The executable prints only aggregates and input fingerprints.
