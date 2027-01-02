# SSM · Seven follow-up tests of exclusion and direction

[Findings](../../DATAFLOW.md#transfer) · [Derivations](../../MATH.md#transfer) · [Design](PLAN.md) · [Scoring rules](SCORING.md) · [Results](results.json)

All seven investigations have measured outcomes. The candidate reader failed the comparative test. The source workflow returns hypotheses and never issues a verification. Existing runtime defaults are unchanged.

| Investigation | Evidence | Scope |
|---|---|---|
| G1.5 | [Journals](panels.json), results → graphs and independent | Candidate partitions and conditional answers with multiple stations, counts and occurrences |
| G2.5 | Results → cells and feedback | Labeled support vs singular values on eight structures, two grammar sets and independent prose |
| G3.2 | [Mode checks](catalogue.json) | All Q58, Q58v and Q59 streams listed in the dataflow, including empty tables |
| G3.3 | Results → exclusion | Three sources of constraints, five finite penalties and a hard mask, through wording and readback |
| G3.5 | Results → stages | S0–S15 on the same mentions, including undefined phase and signed decision changes |
| G3.6 | [Frozen fits](fit.json), results → screen | Held-out observations and reversal pairs, whole-predicate resampling and control interventions |
| G4.7 | [General recurrence and Q57](graphs.json), results → graphs | Exact arithmetic on small graphs, learned constraints and their failure cases |

## Replay

Use the same Python environment as the [companion studies](../README.md), with NumPy, SciPy and CPU PyTorch. Run from the repository root.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/ssm.py transfer
python -B tools/rbf-field/ssm.py transfer --case papers/data/rbf-field/constants/transfer/example.json
python -B tools/rbf-field/ssm_cross_independent.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q tools/rbf-field/test_*.py
```

The first command regenerates the historical tables and graph controls, checks the training split, refits the text reader and compares the source and independent enumerations against archived counts. The standalone checker uses only the standard library. It allocates individual sites first and then merges identical signatures in every possible way. The other solver starts with partitions. The independent code checks reference decisions and the learned reader uses the same frozen coefficients in both implementations.

The [example](example.json) uses a registry of two people, four stations, one known shipment predicate and one to six reports of two to five crates each. Each line names both people once and lists the possible stations for that shipment. Indices start at zero. A grouping numbers events in first appearance order. Each focal answer gives the sender and station for the first report, conditional on that grouping. The pair graph is diagnostic. Its best solution joins the first three reports even though they have no station in common. Use the four alternatives in `possible` for the learned whole-group result. These controlled inputs assume affirmative reports and a complete registry. Negation, disputed sources, aliases and incomplete station lists require separate premise checks.

### Full numerical replay

Keep the private archive `ssm-constraint-transfer-inputs.zip` outside the checkout. Its SHA-256 is `06c8f2a3ece9b9375b951fa3a3d29a37e8e354661573739bc4f8856f013178bd`. Set `raw` to the unpacked directory. The public source replay can run without it.

```bash
(cd "$raw" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/ssm.py transfer --raw "$raw"
python -B tools/rbf-field/ssm_cross_vectors.py "$raw" --output "$raw/private-traces"
```

The second command verifies the [capture](capture.json) and [text order](design.json), repeats the fit, recomputes the numerical route and compares all aggregate results. The optional third command writes private trajectories for inspection. It requires no new encoder calls. Each record follows journal order within its split. Real and imaginary parts are stored to nine significant digits. The score uses these same values.

- `z` gives the S0–S12 readout per report. S11 observes the field using the same readout used for S12 selection.
- S13 is the signed posterior mean computed by `ssm_cross_evidence.posterior`. For the hard learned arm it equals +1 or −1 according to the source sender. Each of `lex` and `return` provides both choices in slot order. Select one with that sender to obtain S14 and S15. A zero magnitude has no phase.
- `scores` gives pre-evidence margins and controls. A negative margin selects the second registered name. `check` records numerical residuals. Swapping the reference roles is a coordinate check. Swapping participants in prose is the semantic test.

### Reading the aggregates

In `results.json`, counts add over journals unless identified as means, bootstrap endpoints or residual maxima. Divide `mass_bad` by `journals` for the mean probability assigned to reference-impossible states. Numerical rank bins use an absolute singular-value cutoff of 1e-10. `phi`, `contains_phi` and `rank1` describe the reference matrix. `spectrum` and `exact` compare it with the proposed matrix. `feedback` additionally substitutes receiver senders while retaining the registered quantities and locations. Its two-receipt controls count both potential readings once per mention, so identical strings may recur.

The primary comparison uses the signed field linear control, with native Gibbs as a safeguard. The adaptive reader must gain complete pairs with a positive lower confidence bound on both controlled panels and lose no single hits there or on authored prose. See `screen` and `passed`. An unsuccessful comparison is a completed experiment. No inference here changes Q56, grants a learned mask verification authority or establishes unrestricted language understanding.
