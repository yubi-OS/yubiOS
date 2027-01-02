"""Verify Q45–46 and passive replays and export directional score differences."""

import argparse
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
OUT = DATA / "recovery-audit/survival"
SOURCES = {
    "ssm-q45-inputs.zip": "d84296d3ce9534574fcac764bf419a77218c14e05899e331ad4f3aa049b11842",
    "ssm-q46-inputs.zip": "41b222de6ce7ef4f03ff37cc8a9e892e510aea833a711b95eedc9f6f543ca302",
    "ssm-passive-inputs.zip": "d32cdec83c66b733544a5b84e6a5ad318416b5082d73829f8c9bc30a860d4753",
}


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def public(name):
    return read(DATA / (name + ".json"))


def inputs(source, tmp):
    first = {
        name: key
        for key, name in (
            row.split()
            for row in (DATA / "verification/INPUTS").read_text().splitlines()
        )
    }
    second = {
        "work/" + name: v
        for name, v in {
            **public("survival/lock")["inputs"],
            **public("survival/inputs"),
        }.items()
    }
    third = {
        folder + "/" + name: v
        for folder, stem in [("val", "paid"), ("heldout", "back")]
        for name, v in public("passive/" + stem)["inputs"].items()
    }
    for (name, signature), manifest in zip(
        SOURCES.items(), [first, second, third], strict=True
    ):
        path = source / name
        if digest(path) != signature:
            raise ValueError(path)
        with ZipFile(path) as z:
            if sorted(z.namelist()) != sorted(manifest):
                raise ValueError("Archive member list mismatch")
            for member, expected in manifest.items():
                p = tmp / member
                if not p.resolve().is_relative_to(tmp.resolve()):
                    raise ValueError(member)
                raw = z.read(member)
                if sha256(raw).hexdigest() != expected:
                    raise ValueError(member)
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_bytes(raw)


def differences(scores):
    return {
        arm: (a[:, ::2] - a[:, 1::2]) / (100 if arm in ("mean", "nearest") else 1)
        for arm, a in scores.items()
    }


def q45(model, base):
    import q45_freeze as q
    import q46_model as m

    lock = public("verification/lock")
    fit = q.develop(q.panel(base, "fit", model), read(base / "fit.gold"))
    assert q.arrays(fit) == lock["policy"]
    cal = q.ladder(q.panel(base, "cal", model), fit)
    assert q.select(cal, read(base / "cal.gold")) == {
        k: v for k, v in lock.items() if k != "policy"
    }
    offers = q.ladder(q.panel(base, "test", model), fit)
    assert offers.pop("logs") == public("verification/queue")
    assert json.loads(json.dumps(offers)) == public("verification/offers")
    original = public("verification/receivers")["table"]
    arrays = {}
    for split in ("fit", "cal", "test"):
        k = m.matrix(base, split + "-keys").reshape(60, 4, -1)
        visible = read(base / (split + ".bank"))["visible"]
        ids = (2 * np.array(visible)[:, None] + [0, 1]).ravel()
        for tag, keys in [("queries", k), ("returns", k[visible])]:
            x = m.matrix(base, split + "-" + tag)
            scores, _ = q.read(model, x, keys)
            for arm, d in differences(scores).items():
                arrays[f"{split}_{tag}_{arm}"] = d
                if split == "test":
                    top = scores[arm].argmax(1)
                    if tag == "queries":
                        np.testing.assert_array_equal(
                            top, np.array(offers["complete"][arm])[:, 0]
                        )
                    else:
                        np.testing.assert_array_equal(ids[top], original[arm])
    return arrays


def pilot_weights(model, base):
    """Store each pilot refit once, including shared inner leave-two-out fits."""
    from itertools import combinations

    import q46_model as q
    from q46_freeze import simple

    lock = public("survival/lock")
    blocks = [q.dev(model, base / str(i)) for i in range(10)]
    training = blocks[:6]
    fit = q.calibrate(q.fit(model, training), blocks[6:])
    assert simple(fit) == lock["policy"]
    assert q.pilot(model, base, training) == lock["size"]
    fits = defaultdict(list)
    for i in range(6):
        sub = q.fit(model, [a for j, a in enumerate(training) if j != i])
        for key, value in sub.items():
            if key != "scale":
                fits[key].append(value)
        # Reproduce the individual pilot observation with these exact coefficients.
        k, y, *_ = training[i]
        plan = q.proposal(model, base / str(i), sub)
        logs = q.purchase(base / str(i), plan)[0]["fixed"][:48]
        picks = q.receiver(model, y, k, sub["coef"], 1)[0]
        voice = plan["forecast"][:, :, 3].argmax(1)
        delta = 0
        for _, t, r in logs:
            if r == "yes":
                j = int(np.flatnonzero(plan["ids"] == t)[0])
                delta += int(picks["cal"][2 * j + voice[j]] == j) - int(
                    picks["mean"][2 * j] == j
                )
        assert delta / 96 == lock["size"]["deltas"][i]
    for pair in combinations(range(6), 2):
        rows = [a[2] for j, a in enumerate(training) if j not in pair]
        fits["inner_coef"].append(q.fit_direction(rows))
    return fit, fits


def q46(model, base, policy):
    import q46_model as q
    from q46_external import evaluate
    from scipy.special import expit

    pred = public("survival/predictions")
    backs = public("survival/back")
    assert json.loads(json.dumps(evaluate(model, base / "external", policy))) == public(
        "survival/external"
    )
    arrays = defaultdict(list)
    for i in [*map(str, range(22)), "external"]:
        w = base / i
        k, ids = q.bank(w)
        if i in pred:
            plan = q.proposal(model, w, policy)
            for field, values in plan.items():
                np.testing.assert_array_equal(values, pred[i][field])
        for tag in ["queries", "returns"]:
            x = q.matrix(w, tag)
            raw, _ = q.read(model, x, k)
            d = differences(raw)
            if tag == "queries":
                if i in pred:
                    np.testing.assert_array_equal(
                        ids[raw["native"].argmax(1)], np.array(pred[i]["choices"])[:, 0]
                    )
            else:
                z = q.contrast(raw, x, k)
                for j, name in enumerate(["active", "passive", "interaction"]):
                    d[name] = z[..., j]
                d["cal"] = z @ policy["coef"][1:]
                np.testing.assert_allclose(z[..., 3], d["nearest"], rtol=0, atol=1e-12)
                event = raw["mean"].argmax(1) // 2
                m = d["cal"][np.arange(len(x)), event]
                if i in backs:
                    for name, v in raw.items():
                        np.testing.assert_array_equal(
                            ids[v.argmax(1)], backs[i]["readers"][name]
                        )
                    np.testing.assert_array_equal(
                        ids[2 * event + (m < 0)], backs[i]["readers"]["cal"]
                    )
                    np.testing.assert_allclose(
                        expit(np.abs(m) * policy["scale"]),
                        backs[i]["confidence"],
                        rtol=0,
                        atol=1e-12,
                    )
            for arm, v in d.items():
                name = tag + "_" + arm
                if i == "external":
                    arrays["external_" + name] = v
                else:
                    arrays[name].append(v)
    return arrays


def passive(model, base):
    import passive_freeze as q
    from q46_model import matrix

    blocks = public("passive/paid")["blocks"]
    backs = public("passive/back")["blocks"]
    store = defaultdict(list)
    for i, record in blocks.items():
        assert len(store["queries_native"]) == int(i)
        w = base / "val" / i
        _, k, ids = q.keys_for(w)
        for name in ["queries", "returns", "alternate"]:
            if name == "queries":
                x = matrix(w, name)
            else:
                # The ZIP stores each ordered text list once in val/. group_bank.archive
                # expects the matching sidecar next to its float matrix.
                sidecar = w / (name + ".json")
                held = base / "heldout" / i
                (held / sidecar.name).write_bytes(sidecar.read_bytes())
                x = q.archive(held, name, read(sidecar))
            raw = q.checked_scores(model, x, k)
            if name == "queries":
                a = raw["native"]
                np.testing.assert_array_equal(ids[a.argmax(1)], record["first"])
                np.testing.assert_allclose(
                    np.diff(np.sort(a)[:, -2:]).ravel(),
                    record["gap"],
                    rtol=0,
                    atol=1e-12,
                )
            else:
                for arm, answers in backs[i][name].items():
                    np.testing.assert_array_equal(ids[raw[arm].argmax(1)], answers)
            for arm, d in differences(raw).items():
                store[name + "_" + arm].append(d)
    return store


def rebuild(source, dest):
    import q46_model as q

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        inputs(source, root)
        model = q.historical(root / "group")
        original = public("phase/fit")
        assert model.Q == original["Q"]
        for name, w in model.weights.items():
            np.testing.assert_allclose(w, original["weights"][name], rtol=0, atol=1e-7)
        dest.mkdir(exist_ok=True, parents=True)
        files = {}

        def save(name, data):
            p = dest / (name + ".npz")
            arrays = {k: np.asarray(v, dtype="<f8") for k, v in sorted(data.items())}
            np.savez_compressed(p, **arrays)
            files[p.name] = {
                "sha256": digest(p),
                "shapes": {k: list(v.shape) for k, v in arrays.items()},
            }
            print(name, p.stat().st_size, flush=True)

        save("q45", q45(model, root / "q45"))
        fit, weights = pilot_weights(model, root / "work")
        save("pilot", weights)
        save("q46", q46(model, root / "work", fit))
        save("passive", passive(model, root))
        public_weights = {
            k: digest(DATA / k)
            for k in ("phase/fit.json", "verification/lock.json", "survival/lock.json")
        }
        info = {"sources": SOURCES, "files": files, "existing_weights": public_weights}
        (dest / "catalogue.json").write_text(
            json.dumps(info, sort_keys=True, indent=2) + "\n"
        )


def verify(dest):
    info = read(dest / "catalogue.json")
    if info["sources"] != SOURCES or sorted(info["files"]) != [
        "passive.npz",
        "pilot.npz",
        "q45.npz",
        "q46.npz",
    ]:
        raise ValueError("Incomplete inventory")
    for name, h in info["existing_weights"].items():
        if digest(DATA / name) != h:
            raise ValueError(name)
    for name, row in info["files"].items():
        path = dest / name
        if digest(path) != row["sha256"]:
            raise ValueError(name)
        count = 0
        with np.load(path, allow_pickle=False) as z:
            if sorted(row["shapes"]) != sorted(z.files):
                raise ValueError(name)
            for key, dims in row["shapes"].items():
                a = z[key]
                if (
                    a.dtype != "<f8"
                    or list(a.shape) != dims
                    or not np.isfinite(a).all()
                ):
                    raise ValueError(name + "/" + key)
                count += a.size
        print(name, count)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--inputs", type=Path, help="Directory containing all three original ZIPs"
    )
    p.add_argument("--output", type=Path, default=OUT)
    args = p.parse_args()
    if args.inputs:
        if not __debug__:
            raise RuntimeError("Rebuild requires assertions")
        rebuild(args.inputs, args.output)
    verify(args.output)
