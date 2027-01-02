"""OMN-250 historical Q65e comparator. Offline, no fit or prior vector cache.

Run with WEIGHTS DIRECTORY. After each new sorted text request, provide an
aligned little-endian float32 BGE-M3 file of the same stem. Rerun with
--verify to recompute the entire trace without writing anything.
"""

import argparse
from pathlib import Path

import numpy as np
import torch
from q53_data import save, sha
from q55_generate import ROUTES, evidence
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs
from q64_run import menu
from q66_switch import matrix
from q66_transport import codec
from q66c_run import choose
from ssm import _selector
from ssm_partitions import read, require


def check_or_write(path, value, verify):
    if verify or path.exists():
        require(read(path) == value, "control drift: " + path.name)
    else:
        save(path, value)


def acquire(directory, stem, menus, bank, verify):
    texts = sorted({s for m in menus for s in m} - bank.keys())
    target = directory / (stem + ".json")
    vectors = directory / (stem + ".f32")
    require(target.exists() or not vectors.exists(), "unbound " + stem + " vectors")
    check_or_write(target, texts, verify)
    if texts and not vectors.exists() and not verify:
        print(stem, len(texts))
        return False
    bank.update(zip(texts, matrix(vectors, len(texts)), strict=True))
    return True


def candidates(generator, row):
    # Same event route as Q55b. A non-event is a miss in this task so
    # avoid generating the unrelated prose or caption fallback.
    base = generator.generator
    route = ROUTES[int(evidence(row, base.router).argmax())]
    if route != "event":
        return []
    offers = menu(generator, row)
    require(
        len(set(offers)) == len(offers) == 29 and offers[:9] == menu(base, row),
        "Q65e menu mismatch",
    )
    return offers


def select(reader, row, options, bank):
    if not options:
        return None
    j, values = choose(row, options, reader, bank)
    require(np.isfinite(values).all(), "nonfinite cosines")
    return {
        "options": options,
        "index": int(j),
        "cosines": values.tolist(),
        "offsets": (values - values[j]).tolist(),
    }


def caption(choice):
    return choice["options"][choice["index"]] if choice else None


def run(weights, directory, verify=False):
    torch.set_num_threads(1)
    manifest = read(
        Path(__file__).resolve().parents[2]
        / "papers/data/rbf-field/weights/manifest.json"
    )
    for filename in ("event.npz", "roles.npz", "direction.npz"):
        require(sha(weights / filename) == manifest[filename]["sha256"], filename)
    texts = read(directory / "queries.json")
    require(
        isinstance(texts, list)
        and texts
        and all(isinstance(s, str) and s.strip() for s in texts),
        "invalid query stream",
    )
    rows = matrix(directory / "queries.f32", len(texts))
    bank = {}
    for s, x in zip(texts, rows, strict=True):
        require(np.array_equal(bank.setdefault(s, x), x), "conflicting query keys")
    generator = AllVerbs(Generator(weights))
    reader = _selector("q65e", weights)
    menus = [candidates(generator, x) for x in rows]
    if not acquire(directory, "keys", menus, bank, verify):
        return
    first = [select(reader, x, m, bank) for x, m in zip(rows, menus, strict=True)]
    selected = sorted({caption(c) for c in first if c})
    back = {s: candidates(generator, bank[s]) for s in selected}
    if not acquire(directory, "feedback", back.values(), bank, verify):
        return
    returned = {s: select(reader, bank[s], back[s], bank) for s in selected}
    results = []
    for s, x, direct in zip(texts, rows, first, strict=True):
        final = returned[caption(direct)] if direct else None
        results.append(
            {
                "first": parse(caption(direct)),
                "returned": parse(caption(final)),
                "forward": direct,
                "feedback": final,
                "codec": codec([s], x[None, :]),
            }
        )
    check_or_write(directory / "control.json", results, verify)
    print("control", len(results), "routed", sum(map(bool, first)))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    run(args.weights, args.directory, args.verify)
