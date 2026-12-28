"""Additional source and caption replay, kept separate from the vector gate."""

import re
from collections import Counter, defaultdict

import ssm
from q53_data import HERE, load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_run import Frozen
from q61_sources import carrier
from q62_context import fit, infer
from q62_events import decode_scoped
from q63_identity import predict
from q63_predicate import AllVerbs, Predicate
from q63_run import frozen

LINKS = HERE / "q63_links.json"


def spans(folder):
    model = fit()
    texts = set()
    for r in load(LINKS):
        text = r["text"]
        for m in infer(model, text)["mentions"]:
            texts.add(carrier(text, *m["span"]))
    batches(folder, "span", sorted(texts, key=digest))


def keysets(folder, weights):
    parts, meta = stream(folder, "span")
    bank, current = stream(folder, "keys")
    if current != frozen(folder, "choices")["keys"]:
        raise ValueError("feedback drift")
    gen = AllVerbs(Generator(weights))
    selected = frozen(folder, "selected")
    need = {}
    for t, x in list(parts.items()) + [(c, bank[c]) for c in selected]:
        proposal = gen.propose(x)
        need[digest(t)] = (
            [o["text"] for o in proposal["options"]]
            if proposal["route"] == "event"
            else []
        )
    missing = sorted({s for m in need.values() for s in m} - set(bank), key=digest)
    batches(folder, "extra", missing)
    info = {
        "spans": meta,
        "carriers": len(parts),
        "selected": len(selected),
        "additional": len(missing),
        "menus": digest(str(sorted(need.items()))),
        "links": sha(LINKS),
    }
    save(folder / "supplement.json", info)
    return info


def quoted(text):
    # Independent written clauses have either two quotations or bookend sentences.
    sentences = re.findall("“([^”]+)”", text)
    if not sentences:
        first, *_, last = text.rstrip(".").split(". ")
        sentences = [first + ".", last + "."]
    if len(sentences) != 2 or not all(parse(t) for t in sentences):
        raise ValueError("unsupported challenge punctuation")
    return sentences


def deliver(folder, weights):
    info = frozen(folder, "supplement")
    bank, current = stream(folder, "keys")
    extra, receipt = stream(folder, "extra") if info["additional"] else ({}, {})
    inputs, meta = stream(folder, "span")
    if (
        current != frozen(folder, "choices")["keys"]
        or meta != info["spans"]
        or set(extra) & set(bank)
        or len(extra) != info["additional"]
    ):
        raise ValueError("feedback receipt")
    feedback = Frozen(bank | extra | inputs)
    generator = Generator(weights)
    expanded = AllVerbs(generator)
    model = fit()
    reader = Predicate(weights)
    reports = []
    for r in load(LINKS):
        ans = decode_scoped(
            r["text"],
            model,
            generator,
            feedback,
            reader,
            relation_reader=predict,
            candidates=AllVerbs,
        )
        if ans["verified"] or any(m["verified"] for m in ans["mentions"]):
            raise ValueError("unverified source only")
        reports.append(
            {
                **ans,
                "mentions": [
                    {k: v for k, v in m.items() if k != "options"}
                    for m in ans["mentions"]
                ],
            }
        )
    received = {}
    for t in frozen(folder, "selected"):
        g = expanded.propose(bank[t])
        received[t] = None
        if g["route"] == "event":
            outcome = ssm.decode(bank[t], expanded, feedback, selector=reader)
            if outcome["verified"]:
                raise ValueError("unverified vector only")
            received[t] = outcome["selected"]["caption"]
    save(
        folder / "received.json",
        {"extra": receipt, "reports": reports, "return_path": received},
    )


def metrics(folder):
    raw = load(folder / "received.json")
    counts = Counter()
    scopes = defaultdict(set)
    for r, result in zip(load(LINKS), raw["reports"], strict=True):
        target = quoted(r["text"])
        mentions = result["mentions"]
        if [m["text"] + "." for m in mentions] != target or result["verified"]:
            raise ValueError("boundary or verification mismatch")
        scopes[r["group"]].add(tuple(m["scope"] for m in mentions))
        facts = [parse(t) == m["frame"] for t, m in zip(target, mentions, strict=True)]
        identity = r["identity"] == result["identity"]
        counts["mentions"] += len(facts)
        counts["frames"] += sum(facts)
        counts["both"] += all(facts)
        counts["identity"] += identity
        counts["joint"] += identity and all(facts)
    counts["variable_scope_groups"] = sum(len(s) > 1 for s in scopes.values())
    bank = load(folder / "captions.json")
    menus = load(folder / "menu.json")
    picks = load(folder / "picks.json")
    back = raw["return_path"]
    if set(back) != set(load(folder / "selected.json")):
        raise ValueError("incomplete return")
    stability = Counter(
        distinct=len(back),
        wording=sum(a == b for a, b in back.items()),
        frames=sum(parse(a) == parse(b) for a, b in back.items()),
    )
    for r in load(folder / "panel.json"):
        k = digest(r["text"])
        if menus[k]:
            t = bank[menus[k][picks[k]["q63_29"]]]
            u = back[t]
            if parse(t) != r["gold"]:
                stability["wrong"] += 1
                stability["wrong_preserved"] += parse(t) == parse(u)
    return {"source": dict(counts), "return_path": dict(stability)}
