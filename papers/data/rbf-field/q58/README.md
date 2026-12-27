# Q58 · Event identity and premise verification

[Findings](../DATAFLOW.md#q58) · [Derivation](../MATH.md#q58) · [Protocol](PLAN.md) · [Scored results](results.json) · [Test record](tests.txt)

The research interface accepts controlled English and no event IDs. Use it from the repository root with `PYTHONPATH=tools/rbf-field`. Direct source reading uses Python's standard library. Candidate checking additionally imports the existing Q55b parser and its model dependencies. The deployed selector stays unchanged.

```python
from q58_runtime import SourceIndex

report = "On Monday morning at North, Aria sent exactly 3 maps to June."
reverse = "On Monday morning at North, June sent exactly 3 maps to Aria."
limit = "Fewer than two shipments of maps between June and Aria occurred on Monday morning at North."
assert SourceIndex([report]).answer(reverse)["prediction"] == "unknown"

index = SourceIndex([report, limit])
wrong = "June sent 3 maps to Aria."
right = "Aria sent 3 maps to June."
assert index.answer(reverse, candidates={0: [wrong]})["prediction"] == "defer"
options = {0: [wrong, right]}
answer = index.answer(reverse, candidates=options)
assert answer["prediction"] == "contradicted"
assert index.replay(reverse, answer, candidates=options)
```

The index reads all supplied lines. Each proposed caption cites a zero-based source line. The reader records the original line positions and spans relative to the newline-joined retrieved bundle. Missing required citations, unsupported wording or an excessive binding count defer. Supplying no candidate map selects direct source reasoning. The experiment assumes complete inputs within the stated grammar.

### Evidence and replay

| Stage | What to inspect |
| --- | --- |
| Fixtures and controls | [Design](design.json), [source challenge](challenge.json), [prior overlap](history.json) |
| Embedding and selection | [Frozen proposals](lists.json), [candidate feedback](rank.json), [blind decisions](seal.json) |
| Geometry and occupancy | [First wave](test-probes.json), [replica](replica-probes.json) |
| Return, verification and interventions | [Supplemental keys](reread-plan.json), [paired scores](results.json), [certificate and rule audit](audit.json) |
| Code | [Source interface](../../../../tools/rbf-field/q58_runtime.py), [ledger](../../../../tools/rbf-field/q58_ledger.py), [vector inference](../../../../tools/rbf-field/q58_blind.py), [measurement](../../../../tools/rbf-field/q58_measure.py) |

Run the unit tests from the repository. The full offline replay additionally needs the private `ssm-q58-replay.zip` containing cached Cloudflare vectors, the Q56 kit and Q57 fit. Run the following inside the extracted replay directory. No live endpoint is used.

```bash
set -e
sha256sum -c SHA256SUMS
export PYTHONPATH=tools/rbf-field OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest discover -s tools/rbf-field -p 'test_q58*.py'
python tools/rbf-field/q58_replay.py work56/ssm-q56 work58
```

The replay reconstructs the 11 reference JSON files, including the expected hashes of detailed per-case traces. Compare the saved and regenerated files in `saved/` and `work58/`. Platform or numerical library differences can change exact floating-point hashes.

### Equation formatting

[MATH.md](../MATH.md) indexes all questions and contains Q45–Q58. [Q1–Q44 and the foundations](../MATH-Q1-Q44.md) have their own page. The original single page passed local checks, but GitHub stopped rendering during the Q50 validation.

Edit the TeX in the Markdown files. Follow [GitHub’s math syntax](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/writing-mathematical-expressions) with dollar signs around backtick-delimited inline math and fenced `math` blocks for displays. In displays, write `i < j` with a space after the less-than sign. GitHub lost parts of subscripts when the sign touched the following letter.

Run the [GFM and MathJax check](../../../../tools/rbf-field/q56_math_check.py) on both math pages and [DATAFLOW.md](../DATAFLOW.md). Then open the three GitHub previews individually. In each rendered article, check that the number of math elements matches the local count and that the final section renders without errors. See the [verification record](tests.txt).

The [archived static exporter](../../../../tools/rbf-field/archive/q58-static-math/README.md) includes instructions for reproducing the earlier SVG edition in a separate directory and restoring its TeX. The live document has no dependency on the exporter or its images.
