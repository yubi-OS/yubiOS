"""Recover ordered cosine differences from archived BGE-M3 feedback.

Build never replaces an existing result. Supply historical ZIPs, not a live
API. A default recount checks the released scalar arrays without ZIPs.
"""

import argparse
import itertools
import json
import re
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest

D = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
ROOT = D / "recovery-audit/feedback"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def unpack(zips, tag, folder, allow):
    """Read only simple data files under the requested archive prefixes."""
    p = zips / ("ssm-" + tag + ".zip")
    with zipfile.ZipFile(p) as z:
        for name in z.namelist():
            k = name.removeprefix(p.stem + "/")
            if not re.fullmatch(r"[A-Za-z0-9_/-]+\.(json|f32|tsv|csv|npz)", k):
                continue
            if not allow(k):
                continue
            dest = folder / k
            check(not k.startswith("/") and not dest.exists(), "invalid archive path")
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(z.read(name))
    return sha(p)


class Record:
    """Unpadded row-major vectors. Keep exact source scalars and origin."""

    def __init__(self, out):
        self.out = out
        self.data = {}
        self.index = {}
        self.zips = {}

    def put(self, name, rows, method, note, learned=None):
        check(name not in self.index, "duplicate panel")
        lengths = [len(r) for r in rows]
        offsets = np.r_[0, np.cumsum(lengths)]
        self.data[name + "_offsets"] = offsets.astype("<i8")
        self.index[name] = {
            "rows": len(rows),
            "missing": lengths.count(0),
            "positions": sum(lengths),
            "provenance": method,
            "order": note,
        }
        for kind, values in [("cos", rows), ("score", learned)]:
            if values is None:
                continue
            check(lengths == [len(r) for r in values], "malformed rows")
            x = np.concatenate([np.asarray(r, dtype="<f8") for r in values])
            check(
                np.isfinite(x).all() and (kind != "cos" or abs(x).max() <= 1.000001),
                "scalar out of range",
            )
            self.data[name + "_" + kind] = x
            self.data[name + "_" + kind + "_delta"] = np.concatenate(
                [x[a:b] - x[a] for a, b in itertools.pairwise(offsets) if a < b]
            )
        print(name, self.index[name]["rows"], sum(lengths), flush=True)

    def write(self, name):
        path = self.out / (name + ".npz")
        np.savez_compressed(path, **self.data)
        save(
            path.with_suffix(".json"),
            {"zip_sha256": self.zips, "panels": self.index, "sha256": sha(path)},
        )


def cosine(x, keys, bank):
    return unit([bank[t] for t in keys]) @ unit(x)[0] if keys else []


def grouped(rec, name, source, bank, groups, note, expected=None):
    queries = {digest(s): v for s, v in source.items()}
    vals = []
    for k, g in sorted(groups.items()):
        c = cosine(queries[k], [o["text"] for o in g["options"]], bank)
        if expected is not None:
            check(np.argmax(c) == expected[k], name + " winner drift")
        vals.append(c)
    rec.put(name, vals, "recomputed", note)


def early(zips, out):
    import q53_data
    import q53_follow
    import q53_model
    import q54_beam_audit as beam
    import q54_judgments as pairs
    import q55_data
    import q55_freeze
    import q55b_run
    import q56_acquire
    import q56_lock
    import q56_pairs

    r = Record(out)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        r.zips["q53-replay"] = unpack(
            zips, "q53-replay", p, lambda s: "/" not in s and not s.endswith(".npz")
        )
        check(
            q53_data.inventory(p) == load(D / "q53/inventory.json"),
            "Q53 inventory drift",
        )
        records = q53_data.rows(p)
        pool = records["field"] + records["transfer"]
        v = q53_data.vectors(p)
        a = q53_model.unit([v[h] for _, _, h, *_ in pool])
        b = q53_model.unit([v[s] for s in dict.fromkeys(row[1] for row in pool)])
        helper = load(p / "retrieved.json")
        scores = a.astype(float) @ b.astype(float).T
        rank = np.argsort(-scores, axis=1, kind="stable")[:, :3]
        check(rank.tolist() == helper["rank"], "Q53 retrieval order")
        np.testing.assert_allclose(
            np.take_along_axis(scores, rank, axis=1),
            helper["cosines"],
            atol=1e-12,
            rtol=0,
        )
        r.put(
            "q53_top3",
            helper["cosines"],
            "archived",
            "retrieved.json rows, descending top three",
        )
        r.put(
            "q53_search",
            scores,
            "recomputed",
            "field then transfer claims against 96 passages in first appearance order",
        )
        messages = q53_model.unit(
            np.fromfile(p / "message.f32", "<f4").reshape(-1, 1024)
        )
        claim_scores = messages @ a.T
        check(
            np.array_equal(claim_scores.argmax(1), np.arange(len(pool))),
            "Q53 claim identity",
        )
        r.put(
            "q53_claims",
            claim_scores,
            "recomputed",
            "message order against field then transfer claims",
        )
        q53_follow.make(p)
        v = q53_follow.read(p)
        train, cal, test = q53_follow.split()
        s = (
            q53_model.unit([v[t[k]] for t in test for k in q53_data.KEYS])
            @ q53_model.unit([v[t["passage"]] for t in train + cal + test]).T
        )
        check(
            s.argmax(1).tolist() == load(p / "followup-blind.json")["retrieved"],
            "Q53 follow-up",
        )
        r.put(
            "q53_follow",
            s,
            "recomputed",
            "follow-up claims in KEYS order against train, calibration and test passages",
        )
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        r.zips["q54-replay"] = unpack(
            zips, "q54-replay", p, lambda s: s.startswith(("work53/", "work54/"))
        )
        old, prior = p / "work53", p / "work54"
        beam.prepare(old, prior)
        beam.run(old, prior)
        check(
            sha(prior / "feedback.json") == sha(D / "q54/feedback.json"),
            "Q54 feedback seal",
        )
        pairs.prepare(old, prior)
        pairs.freeze(old, prior)
        check(
            sha(prior / "return-seal.json") == sha(D / "q54/return-seal.json"),
            "Q54 paired seal",
        )
        gs = load(prior / "pair-beam.json")
        bank, _ = pairs.cache(prior, gs)
        _, x = beam.inputs(old, prior)
        c = [
            cosine(v, m, bank)
            for v, (_, m) in zip(x, load(prior / "beam.json"), strict=True)
        ]
        r.put(
            "q54_beam",
            c,
            "recomputed",
            "beam.json caption and authored order, deduplicated hypotheses",
        )
        panels, src = pairs.inputs(old, prior)
        texts = [s for ps in panels.values() for s in pairs.unique(ps)]
        r.put(
            "q54_pairs",
            [cosine(src[t], m, bank) for t, (_, m) in zip(texts, gs, strict=True)],
            "recomputed",
            "pair-beam.json order, SICK then authored",
        )
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        r.zips["q56-replay"] = unpack(
            zips,
            "q56-replay",
            p,
            lambda s: s.startswith(("work53/", "work54/", "work55/", "work56/")),
        )
        old, prior, prev, new = (p / ("work" + str(i)) for i in range(53, 57))
        texts, src, _ = q55_freeze.sources(old, prior, prev)
        pairs = load(prev / "proposals.json")
        bank = q55b_run.old_cache(prev)
        for arm in ["q54", "q55"]:
            groups = {digest(t): g[arm] for t, g in zip(texts, pairs, strict=True)}
            grouped(
                r,
                "q55_" + arm,
                src,
                bank,
                groups,
                "work55/proposals.json by sorted query SHA-256, " + arm,
            )
        *_, src, bank, groups = q56_lock.history(old, prior, prev)
        q56_lock.check(prev, src, bank, groups, D / "q56/history.json")
        original = {k: v["cosine"] for k, v in load(D / "q56/choices.json").items()}
        grouped(
            r,
            "q56_history",
            src,
            bank,
            groups,
            "sorted Q56 history ordered_lists, includes Q55b revision and regression",
            original,
        )
        texts, src, _ = q55b_run.inputs(old, prior, prev)
        initial = {
            digest(t): g["initial"]
            for t, g in zip(texts, load(prev / "revision-proposals.json"), strict=True)
        }
        winners = {
            k: d["initial"]["index"]
            for k, d in load(prev / "revision-returns.json").items()
        }
        grouped(
            r,
            "q55_initial",
            src,
            bank,
            initial,
            "work55/revision-proposals.json by sorted query SHA-256, initial comparator",
            winners,
        )
        q55_data.batches(new, "new", q56_acquire.prompts())
        q56_acquire.prepare(prev, new)
        src, bank, groups, lock = q56_acquire.fresh(new)
        check(lock == load(D / "q56/new-lock.json"), "Q56 lock")
        grouped(
            r,
            "q56_new",
            src,
            bank,
            groups,
            "sorted Q56 new-lock ordered_lists",
            original,
        )
        texts = sorted([v["text"] for v in q56_pairs.mirrors()], key=digest)
        q55_data.batches(new, "mirror", texts)
        q56_pairs.prepare(prev, new, texts)
        groups = load(new / "mirror-proposals.json")
        src, _ = q55_data.embeddings(new, "mirror", texts)
        bank, _ = q55_data.embeddings(new, "feedback", q56_acquire.options(groups))
        expected = {
            k: v["cosine"] for k, v in load(D / "q56/mirror-choices.json").items()
        }
        grouped(
            r,
            "q56_mirror",
            src,
            bank,
            groups,
            "sorted Q56 mirror-choices keys",
            expected,
        )
    r.write("early")


def stream(p, tag, lock=None, keys=None):
    files = sorted(p.glob(tag + "[0-9]*.f32"), key=lambda f: int(f.stem[len(tag) :]))
    batches = []
    origin = 0
    for f in files:
        check(f.stem == tag + str(origin), "batch gap " + f.name)
        a = np.fromfile(f, "<f4").reshape(-1, 1024)
        if lock is not None:
            check(sha(f) == lock[f.stem][1], "capture drift " + f.name)
            if keys is not None:
                encoded = (
                    json.dumps(
                        keys[origin : origin + len(a)],
                        separators=(",", ":"),
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                check(digest(encoded) == lock[f.stem][0], "feedback order " + f.name)
        origin += len(a)
        batches.append(a)
    check(files and (lock is None or len(files) == len(lock)), "batch count " + tag)
    return np.vstack(batches)


def matrix_rows(menus, source, bank):
    check(set(menus) == set(source), "source keys")
    return [cosine(source[k], menus[k], bank) for k in sorted(menus)]


def middle(zips, out):
    from nexus_blind import mirror
    from q55b_generate import Generator
    from q56_select import Selector
    from q56v_mutex import choose_one
    from q57_cache import expanded

    r = Record(out)
    at = "sorted SHA-256 query keys, proposal option order"
    with tempfile.TemporaryDirectory() as tmp:
        kit = Path(tmp)
        r.zips["q59-full-inputs"] = unpack(
            zips, "q59-full-inputs", kit, lambda k: k.startswith("weights/")
        )
        weights = kit / "weights"
        model = Generator(weights)
        sel = Selector(weights)
        for public, tag, raw, saved in [
            ("q56v", "q56-validation-replay", "work56v", ""),
            ("q57", "q57-replay", "work57", "saved"),
            ("q58", "q58-replay", "work58", "saved"),
            ("q58v", "q58-validation-replay", "q58v/cache", "q58v/saved"),
            ("nexus", "nexus-validation-replay", "raw", "raw"),
            ("powers", "powers-inputs", "raw", None),
            ("turn", "q59-full-inputs", "first", None),
            ("turn/relative", "q59-full-inputs", "second", None),
            ("q59", "q59-full-inputs", "challenge", None),
            ("q59/full", "q59-full-inputs", "matched", None),
        ]:
            with tempfile.TemporaryDirectory() as root:
                d = D / public
                p = Path(root)
                use = (raw + "/", (saved or "unused") + "/")
                r.zips[tag] = unpack(zips, tag, p, lambda k, use=use: k.startswith(use))
                seal = load(d / "lists.json")
                path = p / raw
                source = stream(path, "source", seal["source"])
                picks = None
                if saved:
                    groups = load(p / saved / "proposals.json")
                    picks = load(p / saved / "picks.json")
                    check(
                        sha(p / saved / "proposals.json") == seal["proposals"],
                        "archived menu drift",
                    )
                    check(list(picks) == sorted(groups), "ordered picks")
                else:
                    if public == "q56v":
                        picks = load(d / "choices.json")
                        ids = sorted(picks)
                    else:
                        ids = sorted(load(d / "selected.json"))
                    groups = {
                        k: model.propose(x) for k, x in zip(ids, source, strict=True)
                    }
                    save(p / "generated.json", groups)
                    check(
                        sha(p / "generated.json") == seal["proposals"],
                        "regenerated list drift " + public,
                    )
                keys = sorted(
                    {o["text"] for g in groups.values() for o in g["options"]},
                    key=digest,
                )
                check(len(keys) == seal["strings"], "key count")
                ranking = load(d / "rank.json") if (d / "rank.json").exists() else {}
                if "primary" in seal:
                    check(
                        digest("\n".join(keys)) == seal["primary"],
                        "wrong feedback order",
                    )
                bank = dict(
                    zip(
                        keys,
                        stream(path, "feedback", ranking.get("feedback"), keys),
                        strict=True,
                    )
                )
                rows, learn = [], []
                queries = dict(zip(sorted(groups), source, strict=True))
                for k in sorted(groups):
                    g = groups[k]
                    vectors = [bank[o["text"]] for o in g["options"]]
                    x = choose_one(sel, queries[k], g, vectors)
                    if picks is not None:
                        original = picks[k]
                        for field in ("cos", "score"):
                            np.testing.assert_allclose(
                                x[field], original[field], rtol=0, atol=2e-12
                            )
                        check(x["q56"] == original["q56"], "selection drift")
                        x = original
                    rows.append(x["cos"])
                    learn.append(x["score"])
                name = public.replace("/", "_")
                r.put(
                    name,
                    rows,
                    "archived" if picks is not None else "recomputed",
                    at,
                    learn,
                )
                if public == "q57":
                    more = {
                        k: [expanded(g)["options"][-1]["text"]]
                        if g["route"] == "event"
                        else []
                        for k, g in groups.items()
                    }
                    extra = sorted(
                        {s for m in more.values() for s in m} - set(bank), key=digest
                    )
                    bank.update(zip(extra, stream(path, "extra"), strict=True))
                    r.put(
                        "q57_extra",
                        matrix_rows(
                            {
                                k: [g["options"][0]["text"], *more[k]]
                                for k, g in groups.items()
                            },
                            queries,
                            bank,
                        ),
                        "recomputed",
                        at + ", first and extra only",
                    )
                if "mirrors" in seal:
                    mirrored = {k: mirror(g) for k, g in groups.items()}
                    extra = sorted(
                        {s for m in mirrored.values() for s in m} - set(bank),
                        key=digest,
                    )
                    check(digest("\n".join(extra)) == seal["mirrors"], "mirror order")
                    bank.update(zip(extra, stream(path, "mirror"), strict=True))
                    pairs = {
                        k: [g["options"][0]["text"], *mirrored[k]]
                        for k, g in groups.items()
                    }
                    r.put(
                        name + "_mirror",
                        matrix_rows(pairs, queries, bank),
                        "recomputed",
                        at + ", first then mirror surfaces",
                    )
    r.write("middle")


def by_text(path, tag, texts, lock):
    return dict(zip(texts, stream(path, tag, lock, texts), strict=True))


def options(m):
    return sorted({s for items in m.values() for s in items}, key=digest)


def routed(rec, name, menus, queries, bank, sel, expected, order="menu.json"):
    from q55_frames import PEOPLE
    from q55b_generate import parse
    from q56_select import ANCHOR, WEIGHT

    scores = matrix_rows(menus, queries, bank)
    ranks = []
    for k, c in zip(sorted(menus), scores, strict=True):
        if not len(c):
            check(expected[k] is None, "missing route")
            ranks.append([])
            continue
        _, a, b = sel.evidence(queries[k])
        roles = a + b
        frames = list(map(parse, menus[k]))
        d = np.array(
            [
                roles[PEOPLE.index(f["actor"])] - roles[PEOPLE.index(f["recipient"])]
                for f in frames
            ]
        )
        rank = c if np.max(c) >= ANCHOR else c + WEIGHT * 0.5 * d
        check(int(np.argmax(rank)) == expected[k], name + " learned winner drift " + k)
        ranks.append(rank)
    rec.put(
        name, scores, "recomputed", "sorted keys of " + order + ", full menu", ranks
    )


def late(zips, out):
    import q60_context
    import q60_crop
    import q61_slots
    import q63_delivery
    from q55b_generate import Generator, parse
    from q56_select import Selector
    from q60_acquire import styles
    from q63_predicate import AllVerbs

    for tag, panels in [
        (
            "q60-inputs",
            [
                ("q60", "primary", "source", "feedback", "q56x"),
                ("q60/replica", "replica", "source", "feedback", "q56x"),
            ],
        ),
        (
            "q60-validation-inputs",
            [("q60/validation", "validation", "source", "feedback", "base_13")],
        ),
        (
            "q61-inputs",
            [
                ("q61", "q61", "source", "feedback", None),
                ("q61/modifier", "modifier", "variant", "probe", None),
            ],
        ),
        (
            "q62-inputs",
            [
                ("q62", "vectors", "source", "feedback", "q56_13"),
                ("q62/placement", "placement", "placed", "keys", "q56"),
                ("q62/modifier", "modifier", "placed", "keys", "q56"),
            ],
        ),
        ("q63-inputs", [("q63", "vectors", "source", "keys", "q56_29")]),
    ]:
        r = Record(out)
        with tempfile.TemporaryDirectory() as scratch:
            p = Path(scratch)
            r.zips[tag] = unpack(
                zips, tag, p, lambda k: k.endswith(".f32") or k.startswith("weights/")
            )
            sel = Selector(p / "weights")
            check(
                sha(p / "weights/direction.npz")
                == load(D / "q56/fit.json")["direction"],
                "Q56 fit drift",
            )
            for public, folder, xprefix, yprefix, arm in panels:
                d = D / public
                path = p / folder
                name = public.replace("/", "_")
                raw = load(d / "menu.json")
                lock = load(d / "lists.json")
                check(
                    sha(d / "menu.json") == lock.get("files", lock)["menu"],
                    "menu digest",
                )
                if (d / "captions.json").exists():
                    captions = load(d / "captions.json")
                    check(
                        sha(d / "captions.json") == lock.get("files", lock)["captions"],
                        "caption digest",
                    )
                    menus = {k: [captions[i] for i in m] for k, m in raw.items()}
                else:
                    menus = raw
                ids = sorted(k for k in menus if "/" not in k)
                if arm == "q56x":
                    repeat = load(d / "recollection.json")
                    check(
                        not repeat["choices"]["q56x"]["changed_captions"]
                        and repeat["return_identical"],
                        "recollection drift",
                    )
                    old = repeat["batches"]
                    source = stream(
                        path,
                        xprefix,
                        {k: v for k, v in old.items() if k.startswith("source")},
                    )
                    name += "_resumed"
                else:
                    source = stream(
                        path,
                        xprefix,
                        lock["inputs"] if public == "q62" else lock["source"],
                    )
                queries = dict(zip(ids, source, strict=True))
                if public == "q61":
                    slots = q61_slots.fit(p)
                    check(
                        q61_slots.receipt(slots) == load(d / "audit.json")["slots"],
                        "slot refit drift",
                    )
                    for row in load(d / "panel.json"):
                        k = digest(row["text"])
                        for i, v in enumerate(q61_slots.predict(slots, queries[k])):
                            queries[f"{k}/{i}"] = v
                if arm == "q56x":
                    lock = load(d / "return-lock.json")
                    first = options({k: m[:9] for k, m in menus.items()})
                    extra = sorted(set(options(menus)) - set(first), key=digest)
                    bank = by_text(
                        path,
                        "feedback",
                        first,
                        {k: v for k, v in old.items() if k.startswith("feedback")},
                    )
                    bank.update(
                        by_text(
                            path,
                            "expand",
                            extra,
                            {k: v for k, v in old.items() if k.startswith("expand")},
                        )
                    )
                    primary = load(d / "selected.json")
                    expected = {k: m.index(primary[k][arm]) for k, m in menus.items()}
                    grid = {
                        k: [z for s in m for z in styles(parse(s))]
                        for k, m in menus.items()
                    }
                    costly = sorted(set(options(grid)) - set(bank), key=digest)
                    bank.update(
                        by_text(
                            path,
                            "grid",
                            costly,
                            {k: v for k, v in old.items() if k.startswith("grid")},
                        )
                    )
                    r.put(
                        name + "_grid",
                        matrix_rows(grid, queries, bank),
                        "recomputed",
                        "sorted menu keys, four styles per position",
                    )
                    for variant, edit in [
                        ("crop", q60_crop),
                        ("background", q60_context),
                    ]:
                        mapping, keys, meta = edit.inventory(d)
                        check(meta == load(d / (variant + "-lock.json")), "edit order")
                        new = by_text(
                            path,
                            variant,
                            keys,
                            {k: v for k, v in old.items() if k.startswith(variant)}
                            if variant == "background"
                            else None,
                        )
                        alt = {digest(t): new[u] for t, u in mapping.items()}
                        r.put(
                            name + "_" + variant,
                            matrix_rows(menus, alt, bank),
                            "recomputed",
                            "sorted original menu keys, " + variant + " queries",
                        )
                    gen = Generator(p / "weights")
                    incoming = load(d / "received.json")
                    back = {
                        digest(t): [o["text"] for o in gen.propose(bank[t])["options"]]
                        for t in incoming
                    }
                    keys = sorted(set(options(back)) - set(bank), key=digest)
                    check(digest("\n".join(keys)) == lock["keys"], "return drift")
                    bank.update(
                        by_text(
                            path,
                            "return",
                            keys,
                            {k: v for k, v in old.items() if k.startswith("return")},
                        )
                    )
                    r.put(
                        name + "_return",
                        matrix_rows(back, {digest(t): bank[t] for t in incoming}, bank),
                        "recomputed",
                        "received.json keys sorted by SHA-256, Q55b options",
                    )
                else:
                    choices = load(d / "choices.json")
                    bank = by_text(
                        path,
                        yprefix,
                        options(menus),
                        choices["keys" if yprefix == "keys" else "feedback"],
                    )
                    picks = load(
                        d / ("picks.json" if yprefix == "keys" else "selected.json")
                    )
                    expected = {k: (m[arm] if arm else m) for k, m in picks.items()}
                routed(r, name, menus, queries, bank, sel, expected)
                if public in ("q61", "q62"):
                    back = load(d / "return.json")
                    check(sha(d / "return.json") == choices["return"], "return order")
                    delivered = load(d / "received.json")
                    keys = sorted(set(options(back)) - set(bank), key=digest)
                    sent = {digest(t): v for t, v in bank.items() if digest(t) in back}
                    bank.update(by_text(path, "extra", keys, delivered["extra"]))
                    ret = delivered["indices"]
                    routed(
                        r,
                        name + "_return",
                        back,
                        sent,
                        bank,
                        sel,
                        ret["q56"] if public == "q62" else ret,
                        "return.json",
                    )
                if public == "q63":
                    edits = load(d / "order.json")
                    picks = load(d / "order-picks.json")
                    v = by_text(
                        path,
                        "order",
                        sorted(edits.values(), key=digest),
                        picks["receipt"],
                    )
                    routed(
                        r,
                        "q63_order",
                        {k: menus[k] for k in edits},
                        {k: v[t] for k, t in edits.items()},
                        bank,
                        sel,
                        {k: a["q56_29"] for k, a in picks["choices"].items()},
                        "order.json",
                    )
                    q63_delivery.spans(path)
                    info = load(d / "supplement.json")
                    gen = AllVerbs(Generator(p / "weights"))
                    spans = [
                        t for k in info["spans"] for t in load(path / (k + ".json"))
                    ]
                    sent = by_text(path, "span", spans, info["spans"])
                    sent.update({t: bank[t] for t in load(d / "selected.json")})
                    back = {}
                    for t, v in sent.items():
                        g = gen.propose(v)
                        back[digest(t)] = (
                            [o["text"] for o in g["options"]]
                            if g["route"] == "event"
                            else []
                        )
                    check(
                        digest(str(sorted(back.items()))) == info["menus"],
                        "Q63 return menu",
                    )
                    extra = sorted(set(options(back)) - set(bank), key=digest)
                    bank.update(
                        by_text(
                            path, "extra", extra, load(d / "received.json")["extra"]
                        )
                    )
                    r.put(
                        "q63_supplement",
                        matrix_rows(
                            back, {digest(t): v for t, v in sent.items()}, bank
                        ),
                        "recomputed",
                        "span and selected caption keys sorted by SHA-256, expanded options",
                    )
            r.write(tag.split("-inputs")[0])


GROUPS = ("early", "middle", "q60", "q60-validation", "q61", "q62", "q63")


def validate_panel(data, name, meta):
    key = name + "_offsets"
    b = data[key]
    check(
        b.dtype == "<i8"
        and b.shape == (meta["rows"] + 1,)
        and b[0] == 0
        and b[-1] == meta["positions"],
        key,
    )
    widths = np.diff(b)
    check(
        (widths >= 0).all() and (widths == 0).sum() == meta["missing"],
        key + " bad widths",
    )
    used = {key}
    for kind in ("cos", "score"):
        base = name + "_" + kind
        if kind == "score" and base not in data:
            continue
        values = data[base]
        check(
            values.dtype == "<f8"
            and values.shape == (b[-1],)
            and np.isfinite(values).all(),
            base,
        )
        if kind == "cos":
            check((abs(values) <= 1.000001).all(), base + " outside unit interval")
        mask = widths > 0
        origins = values[b[:-1][mask]]
        delta = base + "_delta"
        check(
            data[delta].dtype == "<f8"
            and np.array_equal(values - np.repeat(origins, widths[mask]), data[delta]),
            delta,
        )
        used.update([base, delta])
    return used


ARCHIVED = {
    "q57": ("q57-replay", "ssm-q57-replay/saved"),
    "q58": ("q58-replay", "ssm-q58-replay/saved"),
    "q58v": ("q58-validation-replay", "q58v/saved"),
    "nexus": ("nexus-validation-replay", "raw"),
}


def extract_gaps(zips, folder):
    """Copy the surviving Q56 winner-vs-reversal margins and check their semantics."""
    from q56v_mutex import key

    values = {}
    for name, (tag, subdir) in ARCHIVED.items():
        with zipfile.ZipFile(zips / ("ssm-" + tag + ".zip")) as archive:
            groups = json.loads(archive.read(subdir + "/proposals.json"))
            picks = json.loads(archive.read(subdir + "/picks.json"))
        check(set(picks) == set(groups), "gap roster")
        rows = []
        for k in sorted(picks):
            g, x = groups[k], picks[k]
            if g["route"] != "event":
                check(x["gap"] is None, "non-event with gap")
                rows.append(None)
                continue
            roles = [key(o["frame"]) for o in g["options"]]
            win = x["q56"]
            a, b = roles[win]
            rivals = [i for i, r in enumerate(roles) if r == (b, a)]
            other = max(rivals, key=x["score"].__getitem__)
            check(x["score"][win] - x["score"][other] == x["gap"], "archived gap")
            rows.append([win, other, x["gap"]])
        values[name] = rows
    save(folder / "archived-gaps.json", values)


def verify_gaps(folder):
    gaps = load(folder / "archived-gaps.json")
    check(gaps.keys() == ARCHIVED.keys(), "gap panels")
    count = 0
    with np.load(folder / "middle.npz", allow_pickle=False) as data:
        for name, entries in gaps.items():
            offsets = data[name + "_offsets"]
            scores = data[name + "_score"]
            for (a, b), entry in zip(itertools.pairwise(offsets), entries, strict=True):
                if entry is None:
                    continue
                win, other, gap = entry
                row = scores[a:b]
                check(
                    win == np.argmax(row)
                    and 0 <= other < b - a
                    and other != win
                    and row[win] - row[other] == gap,
                    "score gap",
                )
                count += 1
    return count


def audit(folder):
    from collections import Counter

    totals = Counter()
    seen = set()
    for stem in GROUPS:
        meta = load(folder / (stem + ".json"))
        binary = folder / (stem + ".npz")
        check(meta["sha256"] == sha(binary), stem + " hash mismatch")
        with np.load(binary, allow_pickle=False) as data:
            used = set()
            for name, m in meta["panels"].items():
                check(
                    name not in seen and m["provenance"] in ("archived", "recomputed"),
                    name,
                )
                seen.add(name)
                used.update(validate_panel(data, name, m))
                totals.update(
                    panels=1,
                    rows=m["rows"],
                    positions=m["positions"],
                    missing=m["missing"],
                )
                totals[m["provenance"]] += m["positions"]
                if name + "_score" in used:
                    totals["scored"] += m["positions"]
            check(
                used == set(data.files) and len(used) == len(data.files),
                stem + " unexpected arrays",
            )
    totals["direction_gaps"] = verify_gaps(folder)
    return dict(totals)


def replay(zips, out):
    for stem in GROUPS:
        for tag, expected_sha in load(ROOT / (stem + ".json"))["zip_sha256"].items():
            check(
                sha(zips / ("ssm-" + tag + ".zip")) == expected_sha, tag + " ZIP drift"
            )
    torch.set_num_threads(1)
    early(zips, out)
    middle(zips, out)
    late(zips, out)
    extract_gaps(zips, out)
    check(
        load(ROOT / "archived-gaps.json") == load(out / "archived-gaps.json"),
        "gap drift",
    )
    check(audit(out) == audit(ROOT), "replay counts differ")
    for stem in GROUPS:
        expected, actual = (load(folder / (stem + ".json")) for folder in (ROOT, out))
        for field in ("panels", "zip_sha256"):
            check(expected[field] == actual[field], stem + " " + field)
        with (
            np.load(ROOT / (stem + ".npz"), allow_pickle=False) as ref,
            np.load(out / (stem + ".npz"), allow_pickle=False) as observed,
        ):
            check(set(ref.files) == set(observed.files), stem + " changed keys")
            for key in ref.files:
                np.testing.assert_array_equal(ref[key], observed[key], err_msg=key)
    print("All scalar arrays matched exactly.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--zips", type=Path, help="rebuild from pinned ssm-*.zip inputs"
    )
    parser.add_argument(
        "--out", type=Path, help="retain rebuilt arrays in a new directory"
    )
    args = parser.parse_args()
    if args.out and not args.zips:
        parser.error("--out needs --zips")
    print(json.dumps(audit(ROOT), sort_keys=True), flush=True)
    if args.zips and args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        replay(args.zips, args.out)
    elif args.zips:
        with tempfile.TemporaryDirectory() as folder:
            replay(args.zips, Path(folder))


if __name__ == "__main__":
    main()
