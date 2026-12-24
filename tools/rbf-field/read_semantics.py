"""Offline reader. Trusted source claims and model proposals remain visibly separate."""

import argparse, json
from pathlib import Path
import numpy as np
from semantic_packet import pack, unpack, ordered_heads
from verified_packet import read
from grounded import fingerprint
from ordered_train import digest
from vector_codec import decode


def read_input(blob):
    if blob[:4] == b"EV02":
        return unpack(blob)
    if blob[:4] == b"EV01":
        return read(blob)
    if blob[:4] == b"RBF1":
        x = decode(blob)
    else:
        x = np.frombuffer(blob, "<f4").reshape(1, -1)
    if x.shape != (1, 1024):
        raise ValueError("one 1024-D row required")
    fingerprint(x[0])
    return x[0], None, None


def result(blob, evidence=None, experimental=None):
    x, e, statement = read_input(blob)
    if evidence is not None:
        if e is not None:
            raise ValueError("one evidence source per packet")
        x, e, statement = unpack(pack(x, evidence))
    out = dict(
        vector_sha256=fingerprint(x),
        source=e["source"] if e else None,
        statement=statement,
        abstained=not statement,
    )
    if experimental and not statement:
        out["unverified_candidates"] = experimental(x)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("--evidence", type=Path)
    p.add_argument(
        "--experimental",
        type=Path,
        help="Path to the optional ordered reader checkpoint",
    )
    p.add_argument("--work", type=Path, default=Path("work"))
    a = p.parse_args()

    def suggest(x):
        from ordered_reader import proposals, restore
        from integration_data import get

        manifest = get("reconstruction/training.json")
        hashes = {
            r["checkpoint"] for r in manifest["training"].values() if "checkpoint" in r
        }
        if digest(a.experimental) not in hashes:
            raise ValueError("unrecognized adapter")
        for name, h in get("integration/inputs.json")["sha256"].items():
            if name.startswith("flan/") and digest(a.work / name) != h:
                raise ValueError("checkpoint dependency")
        return proposals(restore(a.work, a.experimental), x[None])[0]

    print(
        json.dumps(
            result(
                a.input.read_bytes(),
                json.loads(a.evidence.read_text()) if a.evidence else None,
                suggest if a.experimental else None,
            ),
            ensure_ascii=False,
        )
    )
