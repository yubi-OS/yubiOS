# Can one signed reading recover which side is larger?

**Sometimes, on these three swaps.** The native decoder’s 64-reading path followed by a powered readout recovered 5/6 individual signs and both orders at strengths 12 and 24. At strength 8 the decoder generated exactly the same sentence for opposite inputs. Across all eight return combinations, none recovered all three swaps. None of the 28 generated strings explicitly said which side was larger or stated equality.

## From a source embedding to one signed decision

Cloudflare Workers AI embedded seven independently worded probes and their seven reference statements with BGE-M3. The two decoders generated 28 texts from the probe vectors. Cloudflare embedded all 28 returns. The native decoder used the same 404 training definitions, seed 34210, architecture, 50 epochs, 1,024 inputs and 256-token budget as the published powered checkpoint. Its chart power was 1, versus 2.42423 for the powered model. The probes and their labels never entered decoder training. The 64-reading path used each checkpoint’s calibrated landmark order.

In a given readout chart, define the reference groups as the three statements with B larger and the three with A larger. For a unit query vector x the reading is

$$S(x)=\log_2\frac{\frac13\sum_{r\in R_B}\exp(-10\lVert x-r\rVert^2)}{\frac13\sum_{r\in R_A}\exp(-10\lVert x-r\rVert^2)}.$$

Positive favors B, negative favors A and a numerical tie abstains. Each query enters alone, with its magnitude and opposite partner withheld. Reversing the two **reference labels** negates the score exactly. Swapping the quantities in the **input text** changes the embedding. Whether that also reverses its score is the experiment. The score measures relative support from reference statements. Its size has no calibration to the physical ratio B/A.

## Same returned vectors, two readout charts

Each cell gives correct individual sides out of six, then complete swaps out of three. A complete swap requires getting both opposite inputs right. The seventh, equal pair is scored separately.

| Vector being read | Native readout | Powered readout |
|---|---:|---:|
| Original probe embedding | 3/6 · 0/3 | 3/6 · 0/3 |
| Native decoder, direct return | 2/6 · 0/3 | 3/6 · 0/3 |
| Native decoder, 64-reading return | 3/6 · 0/3 | **5/6 · 2/3** |
| Powered decoder, direct return | **4/6 · 1/3** | 2/6 · 0/3 |
| Powered decoder, 64-reading return | 2/6 · 0/3 | 2/6 · 0/3 |

Both original readouts assigned B to all six unequal probes. Q15’s paired assignment could nevertheless recover 3/3 swaps before generation when supplied both partners and their common strength. The two results answer different operational questions. For the powered decoder’s direct returns the native readout recovered both directions at 24. Changing just the readout chart lost that swap. Changing the readout on the native decoder’s 64-reading returns had the opposite effect.

## What happened on the strongest return path?

| Strength | Score for (1,k), expected B | Score for (k,1), expected A | Complete swap |
|---|---:|---:|---|
| 8 | −0.6290 · A | −0.6290 · A | No |
| 12 | +0.1364 · B | −0.2670 · A | Yes |
| 24 | +0.1426 · B | −0.1690 · A | Yes |

The same path gave −0.2670 for equality. Its sentence for (1,1) was identical to its sentence for (12,1). At 8, identical output text gave identical scores for both directions under this acquisition. Those collisions locate an information loss before the returned-vector readout. At 12 and 24 the generated texts differed and the signs agreed with ground truth. A reader could not infer the comparisons from those strings. The sign agreement describes the geometry of their re-embeddings.

**Uncertainty.** Flipping the reference orientations independently at the three strengths gives eight possible assignments. For the strongest individual configuration, 1/8 reached its observed count. Using the same flips across all eight return configurations, 2/8 reached a maximum of at least five. This latter comparison accounts for highlighting the best observed configuration. Three reciprocal pairs, one probe wording pattern, one decoder seed and a direction-only score leave a general recovery claim unsupported. None of the readouts abstained on equality, and this test provides no calibrated equality decision.

**Acquisition control.** Applying the same rule to the independently archived Q15 vectors reproduced the fresh powered-decoder sign and complete-swap counts in both charts and on both paths. The powered decoder also reproduced all 14 historical generated strings on the fresh probe vectors. The new and historical vector digests differ.

[Scoring plan](PLAN.md) · [Every signed score and generated string](readings.csv) · [All eight null outcomes](scores.json) · [Historical control](historical-scores.json) · [Replay instructions](REPLAY.md)
