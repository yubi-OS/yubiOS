"""Restore ordered cosine contrasts for archived candidate lists without fitting."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
OUT = ROOT / "recovery-audit/offers"
TRIALS = (
    "q64",
    "q64b",
    "q65",
    "q65-guarded",
    "q65b",
    "q65c",
    "q65c-confirmation",
    "q65c-final",
    "q65d",
    "q65d-confirmation",
    "q65d-recovery",
    "q65d-validation",
    "q65e",
    "q65e-undated",
)


def require(value, label):
    if not value:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def digest(t):
    return sha(t.encode())


def load(p):
    return json.loads(p.read_bytes())


def matrix(b):
    a = np.frombuffer(b, dtype="<f4").reshape(-1, 1024)
    require(
        np.isfinite(a).all() and (np.linalg.norm(a, axis=1) > 0).all(),
        "invalid coordinate",
    )
    return a


def unit(a):
    z = np.asarray(a, dtype=np.float64)
    return z / np.linalg.norm(z, axis=-1, keepdims=True)


def batches(read, tag, hashes=None):
    parts = []
    n = 0
    while True:
        stem = tag + str(n)
        try:
            b = read(stem + ".f32")
        except (KeyError, FileNotFoundError):
            break
        if hashes is not None:
            require(sha(b) == hashes[stem][1], stem)
        x = matrix(b)
        require(0 < len(x) <= 192, stem)
        parts.append(x)
        n += len(x)
        if len(x) < 192:
            break
    return np.vstack(parts) if parts else np.empty((0, 1024), "<f4")


def check(a):
    ptr = a["ptr"]
    ix = a["offer"]
    p = a["pick"]
    d = a["delta"]
    n = len(a["row"])
    require(
        ptr.shape == (n + 1,) and ptr[0] == 0 and ptr[-1] == len(ix) == len(d), "shape"
    )
    widths = np.diff(ptr)
    require(
        (widths >= 0).all()
        and np.isfinite(d).all()
        and (np.abs(d) <= 2.000000001).all(),
        "domain",
    )
    require(
        p.shape == (n, len(a["arm"]))
        and (p >= -1).all()
        and (p < widths[:, None]).all(),
        "index",
    )
    require((ix >= 0).all() and (ix < len(a["caption"])).all(), "caption index")
    require((d[ptr[:-1][widths > 0]] == 0).all(), "origin")
    require(
        a["row"].shape == (n, 32) and len({v.tobytes() for v in a["row"]}) == n,
        "row ID",
    )
    require(
        np.allclose(a["first"][widths == 0], 0) and np.isfinite(a["first"]).all(),
        "base",
    )
    for start, end, zero in zip(ptr[:-1], ptr[1:], a["first"], strict=True):
        require(np.all(np.abs(zero + d[start:end]) <= 1 + 1e-12), "cosine")
    return {
        "rows": n,
        "empty": int((widths == 0).sum()),
        "differences": len(d),
        "picks": int((p >= 0).sum()),
    }


def record(dest, name, ids, x, menus, keys, caption, arms, picks, fingerprints):
    require(len(ids) == len(x) == len(menus) == len(picks), name)
    require(len(keys) == len(caption), name + " key count")
    require(len(set(caption)) == len(caption), name + " duplicate caption")
    ptr = np.cumsum([0] + list(map(len, menus)), dtype="<i4")
    idx = np.array([i for m in menus for i in m], dtype="<i4")
    chosen = np.full((len(x), len(arms)), -1, dtype="<i2")
    first = np.zeros(len(x), dtype="<f8")
    d = np.zeros(len(idx), dtype="<f8")
    for i, (v, m, p) in enumerate(zip(x, menus, picks, strict=True)):
        if p:
            require(len(p) == len(arms), name + " width")
            chosen[i] = [-1 if j is None else j for j in p]
        if not m:
            continue
        require(min(m) >= 0 and max(m) < len(keys), name + " outside paid keys")
        z = unit(keys[m]) @ unit(v)
        first[i] = z[0]
        d[ptr[i] : ptr[i + 1]] = z - z[0]
        # Independently re-evaluate one position with a scalar dot.
        j = (i + 1) % len(m)
        left = v.astype(float)
        right = keys[m[j]].astype(float)
        require(
            abs(z[j] - left.dot(right) / (np.linalg.norm(left) * np.linalg.norm(right)))
            < 1e-12,
            "dot",
        )
    arr = {
        "row": np.frombuffer(bytes.fromhex("".join(ids)), dtype="u1").reshape(-1, 32),
        "ptr": ptr,
        "offer": idx,
        "caption": np.array([s.encode() for s in caption]),
        "arm": np.array(arms, dtype="U"),
        "pick": chosen,
        "first": first,
        "delta": d,
    }
    stats = check(arr)
    path = dest / (name + ".npz")
    np.savez_compressed(path, **arr)
    return {
        **stats,
        "sha256": sha(path.read_bytes()),
        "source": fingerprints,
        "query_f32": sha(x.tobytes()),
        "keys_f32": sha(keys.tobytes()),
    }


def reader(path):
    return lambda n: (path / n).read_bytes()


def panel(dest, name, read, vec, root, meta):
    raw = {
        n: read(n + ".json") for n in ("menu", "picks", "choices", "captions", "lists")
    }
    menu, picks, choices, caps, lists = map(json.loads, raw.values())
    if (root / "seal.json").exists():
        seal = load(
            root / ("undated-seal.json" if name == "q65e-undated" else "seal.json")
        )
        require(sha(raw["choices"]) == seal["receipt"], name + " seal")
    if "lists" in choices:
        require(sha(raw["lists"]) == choices["lists"], name + " lists")
    require(
        sha(raw["menu"]) == lists["menu"] and sha(raw["picks"]) == choices["picks"],
        name + " choice",
    )
    require(
        sha(raw["captions"])
        == lists["keys" if name in ("q64", "q64b") else "captions"],
        name + " captions",
    )
    require(list(menu) == list(picks), name + " pick order")
    k = batches(vec, "keys", choices["keys"])
    manifest = lists["source"] if isinstance(lists["source"], dict) else None
    a = batches(vec, "source", manifest)
    b = batches(vec, "span", manifest)
    ids = list(menu)
    require(
        ids[len(a) :] == sorted(ids[len(a) :])
        and (name == "q65b" or ids[: len(a)] == sorted(ids[: len(a)])),
        name + " input order",
    )
    if name.startswith(("q65c", "q65d", "q65e")):
        from q61_sources import carrier
        from q64b_panel import accepted

        cuts = json.loads(read("cuts.json"))
        texts = sorted([r["text"] for r in json.loads(read("panel.json"))], key=digest)
        spans = set()
        for text in texts:
            c = cuts[digest(text)]
            for u, v in c["old"] + [
                m["span"] for m in accepted(c["prior"]) + accepted(c["trace"])
            ]:
                spans.add(carrier(text, u, v))
        ordered = sorted(spans - set(texts), key=digest)
        require(ids == list(map(digest, texts + ordered)), name + " query order")
        log = {}
        for tag, rows in (("source", texts), ("span", ordered)):
            for i in range(0, len(rows), 192):
                log[tag + str(i)] = [
                    digest(
                        json.dumps(
                            rows[i : i + 192], ensure_ascii=False, separators=(",", ":")
                        )
                        + "\n"
                    ),
                    sha(vec(f"{tag}{i}.f32")),
                ]
        require(
            digest(json.dumps(log, sort_keys=True)) == lists["source"],
            name + " batches",
        )
    x = np.vstack((a, b))
    meta.update({n: sha(r) for n, r in raw.items()})
    results = {
        name: record(
            dest,
            name,
            ids,
            x,
            list(menu.values()),
            k,
            caps,
            choices["arms"],
            list(picks.values()),
            meta,
        )
    }
    if name == "q64":
        from q64_edit import edit, generate

        variants = sorted(
            [
                (edit(r["text"]), digest(r["text"]))
                for r in generate()
                if r["type"] == "minutes" and r["noise"] != "clean"
            ],
            key=lambda t: digest(t[0][0]),
        )
        data = dict(zip(ids, x, strict=True))
        edited = batches(vec, "edit", load(root / "edit.json")["data"])
        changes = load(root / "edit-picks.json")
        for j, tag in enumerate(("almost", "removed")):
            arm = list(next(iter(changes.values()))[tag])
            rows = [w for _, w in variants]
            queries = (
                edited
                if j == 0
                else np.stack([data[digest(t[1])] for t, _ in variants])
            )
            results["q64-" + tag] = record(
                dest,
                "q64-" + tag,
                rows,
                queries,
                [menu[id_] for id_ in rows],
                k,
                caps,
                arm,
                [[changes[w][tag][u] for u in arm] for w in rows],
                meta,
            )
    if name == "q64b":
        from q64b_run import contrasts

        data = dict(zip(ids, x, strict=True))
        pairs = list(contrasts())
        ids = [digest(t) for t, _ in pairs]
        queries = np.stack([data[digest(alt)] for _, alt in pairs])
        require(
            sha((root / "matched.json").read_bytes()) == choices["matched"],
            "Q64b match",
        )
        match = load(root / "matched.json")
        results["q64b-matched"] = record(
            dest,
            "q64b-matched",
            ids,
            queries,
            [menu[r] for r in ids],
            k,
            caps,
            ["matched"],
            [[match[r]] for r in ids],
            meta,
        )
    return results


def history(dest, archive, base, scratch, name):
    root = ROOT / name.replace("-", "/")
    root = (
        ROOT / name.split("-")[0] if name in ("q65-guarded", "q65e-undated") else root
    )
    if name in ("q65b", "q65e-undated", "q65e"):
        d = {
            "q65b": scratch / "b",
            "q65e-undated": scratch / "run",
            "q65e": base / "primary",
        }[name]
        return panel(
            dest,
            name,
            reader(d),
            reader(d / "vectors" if name == "q65e" else d),
            root,
            {},
        )
    zpath = archive / ("ssm-" + name + "-inputs.zip")
    study = name.split("-")[0]
    if study in ("q65c", "q65d"):
        registered = load(ROOT / study / "archives.json")[zpath.name]
        require(sha(zpath.read_bytes()) == registered["sha256"], zpath.name)
    with ZipFile(zpath) as z:
        if name.startswith(("q65c", "q65d")):
            get = z.read
        else:

            def get(n):
                return (
                    root / (("guarded-" if name == "q65-guarded" else "") + n)
                ).read_bytes()

        return panel(
            dest,
            name,
            get,
            lambda n: z.read("vectors/" + n),
            root,
            {zpath.name: sha(zpath.read_bytes())},
        )


def named(dest, name, texts, x, menu, bank, arms, picks, source):
    captions = list(dict.fromkeys(t for m in menu for t in m))
    lookup = {t: i for i, t in enumerate(captions)}
    ids = [digest(t) for t in texts]
    return record(
        dest,
        name,
        ids,
        x,
        [[lookup[t] for t in m] for m in menu],
        np.stack([bank[t] for t in captions]),
        captions,
        arms,
        picks,
        source,
    )


def scope(dest, archive, name):
    from q61_sources import carrier
    from q64_run import passive
    from q64b_panel import accepted

    zpath = archive / ("ssm-" + name + "-inputs.zip")
    study = name.split("-")[0]
    if study in ("q65c", "q65d"):
        registered = load(ROOT / study / "archives.json")[zpath.name]
        require(sha(zpath.read_bytes()) == registered["sha256"], zpath.name)
    with ZipFile(zpath) as z:
        cuts = json.loads(z.read("cuts.json"))
        menus = json.loads(z.read("menu.json"))
        spans = set()
        keys = set()
        for r in json.loads(z.read("panel.json")):
            t = r["text"]
            c = cuts[digest(t)]
            for a, b in c["old"] + [
                m["span"] for m in accepted(c["prior"]) + accepted(c["before"])
            ]:
                spans.add(carrier(t, a, b))
            for m in accepted(c["before"]):
                keys.update(passive(m["frame"]))
        for m in menus.values():
            keys.update(m)
        texts = sorted(spans, key=digest)
        require(list(menus) == list(map(digest, texts)), name + " order")
        vec = lambda n: z.read("vectors/" + n)
        x = batches(vec, "span")
        bank = dict(zip(texts, x, strict=True))
        bank.update(
            zip(sorted(keys - spans, key=digest), batches(vec, "keys"), strict=True)
        )
        return named(
            dest,
            name,
            texts,
            x,
            list(menus.values()),
            bank,
            [],
            [[]] * len(x),
            {zpath.name: sha(zpath.read_bytes())},
        )


def q66(dest, base, weights):
    from shutil import copyfile
    from tempfile import TemporaryDirectory

    import torch
    from q55b_generate import Generator, parse
    from q63_predicate import AllVerbs
    from q64_run import menu
    from q65e_reader import Reader
    from q66_expand import VERBS, caption, decide, setup
    from q66_switch_run import ARMS, add_stream, infer, pick

    torch.set_num_threads(1)
    pub = ROOT / "q66"
    primary = base / "primary"
    stats = {}
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        for p in (base / "original").iterdir():
            if p.is_file() and p.suffix in (".json", ".f32"):
                copyfile(p, d / p.name)
        for n in ("menu", "picks", "receipts"):
            copyfile(pub / (n + ".json"), d / (n + ".json"))
        info = {
            "receipt": sha((d / "receipts.json").read_bytes()),
            "model": sha((pub / "switch-model.json").read_bytes()),
        }
        rows, menus, ret, need, models, bank, heads = infer(
            d, weights, primary, pub / "switch-model.json"
        )
        require(rows == load(d / "picks.json"), "Q66 selections")
        add_stream(d, "return", need, bank)
        texts = load(d / "sources.json")
        x = matrix((d / "sources.f32").read_bytes())

        def idx(selected):
            return [selected[k] for k in ARMS] if selected else []

        stats["q66"] = named(
            dest,
            "q66",
            texts,
            x,
            menus,
            bank,
            ARMS,
            [idx(r["indices"]) for r in rows],
            info,
        )
        rt = list(ret)
        stats["q66-return"] = named(
            dest,
            "q66-return",
            rt,
            np.stack([bank[t] for t in rt]),
            list(ret.values()),
            bank,
            ARMS,
            [idx(pick(bank[t], ret[t], models, bank, heads)[0]) for t in rt],
            info,
        )
        _, options, bank, extra, _ = setup(d, primary)
        add_stream(d, "expand", extra, bank)

        def verbs(name, choices):
            indices = [decide(v, m, bank) for v, m in zip(x, options, strict=True)]
            require(indices == choices, name + " indices")
            stats[name] = named(
                dest,
                name,
                texts,
                x,
                options,
                bank,
                ["active6", "active14"],
                indices,
                info,
            )

        verbs("q66-expanded", load(pub / "expanded.json")["indices"])
        gen = AllVerbs(Generator(weights))
        model = Reader(weights)
        for stem, tag, report in [
            ("paraphrase", "phr", "paraphrase-results"),
            ("edits", "edit", "interference"),
        ]:
            texts = load(d / (stem + ".json"))
            x = matrix((d / (stem + ".f32")).read_bytes())
            data = load(pub / (report + ".json"))
            for suffix in ("keys", "verbs"):
                t = tag + suffix
                add_stream(d, t, load(d / (t + ".json")), bank)
            ms = [menu(gen, v) for v in x]
            indices = []
            frames = []
            for v, m in zip(x, ms, strict=True):
                if not m:
                    frames.append(None)
                    indices.append([])
                    continue
                result = model.select(
                    v,
                    {
                        "route": "event",
                        "options": [{"text": s, "frame": parse(s)} for s in m],
                    },
                    np.stack([bank[s] for s in m]),
                )
                frames.append(result["frame"])
                indices.append([result["index"]])
            require(frames == data["frames"], stem + " frames")
            name = "q66-" + stem
            stats[name] = named(dest, name, texts, x, ms, bank, ["q65e"], indices, info)
            options = [[caption(f, v) for v in VERBS] if f else [] for f in frames]
            verbs(name + "-expanded", data["choices"])
    return stats


def partial(dest, archive, scratch):
    from q65b_feedback import ARMS, CACHE

    root = ROOT / "q65b"
    archive = archive / "ssm-q65b-diagnostic-inputs.zip"
    records = load(root / "feedback-lists.json")
    for key in ("available", "menu", "picks"):
        expected = load(root / "feedback-results.json") if key == "picks" else records
        require(
            sha((root / f"feedback-{key}.json").read_bytes()) == expected[key],
            "Q65b " + key,
        )
    with ZipFile(archive) as z:
        cap = z.read("feedback-captions.json")
        require(sha(cap) == records["captions"], "Q65b captions")
        captions = json.loads(cap)
        available = load(root / "feedback-available.json")
        raw = z.read("historical.f32")
        require(sha(raw) == CACHE, "Q65b historical keys")
        keys = matrix(raw)
        index = dict(zip(available, range(len(keys)), strict=True))
        ordered = []
        vectors = []
        for tag in ("source", "span"):
            for stem in sorted(
                (s for s in records["source"] if s.startswith(tag)),
                key=lambda s: int(s[len(tag) :]),
            ):
                b = z.read("vectors/" + stem + ".f32")
                lines = (
                    z.read("span768.json")
                    if stem == "span768"
                    else (scratch / "b" / (stem + ".json")).read_bytes()
                )
                require(
                    [sha(lines), sha(b)] == records["source"][stem], stem + " receipt"
                )
                ordered.extend(digest(s) for s in json.loads(lines))
                vectors.append(matrix(b))
    x = np.vstack(vectors)
    menus = load(root / "feedback-menu.json")
    decisions = load(root / "feedback-picks.json")
    require(set(ordered) == set(menus) == set(decisions), "Q65b rows")
    kept = []
    picks = []
    missing = 0
    for rid in ordered:
        m = menus[rid]
        positions = [j for j, k in enumerate(m) if k in index]
        kept.append([index[m[j]] for j in positions])
        missing += len(m) - len(positions)
        picks.append(
            [positions.index(j) if j is not None else None for j in decisions[rid][1]]
        )
    return record(
        dest,
        "q65b-cache",
        ordered,
        x,
        kept,
        keys,
        [captions[k] for k in available],
        ARMS,
        picks,
        {archive.name: sha(archive.read_bytes()), "missing_positions": missing},
    )


def run(dest, archive, base, scratch, weights):
    dest.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in TRIALS:
        results.update(history(dest, archive, base, scratch, name))
    for name in ("q65c-commitment", "q65c-evidence"):
        results[name] = scope(dest, archive, name)
    results["q65b-cache"] = partial(dest, archive, scratch)
    results.update(q66(dest, base, weights))
    (dest / "index.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n"
    )
    verify(dest)


def verify(dest):
    results = load(dest / "index.json")
    expected = set(TRIALS) | {
        "q65b-cache",
        "q64-almost",
        "q64-removed",
        "q64b-matched",
        "q65c-commitment",
        "q65c-evidence",
        "q66",
        "q66-return",
        "q66-expanded",
        "q66-paraphrase",
        "q66-edits",
        "q66-paraphrase-expanded",
        "q66-edits-expanded",
    }
    require(set(results) == expected, "incomplete inventory")
    for name, r in results.items():
        p = dest / (name + ".npz")
        require(sha(p.read_bytes()) == r["sha256"], name + " digest")
        with np.load(p, allow_pickle=False) as z:
            stats = check(dict(z))
            require(all(v == r[k] for k, v in stats.items()), name + " counts")
    print(
        {
            k: sum(v[k] for v in results.values())
            for k in ("rows", "empty", "differences", "picks")
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    for key in ("archive", "base", "scratch", "weights", "dest"):
        parser.add_argument("--" + key, type=Path)
    args = parser.parse_args()
    if args.check:
        verify(args.dest or OUT)
    elif not all(
        vars(args)[k] for k in ("archive", "base", "scratch", "weights", "dest")
    ):
        parser.error("Supply all five paths to recompute.")
    else:
        args.dest.mkdir(parents=True, exist_ok=False)
        run(args.dest, args.archive, args.base, args.scratch, args.weights)
