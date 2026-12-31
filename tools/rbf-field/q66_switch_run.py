"""Q66 signed switching on frozen offers. Test labels enter only score()."""

from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import ssm
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q65_reader import VERBS
from q65_run import Q65E
from q65d_guard_audit import inputs
from q65e_reader import fields

ARMS = ("q56_9", "q56_29", "q65e_9", "q65e_29", "switch", "predicate")
THRESHOLDS = {"switch": 0.0, "predicate": 0.10}
FEATURES = (
    "inside_prefix",
    "wide_cos",
    "cos_delta",
    "best_verb_cos_delta",
    "role_change",
    "sign_change",
    "verb_change",
    "proposal_score",
    "old_delta",
    "specialist_delta",
    "target_delta",
    "pair_delta",
    "primary_verb_delta",
    "sign_delta",
    "wide_role_strength",
)
PENALTY = 0.025


def readers(weights):
    return ssm._selector("q56", weights), ssm._selector("q65e", weights)


def alternate(frames, cos, n, w, arm):
    if arm == "switch":
        return n
    # Freeze the wide event. Only a verb substitution with an actual offer
    # is admissible. The tie-break cannot look at the gold rendering.
    desired = dict(frames[w], verb=frames[n]["verb"])
    matches = [i for i, f in enumerate(frames) if f == desired]
    return max(matches, key=lambda i: cos[i], default=w)


def evidence(row, options, vectors, models):
    if len(options) != 29 or len(vectors) != 29:
        raise ValueError("Q66 requires the full 29-offer menu")
    frames = [o["frame"] for o in options]
    calls = [
        r.select(row, {"route": "event", "options": options[:k]}, vectors[:k])
        for r in models
        for k in (9, 29)
    ]
    idx = {a: s["index"] for a, s in zip(ARMS[:4], calls, strict=True)}
    narrow, wide = calls[2:]
    n, w = narrow["index"], wide["index"]
    if frames[n] == frames[w] or wide["reason"] != "field-fusion":
        return idx, {}
    x = unit(row)[0]
    cos = unit(vectors) @ x
    reader = models[1]
    old = reader._read(x)[1]
    z = x - reader.center
    target = fields(reader.construction, x)[2]
    pair = z @ reader.pair["delta"] + reader.pair["bias"]
    specialist = z @ reader.specialist
    choices = {}
    for arm in THRESHOLDS:
        j = alternate(frames, cos, n, w, arm)
        f, g = frames[j], frames[w]
        if f == g:
            continue
        i, k = VERBS.index(f["verb"]), VERBS.index(g["verb"])

        def delta(values, i=i, k=k):
            return values[i] - values[k]

        def best(verb):
            return max(
                c for c, op in zip(cos, frames, strict=True) if op["verb"] == verb
            )

        features = np.array(
            [
                w < 9,
                cos[w],
                cos[j] - cos[w],
                best(f["verb"]) - best(g["verb"]),
                f["actor"] != g["actor"],
                f["negative"] != g["negative"],
                i != k,
                wide["proposal_score"],
                delta(old[32:38]),
                delta(specialist),
                delta(target),
                delta(pair),
                (f["verb"] == frames[0]["verb"]) - (g["verb"] == frames[0]["verb"]),
                (int(f["negative"]) - int(g["negative"])) * wide["sign_margin"],
                abs(wide["role_margin"]),
            ],
            dtype=float,
        )
        choices[arm] = (j, features)
    return idx, choices


def normalized(x, center, scale):
    z = np.clip((x - center) / scale, -5, 5)
    return np.column_stack((np.ones(len(z)), z))


def softmax(scores):
    q = np.exp(scores - scores.max(axis=1, keepdims=True))
    return q / q.sum(axis=1, keepdims=True)


def head(x, y):
    center = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0), 1e-6)
    z = normalized(x, center, scale)
    labels = np.eye(3)[y]
    w = np.zeros((z.shape[1], 3))
    # Deterministic multinomial likelihood, L2 on slopes only.
    rate = 1 / (np.linalg.norm(z, 2) ** 2 / (2 * len(z)) + PENALTY)
    for _ in range(240):
        gradient = z.T @ (softmax(z @ w) - labels) / len(labels)
        gradient[1:] += PENALTY * w[1:]
        w -= rate * gradient
    return {
        k: v.round(11).tolist()
        for k, v in {"center": center, "scale": scale, "weights": w}.items()
    }


def probabilities(params, x):
    result = softmax(
        normalized(x, np.asarray(params["center"]), np.asarray(params["scale"]))
        @ params["weights"]
    )
    if result.shape != (len(x), 3) or not np.isfinite(result).all():
        raise ValueError("invalid Q66 probabilities")
    return result


def participant_folds(groups):
    for pair in sorted(set(groups)):
        train = [i for i, p in enumerate(groups) if not set(pair).intersection(p)]
        test = [i for i, p in enumerate(groups) if p == pair]
        if not train:
            raise ValueError("no participant-disjoint training rows")
        yield train, test


def crossfit(samples, threshold):
    groups, x, y = zip(*samples, strict=True)
    x, y = np.stack(x), np.array(y)
    probs = np.empty((len(y), 3))
    folds = list(participant_folds(groups))
    for train, test in folds:
        probs[test] = probabilities(head(x[train], y[train]), x[test])
    swap = probs[:, 1] - probs[:, 2] > threshold
    report = {
        "folds": len(folds),
        "minimum_train": min(len(tr) for tr, _ in folds),
        "opportunities": len(y),
        "narrow_only": int(sum(y == 1)),
        "wide_only": int(sum(y == 2)),
        "swaps": int(swap.sum()),
        "repairs": int(sum(swap & (y == 1))),
        "losses": int(sum(swap & (y == 2))),
        "brier": round(float(np.square(probs - np.eye(3)[y]).sum(1).mean()), 8),
    }
    return head(x, y), report


def fit(primary, weights, model):
    rows, source, menus, captions, keys, picks = inputs(primary, Q65E)
    models = readers(weights)
    training = defaultdict(list)
    count = 0
    for r in rows:
        if r["type"] not in ("request", "agenda"):
            continue
        text = r["text"]
        key = digest(text)
        ids = menus[key]
        if not ids:
            continue
        opts = [{"text": captions[i], "frame": parse(captions[i])} for i in ids]
        idx, choices = evidence(source[text], opts, keys[ids], models)
        if list(idx.values()) != [
            picks[key][Q65E.arms.index(a)] for a in ("stock", "q56", "nine", "q65e")
        ]:
            raise ValueError("development differs from Q65e seal")
        count += 1
        (gold,) = r["facts"]
        group = tuple(sorted([gold["actor"], gold["recipient"]]))
        for arm, (j, z) in choices.items():
            y = (
                1
                if opts[j]["frame"] == gold
                else 2
                if opts[idx["q65e_29"]]["frame"] == gold
                else 0
            )
            training[arm].append((group, z, y))
    heads = {}
    reports = {}
    for arm, threshold in THRESHOLDS.items():
        heads[arm], reports[arm] = crossfit(training[arm], threshold)
    save(
        model,
        {
            "features": FEATURES,
            "penalty": PENALTY,
            "thresholds": THRESHOLDS,
            "development": "Q65e request and agenda, all views, routed only",
            "panel": sha(primary / "panel.json"),
            "matched": count,
            "heads": heads,
            "oof": reports,
        },
    )
    return reports


def choose(indices, alternatives, heads):
    selected = dict(indices)
    gains = {}
    for arm, threshold in THRESHOLDS.items():
        selected[arm] = indices["q65e_29"]
        if arm in alternatives:
            j, z = alternatives[arm]
            p = probabilities(heads[arm], z[None, :])[0]
            gain = float(p[1] - p[2])
            if gain > threshold:
                selected[arm] = j
            gains[arm] = round(gain, 8)
    return selected, gains


def add_stream(work, tag, expected, bank):
    from q66_switch import matrix

    texts = load(work / (tag + ".json"))
    if texts != expected:
        raise ValueError("feedback request order drift")
    vectors = matrix(work / (tag + ".f32"), len(texts))
    bank.update(zip(texts, vectors, strict=True))


def infer(work, weights, primary, model):
    from q64_run import menu, passive
    from q66_switch import archive, proposals, required

    params = load(model)
    if (
        params["features"] != list(FEATURES)
        or params["thresholds"] != THRESHOLDS
        or params["panel"] != sha(primary / "panel.json")
    ):
        raise ValueError("unexpected Q66 switching model")
    heads = params["heads"]
    vectors, menus, gen = proposals(work, weights)
    if menus != load(work / "menu.json"):
        raise ValueError("candidate drift")
    bank = archive(primary)
    add_stream(work, "needed", required(menus, bank), bank)
    models = readers(weights)
    rows = []
    chosen = set()
    for row, m in zip(vectors, menus, strict=True):
        selected, gains = pick(row, m, models, bank, heads)
        rows.append({"indices": selected, "gains": gains})
        chosen.update(m[j] for j in selected.values())
    returns = {t: menu(gen, bank[t]) for t in sorted(chosen)}
    extra = {s for t in chosen for s in passive(parse(t))}
    extra.update(s for m in returns.values() for s in m)
    needed = sorted(extra - bank.keys(), key=digest)
    return rows, menus, returns, needed, models, bank, heads


def pick(row, m, models, bank, heads):
    if not m:
        return {}, {}
    options = [{"text": s, "frame": parse(s)} for s in m]
    ids, choices = evidence(row, options, np.stack([bank[t] for t in m]), models)
    return choose(ids, choices, heads)


def predict(work, weights, primary, model):
    rows, _, _, needed, *_ = infer(work, weights, primary, model)
    save(work / "picks.json", rows)
    save(work / "return.json", needed)
    return {
        "rows": len(rows),
        "additional_keys": len(needed),
        "choices_sha256": sha(work / "picks.json"),
    }


def orient(frame, actor):
    """A sender flip must swap both original participants, even on a miss."""
    if actor == frame["actor"]:
        return frame
    if actor != frame["recipient"]:
        raise ValueError("passive sender outside the candidate pair")
    return {**frame, "actor": actor, "recipient": frame["actor"]}


def deliver(work, weights, primary, model):
    from q61_run import Frozen
    from q64_events import readback

    rows, menus, returns, needed, models, bank, heads = infer(
        work, weights, primary, model
    )
    if rows != load(work / "picks.json"):
        raise ValueError("first-pass indices changed")
    add_stream(work, "return", needed, bank)
    feedback = Frozen(bank)
    decoded = {}
    for text, m in returns.items():
        f = parse(text)
        response = readback(f, feedback)
        ids, _ = pick(bank[text], m, models, bank, heads)
        decoded[text] = (
            orient(f, response["actor"]),
            {arm: parse(m[j]) for arm, j in ids.items()},
        )
    traces = []
    for m, r in zip(menus, rows, strict=True):
        trace = {}
        for arm, j in r["indices"].items():
            f, second = decoded[m[j]]
            trace[arm] = {"passive": f, "second": second.get(arm)}
        traces.append(trace)
    save(work / "delivery.json", traces)
    files = [
        "sources.json",
        "sources.f32",
        "menu.json",
        "needed.json",
        "picks.json",
        "return.json",
        "delivery.json",
    ]
    files.extend(n for n in ("needed.f32", "return.f32") if (work / n).exists())
    stamps = {f: sha(work / f) for f in files}
    receipts = {
        "files": stamps,
        "model": sha(model),
        "primary": sha(primary / "choices.json"),
        "q56": sha(weights / "direction.npz"),
        "polarity": sha(weights / "q64b-sign.json"),
        "code": {
            f: sha(Path(__file__).with_name(f))
            for f in ("q66_switch.py", "q66_switch_run.py")
        },
    }
    save(work / "receipts.json", receipts)
    return {
        "rows": len(rows),
        "unique_captions": len(decoded),
        "delivery_sha256": stamps["delivery.json"],
    }


def decode(vector, weights, model, cache, policy):
    """Offline single-observation proposal with the same frozen decisions."""
    import ssm_codec
    from q55b_generate import Generator
    from q63_predicate import AllVerbs
    from q64_run import menu

    x = ssm_codec._raw(vector)
    offers = menu(AllVerbs(Generator(weights)), x)
    out = {
        "verified": False,
        "selector": "q66-" + policy,
        "selected": None,
        "options": offers,
    }
    if not offers:
        return out
    params = load(model)
    if params["features"] != list(FEATURES) or params["thresholds"] != THRESHOLDS:
        raise ValueError("incompatible Q66 model")
    bank = ssm.Embeddings(cache, False).get(offers)
    idx, gains = pick(x, offers, readers(weights), bank, params["heads"])
    j = idx[policy]
    out["selected"] = {
        "index": j,
        "caption": offers[j],
        "frame": parse(offers[j]),
        "gain": gains.get(policy),
        "verified": False,
    }
    return out


def compare(blocks):
    """Paired, cluster-level percentile intervals for descriptive contrasts."""
    a = np.asarray(list(blocks.values()), dtype=float)
    n = len(a)
    if n < 2:
        return None
    ids = np.random.default_rng(660342).integers(0, n, (10000, n))
    draws = a[ids].sum(1)
    return np.round(
        np.quantile(100 * draws[:, 1] / draws[:, 0], [0.025, 0.975]), 4
    ).tolist()


def tally(records):
    counts = {a: Counter() for a in ARMS}
    deltas = {a: defaultdict(lambda: np.zeros(2)) for a in ARMS}
    by_field = {a: defaultdict(Counter) for a in THRESHOLDS}
    for row, m, pick, trace in records:
        gold = row["fact"]
        frames = [parse(t) for t in m]
        selected = {k: frames[j] for k, j in pick["indices"].items()}
        if (m and set(selected) != set(ARMS)) or set(selected) != set(trace):
            raise ValueError("unpaired choices")
        wide = selected.get("q65e_29")
        for arm in ARMS:
            f = selected.get(arm)
            seq = frames[:9] if arm.endswith("_9") else frames
            second = trace.get(arm, {}).get("second")
            passive = trace.get(arm, {}).get("passive")
            exact = f == gold
            narrow = gold in frames[:9]
            transitions = {
                "n": 1,
                "repairs": int(exact and wide != gold),
                "losses": int(not exact and wide == gold),
            }
            counts[arm].update(
                **transitions,
                offered=int(gold in seq),
                routed=int(f is not None),
                exact=int(exact),
                direction=int(
                    bool(f) and all(f[k] == gold[k] for k in ("actor", "recipient"))
                ),
                sign=int(bool(f) and f["negative"] == gold["negative"]),
                verb=int(bool(f) and f["verb"] == gold["verb"]),
                qualified=int(exact and not row.get("day")),
                passive=int(passive == gold),
                second=int(second == gold),
                stable=int(bool(f) and second == f),
                wrong_retained=int(bool(f) and second == f and not exact),
                shared=int(narrow),
                shared_exact=int(narrow and exact),
                changed=int(f != wide),
            )
            deltas[arm][str(row["block"])] += [1, int(exact) - int(wide == gold)]
            if arm in by_field:
                label = gold["verb"] + ("-" if gold["negative"] else "+")
                by_field[arm][label].update(**transitions)
    for arm in ARMS:
        counts[arm]["delta_pp_95"] = compare(deltas[arm])
    return {
        "arms": counts,
        "by_verb_and_sign": by_field,
        "blocks": len(deltas[ARMS[0]]),
    }


def score(work):
    # Trial labels enter only here. Development labels were separate.
    for path, h in load(work / "receipts.json")["files"].items():
        if sha(work / path) != h:
            raise ValueError("changed vector trial file " + path)
    gold, menus, picks, traces = (
        load(work / (tag + ".json")) for tag in ("gold", "menu", "picks", "delivery")
    )
    groups = defaultdict(list)
    for row in zip(gold, menus, picks, traces, strict=True):
        groups[row[0]["group"]].append(row)
    result = {g: tally(rows) for g, rows in groups.items()}
    costs = {}
    for k in (9, 29):
        requests = [t for m in menus for t in m[:k]]
        needed = set(load(work / "needed.json"))
        costs[str(k)] = {
            "logical": len(requests),
            "distinct": len(set(requests)),
            "fresh": len(needed.intersection(requests)),
        }
    save(
        work / "results.json",
        {
            "groups": result,
            "query_count": len(gold),
            "candidates": costs,
            "fresh_return": len(load(work / "return.json")),
            "gold": sha(work / "gold.json"),
        },
    )
    return {g: {a: c["exact"] for a, c in r["arms"].items()} for g, r in result.items()}
