"""Join outcomes after generation. The compact follow-up panel is specified by card row IDs."""

from pathlib import Path
from collections import Counter
import json, sys, lzma
import numpy as np, torch
from bridge_panel import f1
from fact_checks import card_status, score, controls, triple_status, has
from external_readers import records
from ordered_data import field, challenge
from ordered_reader import restore, proposals, select, write_beams, output, record
from ordered_train import digest
from integration_data import c, get


def cards_idx():
    rows, _, _, test = c.bank()
    idx = [rows[i]["term"] for i in test]
    return [idx.index(a["term"]) for a in get("grounded/cards.json")]


def compact(w):
    idx = cards_idx() + list(range(254, 314))
    return idx, field(w)[idx]


def candidates(w, dest):
    x = field(w)
    reader = c.Reader(c.ARCHIVE, "E")
    a = get("conditioning/E.json")
    preds = a["direct"]["field"]
    assert a["terms"] == [c.bank()[0][i]["term"] for i in c.bank()[3]]
    out = preds + reader(x[254:])
    output(dest / "previous.json", out)


def gold(w):
    rows, _, _, te = c.bank()
    roles = records(w / "ewt") + challenge()
    return [rows[i]["text"] for i in te] + [r[0] for r in roles] + json.loads(
        (w / "word.json").read_text()
    )[-24:], roles


def report(w, text, beams, v=None, small=False):
    idx = cards_idx()
    Y, roles = gold(w)
    cards = get("grounded/cards.json")
    if small:
        Y = [Y[i] for i in idx] + Y[254:]
        idx = list(range(24))
    offset = len(Y) - 60
    assert len(Y) == len(text) == len(beams)

    def stats(rows):
        return dict(
            n=len(rows),
            exact=sum(text[i] == Y[i] for i in rows),
            f1=float(np.mean([f1(Y[i], text[i]) for i in rows])),
            unique=len(set(text[i] for i in rows)),
            empty=sum(not text[i] for i in rows),
        )

    facts = [text[i] for i in idx]
    pred = dict(cards=stats(idx), external=stats(list(range(len(Y) - 24, len(Y)))))
    if not small:
        pred["field"] = stats(list(range(254)))
    pred["cards"].update(
        support=score(cards, facts),
        draftHit=sum(
            any(card_status(a, s) == "supported" for s in beams[i])
            for a, i in zip(cards, idx)
        ),
        candidates=sum(len(beams[i]) for i in idx),
        shuffledF1=float(
            np.mean([f1(Y[i], text[j]) for i, j in zip(idx, idx[1:] + idx[:1])])
        ),
    )
    if v is not None:
        x = field(w)[cards_idx()]
        sim = v[idx] @ x.T
        pred["cards"].update(
            cosine=float(np.diag(sim).mean()),
            sourceFirst=int(
                (np.diag(sim) > (sim - 10 * np.eye(len(idx))).max(1)).sum()
            ),
        )
        if not small:
            pred["field"]["cosine"] = float((field(w)[:254] * v[:254]).sum(1).mean())
    for name, lo, hi in [("adapted", 0, 12), ("new", 12, 36)]:
        counts = Counter()
        for i in range(lo, hi):
            _, a, verb, b, *_ = roles[i]
            cs = beams[offset + i]
            counts[triple_status(text[offset + i], a, verb, b)] += 1
            counts["candidates"] += len(cs)
            counts["bothNames"] += sum(has(s, a) and has(s, b) for s in cs)
            counts["draftHit"] += int(
                any(triple_status(s, a, verb, b) == "supported" for s in cs)
            )
        pred[name] = dict(counts)
    return pred


def replay(w, dest, k):
    idx, z = compact(w)
    p = dest / "34245"
    h = select(p / "correct0", field(w))
    prev = [h[i] for i in idx]
    for j in range(1, k + 1):
        prev = select(p / f"feedback{j}", z, prev)
    return prev


def feedback(w, dest, k):
    idx, x = compact(w)
    old = replay(w, dest, k - 1)
    m = restore(w, dest / "34245/correct.pt", 1 if k == 1 else 4)
    beams = proposals(m, x, old)
    write_beams(dest / f"34245/feedback{k}", beams)


def values(rows):
    return [a[0] if a else "" for a in rows], np.stack(
        [a[1] if a else np.zeros(1024) for a in rows]
    )


def summarize(w, dest, folder):
    baseline = json.loads((dest / "previous.json").read_text())
    summary = {"controls": controls()}
    rows, xx, ref, te = c.bank()
    a = get("conditioning/E.json")
    strings = list(
        dict.fromkeys(
            s
            for m in ("direct", "profile")
            for k in ("field", "q15", "q16")
            for s in a[m][k]
        )
    )
    tbl = dict(
        zip(
            strings,
            c.unit(
                np.frombuffer(
                    lzma.decompress((c.ARCHIVE / "E.f32.xz").read_bytes()), "<f4"
                ).reshape(-1, 1024)
            ),
            strict=True,
        )
    )
    prev = np.vstack([np.stack([tbl[t] for t in baseline[:254]]), np.zeros((60, 1024))])
    summary["Q39E"] = report(w, baseline, [[s] for s in baseline], prev)
    nn = ref[np.argmax(field(w) @ c.unit(xx[ref]).T, axis=1)]
    ss = [rows[i]["text"] for i in nn]
    summary["nearest"] = report(w, ss, [[s] for s in ss], c.unit(xx[nn]))
    files = {}
    for p in [w / "additional", w / "challenge", dest / "draft"]:
        files[p.name] = record(p.with_suffix(".json"), True)
    for path in [
        "external0",
        "34245/adapt0",
        "34245/correct0",
        "34246/correct0",
        "34247/correct0",
    ]:
        p = dest / path
        if not p.with_suffix(".beams").exists():
            continue
        beams = json.loads(p.with_suffix(".beams").read_text())
        lines = [q[0] if q else "" for q in beams]
        small = len(lines) == 84
        summary[path] = report(w, lines, beams, small=small)
        if path == "34245/correct0" and p.with_suffix(".f32").exists():
            files["initial"] = record(p.with_suffix(".json"), True)
            s, v = values(select(p, field(w)))
            summary["initial"] = report(w, s, beams, v)
            all_beams = [beams[i][:] for i in compact(w)[0]]
            for j in range(1, 4):
                q = p.parent / f"feedback{j}"
                if not q.with_suffix(".f32").exists():
                    break
                files[q.name] = record(q.with_suffix(".json"), True)
                cs = json.loads(q.with_suffix(".beams").read_text())
                for bs, new in zip(all_beams, cs, strict=True):
                    bs.extend(new)
                s, v = values(replay(w, dest, j))
                summary[q.name] = report(w, s, all_beams, v, True)
                output(folder / f"returned{j}.json", s)
            output(folder / "first.json", lines)
    training = {
        str(p.relative_to(dest)): json.loads(p.read_text())
        for p in [
            dest / "external.json",
            dest / "draft-info.json",
            *sorted(dest.glob("34*/adapt.json")),
            *sorted(dest.glob("34*/correct.json")),
        ]
        if p.exists()
    }
    output(folder / "training.json", dict(training=training, banks=files))
    output(folder / "metrics.json", summary)


if __name__ == "__main__":
    torch.set_num_threads(1)
    w, dest = map(Path, sys.argv[1:3])
    cmd = sys.argv[3]
    if cmd == "previous":
        candidates(w, dest)
    elif cmd == "feedback":
        feedback(w, dest, int(sys.argv[4]))
    elif cmd == "score":
        summarize(w, dest, Path(sys.argv[4]))
    elif cmd == "compact":
        p = dest / sys.argv[4]
        write_beams(
            Path(str(p) + "0"),
            proposals(restore(w, p.with_suffix(".pt"), 3), compact(w)[1]),
        )
    else:
        raise ValueError(cmd)
