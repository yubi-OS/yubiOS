"""Insert exactly one adverb in each transfer from the Q62b placement comparison."""

from shutil import copyfile

from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q62_matched import DEST, generate
from q62_reference import ROOT, core, references


def generate_modified():
    for row in generate():
        before = core(row["gold"], row["style"], "")
        after = core(row["gold"], row["style"], "actually")
        if row["text"].count(before) != 1 or after.replace("actually ", "") != before:
            raise ValueError("not a one-word intervention")
        yield dict(row, text=row["text"].replace(before, after))


def prepare(parent, folder):
    rows = list(generate_modified())
    texts = sorted({r["text"] for r in rows}, key=digest)
    previous = {r["text"] for r in references()}
    for name in ("q61", "q61/modifier", "q62", "q62/placement"):
        previous.update(r["text"] for r in load(ROOT.parent / name / "panel.json"))
    if len(texts) != 2560 or set(texts) & previous:
        raise ValueError("nonfresh reports")
    save(folder / "panel.json", rows)
    batches(folder, "placed", texts)
    copyfile(parent / "q62-presence.npy", folder / "q62-presence.npy")
    lock = load(DEST / "freeze.json")
    if sha(folder / "q62-presence.npy") != lock["gate"]:
        raise ValueError("changed model")
    receipt = {
        "panel": sha(folder / "panel.json"),
        "gate": lock["gate"],
        "parent": sha(DEST / "freeze.json"),
        "keys": digest("\n".join(texts)),
        "edit": "actually",
    }
    save(folder / "freeze.json", receipt)
    return receipt
