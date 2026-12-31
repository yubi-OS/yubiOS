"""Prepare the three distinct menu variants. No pilot labels enter generation."""

import argparse
from pathlib import Path

import ssm_codec
import torch
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs, checked
from q64_run import menu
from q66_switch import matrix
from q66b_alternative import alternate
from q66b_quantity import Dated, previous
from q66c_panel import ROOT, B


def sealed(work, tag):
    hashes = {
        l.split()[1]: l.split()[0]
        for l in (B / "numerical.sha256").read_text().splitlines()
    }
    for ext in (".json", ".f32"):
        if sha(work / (tag + ext)) != hashes[tag + ext]:
            raise ValueError("Q66b input drift " + tag)


def add(bank, folder, tag):
    texts = load(folder / (tag + ".json"))
    for s, x in zip(texts, matrix(folder / (tag + ".f32"), len(texts)), strict=True):
        bank.setdefault(s, x)


def cache(primary, original, b):
    bank = previous(primary, original)
    for tag in ("keys", "extras", "feedback", "diagnostics"):
        sealed(b, tag)
        add(bank, b, tag)
    return bank


def replace(m, n):
    if not m:
        return []
    if parse(m[0])["count"] == n:
        return m
    out = [alternate(s, n) for s in m]
    checked([{"text": s, "frame": parse(s)} for s in out])
    return out


def prepare(work, primary, original, b, weights):
    torch.set_num_threads(1)
    bank = cache(primary, original, b)
    base = Generator(weights)
    gen = AllVerbs(base)
    dated = Dated()
    offers = []
    keys = set()
    if sha(work / "queries.json") != sha(ROOT / "queries.json"):
        raise ValueError("order")
    for i, (t, row) in enumerate(
        zip(load(work / "queries.json"), matrix(work / "queries.f32", 640), strict=True)
    ):
        source, y = ssm_codec.unpack(ssm_codec.pack(t, row))
        if source != t or y.tobytes() != row.tobytes():
            raise ValueError("codec drift")
        if i % 20 >= 16:
            continue
        m = menu(gen, y)
        if m and (len(m) != 29 or m[:9] != menu(base, y)):
            raise ValueError("prefix change")
        q = dated.read(y)
        group = [m, replace(m, q["count"][0]), replace(m, q["count_plain"][0])]
        keys.update(t for seq in group for t in seq)
        offers.append(group)
    save(work / "menus.json", offers)
    save(work / "keys.json", sorted(keys - bank.keys(), key=digest))
    print("menus, keys, new", len(offers), len(keys), len(keys - bank.keys()))


def args():
    p = argparse.ArgumentParser(description=__doc__)
    for s in ("work", "primary", "original", "b", "weights"):
        p.add_argument(s, type=Path)
    return p


if __name__ == "__main__":
    prepare(**vars(args().parse_args()))
