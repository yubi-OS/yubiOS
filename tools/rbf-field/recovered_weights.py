"""Recover research-only coefficients. Never add these controls to the selector.

Running this single-process tool with just 'check' needs only the checkout.
'refit' reruns the archived estimators on their original splits and compares
the results to the historical records before checking the saved coefficients.
"""

import argparse
import hashlib
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from q53_data import D, load, save, sha

DATA = D.parent
OUT = DATA / "recovery-audit" / "weights"
FOLDS = tuple(range(-1, 5))


def same(observed, expected, label):
    if observed != expected:
        raise ValueError(f"{label} drift")


@contextmanager
def capture(module, name):
    """Observe unmodified training returns in call order and restore the binding."""
    original = getattr(module, name)
    outputs = []

    def logged(*args, **kwargs):
        result = original(*args, **kwargs)
        outputs.append(result)
        return result

    with patch.object(module, name, logged):
        yield outputs


def archive53(kits):
    """The archived full files carry scalers in addition to the released layers."""
    import ssm_q53_weights as q53

    fitted = load(D / "fit.json")["fits"]
    scalers = {}
    with ZipFile(kits / "ssm-q53-replay.zip") as archive:
        for i in FOLDS:
            raw = archive.read(f"model{i}.npz")
            same(hashlib.sha256(raw).hexdigest(), fitted[str(i)]["weights"], "Q53 fit")
            with np.load(BytesIO(raw), allow_pickle=False) as params:
                learned = dict(q53.shapes())
                for k in params.files:
                    if k not in learned:
                        scalers[f"{i}/{k}"] = params[k]
    return scalers


def restore53(scalers, output=None):
    """Reassemble and verify all original networks, including NPZ member order."""
    import ssm_q53_weights as q53

    fits = load(D / "fit.json")["fits"]
    originals = {}
    used = set()
    for i in FOLDS:
        path = DATA / "weights/archive/q53" / f"parameters{i}.npz"
        with np.load(path, allow_pickle=False) as params:
            q53.validate(params)
            model = {}
            for arm, widths in q53.WIDTHS.items():
                for block, width in zip(("z", "t"), widths, strict=True):
                    if width:
                        for suffix in ("m", "s"):
                            key = f"{arm}/{block}{suffix}"
                            index = f"{i}/{key}"
                            used.add(index)
                            model[key] = scalers[index]
                for key, _ in q53.shapes():
                    if key.startswith(arm + "/"):
                        model[key] = params[key]
        buf = BytesIO()
        np.savez(buf, **model)
        raw = buf.getvalue()
        same(hashlib.sha256(raw).hexdigest(), fits[str(i)]["weights"], "Q53 restored")
        originals[f"model{i}.npz"] = raw
    same(used, set(scalers), "Q53 scaler inventory")
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
        for name, raw in originals.items():
            (output / name).write_bytes(raw)


def roles65(kits):
    """Save every pair-excluded sender probe used by holdout(), not a pooled head."""
    import q65d_role_probe as probe

    records = load(probe.Q65D.root / "archives.json")
    reader = probe.Reader
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        weights = root / "weights"
        probe.ssm_weights.install(weights, replay=True)
        model = reader(weights, probe.DEFAULT.root / "q65.npz")
        panels = []
        names = []
        for trial in probe.D_TRIALS:
            suffix = "" if trial == probe.Q65D else "-" + trial.root.name
            name = f"ssm-q65d{suffix}-inputs.zip"
            names.append(trial.root.name if suffix else "primary")
            same(sha(kits / name), records[name]["sha256"], name)
            with TemporaryDirectory(dir=root) as folder:
                with ZipFile(kits / name) as z:
                    z.extractall(folder)
                panels.append(list(probe.prepare(Path(folder), trial, model)))

    reference = load(probe.Q65D.root / "role-probe.json")
    result, models = {}, {}
    for i, name in enumerate(names):
        result[name] = {}
        for width in (9, 29):
            # holdout() trains once per distinct routed pair in first-seen order.
            pairs = dict.fromkeys(
                d[0] for _, _, _, n, d in panels[i] if n == width and d
            )
            with capture(probe, "train") as fitted:
                result[name][str(width)] = probe.holdout(panels, i, width)
            for (a, b), beta in zip(pairs, fitted, strict=True):
                models[f"{name}/{width}/{a}-{b}"] = beta
    same(result, reference, "Q65d sender probe")
    return models


def add_head(out, group, params):
    for k, value in params.items():
        out[f"{group}/{k}"] = np.asarray(value, dtype="<f8")


def add_logits(out, group, triple):
    add_head(out, group, dict(zip(("center", "scale", "weights"), triple, strict=True)))


def switches66(base, weights):
    import q66_switch_run as switch
    import q66c_switch as pilot

    out = {}
    current = switch.crossfit

    def crossfit(samples, threshold):
        (name,) = [k for k, t in switch.THRESHOLDS.items() if t == threshold]
        pairs = sorted({s[0] for s in samples})
        with capture(switch, "head") as heads:
            result = current(samples, threshold)
        same(heads.pop(), result[0], name)
        for pair, head in zip(pairs, heads, strict=True):
            add_head(out, f"q66/{name}/{'-'.join(pair)}", head)
        return result

    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        model = work / "switch-model.json"
        with patch.object(switch, "crossfit", crossfit):
            switch.fit(base / "primary", weights, model)
        same(load(model), load(DATA / "q66/switch-model.json"), "Q66 held pairs")
        with capture(pilot, "head") as heads:
            pilot.fit(work, weights, base / "primary", base / "undated", base / "prior")
        same(load(work / "gate.json"), load(pilot.ROOT / "gate.json"), "Q66c pilot")
        same(heads.pop(), load(pilot.ROOT / "gate.json")["model"], "Q66c full gate")
        for fold, head in zip(range(5), heads, strict=True):
            add_head(out, f"pilot/{fold}", head)
    return out


def controls66(base, weights):
    import q66c_defer as defer
    import q66c_predicate as verbs
    import q66c_rank as rank
    import q66c_switch_audit as switch
    import q66d_transfer as transfer

    paths = (base / "trial", weights, base / "prior", base / "primary")
    out = {}
    with capture(verbs, "fit") as heads:
        same(verbs.audit(), load(verbs.RESULT), "Q66c predicate")
    for name, head in zip(("margin", "focal"), heads, strict=True):
        add_logits(out, f"predicate/{name}", head)

    with capture(switch, "binary_fit") as heads, capture(switch, "regression") as ridge:
        result = switch.audit(*paths)
    expected = load(switch.RESULT)
    # Same allowance as the original replay. ridge_pair tests every fold to 1e-10.
    expected["fit"]["max_ridge_difference"] = result["fit"]["max_ridge_difference"]
    same(result, expected, "Q66c binary switch")
    same(len(heads), 4, "binary fits")
    for i, name in enumerate(("full", "reduced")):
        for first, second in zip(heads[i], heads[i + 2], strict=True):
            np.testing.assert_array_equal(first, second)
        add_logits(out, f"switch/{name}", heads[i])
    # switch.ridge_pair first fits the complete design, then the ten event columns.
    # The complete coefficient matrix is already in q66c/trial/event.npz.
    same(len(ridge), 12, "ridge fits")
    for fold, arr in enumerate(ridge[2::2]):
        out[f"event/{fold}"] = arr

    with capture(rank, "models") as fitted:
        same(rank.audit(*paths), load(rank.OUTPUT), "Q66c rank")
    for key, (models, _) in zip((*range(5), "all"), fitted, strict=True):
        for name, beta in models.items():
            out[f"rank/{key}/{name}"] = beta

    with capture(switch, "binary_fit") as binary, capture(defer, "joint_fit") as joint:
        same(defer.evaluate(*paths), load(defer.RESULT), "Q66c defer")
    for fits, names in ((binary, ("count", "return")), (joint, ("reader", "joint"))):
        for i, name in enumerate(names):
            for fold, model in zip(range(5), fits[i::2], strict=True):
                add_logits(out, f"defer/{fold}/{name}", model)

    reader = transfer.Event(weights)
    with capture(transfer, "regression") as fitted:
        same(
            transfer.refit(reader, paths[0]),
            load(transfer.ROOT / "transfer-fit.json"),
            "Q66d transfer coefficients",
        )
    for key, beta in zip((*range(5), "all"), fitted, strict=True):
        out[f"transfer/{key}"] = beta
    return out


def readout57(kits):
    import q57_probes as probes
    from nexus_replay import compare
    from q57_cache import stream
    from q57_data import inventory as generate

    path = kits / "ssm-q57-replay.zip"
    same(
        sha(path),
        "4515635fc89951f6c343537587c9239d8d28895ee1aa42338acab874ed1052ef",
        "Q57 input",
    )
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        with ZipFile(path) as z:
            for name in z.namelist():
                if name.startswith("ssm-q57-replay/work57/source") and name.endswith(
                    ".f32"
                ):
                    (root / Path(name).name).write_bytes(z.read(name))
        generate(root)
        same(load(root / "design.json"), load(DATA / "q57/design.json"), "Q57 pool")
        rows = load(root / "worlds.json")
        bank, batches = stream(root, "source")
        same(batches, load(DATA / "q57/lists.json")["source"], "Q57 streams")

    def pools(name):
        return [
            [
                dict(r, x=bank[r["text"]], unknown=r["family"] in ("dispute", "hidden"))
                for r in pool
            ]
            for pool in rows[name]
        ]

    with capture(probes, "readout_parameters") as fits:
        for tag in ("test", "replica"):
            result = probes.run(pools("reference"), pools(tag), pools("calibration"))
            expected = load(DATA / "q57" / (tag + "-probes.json"))
            expected.pop("S15_text_only")
            compare(result, expected, tag)
    same(len(fits), 2, "Q57 shared readout")
    for key in fits[0]:
        np.testing.assert_array_equal(fits[0][key], fits[1][key])
    return fits[0]


def refits60(kits, folds):
    """Reconstruct Q60 ablations from the recorded second acquisition."""
    import q60_ablate as ablate
    import q60_replay as replay
    from nexus_replay import compare
    from q60_replay import q60_adapt, q60_matched, q60_run

    path = kits / "ssm-q60-inputs.zip"
    same(
        sha(path),
        "61ee0525192b53675502c1bc8267812ccadd7bc43a61c1417194688e23e4f940",
        "Q60 input",
    )
    out = {}
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        raw = scratch / "extracted"
        with ZipFile(path) as z:
            z.extractall(raw)
        with (
            capture(q60_run, "shuffled") as shuffled,
            capture(q60_adapt, "models") as adapted,
            capture(q60_matched, "refits") as matched,
            capture(q60_matched, "balanced") as balanced,
        ):
            replay.private(raw, scratch)
        same(len(adapted), 18, "Q60 adaptation folds")
        same(len(matched), 16, "Q60 historical folds")
        same(len(balanced), 16, "Q60 balanced folds")
        # Each fold uses the fixed Q56 voice coefficients and native prior.
        for k, heads in enumerate(adapted):
            tag = "primary" if k < 10 else "replica"
            i = k if k < 10 else k - 10
            for arm, model in heads.items():
                add_head(
                    folds, f"{tag}/{i}/{arm}", {n: model[n] for n in ("center", "coef")}
                )
        for k, (plain, balanced_fit) in enumerate(zip(matched, balanced, strict=True)):
            panel = "primary" if k < 8 else "replica"
            folds[f"{panel}/{k % 8}/adapted_axes"] = plain["adapted"].axes
            folds[f"{panel}/{k % 8}/balanced_axes"] = balanced_fit.axes

        refs = [scratch / name for name in replay.SOURCES]
        for i, panel in enumerate(("primary", "replica")):
            with capture(ablate, "refits") as roles, capture(ablate, "_fit") as joint:
                report = ablate.report(refs, raw / "weights", scratch / panel)
            ref = replay.ROOT if i == 0 else replay.ROOT / panel
            # Seven first-acquisition batches were unavailable. Retain the
            # published scores and audit this run against the repeat acquisition.
            reference = load(OUT / "q60-resumed.json")[panel]
            compare(report, reference, panel + " resumed ablations")
            same(
                report["choice_sha256"]["q56"],
                load(ref / "refits.json")["choice_sha256"]["q56"],
                panel + " original Q56",
            )
            values = {name: role.axes for name, role in roles[0].items()}
            for label, model in zip(
                (*ablate.PREFIXES, "shuffle"), [*joint, shuffled[i]], strict=True
            ):
                add_head(values, str(label), {k: model[k] for k in ("center", "coef")})
            original = read(DATA / "weights" / "q60.npz")
            for key in ("center", "coef"):
                np.testing.assert_array_equal(values.pop("1536/" + key), original[key])
            if i:
                for key, value in values.items():
                    np.testing.assert_array_equal(out[key], value)
            else:
                out = values
    return out


def probes(kits, base, weights):
    """Reference-only Q59 fusion, Q66b date attachment and Q66d verb alignment."""
    import q59_fusion as fusion
    import q59_replay
    import q66b_clock_holdout as clock
    import q66d_residual as edit
    from q66d_residual_score import SENDER_FILE, receipts, score

    out = {}
    same(clock.replay(), load(clock.OUTPUT), "clock held-out results")
    out["q66b/clock"] = np.asarray(clock.q66b_reader.clock_weights(), dtype="<f8")
    with capture(edit, "setup") as fitted:
        trace, inputs = edit.generate(base, weights)
    same(inputs, load(edit.ROOT / "residual-inputs.json"), "residual inputs")
    same(receipts(trace), load(edit.ROOT / SENDER_FILE), "residual edits")
    same(
        score(edit.ROOT, trace), load(edit.ROOT / "residual.json"), "residual delivery"
    )
    (state,) = fitted
    add_head(
        out,
        "q66d",
        dict(zip(("average", "target", "source_centered", "coef"), state, strict=True)),
    )

    original = fusion.predict

    def saved(dev, test, interact=True, use_lens=False, omit=None):
        margins = original(dev, test, interact, use_lens, omit)
        name = "linear" if not interact else "lens" if use_lens else "interaction"
        if omit is not None:
            name += "/omit/" + omit.replace("/", "-")
        key = "q59/" + name
        if key + "/beta" not in out:
            # Independently reconstruct the design and validate against the
            # original scorer before any evaluation labels are consulted.
            odd, even, people, target = dev
            keep = np.ones(len(target), bool) if omit is None else people != omit
            center = even[keep].mean(0)
            x = fusion.features(odd[keep], even[keep], center, interact, use_lens)
            rms = np.sqrt((x * x).mean(0))
            z = x / rms
            beta = np.linalg.solve(
                z.T @ z + 0.1 * len(z) * np.eye(z.shape[1]), z.T @ target[keep]
            )
            add_head(out, key, {"center": center, "rms": rms, "beta": beta})
        x = fusion.features(*test[:2], out[key + "/center"], interact, use_lens)
        np.testing.assert_array_equal(
            (x / out[key + "/rms"]) @ out[key + "/beta"], margins
        )
        return margins

    path = kits / "ssm-q59-inputs.zip"
    same(
        sha(path),
        "56fcdf94c249d552ae8a8062f7f945be5c58938c16196eb6948462ccb544fd92",
        "Q59 input",
    )
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        raw = scratch / "raw"
        with ZipFile(path) as z:
            z.extractall(raw)
        with patch.object(fusion, "predict", saved):
            q59_replay.rebuild(raw, scratch)
    return out


def verify_alignment(params):
    # Reconstruct both prototype banks from the stored midpoint and target.
    b = params["q66d/target"]
    a = 2 * params["q66d/average"] - b
    u = params["q66d/source_centered"]
    same(u.shape, (56, 1024), "Q66d alignment")
    np.testing.assert_allclose(u, a - a.mean(0), atol=1e-12, rtol=0)
    lhs = (u @ u.T + 0.03 * np.eye(len(u))) @ params["q66d/coef"]
    np.testing.assert_allclose(lhs, b - b.mean(0), atol=1e-12, rtol=0)


def check_arrays(name, arrays):
    for key, value in arrays.items():
        if value.dtype.kind != "f" or not value.size or not np.isfinite(value).all():
            raise ValueError(f"invalid weight {name}/{key}")
    if name == "q53":
        restore53(arrays)
    elif name == "probes":
        verify_alignment(arrays)
    elif name == "controls":
        # The transfer release recorded the raw little-endian matrix digest,
        # not a ZIP digest. The other entries have decision receipts only.
        beta = arrays["transfer/all"]
        same(beta.shape, (1025, 20), "transfer shape")
        same(
            hashlib.sha256(beta.astype("<f8").tobytes()).hexdigest(),
            load(DATA / "q66d/transfer-fit.json")["beta"],
            "Q66d transfer",
        )
    elif name == "q65d" and not all(a.shape == (22,) for a in arrays.values()):
        raise ValueError("invalid role probe")
    return {
        "arrays": len(arrays),
        "values": sum(v.size for v in arrays.values()),
    }


def fold_inventory(folds):
    same(len(folds), 132, "Q60 diagnostic folds")
    check_arrays("folds", folds)
    return {
        k: {
            "shape": list(a.shape),
            "sha256": hashlib.sha256(a.astype("<f8").tobytes()).hexdigest(),
        }
        for k, a in sorted(folds.items())
    }


COUNTS = {
    "q53": 84,
    "q57": 4,
    "q60": 10,
    "q65d": 622,
    "controls": 101,
    "switches": 198,
    "probes": 110,
}
RECEIPTS = (
    "q53/fit.json",
    "q57/design.json",
    "q57/lists.json",
    "q57/test-probes.json",
    "q57/replica-probes.json",
    "q59/selected.json",
    "q59/controls.json",
    "q59/received.json",
    "q59/transport.json",
    "q60/model.json",
    *(
        f"q60/{panel}{stage}.json"
        for panel in ("", "replica/")
        for stage in ("refits", "adapt", "matched", "mix", "recollection")
    ),
    "q65d/archives.json",
    "q65d/role-probe.json",
    "q66/switch-model.json",
    "q66b/clock-holdout-results.json",
    "q66c/gate.json",
    "q66c/predicate.json",
    "q66c/switch-audit.json",
    "q66c/rank.json",
    "q66c/defer.json",
    "q66c/trial/event-fit.json",
    "q66c/trial/ablation.json",
    "q66d/transfer-fit.json",
    "q66d/residual-inputs.json",
    "q66d/residual-edits.json",
    "q66d/residual.json",
)


def read(path):
    with np.load(path, allow_pickle=False) as data:
        same(len(set(data.files)), len(data.files), "duplicate archive key")
        return dict(data)


def inventory(folder):
    records = {}
    for name, count in COUNTS.items():
        path = folder / (name + ".npz")
        arrays = read(path)
        same(len(arrays), count, name)
        records[path.name] = {**check_arrays(name, arrays), "sha256": sha(path)}
    return {
        "files": records,
        "diagnostics": {
            name: sha(folder / name) for name in ("q60-folds.json", "q60-resumed.json")
        },
        "receipts": {k: sha(DATA / k) for k in RECEIPTS},
    }


def check(folder):
    result = inventory(folder)
    same(result, load(folder / "manifest.json"), "coefficient manifest")
    for name, entry in result["files"].items():
        print(name, entry["arrays"], "arrays,", entry["values"], "values")


def recreate(kits, base, weights, export, fold_file):
    import torch

    check(OUT)
    folds = {}
    torch.set_num_threads(1)
    if export:
        export.mkdir(parents=True, exist_ok=False)
    for name, build, args in (
        ("q53", archive53, (kits,)),
        ("q57", readout57, (kits,)),
        ("q60", refits60, (kits, folds)),
        ("q65d", roles65, (kits,)),
        ("controls", controls66, (base, weights)),
        ("switches", switches66, (base, weights)),
        ("probes", probes, (kits, base, weights)),
    ):
        actual = build(*args)
        check_arrays(name, actual)
        path = OUT / (name + ".npz")
        frozen = read(path)
        same(set(actual), set(frozen), name)
        for key, x in actual.items():
            y = frozen[key]
            if x.shape != y.shape or x.dtype != y.dtype or x.tobytes() != y.tobytes():
                raise ValueError(f"refit differs at {name}/{key}")
        if export:
            np.savez_compressed(export / path.name, **actual)
        print(name, "verified", len(actual), "arrays")
    same(fold_inventory(folds), load(OUT / "q60-folds.json"), "Q60 fold matrices")
    if fold_file:
        with fold_file.open("xb") as stream:
            np.savez_compressed(stream, **folds)
    if export:
        for name in ("q60-folds.json", "q60-resumed.json"):
            (export / name).write_bytes((OUT / name).read_bytes())
        save(export / "manifest.json", inventory(export))
    check(export or OUT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_subparsers(required=True, dest="action")
    task.add_parser("check")
    restore = task.add_parser("q53")
    restore.add_argument("output", type=Path)
    replay = task.add_parser("refit")
    replay.add_argument("kits", type=Path, help="directory holding the original ZIPs")
    replay.add_argument("base", type=Path, help="restored Q65e through Q66d inputs")
    replay.add_argument("weights", type=Path, help="installed SSM weights")
    replay.add_argument(
        "--export", type=Path, help="new directory for an independent copy"
    )
    replay.add_argument(
        "--folds", type=Path, help="new NPZ file for Q60 diagnostic folds"
    )
    args = parser.parse_args()
    if args.action == "refit":
        recreate(args.kits, args.base, args.weights, args.export, args.folds)
    else:
        check(OUT)
        if args.action == "q53":
            restore53(read(OUT / "q53.npz"), args.output)


if __name__ == "__main__":
    main()
