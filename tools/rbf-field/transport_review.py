"""Single-record Q44 interface plus a standalone offline viewer."""

import json, sys
from pathlib import Path
import numpy as np
from transport_data import ROOT, data, r, inputs, load, surfaces, PANELS
from transport_roles import Transport, read, select


def one(model, text, names, encode, *, retry=False):
    """encode takes a list of strings and returns ordered BGE-M3 CLS float vectors."""
    names = r.roster(names)
    pair = r.bind(text, names)

    def request(strings):
        mat = np.asarray(encode(strings), float)
        if mat.shape != (len(strings), 1024):
            raise ValueError("unordered shape")
        return np.stack([r.vector(v) for v in mat])

    anchors = data.anchors(names)
    rewritten = list(r.probes(text, pair))
    vectors = request([text] + rewritten + anchors)
    a = vectors[3:]
    bank = dict(zip(rewritten, vectors[1:3], strict=True))
    decision = model.infer([text], vectors[:1], bank, a, names)[0]
    triple = decision["proposals"]["full"]
    if not triple:
        return dict(status="abstain", verified=False)
    possible = surfaces(triple)
    w = request(possible)
    trial = [model.reader.pooled.infer(v, names, a)[1] for v in w]
    wording = possible[select(triple, trial, True)]
    after, other = read(model.reader, request([wording])[0], names, a)
    first = None
    if retry and after != triple:
        from transport_retry import alternatives, choose

        first = dict(text=wording, pooled=after, nearest=other)
        extra = alternatives(triple)
        proposal = choose(
            triple, extra, [read(model.reader, v, names, a)[0] for v in request(extra)]
        )
        if proposal:
            wording = proposal
            after, other = read(model.reader, request([wording])[0], names, a)
    return dict(
        initial_conflict=first,
        status="review" if triple == after else "return_conflict",
        verified=False,
        proposal=triple,
        text=wording,
        pooled=after,
        nearest=other,
        growth=decision["growth"],
        writes=decision["writes"]["full"],
    )


def replay(panel, index, *, retry=False):
    from transport_data import render_bank

    q, x, bank, A, names = inputs(panel)
    staged = {
        q[index]: x[index],
        **bank,
        **dict(zip(data.anchors(names), A, strict=True)),
    }
    staged.update(
        load("styles" if panel == "new" else "priorstyles", render_bank(names))
    )
    echo = load("readback")
    if retry:
        staged.update(load("retry"))
        echo.update(load("recheck"))
    # The one-text call is the separate pass. Only that vector reaches read().
    return one(
        Transport(prior="empirical"),
        q[index],
        names,
        lambda strings: [(echo if len(strings) == 1 else staged)[s] for s in strings],
        retry=retry,
    )


def build():
    results = data.read(ROOT / "results.json")
    free = data.read(ROOT / "open-decisions.json")
    doc = dict(
        scores=results,
        schema=data.read(ROOT / "open-audit.json"),
        selected=free["selected"],
        route=free["routes"]["selected"],
    )
    for p in PANELS:
        decisions = data.read(ROOT / (p + "-decisions.json"))
        audit = data.read(ROOT / (p + "-audit.json"))
        doc[p] = [
            dict(
                q=a["query"],
                gold=a["expected"],
                proposed=z["proposals"]["full"],
                baseline=z["proposals"]["plain"],
                text={
                    k: z["text"][k]
                    for k in ("plainActive", "combined", "fullActive", "full")
                },
                ret={
                    k: a["returned"][k]
                    for k in ("plainActive", "combined", "fullActive", "full")
                },
                growth=z["growth"],
                carry=z["carry"],
                writes=z["writes"]["full"],
                nearest=a["nearest"]["full"],
            )
            for z, a in zip(decisions, audit, strict=True)
        ]
    for attempt in data.read(ROOT / "retry-audit.json"):
        doc[attempt["panel"]][attempt["i"]]["retry"] = attempt
    html = Path(__file__).with_suffix(".html").read_text()
    (ROOT / "review.html").write_text(
        html.replace(
            "@@DATA@@", json.dumps(doc, separators=(",", ":")).replace("<", "\\u003c")
        )
    )


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build()
    elif sys.argv[1] in PANELS:
        print(
            json.dumps(
                replay(sys.argv[1], int(sys.argv[2]), retry="--retry" in sys.argv[3:]),
                indent=2,
            )
        )
    else:
        raise ValueError("use build or new/prior with an index")
