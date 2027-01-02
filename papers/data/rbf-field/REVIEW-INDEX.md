# PR 342 · Study and source crosswalk through Q66c

[Study index](QUESTION-AUDIT.md) · [Stages and measured results](DATAFLOW.md) · [Equations](MATH.md) · [Nine mathematical checks](REVIEW-MATH.md) · [Stage bibliography](SOURCES.md)

The technical review covers [base 1b1be364](https://github.com/yubi-OS/yubiOS/commit/1b1be364cb193708ff699e499d18ba3e0098f944) through [head df915135](https://github.com/yubi-OS/yubiOS/commit/df915135d879c30be1b2181e983e87941dd39edf). A history recount gives **855 commits** with author names OMNI-AGENT on 833 and Claude on 22. The reviewed index contains **76 numbered entries**. There are 66 main numbers plus 36b, 51b, 62b, 64b, 65b–e and 66b–c. Follow-ups inside a row and the parallel investigations below do not increase that count. The phase links point to the original evidence index at that head. Later audits clarify the conclusions without changing the historical tests.

## Four research phases

| Phase and original index | Protocol and measurements | What survived |
| --- | --- | --- |
| I · [Q1–16, 16 entries](https://github.com/yubi-OS/yubiOS/blob/df915135d879c30be1b2181e983e87941dd39edf/papers/data/rbf-field/QUESTION-AUDIT.md#L9-L24) | [Initial plan](PLAN.md), [kernel identities](RBF.md), [placement](reciprocal/placement.json), [decoder audit plan](ratios-review/PLAN.md), [facts](ratios-review/fact-audit.json), [signed return](reciprocal/signed/REPORT.md) | Q6 recovered 159/254 paths with stopping depth supplied. Q7 lacked a scaling window. Q11's interval crossed zero. Q12 improved packing while losing votes. Neither Q13 arm supplied a complete defining proposition on 24 terms. Q15 free text lost direction. |
| II · [Q17–44, 29 entries](https://github.com/yubi-OS/yubiOS/blob/df915135d879c30be1b2181e983e87941dd39edf/papers/data/rbf-field/QUESTION-AUDIT.md#L25-L53) | [Application](applied/REPORT.md), [acquisition](acquisition/results.json), [transfer lock](expansion/lock.json), [switch reliability](reliability/PLAN.md), [persistent decoder](conditioning/results.json), [transport plan](transport/PLAN.md), [checksums](transport/SHA256SUMS), [results](transport/results.json) | Agreement could lower coverage without improving accuracy. Q18 lost ten correct cases for one repair. Q39 improved cosine while missing complete definitions. Q44 preserved 88/96 roles, and the later 92 used the same rows. |
| III · [Q45–59, 16 entries](https://github.com/yubi-OS/yubiOS/blob/df915135d879c30be1b2181e983e87941dd39edf/papers/data/rbf-field/QUESTION-AUDIT.md#L54-L69) | [Q45 lock](verification/lock.json), [Q49 protocol](q49/protocol.json), [lock](q49/lock.json), [results](q49/results.json), [Q54 seal](q54/seal.json), [readback](q54/feedback-check.json), [Q56 validation](q56v/results.json), [partition witnesses](q58v/followup.json), [Q59 delivery lock](q59/full/delivery-lock.json), [results](q59/full/results.json) | Q45 missed superiority. Q54 feedback improved caption reconstruction but the authored texts were absent from the menu. [Lossless records](../../../tools/rbf-field/ssm_codec.py) preserve supplied information. Bare vectors still lose semantics. Pairwise identity plus a count cap can admit impossible joint groupings. |
| IV · [Q60–66c, 15 entries](https://github.com/yubi-OS/yubiOS/blob/df915135d879c30be1b2181e983e87941dd39edf/papers/data/rbf-field/QUESTION-AUDIT.md#L70-L84) | [Q60 plan](q60/PLAN.md), [return lock](q60/return-lock.json), [results](q60/results.json), [Q62 placement](q62/placement/), [Q65d trials](q65d/README.md), [Q66 plan](q66/PLAN.md), [Q66b seals](q66b/study.sha256), [Q66c lock](q66c/trial/LOCK.md), [scores](q66c/trial/scores.json) | Q60 lost 80 and eight facts on the two panels. Q62b's placement gains were vocabulary-bound. Q63 and Q64–65d missed criteria. Q66c returned 3,947/5,120 versus 3,030 at 29 positions. [Preservation](q66c/trial/preservation.json), [prose and empty decisions](q66c/trial/source-results.json) still block promotion. |

**Corrections carried forward.** Read [Q6 placement](PLACEMENT-PROTOCOL.md) with the depth constraint, [Q8](packing/RECHECK.md) with matched packing counts and [Q17](applied/REPORT.md) with the abstention denominator. Compare [Q24](recovery/controls.json) after free reconsideration, [Q29](adaptive/REPORT.md) at the stated price, [Q33](allocation/REPORT.md) against both baselines and [Q35](attainment/REPORT.md) in both directions. [Q46](passive/results.json) and [Q47](nearest/results.json) missed their replication floors. [Q48](order/results.json) measures order-odd **energy**, a squared-norm fraction. In [Q49 validation](MATH.md#axis), 0.99074 mean squared alignment coincided with only 1,592/3,200 correct directions.

**Q53 calibration.** The [protocol](q53/protocol.json), [seal](q53/seal.json), [results](q53/results.json) and [follow-up](q53/followup-results.json) separate retrieval and inference. The [ten-bin error](MATH.md#q53) rose from 0.010 on disjoint SICK to 0.390 on ConjNLI and 0.451 on the CommitmentBank proxy. Retrieving 283/288 assigned passages led to only 97 joint successes. Confidence did not transfer reliably.

**Q65e promotion.** The [plan](q65e/PLAN.md), [seal](q65e/seal.json), [recount](q65e/recount.json), [gates](q65e/gates.json) and [warrants](q65e/warrants-results.json) cover one controlled trial. Competitive complete facts were 878 versus 343 for matched Q56 at 29 offers and 722 versus 395 at nine, each out of 1,024. All 16 preservation checks passed. There were zero false assertions on 96 matched warrant controls, but 17 of 48 confirmations were missed, as were all eight out-of-vocabulary events outside the authored floor. The six true flags include the joint decision. [Commit 814](https://github.com/yubi-OS/yubiOS/commit/2b0c1edbc06a2b3a7e9f88b085a9098ffa417e08) made Q65e the [standard-kit default](DATAFLOW.md#q65e-default) for 29-offer decode, both judge endpoints and source events with span binding. Q56 remains explicit. This is a bounded workflow decision. [New exposure checks](q66c/OVERLAP.md) and [human confirmation requirements](q66c/HOLDOUT.md) limit broader claims.

## Parallel studies and external methods

| Investigation | Local evidence | Interpretation |
| --- | --- | --- |
| Group Actions and Signed Products | [Group plan](symmetry/PLAN.md), [results](symmetry/results.json), [product plan](phase/PLAN.md), [results](phase/results.json), [native control](phase/native-results.json) | [GRAPE](https://arxiv.org/abs/2512.07805) motivates relative position actions. [Liu](https://arxiv.org/abs/2611.38136) supplied an analogy for [finite signed products](MATH.md#signed-products-and-semantic-direction). Neither supplies a semantic-direction theorem. |
| Entropy | [Plan](entropy/Q46.md), [ledger](entropy/ledger.json), [flow](entropy/flow.json) | Seven diagnostics share one investigation. Earlier Q44–48 outcomes retain their own criteria. |
| Nexus, Powers & Ratios, Projected Readers | [Nexus plan](nexus/PLAN.md), [agreement](nexus/agreement.json), [powers plan](powers/PLAN.md), [lock](powers/cycle-lock.json), [results](powers/results.json), [reader plan](turn/PLAN.md), [results](turn/results.json) | Concentration, shared error, phase, prior sensitivity and return stability test different properties. A stable wrong choice remains wrong. |
| G1–G4, G5 and pi_phi | [Plan](constants/PLAN.md), [incidence](constants/incidence.json), [recurrence](constants/recurrence.json), [G5 lock](constants/archimedes/exchange-lock.json), [G5 findings](constants/archimedes/README.md), [24-equation index](constants/transfer/pi-phi/README.md), [checks](constants/transfer/pi-phi/checks.json) | Count identities, cancellation and phase comparisons have defined finite domains. [IIT 4.0](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1011465), Basel products and golden ratios supply comparisons, not evidence for a universal reader or a capability measure. |

## What the bibliography establishes

The reviewer reports checking **66 external works and over 20 later references**. The [verification CSV](../../citations/references-papers-I-V_verification.csv) has 73 distinct keys including seven yubiOS series rows. Its 66 external keys match the [retrieval inventory](../../citations/RETRIEVAL_STATUS.csv). All appear in [SOURCES.md](SOURCES.md), which maps them to [the equations](MATH.md). The [manifest](../../citations/MANIFEST.csv) identifies 45 keyed snapshots and four bibliography records. The remaining 21 external works have no bundled copy. File availability and bibliographic identity are separate from reproducing a paper's results. The links below are targeted record checks. We did not independently repeat the entire historical source review.

The [catalog](../../citations/README.md) retains five substantive corrections.

- Paper III's Kalaba and Ueno attribution at the cited 1974 location becomes [J. J. Brandstatter](https://opg.optica.org/josa/abstract.cfm?uri=josa-64-3-317).
- Paper III's Tyc attribution at the 1997 location becomes [Shen, Zhang, Wang and Zhu](https://opg.optica.org/josaa/abstract.cfm?uri=josaa-14-10-2850).
- The [transport guide](https://link.springer.com/chapter/10.1007/978-3-642-32160-3_1) credits Ambrosio and Gigli in 2013. Savaré is absent from this chapter's byline.
- [NeRF](https://link.springer.com/chapter/10.1007/978-3-030-58452-8_24) uses “Neural Radiance Fields” in its published title.
- The [formerly anonymous submission](https://openreview.net/forum?id=g6UqpVislvH) is indexed under Esteves, Lu, Suhail, Chen and Makadia. The public page challenged automated access during this pass. The author list follows the archived verification record.

| Research question | External record | What SSM actually tested or still needs |
| --- | --- | --- |
| Representation | [BGE-M3](https://arxiv.org/abs/2402.03216), [model card](https://huggingface.co/BAAI/bge-m3), [Workers AI](https://developers.cloudflare.com/workers-ai/models/bge-m3/) | SSM used a single 1,024-coordinate dense vector. Sparse lexical and token-level retrieval are alternatives to benchmark. The dense-only observations cannot establish which head caused a binding error. |
| Reconstruction | [Vec2Text](https://aclanthology.org/2023.emnlp-main.765/), [ALGEN](https://aclanthology.org/2025.acl-long.1185/), [Zero2Text](https://arxiv.org/abs/2602.01757), [DFlash](https://arxiv.org/abs/2602.06036) | [Q39](MATH.md#persistent-decoding) borrows persistent memory. [Q54](q54/return-seal.json) and [Q55](q55/replication-results.json) measured feedback and bounded proposals. Iterative open generation and cross-model alignment still need matched budgets and independent checks. |
| Extraction | [QA-SRL](https://aclanthology.org/2020.acl-main.626/), [non-verbal predicates](https://aclanthology.org/2023.findings-acl.783/), [entity variation](https://aclanthology.org/2024.findings-acl.969/), [BenchIE](https://aclanthology.org/2022.acl-long.307/), [GoLLIE](https://arxiv.org/abs/2310.03668), [GLiNER](https://aclanthology.org/2024.naacl-long.300/) | [Q66b prose labels](q66b/adjudication.md) were model-assisted. The [grading audit](q66c/GRADING.md) tests a narrow inflection rule. A learned extractor and human-adjudicated equivalence sets require separate evidence. Entity recognition alone does not bind time or polarity. |
| Selection and risk | [Defer](https://proceedings.mlr.press/v119/mozannar20b.html), [Learn then Test](https://arxiv.org/abs/2110.01052), [positive-congruent training](https://openaccess.thecvf.com/content/CVPR2021/papers/Yan_Positive-Congruent_Training_Towards_Regression-Free_Model_Updates_CVPR_2021_paper.pdf), [permutation inference](https://pubmed.ncbi.nlm.nih.gov/24530839/) | [Switch](q66c/SWITCH.md) and [width](q66c/WIDTH.md) audits count repairs and harms. Joint training and prospective risk control remain distinct. Repeated exploratory revisions have no retrospective familywise guarantee. |
| Spectra and formation | [Durastanti](https://arxiv.org/abs/2601.20528), [Fraser](https://arxiv.org/abs/2603.10729), [Smith](https://arxiv.org/abs/2607.09967), [Ambrogioni](https://arxiv.org/abs/2603.20092), [Zhang et al.](https://arxiv.org/abs/2605.04830), [Tinaz et al.](https://arxiv.org/abs/2504.15473) | [RBF spectra](RBF.md), [Q43](formation/REPORT.md) and [Q44](transport/REPORT.md) distinguish uniform-sphere results and finite reader measurements. Diffusion analogies and curved weights confer no decoder stability guarantee. [RHYME](https://aclanthology.org/2025.ijcnlp-long.104/) and [HPHF-MMDet](https://doi.org/10.1109/TCSVT.2026.3701598) are cross-domain background for [Q28](SOURCES.md#hyperspherical-fusion). |

## Reconciliation notes

- **Chronology.** The review assigns commits 1–135, 136–385, 386–635 and 636–855 to phases I–IV. Treat these as narrative groupings. In reverse Git log order Q16 ends at 89, Q17 starts at 90, Q44 integration is 337, signed products continue through 386, Q45 starts at 387 and Q60 starts at 633. The review's boundary prefixes `a537e4a520` and `4106f70778` do not occur in this range. This difference leaves the indexed results intact.
- **Scope.** A missing scaling window at Q7 leaves the hypothesis unresolved. An index entry can document a failure without a matching CI assertion. The historical [Q65e recount](q65e/recount.json) separates same-width comparisons from additional candidate coverage. [Q66c's lock](q66c/trial/LOCK.md) designates an engineering trial.
- **Versions.** [ALGEN's preprint](https://arxiv.org/abs/2502.11308) and ACL record use different title wording. Env-DocRED is a dataset attached to the entity-variation study. Smith's arXiv text was available through the literature index, but the specific v3 page was unavailable. The [HPHF author page](https://teacher.qlu.edu.cn/xxxy/lgh2/main.htm) corroborates the title and venue, though its given name spelling differs from the catalog. The IEEE landing page could not be independently inspected here. These are provenance limits.

## Recount

Run from the repository root with the reviewed Git range available. The index check tests file paths, not external URLs or every Markdown fragment.

```bash
base=1b1be364cb193708ff699e499d18ba3e0098f944
head=df915135d879c30be1b2181e983e87941dd39edf
git rev-list --count "$base..$head"
git log --format='%an' "$base..$head" | sort | uniq -c
git log --reverse --format='%h %cs %s' "$base..$head" | cat -n | sed -n '89,90p;337p;386,387p;632,633p;814p'
python -B - <<'PY'
import csv, re
from pathlib import Path
root = Path("papers/data/rbf-field")
index = (root/"QUESTION-AUDIT.md").read_text()
ids = re.findall(r"^\| (\d+[a-z]?)\.", index, re.M)
assert len(ids) == len(set(ids)) == 76
assert set(map(str, range(1,67))) <= set(ids)
paths = re.findall(r"\]\(([^)#]+)", index)
assert all((root/path).exists() for path in paths)
def keys(file):
    with (Path("papers/citations")/file).open() as stream:
        return {r["key"] for r in csv.DictReader(stream)
                if r["key"] and r.get("section") != "yubiOS series"}
external = keys("references-papers-I-V_verification.csv")
saved = keys("MANIFEST.csv")
assert external == keys("RETRIEVAL_STATUS.csv") and len(external) == 66
assert len(saved) == 45 and saved < external
sources = (root/"SOURCES.md").read_text()
assert all(k in sources for k in external)
print(len(ids), len(paths), len(external), len(saved))
PY
```
