# OMN-258 and OMN-266 · What the source warrants

Run from the repository root with the Q66c environment and saved dependency arcs. The default command compares the [aggregate receipt](evidence.json), all [192 per-report records and joint assignments](evidence-traces.json), and their original fingerprints. Use `--write` only to regenerate. The new rules are opt-in and Q65e stays frozen.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/rbf-field/q66d_evidence.py
python -m pytest -q tools/rbf-field/test_q66d_evidence.py tools/rbf-field/test_q58_runtime.py tools/rbf-field/test_q59_joint.py
```

Each report has six reader results. The three entries of each result are the delivered state, observed absence pair if available and the list of asserted inputs with their spans. The list follows the receipt’s `field_order`. The `joint` group records the exact assignment and truth combinations. Hash each group with `hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()` to check against the original receipt.

## Absence is an observation

The [80 controls](evidence-panel.json) use eight fixed dyads and ten variations each. They include a confirmed transfer, a denial, an explicit absence, an uncertain absence, a quote, a missing log, a plan, a question, opposite signed clauses and a denial next to a possibility. A denial retains a signed frame. A plan, a question, a quotation or a missing log leaves the answer open. A silent reader supplies no outcome, so it receives no credit for identifying either absence or uncertainty.

Only an entire sentence of the form “No transfer occurred between A and B.” or “There were no transfers between A and B.” with distinct names licenses the new absence result. An otherwise silent reader defers. Both new rules were designed with these constructions in view. This is a controlled regression test. It does not establish broad coverage of negative language.

| Reader | Right outcome and exact events / 80 | Exact event multisets / 80 | Silent | Incorrect deferral | Partial reports | Extra facts |
|---|---:|---:|---:|---:|---:|---:|
| Q65e | 48 | 80 | 32 | 0 | 0 | 0 |
| Q66b | 60 | 80 | 16 | 4 | 0 | 0 |
| Q66c | 60 | 80 | 16 | 4 | 0 | 0 |
| Q66c with absence rule | 80 | 80 | 0 | 0 | 0 | 0 |
| Dependency spans | 44 | 77 | 33 | 2 | 1 | 0 |
| Dependency spans with absence rule | 77 | 77 | 0 | 2 | 1 | 0 |

The first four paths returned all 40 signed facts. The two span paths returned 37. A passive statement alone cannot communicate the meaning of an empty list. All six readers use the same extra outcome sentence, optional pair and source offsets. Every matched output survived independent text parsing. Zero unresolved outcomes became asserted absences. This measures the new envelope with frozen readers. No claim is made about old codecs carrying those distinctions unaided.

The [archived Q66c panel](../q66c/trial/source.json) has four inventory descriptions labelled empty. None explicitly asserts that no transfer occurred. Q66c's 63/72 includes one silent inventory. Under the stricter rule both Q66c and its extension recover 62 outcomes with exact events and 93/101 facts. Crediting silent inventories would recover 63 for the original again. The new rule does not fix the remaining four partial reports or two incorrect deferrals there.

## Joint identity and truth

The bridge retrieves source sentences using Q58's index. The prose reader supplies six content fields and a predicate citation. The Q58 grammar supplies a fallback only where no event was extracted. Complete cited sentences must verify every retained field. Source scope outranks the prose reader's unresolved day. Quoted or planned bounds cannot exclude another event. Omitted scope stays ambiguous. If there is no matching proposal, a sentence is unsupported, more than six positive mentions are involved or the assignment budget is exhausted, the bridge defers. The default budget is 256 scope assignments.

Each feasible assignment yields allowed partitions of its positive mentions and possible claim truth values. Denials and zero totals constrain the ledger without adding a positive occurrence. A shared slot implies shared occurrence only under an actual scoped limit. Store the union of the assignment-specific products. Crossing the final marginals would create impossible worlds.

| Four reports | Pairwise only | Plus count cap | Direct enumeration | Bridge partitions | Joint pairs |
|---|---:|---:|---:|---:|---:|
| MMMN | 15 | 14 | 11 | 11 | 12 |
| MMNN | 15 | 14 | 12 | 12 | 13 |

The receipt’s `joint.four` values count joint pairs, the last column. The solver test also projects those pairs onto distinct partitions. M permits either morning location, N either shift at North. Both examples have sixteen assignments. Q66c contributed five of eight mentions, and the closed parser supplied the other three. All nine Q59 rule combinations agreed with the original solver. The reverse claim was contradicted in the three with actual North limits and unknown in the other six. In the extra deck `[0,3,5,1,3,6]`, partition `011` permits either truth value, while `012` permits true only. The product of marginals adds one impossible pair. Rewriting selected facts in active voice and solving again preserved the evidence fields, source indices, possible keys, witnesses, partitions and truth on all 18 supported runs. The tests also cover conflicting premises, invalid spans and incorrect candidate frames.

## Historical delivery

The 40 archived letters have 33 labelled assertions. Within a document, each predicted span can match one reference predicate by overlap and all seven fields. Q65e recovered none. Q66b and Q66c each supplied one incorrect proposal. The span reader recovered 12 with zero extras, leaving 21 extraction misses. All 40 full letters fall outside the Q58 grammar. Consequently all 12 correct readings remain unverified and none can authorize an exclusion. This abstention concerns what the solver can warrant.

In a parallel delivery test on those same 12 proposals, the historical passive codec retained eight and failed on four. The explicit SSM/7 text format retained all 12, including their predicate offsets in the outcome envelope. The two losses are measured on parallel paths. Adding constraint abstentions to passive losses would count some records twice. Typed serialization does not recover missing facts or verify the supplied text.

The [receipt](evidence.json) records inputs, checksums of per-report outcomes and offsets, ordered field names, group totals, solver outcomes and a checksum of the locally reconstructed witnesses. A matched fact requires both polarity and the other six fields. Event-only success can include silent controls. The strict outcome metric additionally requires the outcome label and unchanged delivery. The last check is separate from correctness against annotations.
