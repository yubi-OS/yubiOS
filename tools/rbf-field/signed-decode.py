"""Fit the native control or generate Q16 outputs with one full-width checkpoint."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import torch

from decoder import SEED, decode, experiment, export_profile
from reciprocal import CHECKPOINT, DATA, load_bank, save


def fit_native(checkpoint):
    width = DATA.parent / "width"
    receipt = json.loads((width / "archive-receipts.json").read_text())["arms"]["ambient"]
    with ZipFile(width / "bge-m3-bank.zip") as bank:
        rows = bank.read("rows.json")
        vectors = bank.read("vectors.f32")
    for name, data in [("rows_sha256", rows), ("bank_sha256", vectors)]:
        if hashlib.sha256(data).hexdigest() != receipt[name]:
            raise ValueError(f"training archive mismatch: {name}")
    rows = json.loads(rows)
    x = np.frombuffer(vectors, dtype="<f4").reshape(len(rows), 1024)
    experiment(x, rows, checkpoint, native=True, coordinates="ambient", token_limit=256, seed=SEED)


def generate(folder, checkpoint, arm):
    cases = json.loads((DATA / "input.json").read_text())
    texts = [row[k] for k in ("reference", "probe") for row in cases]
    load_bank(folder, "source", texts)
    digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    ck = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if arm == "powered" and digest != CHECKPOINT:
        raise ValueError("expected the published powered checkpoint")
    if arm == "native" and ck["power"] != 1.0:
        raise ValueError("expected native chart")
    if ck["coordinates"] != "ambient" or ck["token_limit"] != 256:
        raise ValueError("expected full-width checkpoint with 256-token budget")
    x = np.fromfile(folder / "source.f32", dtype="<f4").reshape(-1, 1024)[len(cases):]
    rows = []
    for case, vector in zip(cases, x, strict=True):
        profile = export_profile(checkpoint, vector)
        rows.append(dict(a=case["a"], b=case["b"], direct=decode(checkpoint, vector)["direct"],
                         profile=decode(checkpoint, profile, profile=True)["direct"]))
    save(folder / f"{arm}-generations.json", rows)
    save(folder / f"{arm}-model.json", dict(sha256=digest, power=ck["power"], seed=SEED,
         training_references=404, coordinates=1024, token_limit=256, inference_torch=str(torch.__version__),
         numpy=np.__version__, source_sha256=hashlib.sha256((folder / "source.f32").read_bytes()).hexdigest()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["fit-native", "native", "powered"])
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--folder", type=Path, default=DATA / "signed")
    args = parser.parse_args()
    if args.mode == "fit-native":
        fit_native(args.checkpoint)
    else:
        generate(args.folder, args.checkpoint, args.mode)
