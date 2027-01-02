"""OMN-275. Recompute decisions from one frozen observation at a time."""

import argparse
import gzip
import hashlib
import json
from functools import partial
from pathlib import Path
from tempfile import TemporaryFile
from zipfile import ZipFile

import numpy as np
import torch

import followup_expansion_paired as extra
from followup_expansion_plan import ROOT, gate
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator, parse
from q61_run import Frozen
from q63_predicate import AllVerbs
from q64_events import readback
from q64_run import menu, passive
from q65_run import DEFAULT, Q65E
from q65d_guard_audit import inputs
from q65e_reader import Reader
from q66_switch import matrix
from q66_transport import codec
from q66c_proposal_check import feedback
from q66c_run import choose
from q66d_restore import compact, read_inputs
from restore_inputs import assemble, kits

EXPAND = ("competition", "unsupported", "one_sided")
FIXTURES = {"queries.npz": ("queries",), "replies.npz": ("keys", "feedback")}
PANEL = ROOT / "panel.json"


def proposals(base, wide, x):
    menus = []
    for row in x:
        m = menu(wide, row)
        if m[:9] != menu(base, row) or (
            m and len(set(m)) != len(m) or len(m) not in (0, 29)
        ):
            raise ValueError("changed prefix or invalid menu")
        menus.append(m)
    return menus


def select_prefix(reader, row, texts, bank, *, rule=gate):
    if len(texts) != 9:
        raise ValueError("gate needs exactly nine offers")
    opts = [{"frame": parse(t), "text": t} for t in texts]
    keys = np.stack([bank[t] for t in texts])
    n = reader.select(row, {"route": "event", "options": opts}, keys)
    reason = rule(reader, row, n, [o["frame"] for o in opts])
    return n["index"], reason


def paired(reader, x, texts, bank, prefix):
    if not texts:
        return None
    n, reason = prefix(reader, x, texts[:9], bank)
    w, scores = choose(x, texts, reader, bank)
    return {
        "menu": texts,
        "nine": n,
        "wide": w,
        "rule": reason,
        "differences": (scores - scores[w]).tolist(),
    }


def acquire(reader, x, texts, lookup, *, prefix=None):
    """Ask for the prefix first. Extension keys are paid only after the decision."""
    if not texts:
        return None, 0
    keys = lookup(texts[:9])
    n, reason = (prefix or select_prefix)(reader, x, texts[:9], keys)
    if reason not in EXPAND:
        return n, 9
    keys.update(lookup(texts[9:]))
    return choose(x, texts, reader, keys)[0], 29


def compare(reader, vectors, menus, bank, prefix):
    fixed = [
        paired(reader, x, m, bank, prefix) for x, m in zip(vectors, menus, strict=True)
    ]
    for x, m, rec in zip(vectors, menus, fixed, strict=True):
        calls = []

        def lookup(texts, calls=calls):
            calls.extend(texts)
            return {text: bank[text] for text in texts}

        choice, cost = acquire(reader, x, m, lookup, prefix=prefix)
        if rec is None:
            if choice is not None or cost or calls:
                raise ValueError("unrouted report used keys")
            continue
        wide = rec["rule"] in EXPAND
        if (
            choice != rec["wide" if wide else "nine"]
            or calls != m[:cost]
            or cost != (29 if wide else 9)
        ):
            raise ValueError("selective acquisition diverged from fixed scoring")
    return fixed


def missing(bank, menus):
    return sorted({t for m in menus for t in m} - bank.keys())


def collect(scratch, tag, texts, bundle):
    """Acquisition is external. Bind each stream to the exact ordered prompts."""
    path = scratch / (tag + ".json")
    if not path.exists():
        save(path, texts)
        print(tag, "prompts", len(texts))
        return False
    if load(path) != texts:
        raise ValueError("changed prompt list")
    values = matrix(scratch / (tag + ".f32"), len(texts))
    blob = compact(values.tobytes())
    bundle[tag] = np.frombuffer(blob, dtype="<f2").reshape(-1, 1024)
    return True


def checked(bundle, tag, texts, receipt):
    v = bundle[tag]
    if (
        v.dtype != "<f2"
        or v.shape != (len(texts), 1024)
        or not np.isfinite(v).all()
        or np.any(np.max(abs(v), axis=1) == 0)
    ):
        raise ValueError("invalid vector stream")
    x = v.astype("<f4")
    receipt[tag] = {
        "rows": len(texts),
        "order": digest("\n".join(texts)),
        "sha256": hashlib.sha256(x.tobytes()).hexdigest(),
    }
    return x


def archives(root):
    # Keep each new vector file below 1.5 MB without any lossy quantization.
    if root == extra.PAIRED:
        return {tag + ".npz": (tag,) for tag in ("queries", "keys", "feedback")}
    return FIXTURES


def streams(root=ROOT):
    bundle = {}
    for name, tags in archives(root).items():
        with np.load(root / name, allow_pickle=False) as vectors:
            if tuple(vectors.files) != tags:
                raise ValueError("unexpected stream")
            bundle.update(vectors)
    return bundle


def extend_bank(bank):
    """Reuse explicit caption text matches from checked Q66b–Q66d archives."""

    def add(read, tag):
        texts = json.loads(read(tag + ".json"))
        values = np.frombuffer(read(tag + ".f32"), dtype="<f4").reshape(-1, 1024)
        for t, v in zip(texts, values, strict=True):
            bank.setdefault(t, v)

    for label, parts, expected, _ in kits():
        if label in ("prior", "trial"):
            with TemporaryFile() as handle:
                assemble(parts, expected, handle)
                with ZipFile(handle) as z:
                    for tag in ("keys", "feedback"):
                        add(z.read, tag)
    data = read_inputs()
    for directory in ("d", "transfer"):
        for tag in ("keys", "feedback"):
            add(data.__getitem__, directory + "/" + tag)


def replay_development(reader, bank, prefix):
    """Apply the second rule to the first study, with its original input vectors."""
    original = json.loads(gzip.decompress((ROOT / "traces.json.gz").read_bytes()))
    data = streams()
    texts = [r["text"] for r in load(PANEL)]
    receipts = {}
    x = checked(data, "queries", texts, receipts)
    prior = dict(bank)
    for tag, names in original["prompts"].items():
        prior.update(zip(names, checked(data, tag, names, receipts), strict=True))
    if receipts != original["inputs"]:
        raise ValueError("first study inputs changed")
    menus = [r["menu"] if r else [] for r in original["orders"]]
    new = compare(reader, x, menus, prior, prefix)
    for old, r in zip(original["orders"], new, strict=True):
        if old and (r["nine"] != old["nine"] or r["wide"] != old["wide"]):
            raise ValueError("development finalists drifted")
    return dict(original, orders=new)


def run(args):
    torch.set_num_threads(1)
    root = extra.PAIRED if args.paired else ROOT
    prefix = partial(select_prefix, rule=extra.gate if args.paired else gate)
    expected = (
        "44e843183c19c4b7733db898bc476b6c6bc90a0e52eb85b7b20356eafc03de65"
        if args.paired
        else "11b5acf1d269af820c437bf79551a789fc77a5385959d833d75c1d11aad1654e"
    )
    if sha(root / "panel.json") != expected:
        raise ValueError("panel drift")
    texts = [r["text"] for r in load(root / "panel.json")]
    scratch = args.acquire
    bundle = {}
    if scratch:
        if not collect(scratch, "queries", texts, bundle):
            return
    else:
        bundle = streams(root)
    hashes = {}
    vectors = checked(bundle, "queries", texts, hashes)
    prior = inputs(args.primary, Q65E)
    _rows, _sources, ids, caps, keys, picks = prior
    bank = dict(zip(caps, keys, strict=True))
    back = feedback(args.primary, args.weights, ids, picks, caps, bank)
    if args.paired:
        extend_bank(bank)
    base = Generator(args.weights)
    wide = AllVerbs(base)
    reader = Reader(args.weights, DEFAULT.root / "q65.npz")
    menus = proposals(base, wide, vectors)
    needed = missing(bank, menus)
    if scratch and not collect(scratch, "keys", needed, bundle):
        return
    bank.update(zip(needed, checked(bundle, "keys", needed, hashes), strict=True))
    orders = compare(reader, vectors, menus, bank, prefix)
    winners = sorted(
        {r["menu"][r[arm]] for r in orders if r for arm in ("nine", "wide")}
    )
    returns = dict(
        zip(winners, proposals(base, wide, [bank[s] for s in winners]), strict=True)
    )
    required = missing(bank, [m + list(passive(parse(s))) for s, m in returns.items()])
    if scratch and not collect(scratch, "feedback", required, bundle):
        return
    bank.update(
        zip(required, checked(bundle, "feedback", required, hashes), strict=True)
    )
    if scratch:
        for name, tags in archives(root).items():
            np.savez_compressed(root / name, **{tag: bundle[tag] for tag in tags})
        return
    from followup_expansion_score import evaluate

    frozen = Frozen(bank)
    delivery = {}
    for s, m in returns.items():
        p = readback(parse(s), frozen)
        j, d = choose(bank[s], m, reader, bank) if m else (None, None)
        delivery[s] = {
            "menu": m,
            "pick": j,
            "sender": p["actor"],
            "margin": p["margin"],
            "differences": (d - d[j]).tolist() if m else [],
        }
    traces = {
        "inputs": hashes,
        "codec": codec(texts, vectors),
        "orders": orders,
        "delivery": delivery,
        "prompts": {"keys": needed, "feedback": required},
    }
    development = None
    if args.paired:
        # Verify the original rule on new data with its own paid lookups.
        baseline = compare(reader, vectors, menus, bank, select_prefix)
        for rec, old in zip(orders, baseline, strict=True):
            if (
                rec
                and (rec["rule"] if rec["rule"] != "one_sided" else "retain")
                != old["rule"]
            ):
                raise ValueError("unexpected change to original gate")
        development = replay_development(reader, bank, prefix)
    evaluate(args, reader, bank, prior, back, traces, prefix, root, development)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("primary", type=Path)
    p.add_argument("weights", type=Path)
    p.add_argument("--paired", action="store_true")
    actions = p.add_mutually_exclusive_group()
    actions.add_argument("--acquire", type=Path)
    actions.add_argument("--write", action="store_true")
    run(p.parse_args())
