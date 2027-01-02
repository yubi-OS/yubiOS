# OMN-262 · Can a re-embedded caption repair an unfamiliar verb?

**One residual edit raised complete direct facts from 95 to 112 out of 224.** The six-verb first-option reader lost every newly recovered verb during readback. Additional sender edits sometimes displaced correct interpretations. Keep the default and the inventory checks unchanged.

The [protocol](RESIDUAL-PLAN.md) was saved before scoring. This is a development replay of already exposed [Q66c](../q66c/trial/README.md) inputs. Each of the 32 vocabulary groups contains one positive report with familiar words and four substitutions. The other 64 controls vary number and sign within 16 blocks. Counts include eight missing routes. No result establishes generalization or an independent replication.

## A bounded change at the decoder

The [decoder](../../../../tools/rbf-field/q66d_residual.py) starts with the unfiltered Q66c wide choice. It sees the target vector, the current caption, its re-embedding and fixed reference geometry. The six native verbs expand to 56 using earlier Q66 and Q66b forms. No input text, target word, opposite observation or answer is used to generate a substitution. Cached keys supply embeddings of exact generated strings only. A fixed inventory cannot generate arbitrary new words. None of the 112 reference sentences equals a tested sentence.

Let $x$ and $h_t$ denote unit vectors for the observation and current caption. Let $A,B$ be the two matrices of unit reference rows. With $P=(A+B)/2$, rank each alternative $j$ to the current verb $v$ by

$$
r_t=x-h_t, \qquad s_j=\cos(r_t,P_j-P_v).
$$

The alignment control uses centered matrices $U,V$ of $A,B$ respectively. For a row residual, replace the two arguments to the cosine by

$$
r_t U^\top (U U^\top + 0.03 I)^{-1} V, \qquad B_j-B_v.
$$

This uses a fixed dual ridge fit on paired contexts. [Vec2Text](https://aclanthology.org/2023.emnlp-main.765/) motivated re-embedding the current proposal. [ALGEN](https://aclanthology.org/2025.acl-long.1185/) and [Zero2Text](https://arxiv.org/abs/2602.01757) motivated testing alignment. We use one encoder, freeze the map before decoding and have no learned prose generator in this step. These are narrow controls inspired by the papers.

For either method, rerank the remaining members of the initial three-verb shortlist after each attempt. Zero-length comparisons receive score zero. Round proposal cosines to 12 decimal places and break ties in vocabulary order. A candidate key $g$ replaces $h_t$ only if $x^\top(g-h_t)>10^{-10}$. This reduces squared residual by twice the gain. It gives no semantic guarantee. Stop below residual norm $10^{-10}$ or after three attempts. Each proposal uses active wording, so 51 of 216 starts also permit a surface change. Among the other 165 starts with unchanged rendering the first residual edit still improves direct recovery from 95 to 109.

## Results

All accuracy counts use 224 as denominator. The same frozen Q55b first event option reads each selected embedding without seeing the caption. The separate archived 29-option readback scored 95 for both unedited readers. The table uses the common first-option reader throughout. Drift counts a change among exact match, opposite polarity with every other field fixed, a different fact and missing output. Stable errors require the same wrong complete frame before and after readback.

| Sender | Direct | Verb | Wrong new verbs | Readback | Drift | Stable errors | Cumulative extra positions | Distinct edits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Q65e | 95 | 155 | 0 | 84 | 11 | 111 | 0 | 0 |
| Q66c | 95 | 155 | 0 | 84 | 11 | 111 | 0 | 0 |
| Residual 1 | 112 | 182 | 24 | 84 | 30 | 62 | 213 | 210 |
| Residual 2 | 112 | 176 | 33 | 84 | 30 | 55 | 426 | 407 |
| Residual 3 | 110 | 175 | 34 | 83 | 31 | 55 | 639 | 604 |
| Alignment 1 | 110 | 181 | 23 | 84 | 28 | 68 | 213 | 209 |
| Alignment 2 | 111 | 182 | 26 | 84 | 29 | 62 | 426 | 403 |
| Alignment 3 | 111 | 181 | 27 | 84 | 29 | 61 | 639 | 604 |
| Cosine over union | 110 | 175 | 35 | 83 | 31 | 54 | 890 | 833 |

* Each sender reproduced all 64 controls literally and none of the 160 register reports literally. The latter have a prefix outside the renderer. All senders got both roles right on 127, object and sign on 216. Quantity was correct on 216 for Q65e and 202 for Q66c and every edit. The identical direct baseline totals conceal 14 different choices.
* The first residual edit changed 55 verbs. Of these, 31 matched the target verb, 24 did not. It repaired 18 complete facts and broke one. All 18 repairs came from the 32 verb-only substitutions. Exactly 18 target verbs were expressible in the wider inventory. The other 14 remained beyond reach. Across 96 reports with unavailable names, 88 substituted familiar participants, eight lacked a route and none recovered the complete fact.
* The first edit offered 113 complete facts counting each Q66c start and its edit together. The larger union still offered 113 and selected only 110. The correct answer can have a lower cosine. Across familiar register controls, direct recovery fell from 31/32 to 30/32 after one residual edit and 28/32 after three.
* The starting bill is 6,264 logical candidate positions per arm, 29 on each routed row. Three residuals were below the stopping threshold initially. The two edit runs made 1,278 attempts. Their union required 833 distinct keys, of which 777 were newly embedded. There were also 112 reference keys and two restored starting keys. This is a batched acquisition experiment. All shortlisted keys were prefetched, so first-step cost in the table describes a lazy implementation. The common readback used 1,040 distinct keys across all arms.

## Post hoc receiver diagnostic

The six-verb reader cannot emit any of the 18 repaired predicates. To check whether the transferred vector still carries them, the [receiver](../../../../tools/rbf-field/q66d_residual_receiver.py) takes the transmitted key as its query, generates Q55b's initial caption and ranks one alternative from the residual against that caption's own re-embedding. It receives neither the original query nor the sender's selected verb. A forced substitution here uses ranking alone, without buying a check of the proposed replacement.

After sender residual step one, 143 receiver residuals were below threshold, two lacked the initial re-embedding, eight lacked an event route and 71 generated an extra proposal. Keep the initial output wherever no proposal is available. Forcing the proposal when available scored **96/224**, up from 84/224. An oracle choosing between both options could reach 97/224. The new option recovered 13 of the 18 repaired facts. The same experiment at unedited Q66c stayed at 84/224. Either option reproduced the sender frame in 192 cases, split evenly between 96 correct and 96 incorrect. Faithful readback can repeat a mistake. This exploratory comparison needs independent testing before deployment.

## Reproduction and boundaries

The [scores](residual.json), [fingerprints](residual-inputs.json), [ordered sender edits](residual-edits.json), and [aggregate receiver scores](residual-receiver.json) contain no raw embeddings. The [scorer](../../../../tools/rbf-field/q66d_residual_score.py) reconstructs choices before joining labels. Reproduce the public recount from the repository root with the [research environment](../../../../.github/lean/requirements-research.txt).

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
python -B "$t/q66d_residual_score.py"
python -B "$t/q66d_residual_receiver.py"
python -B -m pytest -q "$t/test_q66d_residual.py"
```

The public edit receipt contains one record per Q66c row. It reports `q65e_minus_q66c` for the starting comparison, agreeing with the archived comparison within 4.45e-16 on routed inputs. A missing route carries null. Each method lists only actual attempts in chronological order, without padding. Each `index` is a zero-based verb position in the code's fixed order. The value `cosine_minus_q66c` subtracts the starting Q66c cosine. Subtract the last accepted difference (initially zero) to obtain the gain.

The public recount checks 1,278 attempts, shared keys, acceptance, union selection and direct scores. It treats proposal IDs and stopping as observations. It checks arithmetic consistency of published delivery and receiver aggregates only. Readbacks, receiver decisions, prototype scores, unattempted alternatives, residual norms and vector coordinates are withheld. No per-report receipt includes any caption or a representation of its readback. The private replay reproduced all public decisions and the original delivery and receiver totals.

Full numerical verification uses private directories `primary` (Q65e), `prior` (Q66b), `trial` (Q66c) and `extension` (new embeddings and numerical traces). Keep this base outside the checkout. With those inputs run

```bash
python -B "$t/q66d_residual.py" verify "$base"
python -B "$t/q66d_residual_score.py" --base "$base"
python -B "$t/q66d_residual_receiver.py" --base "$base"
```

The first command regenerates the private rankings and returns. It checks the public projection and all sender and delivery totals. The last two use the saved private sender trace. To reconstruct an absent extension, use `q66d_residual.py refs "$base"`, embed each string in the resulting `extension/refs.json` in order, then repeat for `edits`. Each matching `.f32` contains little-endian Cloudflare BGE-M3 CLS rows of 1,024 float32 coordinates. Check the fingerprints before drawing conclusions about service drift.

Use a separate scratch output directory for a deliberate rebuild. The following sequence keeps all private numerical traces under the private base and writes only allowlisted edit observations and aggregate results alongside the input fingerprints.

```bash
python -B "$t/q66d_residual.py" run "$base" --out "$out"
python -B "$t/q66d_residual_score.py" --base "$base" --write "$out"
python -B "$t/q66d_residual_receiver.py" --base "$base" --write "$out"
```
