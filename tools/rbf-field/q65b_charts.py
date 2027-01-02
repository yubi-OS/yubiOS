"""Observe signed geometry on complete historical charts. No test label enters selection."""

import numpy as np
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import parse
from q64_delivery import stages
from q64_run import chart
from q65_run import Q65B, panel_stream
from q65_score import groups
from q65b_feedback import archive


def required(folder):
    texts, menus, _ = archive(folder)
    offered = {}
    refs = {}
    for r in load(folder / "panel.json"):
        k = digest(r["text"])
        if not menus[k]:
            continue
        f = parse(texts[menus[k][0]])
        offered[k] = f
        pair = tuple(sorted([f["actor"], f["recipient"]]))
        refs[k] = tuple(chart(pair))
    return offered, refs


def run(folder):
    offered, refs = required(folder)
    texts = load(folder / "charts.json")
    raw = folder / "charts.f32"
    data, _ = panel_stream(folder)
    keys = dict(zip(texts, np.fromfile(raw, "<f4").reshape(-1, 1024), strict=True))
    needed = {t for bank in refs.values() for t in bank}
    if not set(keys) <= needed or len(keys) != len(texts):
        raise ValueError("unexpected chart key")
    rows = load(folder / "panel.json")
    keep = {k for k, bank in refs.items() if all(t in keys for t in bank)}
    options = {
        digest(t): {"offered": [offered[digest(t)]] if digest(t) in keep else []}
        for t in data
    }
    result = stages(
        rows, data, keys, options, group_fn=lambda rows: groups(rows, trial=Q65B)
    )
    result.update(
        rows_with_menu=len(offered),
        rows_with_chart=len(keep),
        needed=len(needed),
        available=len(keys),
        texts=sha(folder / "charts.json"),
        vectors=sha(raw),
    )
    save(folder / "charts-check.json", result)
    return result
