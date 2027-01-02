"""Post-score abstention diagnostic. Never refit or change a recorded choice."""

import json
from collections import Counter, defaultdict

from followup_lexical import BASE, observations, read, sentence, truth


def supported(frame, terms, vocab, complete):
    """Necessary piece coverage under the isolated-word model, not an entailment test."""
    if not frame:
        return False
    ids = {i for i, w in terms if w > 0 or complete}
    words = [frame[k] for k in ("actor", "recipient", "verb")]
    if complete:
        words.extend([str(frame["count"]), frame["item"]])
        if frame["negative"]:
            words.append("not")
    return all(set(vocab[w]) <= ids for w in words)


def recount(root, filename, trials, complete=False):
    data = read(BASE / root / "cache.json")
    terms = dict(data["rows"])
    out = defaultdict(Counter)
    detail = []
    for (text, group, gold), row in zip(trials, read(BASE / filename), strict=True):
        decision = row["weighted"]
        f = decision["choice"]
        ok = supported(f, terms[text], data["vocab"], complete)
        back = ok and supported(
            decision["expanded"], terms[sentence(f)], data["vocab"], complete
        )
        correct = f == gold == decision["expanded"]
        detail.append([ok, back])
        for key in (group, "total"):
            out[key].update(
                n=1,
                missing=int(not f),
                held=int(bool(f) and not ok),
                correct_held=int(not ok and correct),
                receiver_held=int(ok and not back),
                wrong_kept=int(back and not correct),
                faithful=int(back and correct),
            )
    return {"rows": detail, "summary": dict(out)}


def compute():
    base = [(t, k, f) for t, (k, f) in zip(observations(), truth(), strict=True)]
    return {
        "full_original": recount("inputs", "choices.json", base, True),
        "full_stress": recount(
            "challenge", "stress-choices.json", read(BASE / "stress.json"), True
        ),
        "original": recount("inputs", "choices.json", base),
        "stress": recount(
            "challenge", "stress-choices.json", read(BASE / "stress.json")
        ),
    }


if __name__ == "__main__":
    print(json.dumps(compute(), sort_keys=True, indent=2))
