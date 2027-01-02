"""Post-Q45 ledger diagnostics. No fitting, live calls or changes to verification."""

import argparse
import json
import tempfile
from pathlib import Path
import numpy as np
from entropy_math import partition, processing, rate_distortion, h
from q45_data import create, receipt, digest
from q45_freeze import ROOT, load

OUT = ROOT.parent / "entropy"


def verify(folder, manifest):
    for line in manifest.read_text().splitlines():
        expected, name = line.split()
        if digest(folder / name) != expected:
            raise ValueError(f"unmatched input: {name}")


def record(name, result, write):
    def clean(x):
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple, np.ndarray)):
            return [clean(v) for v in x]
        if isinstance(x, (float, np.floating)):
            return round(float(x), 10) or 0.0
        if isinstance(x, np.integer):
            return int(x)
        return x

    path = OUT / name
    data = json.dumps(clean(result), indent=2, allow_nan=False) + "\n"
    if write:
        OUT.mkdir(exist_ok=True)
        path.write_text(data)
    elif path.read_text() != data:
        raise ValueError(f"replay mismatch: {name}")
    print("Wrote" if write else "Verified", path.name)


def measured(y, pred):
    # Semantic distortion on a closed bank. Abstention is evaluated separately.
    return dict(
        exact=int((y == pred).sum()),
        flip=int(((y ^ 1) == pred).sum()),
        wrongEvent=int((y // 2 != pred // 2).sum()),
        distortion=np.mean((y != pred).astype(float) + (y // 2 != pred // 2)),
    )


def receiver_panel(ids, table):
    out = {}
    for name, lookup in table.items():
        back = np.array(lookup)[ids]
        info = processing(ids, ids, back)
        residual = info[0] - info[1]
        collapsed = int((back[::2] == back[1::2]).sum())
        if (back // 2 == ids // 2).all():
            np.testing.assert_allclose(residual, 2 * collapsed / len(ids), atol=1e-10)
        out[name] = dict(
            **measured(ids, back), bits=info, loss=residual, collapsed=collapsed
        )
    return out


def audit(w):
    verify(ROOT, ROOT / "SHA256SUMS")
    gold = load(w / "test.gold")
    bank = load(w / "test.bank")
    texts = np.array(load(w / "test-returns.json") + [""])
    y = np.array([g["target"] for g in gold])
    v = np.array([g["voice"] for g in gold])
    single = np.array([g["state"] == "single" for g in gold])
    present = np.isin(y // 2, bank["visible"])
    offers = load(ROOT / "offers.json")
    queues = load(ROOT / "queue.json")
    lock = load(ROOT / "lock.json")
    table = load(ROOT / "receivers.json")["table"]
    reference = load(ROOT / "results.json")
    ids = np.unique(y[present])
    cost = (ids[:, None] != ids).astype(float) + (ids[:, None] // 2 != ids // 2)
    prior = np.full(len(ids), 1 / len(ids))
    rd = {}
    for b in (0, 1, 2, 4, 6, 8, 12, 20):
        r = rate_distortion(prior, cost, b)
        q = 2.0 ** (-b)
        z = 1 + q + (len(ids) - 2) * q * q
        d = (q + 2 * (len(ids) - 2) * q * q) / z
        np.testing.assert_allclose(
            [r["bits"], r["distortion"]], [np.log2(len(ids) / z) - b * d, d], atol=1e-10
        )
        rd[str(b)] = r
    readers = {}
    for name in table:
        first = np.array(offers["plans"][name + ".top.both"])[:, 0]
        if (first == y).sum() != reference["reach"][name]["first"]:
            raise ValueError("first proposal")
        pred = first[present]
        readers[name] = dict(
            **measured(y[present], pred),
            directed=partition(y[present], v[present], pred),
            eventOnly=partition(y[present], v[present], pred // 2),
            missingOffers=int((first[~present] >= 0).sum()),
        )
    # Optimize only over these measured deterministic encodings.
    family = {
        "constant": partition(y[present], v[present], np.zeros(present.sum())),
        "event": readers["nearest"]["eventOnly"],
    }
    family.update({k: a["directed"] for k, a in readers.items()})
    bottleneck = {}
    for lam in (0.5, 1.25, 1.5, 2, 4):
        values = {k: a["rate"] - lam * a["semantic"] for k, a in family.items()}
        bottleneck[str(lam)] = dict(winner=min(values, key=values.get), values=values)
    arms = {}
    for arm in ("simple", "learned"):
        steps = queues[lock[arm]]
        for cap in (0, 240, 480, 960):
            sent = np.full(len(y), -1)
            # Fixed first hypothesis plus paid transcript. Requests and stop
            # patterns can themselves carry information about the input.
            first = np.array(offers["plans"][lock[arm].rsplit(".", 1)[0]])[:, 0]
            transcript = np.full((len(y), 2), -1)
            packet = 0
            for item in steps[:cap]:
                row, reply = divmod(item, 4)
                visit = int((transcript[row] >= 0).sum())
                transcript[row, visit] = reply
                if reply == 1:
                    k, t, size = offers["sent"][str(row)]
                    if (
                        not single[row]
                        or y[row] != k
                        or texts[k] != t
                        or t != receipt(bank["events"][k])
                    ):
                        raise ValueError("unsupported text")
                    sent[row] = k
                    packet += size
            mask = sent >= 0
            back = {}
            for name, lookup in table.items():
                returned = np.array(lookup + [-1])[sent]
                # Keep the no-message symbol in both alphabets.
                info = processing(y, sent, texts[sent], returned)
                back[name] = dict(
                    preserved=int((returned == y).sum()),
                    reversed=int((returned == (y ^ 1)).sum()),
                    bits=info,
                    loss=info[1] - info[2],
                )
            arms[f"{arm}-{cap}"] = dict(
                checks=min(cap, len(steps)),
                verified=int(mask.sum()),
                packetBytes=packet,
                transcriptGain=h(y, first)
                - h(first)
                - h(y, first, transcript)
                + h(first, transcript),
                abstained=int((~mask).sum()),
                receivers=back,
            )
    return dict(
        rows=len(y),
        present=int(present.sum()),
        eligible=int(single.sum()),
        readers=readers,
        schedules=arms,
        bottleneck=bottleneck,
        balanced=receiver_panel(np.unique(y[single]), table),
        visible=receiver_panel(ids, table),
        rateDistortion=rd,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as td:
        create(Path(td))
        record("ledger.json", audit(Path(td)), args.write)
