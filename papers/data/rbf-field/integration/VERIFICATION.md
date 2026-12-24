# Verification record

Run the [replay guide](../../../../tools/rbf-field/INTEGRATION.md) from a fresh PR archive. Use the [asset manifest](../ASSETS.sha256) for binary files, [source hashes](inputs.json) for external models and corpora, and [integration checksums](SHA256SUMS) for the published study records. The numbered studies and integration have separate manifests.

## Environment and separation

Python 3.12.16, CPU torch 2.8.0, NumPy 2.3.5, SciPy 1.17.0, Node 24.24.0, transformers 4.57.3. Use one math thread and enable assertions. The original baseline used its own archived outputs. The new fits use seeds 34211 and 34212 and the same 50-epoch objective. A stopped training attempt produced no complete new seed. The resumed implementation checkpoints weights, optimizer and generator state, and skips projecting padding into the vocabulary. The gradient check covers the compact loss. Separate model files are local artifacts. The ledger records prediction digests, per-observation F1, two-way clause margins and fit-state hashes.

## What was exercised

| Check | Evidence |
|---|---|
| Fresh download | Retrieved the source snapshot at 98f89db24033bd080a71f2363d91fb7e80ced871 and verified every one of the 124 restored files. Repeated from an offline pack in an empty directory. Also retrieved repair/vectors.f32 separately. |
| Current source tree | A new archive of [db7ad9d](https://github.com/yubi-OS/yubiOS/commit/db7ad9d0a5baea14f7ba93a897963674306b2de7) contained no float banks before restore. The conditioning job's shell steps passed locally with dependencies preinstalled, including Q39–41 outputs and reviews, the five omitted suites and 14 integration tests. |
| Historical Q44 | Regenerated free and role predictions, scores, audit, retry and HTML in an isolated copy using empirical mode. The Q44 SHA256SUMS and Q43 archive checks passed. |
| Codec | Reopened the complete title stream in a second Python process and compared bytes. Tested bit patterns, malformed streams, model binding, integer reversibility and the impact of each individual decision at all five rates. All common metrics matched the first experiment after adding row-change counters. |
| Acquisition | Four schedules of 705 checks with distinct title and coordinate pairs. Each answer is audited against the recorded panel. A verifier is terminal. Audit checks that the number of switches does not exceed the count of paid verifications. |
| Mechanism | Compared a dense small-system product with the reduced-basis spectrum. Checked real 1,024-dimensional products using centered directional differences. Compared the probed second decoder layer with normal forward evaluation. |
| Decoder | Regenerated the reference-only and lexical-pretrained panels with separate live re-embedding calls. Checked monotone acceptance, matching binary inputs, ordered roles, clause inclusion and the independent carrier model. Source IDs, exact slot transmission and evidence-free results remain separate. |
| Publications | Built both corrected TeX versions with Tectonic and checked extracted author names. The host's default pdfLaTeX format was unavailable. See publication caveats in the [report](REPORT.md). |

The local workflow replay uses the checked-out scripts and substitutes the installed interpreter for the runner image's system Python. It skips package installation, Action checkout and artifact upload. No hosted pass is inferred from local tests. The new workflow is on the PR branch. Replaying all historical training jobs or obtaining a human proposition adjudication is outside this verification record.

## Resolved issues

The first placement execution lacked a distance import. Both ontology panels were rerun after correcting it. The first isolated Q44 run copied only the RBF tools and lacked the sibling ontology reader. The complete tools directory fixed that setup. The TeX builds needed xcolor. Card provenance hashes refer to source text, while the packet must bind to the vector bytes. The carrier now checks each against the appropriate input.

Use the [integration report](REPORT.md) for denominators and failed scientific comparisons. Passing a software invariant does not promote a new policy or demonstrate lossless text reconstruction.
