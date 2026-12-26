"""Score the independent Q55b panel only after the return seal exists."""

import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q54_judgments import paired
from q55_contrasts import summarize
from q55_data import D, embeddings
from q55_frames import FIELDS, fact
from q55_freeze import all_candidates, digest
from q55b_generate import parse
from q55b_reference import blind, corrected
from q55b_run import inputs, old_cache
from ssm import eligible


def run(old, prior, root):
    seal = load(root / "replication-seal.json")
    for f, h in seal["files"].items():
        assert sha(root / f) == h
    assert sha(HERE / "q55b_blind.json") == seal["blind"]
    assert (
        seal["files"]["revision-proposals.json"]
        == load(D / "replication-candidates.json")["sha256"]
    )
    texts, bank, items = inputs(old, prior, root)
    assert items == seal["fresh"]
    groups = load(root / "revision-proposals.json")
    chosen = load(root / "revision-returns.json")
    cache = old_cache(root)
    new = sorted(set(all_candidates(groups)) - set(cache))
    extra, manifest = embeddings(root, "verify", new)
    assert manifest == seal["verify"]
    cache.update(extra)
    options = dict(zip(texts, groups, strict=True))
    calls = 0
    for t, g in options.items():
        x = bank[t].astype(float)
        for arm, q in g.items():
            y = np.stack([cache[o["text"]] for o in q["options"]]).astype(float)
            cos = (y @ x) / (np.linalg.norm(x) * np.linalg.norm(y, axis=1))
            c = chosen[digest(t)][arm]
            assert cos.argmax() == c["index"] and abs(cos.max() - c["cosine"]) < 1e-10
            assert q["options"][c["index"]]["text"] == c["caption"]
            assert c["frame"] == parse(c["caption"])
            calls += 1
    scores = {"independent_choices": calls}
    records = []
    for name, rows in [("controlled", corrected()), ("blind", blind())]:
        y = [fact(r) for r in rows]
        out = {"n": len(rows)}
        success = {}
        for arm in ("initial", "revision"):
            proposals = [options[r["text"]][arm]["options"] for r in rows]
            picks = [chosen[digest(r["text"])][arm] for r in rows]
            could = [
                any(parse(o["text"]) == target for o in opts)
                for opts, target in zip(proposals, y, strict=True)
            ]
            for which, generated in [
                (arm + "_first", [opts[0]["text"] for opts in proposals]),
                (arm, [c["caption"] for c in picks]),
            ]:
                frames = [parse(t) for t in generated]
                bits = np.array(
                    [
                        [p is not None and p[k] == target[k] for k in FIELDS]
                        for p, target in zip(frames, y, strict=True)
                    ]
                )
                correct = bits.all(1)
                success[which] = correct
                out[which] = {
                    "typed": sum(p is not None for p in frames),
                    "exact_text": sum(
                        t == r["text"] for t, r in zip(generated, rows, strict=True)
                    ),
                    "frame": int(correct.sum()),
                    "available": sum(could),
                    "fields": dict(zip(FIELDS, bits.sum(0).tolist(), strict=True)),
                    "ordered_pair": int(bits[:, :2].all(1).sum()),
                    "swapped": sum(
                        bool(
                            p
                            and p["actor"] == t["recipient"]
                            and p["recipient"] == t["actor"]
                        )
                        for p, t in zip(frames, y, strict=True)
                    ),
                }
                if name == "controlled":
                    out[which]["contrasts"] = summarize(rows, frames)
            safe = [c["frame"] if eligible(c) else None for c in picks]
            out[arm]["eligible"] = sum(x is not None for x in safe)
            out[arm]["eligible_correct"] = sum(
                x == t for x, t in zip(safe, y, strict=True)
            )
            if name == "controlled":
                out[arm]["conservative"] = summarize(rows, safe)["judgments"]
        identities = {}
        for i, r in enumerate(rows):
            key = tuple(sorted([r["actor"], r["recipient"]]))
            identities.setdefault(key, len(identities))
            records.append(
                {
                    "id": r["id"],
                    "text": r["text"],
                    "gold": fact(r),
                    **{
                        k: chosen[digest(r["text"])][k]["caption"]
                        for k in ("initial", "revision")
                    },
                    "first": options[r["text"]]["revision"]["options"][0]["text"],
                }
            )
        groups_ix = np.array(
            [identities[tuple(sorted([r["actor"], r["recipient"]]))] for r in rows]
        )
        out["groups"] = len(identities)
        for base in ("initial", "revision_first"):
            delta = success["revision"].astype(int) - success[base].astype(int)
            out["vs_" + base] = {
                **paired(delta, groups_ix),
                "rescues": int((delta > 0).sum()),
                "losses": int((delta < 0).sum()),
            }
        scores[name] = out
        print(
            name,
            len(rows),
            [(k, out[k]["frame"], out[k]["available"]) for k in success],
            out["vs_initial"],
            out["vs_revision_first"],
        )
        print(
            out["revision"]["fields"],
            out["revision"]["eligible"],
            out["revision"]["eligible_correct"],
        )
    save(root / "replication-results.json", scores)
    save(root / "replication-rows.json", records)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
