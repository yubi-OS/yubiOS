"""Clean replay with pinned public input bytes and private Cloudflare vectors. No network."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import q53_audit
import q53_fit
import q53_follow
import q53_freeze
from q53_data import FILES, D, inventory, load, sha


def sources():
    # Content digests are enforced by q53_data.rows.
    paths = {
        n: f"brmson/dataset-sts/e1d3375f5b3bc24f21aa4e46f96eb379e9fc1081/data/sts/sick2014/SICK_{n[:-4]}.txt"
        for n in list(FILES)[:3]
    }
    paths["cb.csv"] = (
        "mcdm/CommitmentBank/14ea91f56e3575b011d28fca5c37a1f5e92769b7/CommitmentBank-items.csv"
    )
    paths["conj.tsv"] = (
        "swarnaHub/ConjNLI/10e0515c0d1777651b5084d9cca4664ead8162a4/data/NLI/conj_dev.tsv"
    )
    return {k: "https://raw.githubusercontent.com/" + v for k, v in paths.items()}


def replay(file):
    if not __debug__:
        raise RuntimeError("assertions required")
    with ZipFile(file) as z, TemporaryDirectory() as tmp:
        r = Path(tmp)

        def extract(name):
            assert (
                Path(name).name == name and z.getinfo(name).file_size < 8 * 1024 * 1024
            )
            (r / name).write_bytes(z.read(name))

        def check(name):
            assert sha(r / name) == sha(D / name), name
            assert (r / name).read_bytes() == z.read(name), name

        for name in FILES:
            extract(name)
        inv = inventory(r)
        check("inventory.json")
        for name in [*inv["batches"], "message", "anchor"]:
            extract(name + ".f32")
        print("Recreated inputs and checked source hashes.", flush=True)
        q53_fit.run(r)
        check("fit.json")
        q53_freeze.run(r)
        check("seal.json")
        q53_audit.run(r)
        check("results.json")
        for k in ("retrieved.json", "predictions.json"):
            assert (r / k).read_bytes() == z.read(k)
        print(
            "Matched six fits, all probabilities, labels, retrieval and readback.",
            flush=True,
        )
        for name in load(D / "followup-plan.json")["batches"]:
            extract(name + ".f32")
        q53_follow.freeze(r)
        check("followup-plan.json")
        check("followup-seal.json")
        q53_follow.score(r)
        check("followup-results.json")
        print("Matched adapter, fresh decisions, label sets and retrieval.", flush=True)


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
