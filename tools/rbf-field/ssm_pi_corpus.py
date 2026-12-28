"""pi_phi section 3 on registered reports and two matched S14 receipts.

The counterfactual exchanges only the two sender slots used by the renderer.
Scores count every report, including repeats. No model is fitted on these rows.
"""

import math
import re
from collections import Counter
from itertools import pairwise

import numpy as np
import ssm_information as info
from q53_data import load, sha
from ssm_cross_evidence import emitted, strip
from ssm_cross_language import infer
from ssm_cross_panel import ROOT, panel


def _tokens(text):
    # The same within-report tokenization as the archived Q63 controls.
    return re.findall(r"[a-z]+|[0-9]+", text.lower())


def _coverage(lines, train):
    tokens = Counter(w for t in lines for w in _tokens(t))
    return {
        "unseen_types": len(tokens.keys() - train),
        "unseen_tokens": sum(n for w, n in tokens.items() if w not in train),
    }


def _check(summary):
    # Integral bounds for the tail of sum i^-2. The observed rank law is finite.
    n = summary["types"]
    context = summary["context"]
    if not (
        1 / (n + 1) < summary["basel_gap"] < 1 / n
        and summary["mandelbrot"]["cross_bits"] <= summary["zipf"]["cross_bits"]
        and math.isclose(
            summary["perplexity"], summary["perplexity_nats"], rel_tol=1e-12
        )
        and math.isclose(context["mi_bits"], context["mean_pmi_bits"], abs_tol=1e-12)
        and context["unigram_residual"] < 1e-12
        and context["adjusted_residual"] < 1e-12
    ):
        raise ValueError("corpus identity")


def _split(rows, model, train):
    original, positive, reverse = [], [], []
    permutation = {}
    table = np.zeros((2, 2), dtype=int)
    for r in rows:
        observed = strip(r)
        names = [name.lower() for name in observed["people"]]
        permutation.update(zip(names, reversed(names), strict=True))
        sender = infer(observed, model)["actor"]
        original.extend(observed["lines"])
        positive.extend(emitted(observed, sender)["lines"])
        reverse.extend(emitted(observed, [1 - a for a in sender])["lines"])
        for pred, gold in zip(sender, r["facts"], strict=True):
            table[gold[0], pred] += 1
    if any(permutation[b] != a for a, b in permutation.items()):
        raise ValueError("inconsistent registry")
    # Check an exact conjugacy of the token sequences, stronger than a
    # coincidence of two MI estimates. Also compare counts in the original labels.
    pairs = Counter()
    swapped = Counter()
    for t, u in zip(positive, reverse, strict=True):
        first, second = _tokens(t), _tokens(u)
        if (
            first == second
            or Counter(first) != Counter(second)
            or [permutation.get(w, w) for w in first] != second
        ):
            raise ValueError("expected sender-only receipt exchange")
        pairs.update(pairwise(first))
        swapped.update(pairwise(second))
    corpora = {}
    for name, lines in (
        ("source", original),
        ("receipt", positive),
        ("reverse", reverse),
    ):
        stats = info.corpus(lines)
        _check(stats)
        stats.update(_coverage(lines, train))
        corpora[name] = stats
    p, q = corpora["receipt"], corpora["reverse"]
    for k in (
        "tokens",
        "types",
        "entropy_bits",
        "perplexity",
        "zipf",
        "mandelbrot",
        "heaps",
        "basel_gap",
    ):
        if p[k] != q[k]:
            raise ValueError("rank, entropy or growth changed under a token bijection")
    if abs(p["context"]["mi_bits"] - q["context"]["mi_bits"]) > 1e-12:
        raise ValueError("context MI changed under a token bijection")
    return {
        "texts": corpora,
        "reports": len(original),
        "changed_receipts": len(positive),
        "unchanged_token_bags": len(positive),
        "same_receipt_multiset": Counter(positive) == Counter(reverse),
        "pair_count_moved": (pairs - swapped).total(),
        "sender_table": table.tolist(),
        "correct": int(np.trace(table)),
        "reverse_correct": int(np.trace(table[:, ::-1])),
        "sender_bits": info.information(table),
        "reverse_sender_bits": info.information(table[:, ::-1]),
    }


def run():
    rows = list(panel())
    if (
        rows != load(ROOT / "panels.json")
        or sha(ROOT / "fit.json") != load(ROOT / "capture.json")["hash"]
    ):
        raise ValueError("changed source panel or fit")
    model = load(ROOT / "fit.json")["source"]
    train = {
        w for r in rows if r["split"] == "train" for t in r["lines"] for w in _tokens(t)
    }
    return {
        "train_source_types": len(train),
        "splits": {
            s: _split([r for r in rows if r["split"] == s], model, train)
            for s in ("primary", "replica", "prose")
        },
    }
