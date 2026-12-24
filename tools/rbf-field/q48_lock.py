"""Prospective decisions for Q48. Recompute with the generated text manifest."""
import json
import sys
from pathlib import Path
import numpy as np
from q48_data import D, save, digest

PLAN = {
    "base": "f967f479a9b9262d62e95cfb87499bb6f242dd02",
    "encoder": "@cf/baai/bge-m3", "pooling": "cls", "dimensions": 1024,
    "blocks": {"fit": [0, 11], "calibration": [12, 17], "test": [18, 53]},
    "unit": "Four invented names and two verb pairs per block. Test holds out relative forms, openings and vocabulary from Q48 fit and calibration.",
    "receiver": "Both directions right in the same construction, all 5 visible pairs x 8 frames per block, alternate predicate keys. Candidate is a shared conditional logit over signed and interaction features. Compare to nearest, historical native, phase, voice centroid routing and scalar lens. Require a positive paired lower bound against every comparator and no negative point difference versus nearest for any voice x mention order.",
    "controls": "Original predicate, opposite voice only, absent by replacement with other predicate, exact surface in passive and active returns. Calibrate rejection on visible versus absent. Keep known grammar and text parser separate. Separate PUD subject-object diagnostic.",
    "schedule": "100 inputs per block including four nonassertions. Frozen native proposal on alternate keys. Always spend 50 first checks. Baseline largest native margin. Candidate estimated P(yes) times P(passive success given yes). Matched uniform and 10 random plus 40 priority audit. No second attempts.",
    "delivery": "Correct supported passive deliveries per 100 inputs at 50 checks with alternate keys and nearest receiver. Compare candidate queue with gap and uniform separately. Also cross both queues with candidate receiver. EV02 for positive only. No promotion on any unsupported output or if one-sided exact 95% upper bound on risk of a block with any unsupported output exceeds 10%.",
    "secondary": "Joint conditional repair/harm with shared default, active vs passive nearest return, plus direct difference. Calibrate on separate blocks. Switch only for gain >0.025. All seven information diagnostics after freeze.",
    "uncertainty": "20000 paired whole-block percentile resamples, seed 4808. Two primary families use 97.5% two-sided intervals for promotion. Require all comparisons inside a family. Targets +5 percentage points for receiver and +5 per 100 for paid with lower endpoints >0. Simulation assumes paired block sd 0.09 for each rate and independent blocks, not a guarantee. No sample extension.",
    "limits": "Bootstraps condition on reused wording and verb menus. Report predicate-cluster sensitivity and individual holdouts. Fixed synthetic source, PUD prose is a secondary grammar check only."
}


def lock(src):
    rng = np.random.default_rng(4802)
    # Correlated row effects are represented by one paired difference per block.
    draws = rng.normal(.05, .09, (20000, 36))
    prob = (draws.mean(1) > 2.2414 * draws.std(1, ddof=1) / 6).mean()
    return dict(plan=PLAN, simulatedMarginalPower=round(float(prob), 5),
                textHashes=json.loads((src / "texts.json").read_text()),
                references={f.name: digest(f) for f in sorted((src / "group").iterdir())})


if __name__ == "__main__":
    save(D / "protocol.json", lock(Path(sys.argv[1])))
