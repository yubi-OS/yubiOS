"""Validate a local SSM Q48 archive and replay the pipeline in isolation."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from q48_data import D, digest, save, rows, prose
from q48_lock import lock
from q48_model import load
from q48_freeze import freeze
from q48_audit import analyze
from q48_checks import check
from q48_pairs import pairs
from q48_information import metrics


def extract(archive, root, pud):
    protocol = load(D/"protocol.json")
    plan = load(D/"plan.json")
    files = {k+".f32": v for k, v in plan["inputs"].items()}
    files.update({"group/"+k: v for k, v in protocol["references"].items()})
    with ZipFile(archive) as z:
        if sorted(z.namelist()) != sorted(files):
            raise ValueError("unexpected input set")
        for name, h in files.items():
            if z.getinfo(name).file_size > 2**20:
                raise ValueError("oversize matrix")
            dst = root/name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(z.read(name))
            if digest(dst) != h:
                raise ValueError("input drift "+name)
    for i in range(54):
        path = root/f"{i}.json"
        save(path, rows(i))
        assert digest(path) == protocol["textHashes"][str(i)]
    save(root/"prose.json", [s for _, *r in prose(pud) for s in r])
    assert digest(root/"prose.json") == protocol["textHashes"]["prose"]
    save(root/"texts.json", protocol["textHashes"])
    assert lock(root) == protocol


def replay(archive, pud):
    with TemporaryDirectory() as d:
        root = Path(d)
        out = root/"out"
        extract(archive, root, pud)
        freeze(root, out)
        save(out/"results.json", analyze(out))
        save(out/"checks.json", check(out))
        save(out/"pairs.json", pairs(root, out))
        save(out/"information.json", metrics(root, out))
        for name in ("model", "plan", "paid", "back", "results", "checks", "information", "pairs"):
            f = name+".json"
            if digest(out/f) != digest(D/f):
                raise ValueError("replay mismatch "+name)
            print("verified", f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("pud", type=Path)
    args = parser.parse_args()
    replay(args.archive, args.pud)
