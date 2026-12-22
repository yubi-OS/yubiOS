# PR 342 · A response study across the five papers

The primary paper is [Ambrogioni, arXiv 2603.20092v6](https://arxiv.org/html/2603.20092v6). Open PR342-Ambrogioni.html in a browser. All charts use embedded data. External article and repository links require network access. The bibliography uses the paper's reference numbers.

## Scope

These exploratory experiments use the archived BGE-M3 observations, reference bank, decoder checkpoints, returns, simulated evidence and paid histories from [yubiOS PR 342 at c804007f](https://github.com/yubi-OS/yubiOS/tree/c804007f53f6ef7c480827be86de44434a5e8b97). The raw inputs remain in that checkout. No network access or API credentials are needed for the replay once they are present. The scripts write outputs beside themselves. Preserve a copy of the original archive before rerunning.

The dataflow uses separate operations for the geometric lens, class weighting, decision and text generation. The deterministic iteration here is an additional diagnostic. The cube's two-component growth law is a constructed positive control. None of the tests establishes a Turing instability in the deployed system.

## Reproduction

Tested with CPython 3.12.16, NumPy 2.3.5, SciPy 1.17.0, PyTorch 2.8.0 CPU and Node.js 24.24.0. Extract the archive. From the PR checkout root, set dir to the absolute directory containing these scripts. Keep the checkout's tools and papers directories in place.

```sh
set -e
dir=/absolute/path/to/PR342-Ambrogioni-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for name in field match cases graph diverge refine roles cube
do
    python "$dir/$name.py"
done
node "$dir/switches.mjs"
python "$dir/check.py"
python "$dir/make.py"
```

To check the original package, run `sha256sum -c SHA256SUMS` in the extracted script directory before recomputing. Numerical libraries can change low-order digits and decisions near ties. The report builder reads the recorded chart values, stage map and references. Its narrative and static tables describe the original run. Check the JSON before reusing that narrative for another experiment.

## Output guide

- field.py produces native and lens noise and pulse JSON files. It tests the probability derivatives, partitions entropy into family and within-family terms and computes the leave-one-out timing rule. Its noise seed differs from the follow-up scale test.
- match.py fits a single reference-only distance ratio on each of three banks. cases.py repeats one resolution with independent noise and without corruption.
- diverge.py separates query and reference changes, checks global dilation cancellation and compares 24 and 96 steps. The last axis of changes and hits lists iteration first and direct classification second. The first axis of hits lists native then matched lens.
- refine.py compares the same one-step pulse at every possible time. Each reported interval pairs the two outcomes on each term. It is exploratory and unadjusted. A cyclic shift is a source-mismatch control, which may preserve family.
- graph.py tests a label field on the normalized reference graph. graph.json includes permutation controls, subspace overlaps and vote ablations. The graph vote uses different priors and bandwidth from field.py.
- roles.py intervenes on decoder memory, measures first-token responses and checks the encoding of active-voice candidate pairs. It does not probe hidden layers of the external embedding model.
- cube.py separates a constructed dispersion relation from a learned log odds function. The latter comes from simulated records.
- switches.mjs attributes changes of the chosen class to menu and ranking at fixed paid histories. Its results include post hoc labels for scoring.
- check.py verifies the high-level results against the JSON. make.py rebuilds the standalone HTML using Python's standard library.

Occupation inputs and derived family codes use the [O*NET 27.0 database](https://www.onetcenter.org/database.html), National Center for O*NET Development, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The PR groups occupations into families and divides records into two panels. The released results describe analyses of those groups.
