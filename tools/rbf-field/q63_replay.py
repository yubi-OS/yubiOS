"""Q63 offline replay. No Cloudflare account or network access required."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import q63_delivery as delivery
import q63_order as order
from q53_data import HERE, load
from q55_data import batches
from q55_freeze import digest
from q62_reference import references
from q63_diagnostics import examine
from q63_identity import evaluate as identity
from q63_panel import ROOT, prepare
from q63_run import frozen, propose, refit, select
from q63_score import evaluate


def checks(folder, names):
    for name in names.split():
        frozen(folder, name)


def compare(name, result):
    if result != load(ROOT / (name + ".json")):
        raise ValueError(name + " mismatch")


def public():
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        prepare(folder)
        checks(folder, "panel audit")
        order.prepare(folder)
        checks(folder, "order")
    compare("development", identity(HERE / "q62_links.json"))
    compare("identity", identity(delivery.LINKS))
    scores, counts = evaluate()
    compare("results", scores)
    compare("recount", counts)
    compare("order-results", order.evaluate())
    compare("diagnostics", examine())
    compare("delivery", delivery.metrics(ROOT))
    print("Q63 public replay passed")


def private(raw):
    weights = raw / "weights"
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        for f in (raw / "vectors").glob("*.f32"):
            (folder / f.name).symlink_to(f.resolve(strict=True))
        batches(folder, "train", sorted((r["text"] for r in references()), key=digest))
        refit(folder, weights)
        prepare(folder)
        propose(folder, weights)
        checks(folder, "menu captions lists")
        select(folder, weights)
        checks(folder, "picks selected choices")
        delivery.spans(folder)
        delivery.keysets(folder, weights)
        checks(folder, "supplement")
        delivery.deliver(folder, weights)
        checks(folder, "received")
        order.prepare(folder)
        order.select(folder, weights)
        checks(folder, "order-picks")
    print("Q63 numerical replay passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    public()
    if args.private:
        private(args.private)
