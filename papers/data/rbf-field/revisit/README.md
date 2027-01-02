# OMN-268 · Where does an answer disappear?

[Data flow](../DATAFLOW.md#omn-268) · [Math](../MATH.md#omn-268) · [32 input and result checksums](SHA256SUMS) · [Linear](https://linear.app/omni-agent/issue/OMN-268)

**The same final score can hide different failures.** A sender may never offer the target, fail to choose it, or lose it in transmission. A receiver can also turn a wrong selection into a correct final label. Count those corrections separately.

| Study | Comparison | Finding |
|---|---|---|
| [Q17–19](family/README.md) | Fit on three families, score on the other three. Use five folds within each fit and a common six-class evaluation bank. | Adding two choices exposed 26 and 17 additional property targets. Net correct selection rose by four and three. The paired context did not consistently beat shuffled controls. |
| [Q29–38](paid/README.md) | Recount archived histories. Compare readouts on the same purchases, then change buyers at equal cost. | On 705 questions, Q35 purchases added 1 and 7 correct titles with the common vote. Retaining subsets added 15 and 15. No historical text return was measured. |
| [Occupation holdout](occupation/README.md) | Train on 366 titles, exclude relatives and compare four scalar reads per title on 117 and 126 changed occupations. | Information purchases improved faithful correct delivery by 5 and 1 against immediate gain. Both paired intervals included zero. |
| [Receiver transfer](messages/README.md) | Change only the interpretation of separately written messages. | Three reference views raised occupation paraphrase fidelity from 16/22 to 21/22. Explicit labels tied at 22/22. The earlier six-family success failed to transfer. |

The first two plans were [committed together](https://github.com/yubi-OS/yubiOS/commit/40d13fdbd449e59ef06a63730baa6ebbfab1b622). The occupation [partition lock](occupation/PLAN.md) and [prediction freeze](https://github.com/yubi-OS/yubiOS/commit/74471dd56feb080b0f650abf263a786c874fd1f1) precede its outcome join. The [additional messages](messages/PLAN.md) are a separate test after the caption diagnostic. Every historical pass or failure stands. Q65e remains the default. The work uses existing ontology data and controlled messages. Independent human prose validation remains open under OMN-259.

## Reproduce from the repository root

Use Node 24 and the [CPU research environment](../../../../.github/lean/requirements-research.txt). Run the first command once to restore missing historical inputs. The remaining commands use local files only.

```bash
set -euo pipefail
python tools/rbf-field/replay_assets.py
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/tools/rbf-field"
(cd papers/data/rbf-field/revisit && sha256sum --strict -c SHA256SUMS)
t=tools/rbf-field
python "$t/family_revisit.py"
python "$t/family_receiver.py"
node "$t/paid_revisit.mjs" --check
node "$t/occupation_revisit.mjs" check
python "$t/occupation_check.py"
python "$t/occupation_score.py" check
python "$t/revisit_messages.py" check
python -m pytest -q -p no:cacheprovider "$t"/tests/test_*revisit*.py
```

The [shared replay runner](../../../../.github/lean/rbf-replay-late.sh) checks both manifests, recomputes the choices and runs the regression suite through the recovery runner. The data directories contain the new vectors, scalar differences, fitted parameters, model and input identities, decisions, costs, outcomes and alternative receiver mappings. Existing weights and historical inputs are referenced in place.
