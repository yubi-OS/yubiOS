# Q59 · Can a source reader recover unfamiliar names and scoped denials?

[Panel](panel.json) · [Per-report receipts](results.json) · [Reader](../../../../../../tools/rbf-field/q59p_source.py) · [Evaluation](../../../../../../tools/rbf-field/q59p_measure.py)

Each hand-authored panel has eight affirmative reports, their eight matched denials and eight cases requiring deferral. Across panels the 32 names and 16 transfer verbs on the paired reports are disjoint from each other and the Q55 transfer vocabulary. A denial negates the exact statement. It need not assert that the quantity was zero. The examples use “it is not the case that” for object passives to avoid treating a subject like “exactly three parcels” as inside a later negation.

The panel was fixed before the source reader was written. Its author also wrote the reader and labels. Both panels exercise a declared source grammar and an expanded verb table. They measure coverage of this small fixture. Only Q55b faces vocabulary it was never given. Neither panel independently establishes open-domain generalization.

| Reader | Frames A /16 | Frames B /16 | Both signs correct /16 pairs | Incorrect deliveries | Deferred targets /32 | Guard deferrals /16 |
|---|---:|---:|---:|---:|---:|---:|
| Frozen Q55b caption parser | 0 | 0 | 0 | 0 | 32 | 16 |
| Argument order and passage-wide negation | 7 | 9 | 7 | 12 | 4 | 16 |
| Source clauses and local negation | 14 | 14 | 14 | 0 | 4 | 16 |

The first row applies the fixed caption parser directly to the source. It is separate from the bare-vector experiment. The second row keeps the third row’s syntax gate, pronoun resolution, quantities, verbs and items. It assigns roles by argument order within the transfer clause and treats a negative anywhere in the passage as a transfer denial. This lost ten role readings and two polarity readings. An unrelated negation about a printer or terminal reversed both affirmative transfer readings in that context.

The reader returned eight correct frames in the eight single-antecedent pronoun cases. It deferred on both versions of the fronted, elided item in A08 and both versions of the parenthetical interruption in B08. It also deferred on competing antecedents, quotations, plans, conditionals, multiple transfers, missing actors, uncertainty about another statement and inexact quantities.

Character spans use zero-based offsets with the end excluded. A receipt binds the complete supplied text, transfer sentence and any antecedent. Replay checks the same source and every field. A successful match establishes what the text asserts within this fragment. It supplies no occurrence identity, reliable provenance, time, binding limit or external confirmation. Keep the full evidence for any later scope decision.

From the repository root, regenerate the receipt and run the checks offline.

```bash
python -B tools/rbf-field/q59p_measure.py
python -B -m unittest discover -s tools/rbf-field -p 'test_q59p*.py'
```
