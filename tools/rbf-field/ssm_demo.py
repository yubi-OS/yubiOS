"""Offline demonstration. Run beside reader.npz and the supplied sample files."""

import json
from pathlib import Path

import numpy as np
from q52_model import Reader
from ssm_cli import NearestReader, run


def demo(folder, tag, reader, experimental=False):
    if not experimental:
        reader = NearestReader(reader)
    policy = "experimental" if experimental else "default"
    with np.load(folder / (tag + ".npz"), allow_pickle=False) as f:
        bank, x, y = f["bank"], f["vectors"], f["returns"]
    sample = json.loads((folder / (tag + ".json")).read_text())
    events = sample["events"]
    queue = reader.acquire(x, bank, 8, sample["fallback"])
    assert queue["checks"] == sample["checks" if experimental else "nearestChecks"]
    assert list(queue["slots"]) == sample["slots" if experimental else "nearestSlots"]
    print(
        f"\n{tag.upper()}   ·   {policy}   |   {len(x)} observations   |   {len(queue['checks'])} checks"
    )
    print(
        "The statements below come from the source simulator. The reader sees only vectors."
    )
    delivered = 0
    verified = 0
    for j in queue["checks"]:
        proposal = reader.propose(x[j], bank)
        slot = proposal["slot"]
        assert slot == queue["slots"][j]
        print(f"\n{j + 1:02d}   {sample['queries'][j]}")
        print(
            f"     {proposal['reader']}   |   slot {slot}   |   score {proposal['confidence']:.3f}"
        )
        request = {
            "events": events,
            "bank": bank,
            "vector": x[j],
            "evidence": sample["evidence"][j],
        }
        got = run("verify", request, reader)
        if got["status"] != "verified":
            print("     Withheld   |   " + got["status"])
            continue
        verified += 1
        assert sample["texts"][slot] == got["text"]
        # A distinct inference call on the cached Cloudflare return.
        read = run(
            "readback", {"events": events, "bank": bank, "vector": y[slot]}, reader
        )
        ok = read["slot"] == slot
        delivered += int(ok)
        print(
            "     "
            + got["text"]
            + "   |   "
            + ("preserved" if ok else "readback mismatch")
        )
    print(
        f"\nVerified {verified}   |   Correct after readback {delivered} of 6 eligible"
    )
    return verified, delivered


def main():
    folder = Path(__file__).resolve().parent
    reader = Reader(folder / "reader.npz")
    print("Small Semantic Model   /   Q52   /   historical experiment")
    for name in ["primary", "replication"]:
        demo(folder, name, reader)
        demo(folder, name, reader, True)


if __name__ == "__main__":
    main()
