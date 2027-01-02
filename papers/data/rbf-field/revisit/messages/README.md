# OMN-268 · Does the receiver fix survive a change of wording?

[Preregistered wording and contrasts](https://github.com/yubi-OS/yubiOS/commit/c32c5d677e4fed55d356fcdf5a7f151260fad2d6) · [Messages](messages.json) · [Results and hashes](receivers.json) · [Scores](differences.npz) · [Recount](../../../../../tools/rbf-field/revisit_messages.py)

**Neither proposed improvement passed its stated test.** The two fitted family receivers had each read all six earlier captions correctly. Neither kept that record under both new styles. Averaging three occupation views fixed five paraphrase errors without introducing any, but tied the heading reader on explicit labels. The test required a positive gain in each style. The explicit baseline reached its ceiling.

A separate model writer received the six family names and the 22 existing occupational definitions without scores or predictions. It produced one explicit and one descriptive sentence per class. We froze all 56 sentences before requesting Cloudflare Workers AI BGE-M3 CLS embeddings. Some pairs also change the example or level of detail. These sentences test the intended class. They are neither human annotations nor minimal edits.

| Receiver | Explicit family /6 | Descriptive family /6 |
|---|---:|---:|
| Native RBF | 6 | 4 |
| Lensed RBF | 6 | 4 |
| Nearest anchor | 4 | 1 |
| Nine-neighbor plurality | 5 | 6 |
| Frozen four-choice A | 5 | 5 |
| Frozen four-choice B | 6 | 4 |

The descriptive native reader confused Action with Intangible and Event with Organization. B reproduced both errors. A repaired both but confused Organization with Place. The native reader preserved all 92 correct A → B property decisions with either new style. On B → A properties it kept all 38 with explicit wording but only **one of 38** with descriptive wording. Many rows reused the same Action message. That collapse is a concentration of exposure to one faulty message. It is not evidence from dozens of independent paraphrases.

| Occupation channel | Headings alone | Mean across three views | Repairs / harms |
|---|---:|---:|---:|
| Explicit | 22/22 | 22/22 | 0 / 0 |
| Descriptive | 16/22 | 21/22 | 5 / 0 |

The three views are the heading, a list of occupations and an activity sentence. Both readers misclassified the engineering description as construction. On the 30.3 information purchases, the three-view receiver preserved 60 of 68 original and 68 of 75 reverse correct choices from descriptive messages. Headings alone preserved 45 and 53. Explicit labels preserved all 68 and 75 with either reader. The same differences for gain purchases were 41 → 56 of 64 and 52 → 65 of 72. The sender was frozen.

[Explicit](explicit.f32) and [descriptive](paraphrase.f32) vectors are little-endian float32 matrices of shape 28 × 1,024 in message order. The NPZ file stores both family cosine matrices against 404 anchors per style, both frozen family logits and four 22 × 22 occupation matrices per style. Subtract each cosine row's maximum. Center the mean score after averaging. The mappings and their effects on the frozen trials are in the results file. All checks run locally. No program default changed.
