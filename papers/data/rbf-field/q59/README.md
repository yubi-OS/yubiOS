# Q59 · Pilot and offline replay

[Pilot dataflow](../DATAFLOW.md#q59) · [Mathematical derivation](../MATH.md#q59) · [Pilot plan](PLAN.md) · [Source examples](joint.md)

Q59 tests the cost of identifying events and the transport of directional evidence. The source pilot and focused grammar panel are separate. The only connection that feeds vector errors into the source pilot is an explicit sensitivity calculation. The pilot left runtime behavior unchanged. See the [full implementation](full/README.md) for the subsequent opt-in commands and paid search.

## Decisions and evidence

| Stage | Record |
|---|---|
| Before collection | [Commitments](https://github.com/yubi-OS/yubiOS/commit/329aae7bbf88475fc11243a080ac0bbc3e1a9a64) and [fresh panel](https://github.com/yubi-OS/yubiOS/commit/6d812183017f9c44fe6a6a79fe09699621d63cc9) |
| Before candidate feedback | [Original lists and auxiliary keys](https://github.com/yubi-OS/yubiOS/commit/0c474578a751e7211969a77628d0814d06fc231b) |
| Before scoring | [Signed rules, candidate choices and return inventory](https://github.com/yubi-OS/yubiOS/commit/4ba74756f89886917f5bf1c03aca8523145f4fa0) |
| Source pilot | [Occurrence and budget enumeration](joint.json) · [Value of verified information](information.json) |
| Grammar pilot | [Selections](selected.json) · [Outcomes and uncertainty](results.json) · [Re-embedded captions](received.json) |
| Additional checks | [Full-vector check](direct.json) · [Motion and agreement](controls.json) · [Chart and signed spectrum](transport.json) · [Error propagation](bridge.json) |

The coupled truth and grouping test extends the planned two projections. The hint comparison, chart and spectral checks, extra vote combinations, polarity breakdown and error propagation are exploratory. Intervals are descriptive and unadjusted for multiple comparisons. Each role block has eight correlated reports. Uncertainty is over 32 event blocks conditional on these templates and development fits. It does not quantify uncertainty over unseen grammar families.

## Public replay

From the repository root, with the existing SSM dependencies installed, run

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q59_replay.py
python -B -m unittest discover -s tools/rbf-field -p 'test_q59*.py'
```

This regenerates the finite catalogue, checks the Q58 source comparison, acquisition and hint calculations, validates receipt links, reparses the 18 reader outputs per row, and scores their returns. The historical archive used for the initial overlap screen is separate. Public replay starts from the [sealed panel](panel.json) and [overlap report](audit.json). It cannot recreate geometric scores from captions alone.

## Full numerical replay

Use the private `ssm-q59-inputs.zip` with SHA-256 `56fcdf94c249d552ae8a8062f7f945be5c58938c16196eb6948462ccb544fd92`. It holds the original float32 batches and frozen model weights. Extract it outside the checkout. From the repository root run

```bash
cache=/path/to/extracted
(cd "$cache" && sha256sum -c SHA256SUMS)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q59_replay.py --private "$cache"
```

The run used Python 3.12, NumPy 2.3.5 and CPU PyTorch 2.10. Byte-level intermediate hashes can depend on the backend. The [replay](../../../../tools/rbf-field/q59_replay.py) uses temporary directories and makes no network calls. It regenerates both development panels, verifies the frozen lists, fits on those panels alone and checks the new selections before joining truth. The [second calculation](../../../../tools/rbf-field/q59_direct.py) checks full coordinates by least squares and squared distance. The [geometry diagnostic](../../../../tools/rbf-field/q59_transport.py) uses all 768 development sources as its reference set. The two-dimensional chart does not enter scoring.

## Interpret the arms

- **Fixed.** Q56, the six-pair reader, projection and the relative gate use the existing rules. The four literal-pair controls select a direction by the first caption and its reversal. For every new arm the winning direction receives its best original cosine wording. A zero directional score falls back to Q56. There were no ties or near-match fallbacks.
- **Fused.** Combine projection or Q56 with half of the power-2 pair margin after median squared chord matching. Use the same coefficient for the native and gain-only controls. The pole offset can reverse the literal gap. Reweighting can still change the sign of a sum.
- **Learned.** The [linear and interacting maps](../../../../tools/rbf-field/q59_fusion.py) use 9 and 72 features. Adding the power-2 channel gives 80 features with interactions. The leave-pair-out fit drops all development rows with the query’s generated name pair from the interaction model. No grammar or gold labels are exposed at inference.
- **Return.** Re-embed the union of selected captions and regenerate under Q56. Correctness before return, conditional frame reasoning, stability after return and verified source judgments have separate denominators.
- **Error propagation.** The [bridge](../../../../tools/rbf-field/q59_results.py) substitutes only mistakes in the direction bit into the exact catalogue. For each of 16 affirmative blocks use each of four cyclic offsets for the three slots, in actor-first active, recipient-first active, actor-first passive and recipient-first passive order. Select the appropriate truth direction only to measure the corresponding error. All other fields and policies are held exact. This gives 64 repetitions per source bundle, with no independent sample-size gain. Negative frames are excluded because the source fragment uses positive witnesses.
