# OMN-256 · Competing requests and agenda items

**Keep the wide Q65e teacher.** On 1,024 reports with competing proposals, teacher weighting prevented five net errors relative to the unweighted pair model. It still lost 34 complete facts against Q65e. Both learned variants broke five of the teacher's 497 correct clean readings and repaired none.

This retrospective check uses the [Q65e primary panel](../q65e/README.md) and the unchanged [pair models](../../../../tools/rbf-field/q66c_predicate.py). The two heads train on the same 233 decisive verb disagreements from 3,072 earlier Q66b reports. The prefix won 93 and the teacher won 140. The focal variant gives teacher wins twice the weight. Neither learner fits to these Q65e results. These are familiar synthetic templates and vocabulary. They supply no independent evidence about unrestricted prose.

## Matched choices and returns

Each report has a clean version, a proposal with neutral wording and one where the proposal itself is negated. The participant order and target assertion polarity vary within each family. The selector sees no source wording. We recomputed both Q65e winners on their own nine- and 29-position menus and checked every position against the sealed choices. Both learned variants see the same ordered 29 candidates, score the two finalists using the same cosine differences and can override only on a verb disagreement. No extra embedding enters either model. Five missing routes count as failures.

| Policy | Requests / 512 | Agenda / 512 | Direct / 1,024 | Passive / 1,024 | Full return / 1,024 | Repairs / harms vs teacher | Clean return / 512 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Teacher | 416 | 462 | 878 | 874 | 878 | 0 / 0 | 497 |
| Prefix | 328 | 394 | 722 | 718 | 722 | 17 / 173 | 490 |
| Margin | 391 | 448 | 839 | 835 | 839 | 9 / 48 | 492 |
| Focal | 396 | 448 | 844 | 840 | 844 | 8 / 42 | 492 |

The passive receiver independently checks the sender. Full return re-embeds each selected caption using its archived embedding, generates another 29 offers and decodes with the same Q65e wide receiver for all four policies. Per routed competitive report, the teacher and both learned policies use 29 first-pass slots, or 29,551 total. The two learners additionally compute the nine-position winner from that prefix and one small linear comparison on verb disagreements. Fixed prefix alone needs 9,171 first-pass slots. The common return uses another 29 slots per routed report. These are logical costs before cache reuse.

| Correct field or subgroup after full return | Teacher | Prefix | Margin | Focal |
| --- | ---: | ---: | ---: | ---: |
| Sender and recipient, each | 951 | 951 | 952 | 952 |
| Verb | 938 | 813 | 893 | 900 |
| Polarity | 1,019 | 949 | 1,016 | 1,017 |
| Quantity and object, each | 1,019 | 1,019 | 1,019 | 1,019 |
| Complete denials / 512 | 423 | 383 | 401 | 400 |
| Complete swapped roles / 512 | 432 | 352 | 418 | 419 |
| Proposal first / 512 | 427 | 353 | 415 | 417 |
| Proposal last / 512 | 451 | 369 | 424 | 427 |

The focal model overrode 60 teacher choices. It fixed eight verb readings, broke 46 and introduced two polarity errors. Roles gained one correct sender and recipient. The margin variant overrode 69, fixed nine verbs, broke 54 and introduced three polarity errors. Field errors can overlap. The matched pair comparison isolates weighting only between those two learners. Teacher versus either learner also includes the effect of adding Q66b supervision.

## Replay

Use the verified primary input directory and installed weights from the [Q65e guide](../q65e/README.md). The [script](../../../../tools/rbf-field/q66c_proposal_check.py) checks the frozen choices, feedback stream, baseline counts and repair identities. It verifies the saved output by default. Use `--write` only to regenerate it.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python tools/rbf-field/q66c_proposal_check.py "$e" "$weights"
```

[proposal-check.npz](proposal-check.npz) contains a JSON string in `summary`, including both clean and competing subgroups. For each routed report, `positions` gives the zero-based panel row, prefix winner and teacher winner. The 29 columns of `direct` are offer cosines minus the teacher cosine. For each distinct selected caption, `returns` gives its Q65e caption index and second winner. The corresponding `feedback` row contains the 29 ordered return differences relative to that winner and `passive` contains the signed sender margin. No embedding vectors are included.
