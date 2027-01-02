"""OMN-268. Frozen supplementary receiver test, with no changes to senders."""

import argparse
import base64
import gzip
import json
from pathlib import Path

import family_revisit as family
import numpy as np
from occupation_score import ledger

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
ROOT = DATA / "revisit/messages"
SHA = {
    "messages.json": "78887be2a17ad58c78c69e1220834affaf8d43b0d86748a549239b2958aa53b0",
    "explicit.f32": "dfce9e073bed26d12e9175187102b945b335028fed57677652e2e54543f956cc",
    "paraphrase.f32": "b529eec5e3c2f8e3f089d4ce49f5cd79473e84a258e55aaaefed5756558aae30",
}
read = family.old.load


def describe(labels, outputs, base):
    records = {}
    for name, mapping in outputs.items():
        hit = labels == mapping
        reference = labels == outputs[base]
        records[name] = {
            "outputs": mapping.tolist(),
            "faithful": int(hit.sum()),
            "repairs": labels[hit & ~reference].tolist(),
            "harms": labels[~hit & reference].tolist(),
        }
    return records


def families(embeddings, gaps):
    labels = family.FAMILIES
    bank, classes, _, _ = family.old.datasets()
    features, menu = family.read(bank, classes, embeddings, gaps, "family")
    models = read(family.ROOT / "models.json")
    logits = {}
    out = dict(zip(family.ARMS, menu.T, strict=True))
    for name, model in models.items():
        choices, _ = family.choose(features, menu, model, logits, name)
        out[name] = choices["four"]
    # Attach sender trials only after all receiver maps have been derived.
    sender = read(family.ROOT / "choices.json")["properties"]
    truth = np.array(sender["truth"])
    effects = {}
    for name, model in models.items():
        held = ~np.isin(truth, model["families"])
        pick = np.array(sender[name]["four"])[held]
        effects[name] = {
            arm: family.account(
                truth[held],
                np.array(sender["menu"])[held],
                pick,
                family.deliver(pick, out[arm]),
            )
            for arm in ["native", name]
        }
    gaps.update({"logits_" + k: v for k, v in logits.items()})
    return {
        "sent": labels.tolist(),
        "channels": describe(labels, out, "native"),
        "properties": effects,
    }


def occupations(embeddings, gaps):
    labels = np.array([a[0] for a in read(DATA / "allocation/anchors.json")])
    x = family.old.normalize(embeddings.astype(float))
    sims = []
    for k in range(1, 4):
        view = read(DATA / f"allocation/view{k}.json")
        keys = family.old.normalize(
            np.array(
                [
                    np.frombuffer(base64.b64decode(s), dtype="<f4")
                    for s in view["f32le"]
                ],
                dtype=float,
            )
        )
        m = x @ keys.T
        np.testing.assert_allclose(
            m, np.einsum("ij,kj->ik", x, keys), atol=1e-12, rtol=0
        )
        gaps[f"occupation_view{k}"] = m - m.max(1, keepdims=True)
        sims.append(m)
    blend = np.mean(sims, axis=0)
    gaps["occupation_combined"] = blend - blend.max(1, keepdims=True)
    maps = {"headings": sims[0].argmax(1), "mean": blend.argmax(1)}
    reports = describe(labels, {k: labels[v] for k, v in maps.items()}, "headings")
    table = read(DATA / "repair/occupations.json")["rows"]
    with gzip.open(ROOT.parent / "occupation/choices.json.gz") as stream:
        trials = json.load(stream)
    effects = {}
    for panel, rows in trials.items():
        gold = np.array([labels.tolist().index(table[r["id"]][0][:2]) for r in rows])
        for buyer in ("gain", "information"):
            choices = [r["new"][buyer] for r in rows]
            option = np.array([c["winners"] for c in choices])
            pick = np.array([c["select"]["full"] for c in choices])
            effects[panel + "_" + buyer] = {
                name: {
                    k: int(v.sum())
                    for k, v in ledger(gold, option, pick, mapping).items()
                }
                for name, mapping in maps.items()
            }
    return {"sent": labels.tolist(), "channels": reports, "occupations": effects}


def evaluate():
    for path, digest in SHA.items():
        if family.old.digest((ROOT / path).read_bytes()) != digest:
            raise ValueError("message input changed: " + path)
    rows = read(ROOT / "messages.json")
    report = {
        "encoder": "@cf/baai/bge-m3",
        "pooling": "cls",
        "dtype": "<f4",
        "hashes": SHA,
    }
    archive = {}
    for style in ("explicit", "paraphrase"):
        embeddings = np.fromfile(ROOT / (style + ".f32"), dtype="<f4").reshape(28, 1024)
        if not np.isfinite(embeddings).all() or np.any(
            np.linalg.norm(embeddings, axis=1) == 0
        ):
            raise ValueError("invalid message embedding")
        temp = {}
        result = {
            "family": families(embeddings[:6], temp),
            "occupation": occupations(embeddings[6:], temp),
        }
        if [(m["group"], m["label"]) for m in rows] != [
            (kind, label) for kind, data in result.items() for label in data["sent"]
        ]:
            raise ValueError("message codebook order")
        report[style] = result
        archive.update({style + "_" + k: v for k, v in temp.items()})
    return report, archive


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["check", "save"])
    args = cli.parse_args()
    book, arrays = evaluate()
    path = ROOT / "receivers.json"
    blob = ROOT / "differences.npz"
    if args.action == "save":
        with path.open("x") as f:
            json.dump(book, f, indent=1, allow_nan=False)
            f.write("\n")
        with blob.open("xb") as f:
            np.savez_compressed(f, **arrays)
    elif read(path) != book:
        raise ValueError("receiver result changed")
    with np.load(blob, allow_pickle=False) as frozen:
        if set(frozen) != set(arrays):
            raise ValueError("difference keys changed")
        for k, a in arrays.items():
            np.testing.assert_allclose(
                frozen[k], a, rtol=0, atol=1e-6 if "logits" in k else 1e-12
            )
    for style in ("explicit", "paraphrase"):
        for group, section in book[style].items():
            print(
                style, group, {k: v["faithful"] for k, v in section["channels"].items()}
            )


if __name__ == "__main__":
    main()
