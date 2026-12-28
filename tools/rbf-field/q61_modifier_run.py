"""Replay the modifier extension separately. No training on Q61 responses."""

from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q56v_acquire import verify
from q57_cache import stream
from q61_evaluate import caption, paired
from q61_modifier import ROOT
from q61_run import choose, keys, menus_for
from q61_score import score
from q61_sources import carrier


def fixed(folder, name):
    f = folder / (name + ".json")
    if sha(f) != sha(ROOT / f.name):
        raise ValueError("changed modifier " + name)
    return load(f)


def inputs(folder):
    audit = fixed(folder, "audit")
    bank, meta = stream(folder, "variant")
    if digest("\n".join(bank)) != audit["keys"] or len(bank) != audit["inputs"]:
        raise ValueError("modifier sources changed")
    return {digest(t): v for t, v in bank.items()}, meta


def propose(raw, folder):
    verify(raw / "weights")
    vectors, meta = inputs(folder)
    menus = menus_for(Generator(raw / "weights"), vectors)
    captions = keys(menus)
    if any(digest(t) in vectors for t in captions):
        raise ValueError("feedback overlap")
    save(folder / "menu.json", menus)
    batches(folder, "probe", captions)
    lock = {
        "audit": sha(folder / "audit.json"),
        "source": meta,
        "menu": sha(folder / "menu.json"),
        "feedback": len(captions),
        "keys": digest("\n".join(captions)),
    }
    save(folder / "lists.json", lock)
    return lock


def select(raw, folder):
    vectors, meta = inputs(folder)
    menus = fixed(folder, "menu")
    lock = fixed(folder, "lists")
    bank, feedback = stream(folder, "probe")
    if lock["source"] != meta or list(bank) != keys(menus):
        raise ValueError("changed feedback")
    model = Generator(raw / "weights")
    picks = choose(model, verify(raw / "weights"), bank, vectors, menus)
    save(folder / "selected.json", picks)
    save(
        folder / "choices.json",
        {
            "feedback": feedback,
            "lists": sha(folder / "lists.json"),
            "selected": sha(folder / "selected.json"),
        },
    )


def evaluate(folder=ROOT):
    for name, lock in (
        ("panel", "audit"),
        ("cuts", "audit"),
        ("audit", "lists"),
        ("menu", "lists"),
        ("lists", "choices"),
        ("selected", "choices"),
    ):
        if sha(folder / (name + ".json")) != load(folder / (lock + ".json"))[name]:
            raise ValueError("modifier lock drift " + name)
    rows, cuts, menus, picks = (
        load(folder / (name + ".json"))
        for name in ("panel", "cuts", "menu", "selected")
    )
    out = {}
    used = set()
    for row in rows:
        obs = out[row["id"]] = {}
        for name, spans in cuts[row["id"]].items():
            obs[name] = []
            for s in spans:
                k = digest(carrier(row["text"], *s))
                used.add(k)
                caption(menus[k], picks[k])
                obs[name].append({"span": s, "menu": menus[k], "index": picks[k]})
    if used != menus.keys() or used != picks.keys() or cuts.keys() != out.keys():
        raise ValueError("modifier coverage drift")
    results = score(rows, out)
    results["paired_orders"] = paired(rows, out)
    return results
