"""Q67c/d end-to-end replay. Offline inputs only. Use --prepare to emit missing prompts."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

import followup_expansion as archive
import numpy as np
import torch
from q55_generate import ROUTES, evidence
from q55b_generate import Generator
from q61_run import Frozen
from q63_predicate import AllVerbs
from q64_events import readback
from q64_run import menu, passive
from q65_run import Q65E
from q65e_reader import Reader
from q66_transport import codec
from q67_reader import acquire, perturbation_safe, score
from q67_trace import (
    ARCHIVE,
    OUT,
    account,
    commit,
    frame,
    loss_fields,
    read,
)

ARMS = ("q56", "q65e", "prefix", "guarded", "contrast")
COSTS = ("nine", "wide", "policy")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def archive_stream(primary, weights, paired):
    _, _, ids, caps, keys, picks = archive.inputs(primary, Q65E)
    bank = dict(zip(caps, keys, strict=True))
    archive.feedback(primary, weights, ids, picks, caps, bank)
    root = ARCHIVE
    if paired:
        archive.extend_bank(bank)
        root /= "paired"
    rows, check = read(root)
    originals = archive.streams(root)
    hashes = {}
    vectors = archive.checked(originals, "queries", [r["text"] for r in rows], hashes)
    for tag, prompts in check["prompts"].items():
        bank.update(
            zip(prompts, archive.checked(originals, tag, prompts, hashes), strict=True)
        )
    if hashes != check["inputs"]:
        raise ValueError("original streams differ")
    return rows, vectors, bank, check


def route(base, gen, vector):
    routing = evidence(vector, base.router)
    name = ROUTES[int(routing.argmax())]
    texts = menu(gen, vector) if name == "event" else []
    return texts, {"route": name, "scores": routing.tolist()}


def compute(reader, base, gen, vectors, bank, old=None):
    """No targets enter either selection or re-embedding."""
    decisions, winners = [], set()
    for i, x in enumerate(vectors):
        m, record = route(base, gen, x)
        previous = old["orders"][i] if old else None
        if old and m != (previous["menu"] if previous else []):
            raise ValueError("route or ordered menu changed")
        decisions.append(record)
        if not m:
            continue
        requested = []

        def lookup(texts, requested=requested):
            requested.extend(texts)
            return {t: bank[t] for t in texts}

        # Run the actual selective reader before scoring both fixed budgets.
        selected, cost, why = acquire(reader, x, m, lookup)
        if requested != m[:cost]:
            raise ValueError("access beyond purchase")
        k = np.stack([bank[t] for t in m])
        record.update(menu=m, cost=cost, reason=why)
        for mode, n in (("nine", 9), ("wide", 29)):
            picks, info = score(reader, x, m[:n], k[:n])
            if previous and (
                picks["q65e"] != previous[mode]
                or (
                    n == 29
                    and not np.allclose(
                        info["cosine_delta"],
                        previous["differences"],
                        rtol=0,
                        atol=1e-12,
                    )
                )
            ):
                raise ValueError("frozen score or choice drift")
            if n == cost and selected != commit(m[:n], picks["guarded"]):
                raise ValueError("premature branch")
            commitments = {
                str(j): commit(m[:n], j).record() for j in sorted(set(picks.values()))
            }
            winners.update(c["caption"] for c in commitments.values())
            record[mode] = {"picks": picks, "scores": info, "commitments": commitments}
    return decisions, sorted(winners)


def return_menus(base, gen, winners, bank):
    return {t: route(base, gen, bank[t])[0] for t in winners}


def return_requests(menus, bank):
    return sorted(
        {t for s, m in menus.items() for t in [*m, *passive(frame(s))]} - bank.keys()
    )


def receive(reader, menus, bank):
    cache = Frozen(bank)
    out = {}
    for s, m in menus.items():
        passive_result = readback(frame(s), cache)
        if m:
            j, d = archive.choose(bank[s], m, reader, bank)
            record = commit(m, j).record()
            delta = (d - d[j]).tolist()
        else:
            record, delta = None, []
        out[s] = {
            "menu": m,
            "committed": record,
            "cosine_delta": delta,
            "passive_actor": passive_result["actor"],
            "passive_margin": passive_result["margin"],
        }
    return out


def choice(r, mode, arm):
    if not r.get("menu"):
        return None, 0
    if mode == "policy":
        mode = "wide" if r["cost"] == 29 else "nine"
    entry = r[mode]
    return entry["commitments"][str(entry["picks"][arm])], 29 if mode == "wide" else 9


def evaluate(rows, records, delivery):
    scores, calls = {}, {}
    for mode in COSTS:
        for arm in ARMS:
            key = mode + "_" + arm
            c = Counter()
            by, errors = Counter(), Counter()
            bits = []
            for row, r in zip(rows, records, strict=True):
                target = row["fact"]
                hit, n = choice(r, mode, arm)
                options = [frame(t) for t in r["menu"][:n]] if hit else []
                pred = hit["fields"] if hit else None
                ack = delivery[hit["caption"]] if hit else None
                after = ack["committed"]["fields"] if ack and ack["committed"] else None
                a = account(options, pred, after, target)
                c.update(
                    a,
                    slots=n,
                    return_slots=len(ack["menu"]) if ack else 0,
                    passive=int(
                        bool(
                            ack
                            and pred == target
                            and ack["passive_actor"] == target["actor"]
                        )
                    ),
                )
                if a["missed"]:
                    errors.update(loss_fields(pred, target))
                by[
                    row["family"]
                    + ("_clean" if row["view"] == "clean" else "_competing")
                ] += a["faithful"]
                bits.append(a["faithful"])
            calls[key] = bits
            scores[key] = dict(c, by=by, errors=errors)
    for key, result in scores.items():
        mode = key.split("_")[0]
        ref = calls[mode + "_q65e"]
        result["repairs"] = [
            i for i, (a, b) in enumerate(zip(ref, calls[key], strict=True)) if b > a
        ]
        result["harms"] = [
            i for i, (a, b) in enumerate(zip(ref, calls[key], strict=True)) if a > b
        ]
        if mode == "policy":
            n = result["rows"] - result["unrouted"]
            p = (result["slots"] - 9 * n) / (20 * n) if n else 0
            arm = key.split("_")[1]
            result["random_expected"] = sum(
                (1 - p) * a + p * b
                for a, b in zip(calls["nine_" + arm], calls["wide_" + arm], strict=True)
            )
    return scores


def digest_order(texts):
    return hashlib.sha256(chr(10).join(texts).encode()).hexdigest()


def prompt_list(name, prompts, prepare):
    """Use exactly the frozen order, fail closed without externally collected input."""
    if not prompts:
        return []
    path = OUT / (name + ".npz")
    if prepare:
        (prepare / (name + ".json")).write_text(
            json.dumps(prompts, ensure_ascii=False) + "\n"
        )
    if not path.exists() and prepare:
        print("missing", name, len(prompts))
        return None
    checksum = json.loads((OUT / "embeddings.json").read_bytes())["streams"][path.name]
    if (
        sha(path) != checksum["npz_sha256"]
        or digest_order(prompts) != checksum["order_sha256"]
    ):
        raise ValueError("stream or order changed " + name)
    with np.load(path, allow_pickle=False) as data:
        if data["texts"].tolist() != prompts:
            raise ValueError("prompt drift " + name)
        values = data["vectors"].astype("<f4")
    if (
        hashlib.sha256(values.tobytes()).hexdigest() != checksum["vectors_f32le"]
        or values.shape != (len(prompts), 1024)
        or not np.isfinite(values).all()
        or (np.linalg.norm(values, axis=1) == 0).any()
    ):
        raise ValueError("invalid input")
    return values


def complete(name, rows, vectors, reader, records, menus, bank):
    delivery = receive(reader, menus, bank)
    result = evaluate(rows, records, delivery)
    return {
        "name": name,
        "codec": codec([r["text"] for r in rows], vectors),
        "scores": result,
        "records": records,
        "delivery": delivery,
    }


def history(args, reader, base, gen, name):
    rows, x, bank, original = archive_stream(
        args.primary, args.weights, name == "paired"
    )
    records, sent = compute(reader, base, gen, x, bank, original)
    menus = return_menus(base, gen, sent, bank)
    required = return_requests(menus, bank)
    extra = prompt_list(name + "-extra", required, args.prepare)
    if extra is None:
        return None
    bank.update(zip(required, extra, strict=True))
    outcome = complete(name, rows, x, reader, records, menus, bank)
    for t, d in original["delivery"].items():
        r = outcome["delivery"][t]
        if (
            r["menu"] != d["menu"]
            or (r["committed"] and r["committed"]["index"]) != d["pick"]
            or r["passive_actor"] != d["sender"]
            or abs(r["passive_margin"] - d["margin"]) > 1e-12
            or not np.allclose(r["cosine_delta"], d["differences"], atol=1e-12, rtol=0)
        ):
            raise ValueError("receiver drift")
    return outcome


def fresh(args, reader, base, gen):
    path = OUT / "challenge.json"
    if sha(path) != "fa6bb903410076899dde8d4f1100288e6011a97d52637eab4e676bb25424035e":
        raise ValueError("challenge changed")
    rows = json.loads(path.read_bytes())

    def collect(tag, prompts):
        return [prompt_list(tag + j, prompts, args.prepare) for j in ("a", "b")]

    xs = collect("q", [r["text"] for r in rows])
    if any(x is None for x in xs):
        return
    names = sorted({t for x in xs for row in x for t in route(base, gen, row)[0]})
    keys = collect("k", names)
    if any(k is None for k in keys):
        return
    banks = [dict(zip(names, key, strict=True)) for key in keys]
    trials = [compute(reader, base, gen, x, b) for x, b in zip(xs, banks, strict=True)]
    menus = [
        return_menus(base, gen, t[1], b) for t, b in zip(trials, banks, strict=True)
    ]
    needed = sorted(
        {t for m, b in zip(menus, banks, strict=True) for t in return_requests(m, b)}
    )
    extra = collect("f", needed)
    if any(v is None for v in extra):
        return
    out = []
    for j, bank in enumerate(banks):
        bank.update(zip(needed, extra[j], strict=True))
        out.append(
            complete(
                "live-" + str(j + 1), rows, xs[j], reader, trials[j][0], menus[j], bank
            )
        )
    return out, {"queries": xs, "keys": keys, "feedback": extra}


def branch_test(records):
    """Compare observed passes. This does not bound a future service response."""
    a, b = records
    out = Counter()
    for x, y in zip(a, b, strict=True):
        out["reports"] += 1
        out["route_changes"] += x["route"] != y["route"]
        out["menu_changes"] += x.get("menu") != y.get("menu")
        out["gate_changes"] += x.get("reason") != y.get("reason")
        out["routing_max"] = max(
            out["routing_max"],
            max(abs(i - j) for i, j in zip(x["scores"], y["scores"], strict=True)),
        )
        for mode in COSTS:
            for arm in ARMS:
                u, v = (choice(r, mode, arm)[0] for r in (x, y))
                out[mode + "_" + arm + "_flips"] += u != v
        if not x.get("menu") or x.get("menu") != y.get("menu"):
            continue
        for mode in ("nine", "wide"):
            l, r = x[mode]["scores"], y[mode]["scores"]
            out["width_pairs"] += 1

            # Deltas centered on the same index avoid a change of origin.
            def aligned(key, l=l, r=r):
                p, q = np.array(l[key]), np.array(r[key])
                return p - p[0], q - q[0]

            cos1, cos2 = aligned("cosine_delta")
            out["delta_max"] = max(out["delta_max"], float(abs(cos1 - cos2).max()))
            if l.get("near_match") or r.get("near_match"):
                out["bypass_pairs"] += 1
                continue
            for key in ("role", "prefix_role", "anchor_gap", "competition_gap", "sign"):
                out[key + "_max"] = max(out[key + "_max"], abs(l[key] - r[key]))
                out[key + "_strict"] += abs(l[key]) > abs(l[key] - r[key])
            j = x[mode]["picks"]["q65e"]
            mask = np.array(l["same"]) == l["same"][j]
            v, w = aligned("logits")
            out["logit_max"] = max(out["logit_max"], float(abs(v - w).max()))
            out["scored_pairs"] += 1
            out["strict_within_sender"] += perturbation_safe(
                v[mask], abs(v[mask] - w[mask]), int(mask[:j].sum())
            )
    return out


def drift(out, streams):
    a, b = out
    changes = branch_test([a["records"], b["records"]])
    left, right = a["delivery"], b["delivery"]
    shared = left.keys() & right.keys()
    changes.update(
        shared_returns=len(shared),
        exclusive_returns=len(left.keys() ^ right.keys()),
        passive_flips=sum(
            left[s]["passive_actor"] != right[s]["passive_actor"] for s in shared
        ),
        return_flips=sum(left[s]["committed"] != right[s]["committed"] for s in shared),
    )
    delta = {}
    for key, (u, v) in streams.items():
        delta[key] = {
            "rows": len(u),
            "coordinate_max": float(np.max(abs(u - v))) if len(u) else 0,
            "changed_rows": int(np.any(u != v, axis=1).sum()) if len(u) else 0,
        }
    return {"streams": delta, "comparisons": changes}


def equality(a, b):
    if type(a) != type(b):
        return False
    if isinstance(a, float):
        return abs(a - b) <= 1e-12
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equality(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(
            equality(u, v) for u, v in zip(a, b, strict=True)
        )
    return a == b


def receipt(name, data, write):
    content = (
        json.dumps(
            data,
            sort_keys=True,
            allow_nan=False,
            indent=None if name.endswith(".gz") else 2,
        )
        + "\n"
    )
    file = OUT / name
    if write:
        file.write_bytes(
            gzip.compress(content.encode(), mtime=0)
            if name.endswith(".gz")
            else content.encode()
        )
    raw = file.read_bytes()
    saved = json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)
    if not equality(json.loads(content), saved):
        raise ValueError("replay disagreement " + name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("weights", type=Path)
    p.add_argument(
        "--primary",
        type=Path,
        help="also rerun both archived studies from the original Q65e kit",
    )
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--prepare", type=Path, help="directory to write external embedding orders"
    )
    g.add_argument("--write", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(1)
    reader = Reader(args.weights)
    base = Generator(args.weights)
    gen = AllVerbs(base)
    runs = []
    if args.primary:
        for name in ("first", "paired"):
            outcome = history(args, reader, base, gen, name)
            if outcome:
                runs.append(outcome)
    observations = fresh(args, reader, base, gen)
    if args.prepare:
        return
    live, streams = observations
    receipt("drift.json", drift(live, streams), args.write)
    for data in runs + live:
        tag = data["name"]
        detailed = {k: data.pop(k) for k in ("records", "delivery")}
        receipt(tag + ".json.gz", detailed, args.write)
        receipt(tag + ".json", data, args.write)
        print(tag, {k: r["faithful"] for k, r in data["scores"].items()})


if __name__ == "__main__":
    main()
