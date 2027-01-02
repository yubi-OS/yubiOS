"""Restore historical Q47–Q52 score differences. Never run code from a source ZIP."""

import argparse
import hashlib
import json
from collections import defaultdict
from contextlib import chdir
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "papers/data/rbf-field"
OUT = DATA / "recovery-audit/mid"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def published(name):
    return json.loads((DATA / name).read_bytes())


def checked(z, name, signature):
    data = z.read(name)
    if sha(data) != signature:
        raise ValueError(f"Wrong member digest: {name}")
    return data


def relative(scores):
    return scores[..., ::2] - scores[..., 1::2]


def signcheck(m, slot):
    valid = np.abs(m) > 1.0e-10
    np.testing.assert_array_equal(valid, slot >= 0)
    np.testing.assert_array_equal(m[valid] < 0, slot[valid] % 2)


def q47(z, dest, pole):
    import q47_freeze as q
    from q45_policy import read

    lock = published("q47/lock.json")
    inputs = {
        **lock["inputs"],
        **published("q47/inputs.json"),
        **published("q47/returns.json"),
    }
    assert sha((DATA / "survival/lock.json").read_bytes()) == inputs.pop(
        "papers/data/rbf-field/survival/lock.json"
    )
    assert set(inputs) == set(z.namelist()) and len(z.namelist()) == len(inputs)
    with TemporaryDirectory() as tmp, chdir(tmp):
        for name, digest in inputs.items():
            p = Path(name)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError(name)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(checked(z, name, digest))
        q.historical.cache_clear()
        q.diagonal.cache_clear()
        model = q.historical(q.REF)
        original = published("phase/fit.json")
        assert model.Q == original["Q"]
        np.testing.assert_allclose(model.pole, pole, atol=1e-12, rtol=0)
        for key, value in model.weights.items():
            np.testing.assert_allclose(
                value, original["weights"][key], atol=1e-7, rtol=0
            )
        dest.save("probe", {"diagonal": q.diagonal()})
        plans = published("q47/predict.json")
        backs = published("q47/back.json")
        store = defaultdict(list)
        for i, (plan, back) in enumerate(zip(plans, backs, strict=True)):
            w, h = q.roots(i)
            k, ids = q.bank(w)
            np.testing.assert_array_equal(ids, plan["ids"])
            for name in ["queries", *back]:
                x = (
                    q.matrix(w, name)
                    if name == "queries"
                    else vectors(
                        z, str(h / (name + ".f32")), inputs[str(h / (name + ".f32"))]
                    )
                )
                s = read(model, x, k)[0]
                for arm, a in s.items():
                    store[f"{name}_{arm}"].append(
                        relative(a) / (100 if arm in ("nearest", "mean") else 1)
                    )
                if name == "queries":
                    np.testing.assert_array_equal(
                        ids[s["native"].argmax(1)], plan["first"]
                    )
                else:
                    e = s["mean"].reshape(len(x), -1, 2).max(2).argmax(1)
                    margin = ((x - k.mean(1)[e]) * q.axis(k)[e]) @ q.diagonal()
                    store[f"{name}_probe"].append(margin)
                    np.testing.assert_array_equal(
                        ids[2 * e + (margin < 0)], back[name]["probe"]
                    )
                    for arm, a in s.items():
                        np.testing.assert_array_equal(ids[a.argmax(1)], back[name][arm])
        dest.save("q47", store)
        q.historical.cache_clear()
        q.diagonal.cache_clear()
        return model


def vectors(z, name, digest):
    a = np.frombuffer(checked(z, name, digest), "<f4").reshape(-1, 1024).astype(float)
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


def nearest(z, dest, ref):
    from q45_policy import read

    hashes = published("nearest/vectors.json")
    answers = published("nearest/predictions.json")
    requests = published("nearest/requests.json")
    store = defaultdict(list)
    for i, (answer, receipt) in enumerate(zip(answers, requests, strict=True)):

        def get(name, i=i):
            member = f"{i}/{name}.f32"
            return vectors(z, member, hashes[member])

        k = get("keys").reshape(10, 4, 1024)
        for name in ("queries", "messages"):
            s = read(ref, get(name), k)[0]
            for j, arm in enumerate(("nearest", "native", "phase")):
                a = s[arm]
                store[f"{name}_{arm}"].append(
                    relative(a) / (100 if arm == "nearest" else 1)
                )
                if name == "messages":
                    np.testing.assert_array_equal(
                        a.argmax(1), np.array(answer["local"])[:, j]
                    )
            if name == "queries":
                order = np.argsort(
                    -np.diff(np.sort(s["native"])[:, -2:]).ravel(), kind="stable"
                )
                np.testing.assert_array_equal(
                    order[:48], np.array([r[0] for r in receipt])
                )
    dest.save("nearest", store)


def q48(z, dest, ref):
    import q48_model as q
    from q48_data import TEST

    lock = published("q48/model.json")
    plans = published("q48/plan.json")
    backs = published("q48/back.json")["blocks"]
    store = defaultdict(list)
    for i, answer in zip(TEST, backs, strict=True):
        a = vectors(z, f"{i}.f32", plans["inputs"][str(i)])
        orig, alt, _ = a[:72].reshape(3, 6, 4, 1024)
        events = np.asarray(q.block(i)[3])
        for name, x, k in [
            ("pred", a[72:172], alt),
            ("original", a[72:172], orig),
            ("returns", a[172:], alt),
            ("exact", a[172:], orig),
        ]:
            s, _ = q.scores(ref, x, k[events], lock)
            for arm, v in s.items():
                np.testing.assert_array_equal(v.argmax(1), answer[name][arm])
                store[f"{name}_{arm}"].append(
                    relative(v) / (100 if arm == "nearest" else 1)
                )
    dest.save("q48", store)


def order(z, dest):
    from order_check import parse

    values = defaultdict(list)
    for i, source in enumerate(published("order/blocks.json")["inputs"]):
        x = vectors(z, f"{i}.f32", source["vectors"])
        texts = json.loads(checked(z, f"{i}.json", source["texts"]))
        sets = defaultdict(dict)
        for j, text in enumerate(texts):
            key, cell = parse(text)
            sets[key][cell] = j
        assert len(sets) == 40
        for k, g in sets.items():
            rows = [g[s, t] for s in (0, 1) for t in (0, 1)]
            a, b, c, d = x[rows]
            values[k[0]].append(
                [i, *rows, a @ c - a @ d, b @ d - b @ c, 1 - a @ b, 1 - c @ d]
            )
    for kind, rows in values.items():
        gold = published("order/results.json")[kind]["mention"]
        cross = np.asarray(rows)[:, 5:7].sum(1)
        assert len(rows) == gold["n"] and (cross < 0).sum() == gold["negative"]
        share = (1 - cross.sum() / np.asarray(rows)[:, 7:].sum()) / 2
        np.testing.assert_allclose(share, gold["oddShare"], atol=1e-12, rtol=0)
    dest.save("order", values)


def votes(z, dest, key):
    plate = {
        "q49": "q49/lock.json",
        "q50": "q50/frozen.json",
        "axis": "axis/frozen.json",
    }
    meta = published(plate[key])
    if key == "axis":
        raw = checked(z, "calls.npz", meta["calls"])
        pattern = "_margin"
    else:
        raw = checked(z, "votes.npz", meta["frozen"]["votes.npz"])
        pattern = "_margin_" if key == "q49" else "_m_"
    store = defaultdict(list)
    with np.load(BytesIO(raw), allow_pickle=False) as arrays:
        for k in arrays.files:
            if pattern not in k:
                continue
            if key == "axis":
                marker, arm = k.split("_", 1)
                target = k.removesuffix(pattern) + "_full"
            else:
                tag, arm = k.split(pattern)
                marker = tag[:-1] if key == "q49" else tag
                if key == "q49":
                    arm = tag[-1] + "_" + arm
                target = k.replace(pattern, "_")
            assert int(marker) == len(store[arm])
            value = arrays[k]
            signcheck(value, arrays[target])
            store[arm].append(value)
    assert {len(v) for v in store.values()} == {76 if key == "q50" else 40}
    if key == "q49":
        assert json.loads(z.read("fit.json")) == meta["fit"]
    if key == "q50":
        original = json.loads(z.read("model.json"))
        fixed = published("q50/model.json")
        assert original["cal"]["power"] == [0, 0, -320] and fixed["cal"]["power"] == [
            0,
            0,
            0,
        ]
        original["cal"]["power"] = fixed["cal"]["power"]
        assert original == fixed and not np.any(store["power"])
    dest.save(key, store)


def axis_design(z, dest, pole):
    """Restore cosine gaps and six Walsh contrasts from the two planning checks."""
    with ZipFile(dest.path / "SSM-Q50-check.zip") as pack:
        walsh = json.loads(pack.read("check.json"))
    with ZipFile(dest.path / "ssm-circle-check.zip") as pack:
        circle = json.loads(pack.read("results.json"))
    scale = published("phase/fit.json")["Q"]

    def lens(x):
        h = x @ pole[:, None]
        a = scale * scale * (1 - h)
        return (2 * scale * (x - h * pole) + (a - 1 - h) * pole) / (a + 1 + h)

    direction, voice, position = np.indices((2, 2, 2)).reshape(3, -1) * -2 + 1
    h = np.stack(
        [
            direction,
            position,
            direction * position,
            voice,
            direction * voice,
            voice * position,
            direction * voice * position,
        ]
    )
    store = defaultdict(list)
    hits = defaultdict(list)
    target = np.arange(80) // 8
    for i, digest in enumerate(published("axis/frozen.json")["inputs"]):
        x = vectors(z, f"{i}.f32", digest).reshape(5, 54, -1)
        for panel, name in enumerate(("former", "repeat")):
            probes = x[:, 22:].reshape(5, 2, 16, -1)[:, panel].reshape(80, -1)
            neutral = x[:, :4].reshape(20, -1)
            ref = x[:, 6:22].reshape(5, 2, 8, -1)[:, panel]
            e = (probes @ neutral.T).argmax(1) // 4
            np.testing.assert_array_equal(e, np.arange(80) // 16)
            for label, bank in [
                ("neutral", neutral),
                ("expanded", ref.reshape(40, -1)),
            ]:
                for tag, sim in [
                    (label, probes @ bank.T),
                    (label + "Lens", lens(probes) @ lens(bank).T),
                ]:
                    score = sim.reshape(80, 10, -1).max(2)
                    store[name + "_" + tag].append(relative(score))
                    hits[name, tag].append(score.argmax(1) == target)
            k = ref[e]
            raw = ((probes[:, None] - k.mean(1, keepdims=True)) @ k.swapaxes(-1, -2))[
                :, 0
            ]
            g = raw - raw.mean(1, keepdims=True)
            s = g @ h.T / 8
            u = s / np.linalg.norm(h @ k / 8, axis=-1)
            terms = 2 * s[:, 1::2] * s[:, 2::2]
            np.testing.assert_allclose(
                terms.sum(1),
                (np.var(g[:, :4], axis=1) - np.var(g[:, 4:], axis=1)) / 2,
                rtol=0,
                atol=1e-15,
            )
            for tag, m in [
                ("order_position", terms[:, 0]),
                ("voice_roleVoice", terms[:, 1]),
                ("mixed", terms[:, 2]),
                ("equal", terms.sum(1) / (s * s).sum(1)),
                ("unitAxes", (u[:, 1::2] * u[:, 2::2]).sum(1)),
                ("directRole", s[:, 0]),
            ]:
                store[name + "_" + tag].append(m)
                hits[name, tag].append((2 * e + (m < 0)) == target)
    for (name, tag), values in hits.items():
        ok = np.array(values).reshape(-1, 2, 8)
        if tag in walsh[name]:
            gold = walsh[name][tag]
            assert (
                ok.all(1).sum() == gold["both"] and (~ok).all(1).sum() == gold["swaps"]
            )
        else:
            gold = circle["former" if name == "former" else "repeatedNames"]["rows"][
                tag
            ]
            assert ok.all(1).sum() == gold["pairs"]
        assert ok.sum() == gold["hits"]
    dest.save("axis-design", store)


def validation(z, dest, key):
    meta = published(f"{key}/blind.json")
    plans = json.loads(checked(z, "plans.json", meta["plans"]))
    store = defaultdict(list)
    assert len(plans) == len(meta["vectors"])
    for i, row in enumerate(plans):
        for tag in ["former", "names"] if key == "coverage" else ["plan"]:
            block = row[tag]
            m = np.asarray(block["margin"])
            signcheck(m, np.asarray(block["slots"]["gated"]))
            store[tag].append(m)
        x = vectors(z, f"{i}.f32", meta["vectors"][str(i)])
        bank = x[:100].reshape(5, 20, -1)[:, :4].reshape(20, -1)
        sim = (x[200:210] @ bank.T).reshape(10, 10, 2)
        score = sim.max(2)
        if key == "coverage":
            gap = np.diff(np.sort(score, axis=1)[:, -2:]).ravel()
            np.testing.assert_allclose(gap, row["gap"], atol=1e-12)
            np.testing.assert_array_equal(score.argmax(1), row["receiver"])
            store["gap"].append(row["gap"])
            store["neutral"].append(relative(score))
        else:
            np.testing.assert_allclose(sim, row["cosines"], atol=1e-12)
            for arm, a in row["scores"].items():
                v = np.asarray(a)
                two = np.sort(v)[:, -2:]
                win = np.where(two[:, 1] - two[:, 0] > 1.0e-10, v.argmax(1), -1)
                np.testing.assert_array_equal(win, row["returns"][arm])
                store[arm].append(relative(v))
    dest.save(key, store)


def blind(z, dest, key):
    import q51_model as q
    import q51b_model as b
    import q52_model as c

    weights = DATA / "weights/archive"
    fit = published("q51/model.json")["fit"]
    means = np.load(weights / "q51/means.npy")
    w = np.load(weights / "q51b/weights.npy")
    reader = c.Reader(weights / "q52/reader.npz")
    hashes = published(f"{key}/blind.json")["blocks"]
    store = defaultdict(list)
    for index in range(len(hashes)):
        raw, signature = hashes[str(index)]
        row = json.loads(checked(z, f"{index}.blind", signature))
        if key == "q52":
            x = vectors(z, f"pair{index - index % 2}.f32", raw).reshape(2, 168, 1024)[
                index % 2
            ]
        else:
            x = vectors(z, f"{index}.f32", raw)
        k = x[:100].reshape(5, 20, -1)
        if key == "q52":
            slots, m, *_ = c.compare(x[100:158], k, reader.w)
            for arm, margins in row["margins"].items():
                np.testing.assert_allclose(m[arm], margins, atol=1e-10, rtol=0)
                np.testing.assert_array_equal(slots[arm], row["slots"][arm])
                store["proposal_" + arm].append(margins)
            test = q.features(x[158:], k, reader.w["means"], True)
            shrink = q.margin(
                test,
                {"shrink": reader.w["shrink"], "sentence": reader.w["sentence"]},
                "shrink",
            )
            for arm, v in [("nearest", test["base"]), ("shrink", shrink)]:
                np.testing.assert_array_equal(q.slots(test, v), row["read"][arm])
                store["return_" + arm].append(v)
            continue
        queries = x[100:242] if key == "q51" else np.vstack([x[100:242], x[262:266]])
        for recv, split, field in [
            (False, queries, "m"),
            (True, x[242:252], "returnMargins"),
        ]:
            feat = q.features(split, k, means, recv)
            expected = {a: q.margin(feat, fit[int(recv)], a) for a in q.ARMS}
            expected["uncorrected"] = feat["m"]
            if key == "q51" and recv:
                bias = (x[252:].reshape(5, 2, -1).mean(1) * (k[:, 1] - k[:, 3])).sum(1)
                expected["roster"] = feat["m"] - bias[feat["event"]]
            if not recv:
                np.testing.assert_array_equal(row["events"], feat["event"])
                if key == "q51b":
                    extra, axes = b.factors(split, k, feat["event"], w)
                    np.testing.assert_allclose(axes, row["axes"], atol=1e-10, rtol=0)
                    expected.update(extra)
                    store["axes"].append(row["axes"])
            assert set(row[field]) == set(expected)
            for arm, margins in row[field].items():
                np.testing.assert_allclose(expected[arm], margins, atol=1e-10, rtol=0)
                if recv:
                    np.testing.assert_array_equal(
                        q.slots(feat, expected[arm]), row["read"][arm]
                    )
                store[("return_" if recv else "proposal_") + arm].append(margins)
    if key == "q51b":
        dest.save(
            "q51b-proposal",
            {
                k: v
                for k, v in store.items()
                if k.startswith("proposal")
                and k
                not in (
                    "proposal_factor",
                    "proposal_rawVoice",
                    "proposal_subjectOnly",
                    "proposal_direct",
                )
            },
        )
        store = {
            k: v
            for k, v in store.items()
            if not k.startswith("proposal")
            or k
            in (
                "proposal_factor",
                "proposal_rawVoice",
                "proposal_subjectOnly",
                "proposal_direct",
            )
        }
    dest.save(key, store)


def kit(z, dest):
    import q52_model as c

    for name, digest in json.loads(z.read("ssm/checksums.json")).items():
        checked(z, "ssm/" + name, digest)
    reader = c.Reader(DATA / "weights/archive/q52/reader.npz")
    store = {}
    for key in ["primary", "replication"]:
        with np.load(BytesIO(z.read("ssm/" + key + ".npz")), allow_pickle=False) as a:
            data = json.loads(z.read("ssm/" + key + ".json"))
            slots, m, *_ = c.compare(c.unit(a["vectors"]), c.unit(a["bank"]), reader.w)
            for arm, target in [("selector", "slots"), ("nearest", "nearestSlots")]:
                np.testing.assert_array_equal(slots[arm], data[target])
            store.update({key + "_" + arm: v for arm, v in m.items()})
    dest.save("kit", store)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Output:
    def __init__(self, path, inputs):
        self.path = path.resolve()
        self.path.mkdir(parents=True, exist_ok=True)
        self.inputs = inputs.resolve()
        self.expected = json.loads((OUT / "catalogue.json").read_bytes())["sources"]
        self.sources = {}
        self.files = {}
        self.matches = {}
        self.prior = {
            digest(p): str(p.relative_to(DATA))
            for p in sorted((DATA / "weights/archive").rglob("*"))
            if p.suffix in (".npy", ".npz") and p.is_file()
        }

    def source(self, name, copy=False):
        path = self.inputs / (name + ".zip")
        self.sources[path.name] = digest(path)
        if self.expected[path.name] != self.sources[path.name]:
            raise ValueError("Source checksum mismatch: " + path.name)
        if copy:
            (self.path / path.name).write_bytes(path.read_bytes())
            self.files[path.name] = {"sha256": self.sources[path.name]}
        z = ZipFile(path)
        for m in z.namelist():
            if m.endswith((".npy", ".npz")) and m not in (
                "votes.npz",
                "calls.npz",
                "ssm/primary.npz",
                "ssm/replication.npz",
                "pole.npy",
            ):
                signature = sha(z.read(m))
                self.matches[path.name + "/" + m] = {
                    "sha256": signature,
                    "public": self.prior[signature],
                }
        return z

    def save(self, key, values):
        path = self.path / (key + ".npz")
        arrays = {n: np.asarray(a, dtype="<f8") for n, a in sorted(values.items())}
        np.savez_compressed(path, **arrays)
        self.files[path.name] = {
            "sha256": digest(path),
            "shapes": {n: list(a.shape) for n, a in arrays.items()},
        }
        print(key, path.stat().st_size, flush=True)

    def write(self):
        info = {
            "sources": self.sources,
            "files": self.files,
            "existing_weights": self.matches,
        }
        (self.path / "catalogue.json").write_text(
            json.dumps(info, indent=2, sort_keys=True) + "\n"
        )


def rebuild(dest):
    with dest.source("ssm-circle-check", copy=True) as z:
        pole = np.load(BytesIO(z.read("pole.npy")), allow_pickle=False)
    for k in ["SSM-Q50-check", "SSM-Q51-check"]:
        with dest.source(k, copy=True) as z:
            assert z.testzip() is None
    with dest.source("ssm-q47-inputs") as z:
        ref = q47(z, dest, pole)
    with dest.source("ssm-nearest-inputs") as z:
        nearest(z, dest, ref)
    with dest.source("ssm-q48-inputs") as z:
        q48(z, dest, ref)
    with dest.source("ssm-mention-order-inputs") as z:
        order(z, dest)
    for k in ["q49", "q50", "axis", "coverage", "readback", "q51", "q51b", "q52"]:
        name = "ssm-" + k + ("-replay" if k.startswith("q") else "-validation")
        with dest.source(name) as z:
            if k in ("q49", "q50", "axis"):
                votes(z, dest, k)
                if k == "axis":
                    axis_design(z, dest, pole)
            elif k in ("coverage", "readback"):
                validation(z, dest, k)
            else:
                blind(z, dest, k)
    with dest.source("ssm-q52-kit") as z:
        kit(z, dest)
    dest.write()


def verify(directory):
    info = json.loads((directory / "catalogue.json").read_bytes())
    if (len(info["sources"]), len(info["files"]), len(info["existing_weights"])) != (
        16,
        19,
        20,
    ):
        raise ValueError("Incomplete Q47–Q52 catalogue")
    for alias in info["existing_weights"].values():
        if digest(DATA / alias["public"]) != alias["sha256"]:
            raise ValueError(alias["public"])
    count = 0
    for name, record in info["files"].items():
        p = directory / name
        if digest(p) != record["sha256"]:
            raise ValueError(name)
        if name.endswith(".zip"):
            if record["sha256"] != info["sources"][name]:
                raise ValueError(name)
            continue
        with np.load(p, allow_pickle=False) as data:
            if sorted(data.files) != sorted(record["shapes"]):
                raise ValueError(name)
            for key, shape in record["shapes"].items():
                a = data[key]
                if (
                    a.dtype != "<f8"
                    or list(a.shape) != shape
                    or not np.isfinite(a).all()
                ):
                    raise ValueError(f"{name}/{key}")
                count += a.size
    if count != 3_220_858:
        raise ValueError("Incomplete Q47–Q52 arrays")
    print(
        f"Verified {len(info['files'])} files, {count:,} values, {len(info['existing_weights'])} original weight matches."
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--inputs",
        type=Path,
        help="Directory with the original source ZIPs for a rebuild",
    )
    ap.add_argument(
        "--output", type=Path, default=OUT, help="Directory to verify or rebuild"
    )
    args = ap.parse_args()
    if args.inputs:
        if not __debug__:
            raise RuntimeError("Rebuild requires enabled assertions")
        rebuild(Output(args.output, args.inputs))
    verify(args.output)
