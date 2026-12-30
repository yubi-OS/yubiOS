"""Q65 offline freeze. No target, partner, context key or label reaches a selector."""

import json
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import ssm
import ssm_codec
from q53_data import load, save, sha
from q55_data import batches, embeddings
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_sources import carrier
from q63_predicate import AllVerbs
from q63_run import lock
from q64_reader import HISTORY, Router
from q64_run import chart, menu, passive
from q64b_panel import accepted
from q64b_sign import SignRouter
from q65_panel import ROOT

ARMS = ("stock", "q56", "refit", "wide", "q64", "q64b", "nine", "q65")
NARROW = ("stock", "nine")
RETURN = ("stock", "q56", "q64b", "nine", "q65")


@dataclass(frozen=True)
class Trial:
    root: Path
    target: str
    arms: tuple
    narrow: tuple
    returns: tuple


DEFAULT = Trial(ROOT, "q65", ARMS, NARROW, RETURN)
Q65B = Trial(
    ROOT.parent / "q65b",
    "q65b",
    ARMS[:-2] + ("q65_nine", "q65", "nine", "q65b"),
    (*NARROW, "q65_nine"),
    (*RETURN, "q65_nine", "q65b"),
)

Q65C = Trial(
    ROOT.parent / "q65c",
    "q65c",
    Q65B.arms[:-2] + ("q65b_nine", "q65b", "nine", "q65c"),
    (*Q65B.narrow, "q65b_nine"),
    (*Q65B.returns, "q65b_nine", "q65c"),
)

CONFIRM = replace(Q65C, root=Q65C.root / "confirmation")
FINAL = replace(Q65C, root=Q65C.root / "final")
Q65D = Trial(
    ROOT.parent / "q65d",
    "q65d",
    Q65C.arms[:-2] + ("q65c_nine", "q65c", "nine", "q65d"),
    (*Q65C.narrow, "q65c_nine"),
    (*Q65C.returns, "q65c_nine", "q65d"),
)


D_CONFIRM = replace(Q65D, root=Q65D.root / "confirmation")


D_RECOVERY = replace(Q65D, root=Q65D.root / "recovery")
D_VALIDATE = replace(Q65D, root=Q65D.root / "validation")
D_TRIALS = (Q65D, D_CONFIRM, D_RECOVERY, D_VALIDATE)
Q65E = Trial(
    ROOT.parent / "q65e",
    "q65e",
    Q65D.arms[:-2] + ("q65d_nine", "q65d", "nine", "q65e"),
    (*Q65D.narrow, "q65d_nine"),
    (*Q65D.returns, "q65d_nine", "q65e"),
)
C_TRIALS = (Q65C, CONFIRM, FINAL, *D_TRIALS, Q65E)
B_TRIALS = (Q65B, *C_TRIALS)


def archive(name, guarded=False, *, trial=DEFAULT):
    if guarded and trial != DEFAULT:
        raise ValueError("guarded is a Q65-only trial")
    return trial.root / (("guarded-" if guarded else "") + name)


def frozen(folder, name, guarded=False, *, trial=DEFAULT):
    file = folder / (name + ".json")
    if trial == Q65E and name == "design":
        receipt = load(folder / "private-receipts.json")
        data = load(file)
        public = load(trial.root / file.name)
        if sha(file) != receipt["inputs"][file.name] or any(
            data[k] != public[k] for k in ("source_code", "spans", "reader")
        ):
            raise ValueError("changed Q65e source design")
        return data
    if trial in C_TRIALS and name == "lists":
        if sha(file) != sha(folder / "frozen" / file.name):
            raise ValueError("changed private Q65c lists")
        meta = load(file)
        counts = load(trial.root / "lists.json")
        if any(meta[k] != v for k, v in counts.items()):
            raise ValueError("changed Q65c menu totals")
        return meta
    if trial in C_TRIALS and name == "panel":
        if sha(file) != frozen(folder, "inventory", trial=trial)["panel"]:
            raise ValueError("changed Q65c panel")
        return load(file)
    if trial in B_TRIALS and name == "choices":
        if sha(file) != load(trial.root / "seal.json")["receipt"]:
            raise ValueError("changed private Q65 choices")
        return load(file)
    if trial in B_TRIALS and name in (
        "captions",
        "menu",
        "picks",
    ):
        receipt = "choices" if name == "picks" else "lists"
        if sha(file) != frozen(folder, receipt, guarded, trial=trial)[name]:
            raise ValueError("changed private Q65 " + name)
        return load(file)
    if sha(file) != sha(archive(file.name, guarded, trial=trial)):
        raise ValueError("changed Q65 " + name)
    return load(file)


def panel_stream(folder):
    """Q65b freezes generated reports first and authored reports second."""
    files = sorted(folder.glob("source[0-9]*.json"), key=lambda p: int(p.stem[6:]))
    texts = [text for f in files for text in load(f)]
    manifest = frozen(folder, "inventory", trial=Q65B)
    if len(set(texts)) != len(texts) or digest("\n".join(texts)) != manifest["inputs"]:
        raise ValueError("Q65b source order")
    return embeddings(folder, "source", texts)


def inputs(folder, weights, *, guarded=False, trial=DEFAULT):
    if lock(weights) != load(HISTORY / "fit.json"):
        raise ValueError("Q63 controls changed")
    data, src = panel_stream(folder) if trial == Q65B else stream(folder, "source")
    spans, sub = stream(folder, "span")
    audit = frozen(folder, "inventory", guarded, trial=trial)
    design = frozen(folder, "design", guarded, trial=trial)
    if (
        digest("\n".join(data)) != audit["inputs"]
        or digest("\n".join(spans)) != design["span_inputs"]
        or sha(folder / "cuts.json") != design["cuts"]
        or sha(folder / "panel.json") != audit["panel"]
        or set(data) & set(spans)
    ):
        raise ValueError("Q65 input drift")
    return data | spans, src | sub


def propose(folder, weights, *, guarded=False, trial=DEFAULT):
    data, receipts = inputs(folder, weights, guarded=guarded, trial=trial)
    g = Generator(weights)
    gen = AllVerbs(g)
    options = {}
    charts = set()
    for text, x in data.items():
        original, v = ssm_codec.unpack(ssm_codec.pack(text, x))
        if original != text or v.tobytes() != x.tobytes():
            raise ValueError("lossless codec failure")
        m = menu(gen, v)
        if m:
            if len(m) != 29 or m[:9] != menu(g, v):
                raise ValueError("Q56 generator drift")
            f = parse(m[0])
            charts.update(chart(sorted((f["actor"], f["recipient"]))))
        options[digest(text)] = m
    captions = {s for m in options.values() for s in m}
    keys = sorted(captions | charts, key=digest)
    ids = {s: j for j, s in enumerate(keys)}
    save(folder / "captions.json", keys)
    save(folder / "menu.json", {k: [ids[x] for x in m] for k, m in options.items()})
    batches(folder, "keys", keys)
    save(
        folder / "lists.json",
        {
            "source": digest(json.dumps(receipts, sort_keys=True))
            if trial in C_TRIALS
            else receipts,
            "observations": len(options),
            "codec": len(data),
            "chart": len(charts),
            "options": len(captions),
            "empty": sum(not m for m in options.values()),
            "menu": sha(folder / "menu.json"),
            "captions": sha(folder / "captions.json"),
            "q64": sha(ROOT.parent / "q64/router.json"),
            "q64b": sha(weights / "q64b-sign.json"),
        },
    )


def readers(weights, file, *, guarded=False, trial=DEFAULT):
    if guarded:
        from q65_guarded import Guarded as Reader
    else:
        from q65_reader import Reader

    old = Router(weights)
    current = Reader(weights, file)
    additional = []
    if trial in B_TRIALS:
        from q65b_reader import Reader as NewReader

        additional.extend([NewReader(weights, file)] * 2)
    if trial in C_TRIALS:
        if trial == FINAL:
            from q65c_final_reader import Reader as Selective
        else:
            from q65c_reader import Reader as Selective

        additional.extend([Selective(weights, file)] * 2)
    if trial in (*D_TRIALS, Q65E):
        if trial in (D_VALIDATE, Q65E):
            from q65d_dual_reader import Reader as Joint
        elif trial in (D_CONFIRM, D_RECOVERY):
            from q65d_confirm_reader import Reader as Joint
        else:
            from q65d_reader import Reader as Joint

        additional.extend([Joint(weights, file)] * 2)
    if trial == Q65E:
        from q65e_reader import Reader as Candidate

        additional.extend([Candidate(weights, file)] * 2)
    return dict(
        zip(
            trial.arms,
            (
                old.original,
                old.original,
                old.wide.matched(),
                old.wide,
                old,
                SignRouter(weights),
                current,
                current,
                *additional,
            ),
            strict=True,
        )
    )


def choose(folder, weights, *, guarded=False, trial=DEFAULT):
    source, receipts = inputs(folder, weights, guarded=guarded, trial=trial)
    meta = frozen(folder, "lists", guarded, trial=trial)
    keys, hashes = stream(folder, "keys")
    menus = frozen(folder, "menu", guarded, trial=trial)
    captions = frozen(folder, "captions", guarded, trial=trial)
    model = folder / "q65.npz"
    if (
        list(keys) != captions
        or (
            digest(json.dumps(receipts, sort_keys=True))
            if trial in C_TRIALS
            else receipts
        )
        != meta["source"]
        or sha(model) != sha(ROOT / "q65.npz")
        or meta["q64b"] != sha(weights / "q64b-sign.json")
        or meta["q64"] != sha(ROOT.parent / "q64/router.json")
    ):
        raise ValueError("model, order or inputs drift")
    controls = readers(weights, model, guarded=guarded, trial=trial)
    picks = {}
    selected = set()
    extra = set()
    for text, x in source.items():
        k = digest(text)
        m = menus[k]
        picks[k] = []
        if not m:
            continue
        opts = [{"text": captions[j], "frame": parse(captions[j])} for j in m]
        v = np.stack([keys[o["text"]] for o in opts])
        for arm, reader in controls.items():
            n = 9 if arm in trial.narrow else 29
            proposal = {"route": "event", "options": opts[:n]}
            pick = ssm._pick(x, proposal, v[:n], reader)
            picks[k].append(pick["index"])
            if arm in trial.returns:
                selected.add(pick["caption"])
                extra.update(passive(pick["frame"]))
    save(folder / "picks.json", picks)
    cuts = load(folder / "cuts.json")
    for text in source:
        k = digest(text)
        if k in cuts:
            for mention in accepted(cuts[k]["trace"]):
                sub = digest(carrier(text, *mention["span"]))
                f = mention["frame"]
                if any(parse(captions[j]) == f for j in menus[sub]):
                    extra.update(passive(f))
    gen = AllVerbs(Generator(weights))
    for t in sorted(selected):
        extra.update(menu(gen, keys[t]))
    need = sorted(extra - set(keys), key=digest)
    batches(folder, "extra", need)
    save(
        folder / "choices.json",
        {
            "arms": list(trial.arms),
            **(
                {
                    "variant": trial.target,
                    "fit": sha(trial.root / "fit.json"),
                    "code": sha(
                        Path(__file__).with_name(
                            "q65c_final_reader.py"
                            if trial == FINAL
                            else "q65d_dual_reader.py"
                            if trial == D_VALIDATE
                            else "q65d_confirm_reader.py"
                            if trial in (D_CONFIRM, D_RECOVERY)
                            else trial.target + "_reader.py"
                        )
                    ),
                }
                if trial in B_TRIALS
                else {}
            ),
            **({"variant": "guarded"} if guarded else {}),
            "picks": sha(folder / "picks.json"),
            "model": sha(model),
            "keys": hashes,
            "extra": len(need),
            "extra_digest": digest("\n".join(need)),
            "selected": len(selected),
            "lists": sha(folder / "lists.json"),
        },
    )


if __name__ == "__main__":
    import sys

    import torch

    torch.set_num_threads(1)
    {"propose": propose, "choose": choose}[sys.argv[1]](*map(Path, sys.argv[2:]))
