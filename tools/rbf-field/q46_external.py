"""External documentary audit. Query reports and adjudication draws are separate."""

from pathlib import Path
import sys
import numpy as np
from group_bank import variants
from q45_data import save
from semantic_packet import pack, unpack
from grounded import fingerprint
from q46_model import bank, matrix, forecast, receiver, load, read

# Reporting order and source transcriptions are separately keyed by match.
REPORTS = [
    ("2007_MS", "Roger Federer", "Rafael Nadal", "2007/jul/08/tennis.wimbledon7"),
    ("2008_LS", "Venus Williams", "Serena Williams", "2008/jul/05/wimbledon.tennis10"),
    ("2008_MS", "Rafael Nadal", "Roger Federer", "2008/jul/07/wimbledon.tennis3"),
    (
        "2009_LS",
        "Serena Williams",
        "Venus Williams",
        "2009/jul/04/serena-williams-wins-wimbledon-womens-singles",
    ),
]
DRAWS = {
    "2008_MS": ["Rafael Nadal", "Roger Federer", "6-4 6-4 6-7 6-7 9-7"],
    "2007_MS": ["Roger Federer", "Rafael Nadal", "7-6 4-6 7-6 2-6 6-2"],
    "2009_LS": ["Serena Williams", "Venus Williams", "7-6 6-2"],
    "2008_LS": ["Venus Williams", "Serena Williams", "7-5 6-4"],
}
PAIRS = [("Roger Federer", "Rafael Nadal"), ("Serena Williams", "Venus Williams")]


def write(w):
    w.mkdir(exist_ok=True, parents=True)
    triples = [(a, v, b) for a, b in PAIRS for v in ("defeated", "congratulated")]
    save(
        w / "bank.json",
        dict(visible=[3, 0, 2, 1], events=[t[::s] for t in triples for s in (1, -1)]),
    )
    save(w / "keys.json", sum(map(variants, triples), []))
    save(
        w / "queries.json",
        [
            f"In the {m[:4]} Wimbledon final, {a} defeated {b}."
            for m, a, b, _ in REPORTS
        ],
    )
    save(
        w / "returns.json",
        [
            f"Wimbledon {m[:4]} final — {t}."
            for m, (a, b, _) in DRAWS.items()
            for t in variants((a, "defeated", b))[:2]
        ],
    )
    save(w / "source.json", DRAWS)


def evaluate(model, w, policy):
    k, ids = bank(w)
    x = matrix(w, "queries")
    raw = np.fromfile(w / "queries.f32", "<f4").reshape(-1, 1024)
    first = ids[read(model, x, k)[0]["native"].argmax(1)]
    probs = forecast(model, k, policy)[0][:, :, 3]
    ev = load(w / "bank.json")["events"]
    returned = matrix(w, "returns")
    back = receiver(model, returned, k, policy["coef"], policy["scale"])[0]
    results = []
    for i, (m, a, b, url) in enumerate(REPORTS):
        actor, patient, score = DRAWS[m]
        event = "Wimbledon " + m[:4] + " final"
        record = dict(
            source="https://assets.wimbledon.com/archive/draws/pdfs/draws/"
            + m
            + "_A4.pdf",
            claims=[
                dict(
                    event=event,
                    actor=actor,
                    verb="defeated",
                    patient=patient,
                    negative=False,
                )
            ],
            vector_sha256=fingerprint(raw[i]),
        )
        truth = ev.index([actor, "defeated", patient])
        assert [a, b] == [actor, patient]
        attempts = []
        for t in [int(first[i]), int(first[i]) ^ 1]:
            voice = int(probs[np.flatnonzero(ids == t)[0]].argmax())
            attempts.append([t, voice, t == truth])
            if t == truth:
                break
        j = 2 * list(DRAWS).index(m)
        _, _, active = unpack(pack(raw[i], record))
        assert active == load(w / "returns.json")[j]
        assert (
            load(w / "returns.json")[j + 1]
            == f"{event} — {patient} was defeated by {actor}."
        )
        results.append(
            dict(
                match=m,
                source=record,
                score=score,
                report="https://www.theguardian.com/sport/" + url,
                truth=truth,
                attempts=attempts,
                active=active,
                returned={
                    name: ids[arr[j : j + 2]].tolist() for name, arr in back.items()
                },
            )
        )
    return results


if __name__ == "__main__":
    write(Path(sys.argv[1]) / "external")
