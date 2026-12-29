"""Source-only follow-up. Derive menus without outcomes, then replay frozen readers."""

from collections import Counter

import q64_panel
import q64b_bind
import q65c_commitment as amended
import q65c_evidence
import q65c_panel
import q65c_source as original
from q53_data import load, save
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, phrase
from q57_cache import stream
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_run import menu, passive
from q64b_panel import accepted
from q65_panel import signature

ROOT = q65c_panel.ROOT


def challenge(folder, prior, *, revised=False):
    reports = load(folder / ("third.json" if revised else "second.json"))
    earlier = load(prior / "panel.json") + load(prior / "old-evidence.json")
    if revised:
        earlier += load(folder / "second.json")
    old, seen = q65c_panel.history()
    old = old | {r["text"] for r in earlier}
    seen = seen | {signature(f) for r in earlier for f in r["facts"]}
    texts = {r["text"] for r in reports}
    if (
        Counter(r["type"] for r in reports) != {"single": 96, "dual": 16, "empty": 48}
        or len(texts) != 160
        or old & texts
        or sum(r.get("competition", False) for r in reports if r["type"] == "single")
        != 48
        or any(signature(f) in seen for r in reports for f in r["facts"])
    ):
        raise ValueError("unbalanced or repeated authored cases")
    # Use one familiar fact per block and construction, balancing negation
    # and direction. The only intervention is on the embedding context.
    for r in earlier:
        if r.get("view") != "clean":
            continue
        f = r["facts"][0]
        b, j = r["block"], r["form"]
        if r["flip"] != (bool(b % 2) != revised) or f["negative"] != bool(
            (j + b // 2) % 2
        ):
            continue
        clause = phrase(f, "active", True)[:-1]
        suspended = (
            f"Several neighbors are saying that {clause}.",
            f"In the remote event that {clause}, inform the board.",
            f"Evidence that {clause} has yet to emerge.",
            f"The conjecture that {clause} is being debated.",
        )[j]
        positive = f"The audit conclusively established that {clause}."
        if revised:
            suspended = (
                f"Investigators have yet to establish that {clause}.",
                f"It sounds as if {clause}, but we cannot be sure.",
                f"The panel has still to verify that {clause}.",
                f"The minutes suggest that {clause}, without confirmation.",
            )[j]
            positive = f"The inspectors found that {clause}."
        reports.extend(
            [
                {"type": "withheld", "text": suspended, "facts": []},
                {
                    "type": "confirmed",
                    "text": positive,
                    "facts": [f],
                },
            ]
        )
    if len(reports) != 416 or len({r["text"] for r in reports}) != 416:
        raise ValueError("invalid scope panel")
    return reports


def trace(model, text, *, revised=False):
    first = original.infer(model, text)
    second = (q65c_evidence if revised else amended).infer(model, text)
    for a, b in zip(first, second, strict=True):
        if a != b and not (
            a["scope"] == "asserted"
            and b["scope"] == "defer"
            and a["span"] == b["span"]
            and a["frame"] == b["frame"]
            and not b["limitation"]["verified"]
        ):
            raise ValueError("amendment changed a frame or promoted a premise")
    return first, second


def prepare(folder, prior, *, revised=False):
    reports = challenge(folder, prior, revised=revised)
    base, binding, model = q64_panel.models(), q64b_bind.fit(), amended.fit()
    inputs = set()
    cuts = {}
    for r in reports:
        text = r["text"]
        before, after = trace(model, text, revised=revised)
        old = q64_panel.spans(text, base)["accepted"]
        prior_trace = q64b_bind.infer(binding, text)
        cuts[digest(text)] = {
            "old": old,
            "prior": prior_trace,
            "before": before,
            "after": after,
        }
        for a, b in old + [m["span"] for m in accepted(prior_trace) + accepted(before)]:
            inputs.add(carrier(text, a, b))
    batches(folder, "span", sorted(inputs, key=digest))
    save(folder / "cuts.json", cuts)
    save(folder / "panel.json", reports)


def propose(folder, weights):
    vectors, _ = stream(folder, "span")
    generator = AllVerbs(Generator(weights))
    menus = {digest(t): menu(generator, x) for t, x in vectors.items()}
    keys = {k for opts in menus.values() for k in opts}
    cuts = load(folder / "cuts.json")
    for r in load(folder / "panel.json"):
        t = r["text"]
        c = cuts[digest(t)]
        for m in accepted(c["before"]):
            keys.update(passive(m["frame"]))
    save(folder / "menu.json", menus)
    batches(folder, "keys", sorted(keys - set(vectors), key=digest))
