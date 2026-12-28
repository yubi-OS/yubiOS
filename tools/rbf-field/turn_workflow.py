"""Measure conditional judgments over fixed captions separately from truth of frames."""

from collections import Counter

import numpy as np
from nexus_field import digest, digest_text, load
from nexus_replay import compare, require
from q55_logic import solve
from q55b_generate import parse
from turn_panel import check
from turn_read import ARMS
from turn_results import compare as contrast
from turn_results import draws, endpoints


def cases():
    # Voice or role changes only. Each unordered edge is used once per toggle.
    for i in range(512):
        if not i & 2:
            yield i, i ^ 2, "voice", "supported"
            yield i, i ^ 2, "voice_negated", "contradicted"
        if not i & 4:
            yield i, i ^ 4, "reverse", "unknown"


def replay(root):
    """Recover endpoints directly from the three archives of original captions."""
    rows = load(root / "panel.json")
    check(rows)
    seal = load(root / "cycle-lock.json")
    keys = [digest_text(r["text"]) for r in rows]
    selected = load(root / "selected.json")
    received = load(root / "received.json")
    require(
        set(keys) == set(selected) and len(received) == seal["unique"],
        "incomplete delivery",
    )
    require(
        set(received) == {s for t in selected.values() for s in t.values()},
        "return coverage",
    )
    for name, ref in [
        ("panel", load(root / "audit.json")["sha256"]),
        ("selected", seal["selected"]),
        ("received", load(root / "delivery-lock.json")["received"]),
        ("lists", load(root / "rank.json")["lists"]),
        ("capture", seal["capture"]),
        ("rank", seal["rank"]),
        ("head", seal["head"]),
        ("cycle-lock", load(root / "delivery-lock.json")["cycle"]),
    ]:
        require(digest(root / (name + ".json")) == ref, name + " receipt")
    truth = [r["gold"] for r in rows]
    reference = load(root / "results.json")
    summary = {}
    metrics = {}
    hits = {}
    for arm in ARMS:
        captions = [selected[k][arm] for k in keys]
        decoded = [parse(s) for s in captions]
        back = [parse(received[s]["text"]) for s in captions]
        require(all(decoded) and all(back), "unsupported frame")
        role = np.array(
            [
                (a["actor"], a["recipient"]) == (b["actor"], b["recipient"])
                for a, b in zip(decoded, truth, strict=True)
            ]
        )
        fact = np.array([a == b for a, b in zip(decoded, truth, strict=True)])
        hits[arm] = {"role": role, "fact": fact}
        delivery = Counter()
        for text, a, b, y in zip(captions, decoded, back, truth, strict=True):
            delivery.update(
                same_string=text == received[text]["text"],
                same_frame=a == b,
                returned_correct=b == y,
                persisted_wrong=a == b and b != y,
                harms=a == y and b != y,
                repairs=a != y and b == y,
            )
        for k, v in hits[arm].items():
            compare(endpoints(v), reference["arms"][arm][k], arm + "/" + k)
        compare(dict(delivery), reference["arms"][arm]["delivery"], arm)
        summary[arm] = {}
        for i, j, tag, target in cases():
            pair = summary[arm].setdefault(tag, Counter())
            claim = decoded[j]
            if tag == "voice_negated":
                claim = dict(claim, negative=not claim["negative"])
            got = solve([decoded[i]], claim)["prediction"]
            pair.update([got])
            pair.update(
                correct=got == target,
                correct_with_wrong_frame=got == target and not (fact[i] and fact[j]),
            )
        metrics[arm] = {tag: dict(cnt) for tag, cnt in summary[arm].items()}
    for baseline in ARMS[:2]:
        for key, a in hits[baseline].items():
            compare(
                contrast(hits["projected"][key], a, draws()),
                reference["comparisons"][baseline][key],
                baseline,
            )
    return metrics


def live(weights, root):
    """Cross-check native two-vector decisions with both deployable selectors."""
    import ssm
    from nexus_blind import Offline, prep
    from q55b_generate import Generator

    source, _, bank, _ = prep(root)
    gen, cache = Generator(weights), Offline(bank)
    rows = load(root / "panel.json")
    selected = load(root / "selected.json")
    stats = {}
    for arm in ("q56", "projected"):
        model = ssm._selector(arm, weights)
        counts = Counter()
        for i, j, tag, target in cases():
            if tag == "voice_negated":
                continue
            texts = [rows[k]["text"] for k in (i, j)]
            # Only bare vectors enter inference. Compare with the sealed
            # endpoint decisions after independently decoding the two sides.
            result = ssm.judge(
                source[texts[0]], source[texts[1]], gen, cache, weights, selector=model
            )
            pair = [result[k]["selected"] for k in ("premise", "claim")]
            require(
                not result["verified"] and result["reader"] == "event",
                "verification drift",
            )
            for t, p in zip(texts, pair, strict=True):
                require(
                    p["caption"] == selected[digest_text(t)][arm] and not p["verified"],
                    "endpoint changed",
                )
            require(
                result["decision"]
                == solve([pair[0]["frame"]], pair[1]["frame"])["prediction"],
                "logic drift",
            )
            counts.update(calls=1, eligible=all(map(ssm.eligible, pair)))
            counts[tag] += int(result["decision"] == target)
        stats[arm] = dict(counts)
    return stats
