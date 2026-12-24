"""Unseen quantities, event polarity, source conflicts and abstention in the public reader."""

import json, sys, time
from collections import Counter
from pathlib import Path
from itertools import permutations
import numpy as np
import torch
from ordered_reader import proposals, restore, output, c, record
from ordered_data import challenge
from read_semantics import result
from semantic_packet import pack, unpack, fingerprint
from fact_checks import bindings, triple_status


def numeric():
    pairs = [(97, 101), (-97, 101), (0, -1), (2004, 2040), (36, 36), (417, 471)]
    return [
        {"A": (x, u), "B": (y, u)}
        for a, b in pairs
        for x, y in [(a, b), (b, a)]
        for u in ["kg", "m"]
    ]


def targets():
    return ["; ".join(f"{k}={x} {u}" for k, (x, u) in row.items()) for row in numeric()]


def test(w):
    assert json.loads((w / "numbers.json").read_text()) == targets()
    x = np.fromfile(w / "numbers.f32", "<f4").reshape(24, 1024)
    roles = challenge()
    v = np.fromfile(w / "challenge.f32", "<f4").reshape(24, 1024)
    d = Counter()
    n = 0
    for i, (row, a) in enumerate(zip(numeric(), x)):
        raw = a.tobytes()
        assert result(raw)["abstained"]
        nums = [dict(variable=k, value=value, unit=u) for k, (value, u) in row.items()]
        p, q = (s["value"] for s in nums)
        op = "<" if p < q else ">" if p > q else "="
        e = dict(source="known measurements", vector_sha256=fingerprint(a), claims=nums)
        st = result(raw, e)["statement"]
        assert f"A {op} B." in st
        assert bindings(st.rsplit(". ", 1)[0].replace(". ", "; "), row) == "supported"
        d["quantityPairs"] += 1
        _, actor, verb, patient = roles[i]
        ev = dict(event="A1", actor=actor, verb=verb, patient=patient, negative=False)
        blob = pack(
            v[i],
            dict(source="known actors", vector_sha256=fingerprint(v[i]), claims=[ev]),
        )
        assert (
            triple_status(result(blob)["statement"], actor, verb, patient)
            == "supported"
        )
        d["roles"] += 1
        for order in permutations([*nums, ev, dict(ev, event="A2", negative=True)]):
            blob = pack(a, dict(e, claims=list(order)))
            st = result(blob)["statement"]
            if n == 0:
                expected = st
            assert st == expected and "false" in st
            n = (n + 1) % 24
            d["permutations"] += 1
            d["packetBytes"] += len(blob)
        for bad in [
            nums + [dict(nums[0], value=p + 1)],
            [ev, dict(ev, negative=True)],
            [ev, dict(ev, actor=patient, patient=actor)],
        ]:
            try:
                result(raw, dict(e, claims=bad))
            except ValueError:
                d["rejected"] += 1
            else:
                raise AssertionError("accepted contradiction")
        d["abstained"] += 1
    return x, dict(d)


if __name__ == "__main__":
    w = Path(sys.argv[1])
    if sys.argv[2] == "prepare":
        output(w / "numbers.json", targets())
    else:
        torch.set_num_threads(1)
        x, trust = test(w)
        m = restore(w, w / "ordered/34245/correct.pt")
        now = time.perf_counter()
        beams = proposals(m, x)
        elapsed = time.perf_counter() - now
        q = c.Reader(c.ARCHIVE, "E")(x)

        def grade(rows):
            return dict(
                top=dict(
                    Counter(
                        bindings(t[0] if t else "", a) for t, a in zip(rows, numeric())
                    )
                ),
                anySupported=sum(
                    any(bindings(s, a) == "supported" for s in t)
                    for t, a in zip(rows, numeric())
                ),
                candidates=sum(map(len, rows)),
            )

        output(
            Path(sys.argv[2]),
            dict(
                verified=trust,
                uniqueInputs=len(set(targets())),
                dense=grade(beams),
                Q39E=grade([[s] for s in q]),
                bank=record(w / "numbers.json", True),
                seconds=elapsed,
                outputs=beams,
                previous=q,
            ),
        )
