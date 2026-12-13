# Q20 · Four questions along a signed class direction

**Yes, four targeted structural questions improved recognition and beat the shuffled-evidence controls on both sets of records.** The result depends on which evidence is available. We started with prose and asked about hidden fields. In the original Q19 direction, starting with fields and adding generic prose, the shuffle test still failed. Neither a unique benefit from lensing nor the need to personalize every request was established.

[Protocol](PLAN.md) · [Probe vocabulary](probes.json) · [Sealed requests](requests.json) · [Results](results.json) · [Transfer protocol](TRANSFER-PLAN.md) · [Nested results](nested/results.json) · [Stronger controls](controls.json) · [Run or inspect](../../../../tools/rbf-field/DIRECTION.md)

## What changed

| Test | Before | After | Repairs | Harms | Wrong → different wrong |
|---|---:|---:|---:|---:|---:|
| Primary, 159 original subjects | 70 (44.0%) | 87 (54.7%) | 17 | 0 | 2 |
| One per distinct starting text, 148 | 65 | 81 | 16 | 0 | 2 |
| Transfer, 172 new nested subjects | 94 (54.7%) | 108 (62.8%) | 15 | 1 | 2 |
| One nested subject per block, 86 | 43 | 53 | 10 | 0 | 2 |

A repair means a wrong prediction became correct. A harm means a correct prediction became wrong. Only the initial runner-up could replace the winner. In the primary test 41 errors could be repaired by choosing the runner-up and 48 had neither candidate correct. With nested subjects those counts were 47 and 31. The primary gain was 10.69 percentage points. The nested gain was 8.14 points. Both analyses keep every subject in the denominator, including the 85 original and 118 nested subjects with no confirmed question.

| Family | Primary before → after | Nested before → after |
|---|---:|---:|
| CreativeWork | 34 → 46 of 78 | 31 → 39 of 69 |
| Event | 2 → 2 of 16 | 1 → 1 of 7 |
| Intangible | 21 → 22 of 28 | 60 → 64 of 78 |
| Organization | 8 → 11 of 26 | 1 → 3 of 12 |
| Place | 5 → 6 of 11 | 1 → 1 of 6 |

Most primary repairs were CreativeWork. Event remained weak. The six candidate families included Action, but no evaluation subject in these two sets had that gold label.

## Experimental boundary

Q19 acquired generic prose for 159 of 220 property sets. Here we reverse the task. The starting point is that archived, cleaned name/headline/description vector. We hide property keys until the questions have been selected. The 61 cases without prose are ineligible. The original corpus and its prior outcomes were already known. Aggregate frequencies informed 16 hand-written probe groups. We chose the groups and rules before embedding them, without fitting their weights on query outcomes.

Cloudflare Workers AI BGE-M3 CLS supplied the 1,024-coordinate probe vectors and the new nested-subject vectors. Training uses the same 404 reference definitions. The [primary requests](https://github.com/yubi-OS/yubiOS/commit/4cba74c258850a57519b6ff5139e405315012328) and [nested requests](https://github.com/yubi-OS/yubiOS/commit/1479722c021dd6653d205b73c5ae2572009f8df4) were recorded before their answer matrices were generated. Each question asks whether at least one key in its group exists at the subject's top level. No field value, parent key, type annotation, target label or source ID contributes to the answers. Confirmed key presence can be a strong ontology clue. It does not verify that a field's value is correct. Empty and null values still count as key presence.

The counts of 636 and 688 represent simulated binary field-group checks against public records. We extracted all 16 answers locally to test the alternative policies. A group can have several keys, so four questions need not represent four equally expensive database lookups. No person was asked to supply answers.

## How the direction is derived

Use Q17's native normalized ×4 RBF scores to select A (leader) and B (runner-up). Keep this pair fixed across charts. Use S4's native and powered charts on the same ambient sphere, with reference-derived power 2.42423. Let $u$ be the chart's unit query and $r$ a unit reference. With uniform family priors define

$$
Z_c(u)=\frac{1}{n_c}\sum_{r\in c}\exp((u^Tr-1)/\tau),\quad
p_c=\frac{Z_c}{\sum_j Z_j},\quad L(u)=\log_2(p_B/p_A).
$$

The native temperature is 0.05. Powered temperature follows Q17's reference median-energy ratio. Every chart separately conserves $\sum_c p_c=1$. Let $\mu_c$ be the within-class mean of references weighted by those exponentials and divided by their sum. Differentiating log mean exponentials cancels the global partition and class counts. Project the resulting vector onto the tangent plane of the sphere:

$$
g(u)=\nabla_{S} L(u)=\frac{(I-uu^T)(\mu_B-\mu_A)}{\tau\ln 2}.
$$

Exchanging A and B negates the log ratio and the tangent. This is the signed reciprocal identity for the reading. No inversion property of the lens is assumed. For affirmative probe vector $v$, the geometric contribution is the cosine of $g$ with $(I-uu^T)v$, averaged over the two charts. A zero direction contributes zero. These are two local coordinate computations. We combine scalar alignments and never add vectors in different tangent planes.

For each chart compute five signed probe-to-class contrasts. With $C_K(v,c)$ the kernel cosine to the reference family mean from Q19, each contrast is $(C_K(v,B)-C_K(v,A))/2$. Use the degree-averaged Walsh kernels over eight median bits at degrees 1, 2 and 3 (8, 28 and 56 modes) and degree-three Legendre kernels on PC 1–3 and PC 4–6. The latter sum each sphere's seven harmonic components. The combined weight $w$ is half the mean tangent alignment plus half the mean of ten spectral contrasts. The Walsh component is discrete and separate from the derivative.

Ask about the two lowest and two highest weights, using stable probe order. With positive response indicator $b_j$, compute

$$
D_0=\log_2(s_B/s_A),\qquad D_1=D_0+\sum_{j\in Q} b_j w_j.
$$

Switch to B only when $D_1>0$. The $s$ values are the normalized RBF scores. The Gibbs log ratio supplies a direction, while the RBF ratio supplies the initial decision. Assigning one bit per unit of alignment and ignoring absent keys are exploratory choices. The result is a signed decision score with no posterior calibration. Asking different questions can change the result.

## Locked tests

Each Monte Carlo test uses 9,999 draws with seed 34220. The upper tail is (1 + draws at least as good as matched) / 10,000. The outcome is correct families. We permute complete answer records, preserving correlations between their fields, and rescore each recipient with its own frozen questions.

| Test | Primary, 87 correct | Nested, 108 correct |
|---|---:|---:|
| Unchanged native, exact paired two-sided p | 0.0000153 | 0.000519 |
| Whole-record shuffle, mean correct and p | 69.31 · 0.0001 | 90.61 · 0.0001 |
| Within unordered candidate pair, mean correct and p | 71.48 · 0.0003 | 93.47 · 0.0002 |
| Four random probes per record, mean correct and p | 80.26 · 0.0102 | 101.24 · 0.0060 |

The matched result passed all predeclared primary criteria. A reported 0.0001 is the Monte Carlo floor. The unique-text and one-per-block analyses also passed. Candidate-pair groups are uneven, with singleton groups fixed under restricted shuffling. Shared documents and source conventions limit exchangeability and external inference.

**Forward continuity.** Reapplying the signed update to the original Q19 44 generic responses gave 19 correct versus seven originally, 14 repairs and two harms. The matched score did not clear the response shuffle (mean 15.87, p = 0.0917). Q19's equal-vector fusion had yielded 14. This continuity analysis reused already acquired generic evidence and did not target the requests.

## How much of the mechanism is necessary?

| Probe policy and scoring | Primary correct | Nested correct |
|---|---:|---:|
| Native tangent only | 83 | 105 |
| Powered tangent only | 81 | 108 |
| Both tangents | 81 | 107 |
| Both charts, spectral contrasts only | 83 | 108 |
| Full four-question rule | 87 | 108 |
| All 16 with the full score | 94 | 117 |

Each ablation selects and scores its own probes. These comparisons cannot isolate a causal contribution. In the subsequent primary no-lens check, combining native tangent and native spectral evidence gave 88 correct, with 19 repairs and one harm.

**Stronger follow-ups.** Four common questions for everyone (financial, publication, media, premises) gave 83 primary correct. Asking the four most frequent questions within each competing pair gave 85. The individual policy's two-case advantage over this latter baseline had paired p = 0.50. Swapping requested question sets within each pair while keeping evidence fixed gave mean 84.75, upper p = 0.088. This differs from shuffling the evidence itself. We have evidence for informative answers and for an advantage over random requests. Extra value from tailoring questions to each individual remains uncertain.

Among 1,820 possible fixed four-question sets, 252 equaled or exceeded 87. The retrospective maximum was 95. In a post-hoc transfer comparison that first maximum in enumeration order scored 106 on nested subjects. The common four questions from the primary set scored **110** on nested subjects, two more than the adaptive policy. No policy was replaced or refitted after seeing these results.

## Two decisions to inspect

- P044 began with Organization versus Place at −0.0316. The geographic field group was present, contributing +0.1210. The resulting +0.0894 changed the candidate to Place, the correct family.
- N114 began with CreativeWork versus Intangible at −0.0152. A transaction field contributed +0.1218. The move to Intangible was wrong. A work can have offers associated with it.

## Provenance and next decision

The transfer analysis used the first occurrence of each cleaned nested text absent from the primary set, from 86 example blocks. Paths are recorded for source verification only. It was planned after seeing the primary result. The two studies share a collection and should not be pooled as independent replications. The next validation should hold out entire sources and compare a fixed questionnaire, pair-level questions and individual targeting at the same cost. Keep source labels unchanged and require review.

The [Schema.org examples](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-all-examples.txt) and [type hierarchy](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-current-https-types.csv) are release 30.1, adapted under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Gold follows the first listed parent. [Nested provenance](nested/manifest.json) · [Nested answers](nested/answers.json) · [Primary answers](answers.json) · [Model receipt](receipt.json)
