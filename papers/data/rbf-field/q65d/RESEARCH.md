# Q65d research notes

Q65c won the main recognition comparisons. Its last panel still missed the agenda direction floor and promoted three attributed claims. These are two different errors. A vector can pick the wrong sender from the right menu. A source reader can reconstruct all fields correctly and still have no reason to assert the embedded proposition.

## What changed and why

| Research | Implication for SSM | Boundary of this test |
| --- | --- | --- |
| [Positive-congruent training](https://arxiv.org/abs/2011.09161) and [backward-compatible prediction updates](https://arxiv.org/abs/2107.01057) | Measure the transitions from correct to wrong separately from the reverse. Preserve a reference sender when the evidence for changing it is weak. | We use an inference constraint. We have no theorem that the constraint prevents every regression. |
| [Constrained inference in semantic role labeling](https://aclanthology.org/Q15-1003/) and [pairwise kernel ridge regression](https://arxiv.org/abs/1606.04275) | Learn a contrast between the two supplied participants and rank coherent, offered frames. Direction and predicate evidence have different roles. | Our signed incidence features, two responses and within-triple penalty are specific to this trial. We did not implement the papers’ full parsers or two-step algorithm. |
| [Factuality as modal dependency parsing](https://aclanthology.org/2021.acl-long.122/) | Distinguish the narrator’s commitment from what a quoted or reported source claims. Link a supporting expression to one proposition. | This is a local grammar over six transfer predicates. A recorded claim is not proof of an external event. |
| [FEVER](https://aclanthology.org/N18-1074/) | Withhold on inadequate evidence. A supported negative statement has different semantics from missing support. | These reports supply the evidence. There is no open-world retrieval test. |
| [Contrast sets](https://aclanthology.org/2020.findings-emnlp.117/) and [CheckList](https://aclanthology.org/2020.acl-main.442/) | Hold the proposition fixed and vary what the follow-up licenses. Measure the intersection of three correct judgments. | The 144 judgments share 48 propositions and 24 response patterns. Treating them as independent would inflate precision. |
| [Paired testing for NLP](https://aclanthology.org/P18-1128/) and [Learn then Test](https://arxiv.org/abs/2110.01052) | Choose the reader on earlier data. Keep matched units together, freeze the rule and evaluate all required conditions on a separate panel. | We retained the original paired procedure. We have no distribution-free guarantee, no correction across repeated research rounds and no estimate of unrestricted prose risk. |

## Development choices

We fit three diagnostic models, each holding out one entire earlier Q65c study. Each fit used the other two studies. We examined mixtures of historical and corrected predicate scores, mixtures of role fields, and locks on changes to the matched Q56 sender. Those panels are development data. The final model uses all three. We kept the existing role term inside the rank, used the two learned pair scores for permission to change the sender and mixed in the corrected target predicate at one half under competition and one quarter otherwise. The older sender and learned scores share an embedding and can make correlated errors. Three dissenting scores count as one decision rule.

The 24 historical attribution pairs informed scope development. The reader treats a bare report of another person's statement as insufficient evidence. Some labels in the first Q65c trial counted a clerk attribution as affirmative. That change of convention matters for historical positive comparisons. The archive regression tests the registered **negative** controls. It cannot establish unchanged recall of every historically accepted assertion.

See [the prospective protocol](PLAN.md), [equations](../MATH.md#q65d) and [dataflow](../DATAFLOW.md#q65d) for the comparisons, results and limitations.
