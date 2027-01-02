"""Run the local classifier and passage adapter on all 180 fresh claims."""

import argparse
import json
from pathlib import Path

import numpy as np
from ssm_evidence import models, read
from ssm_infer import process


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--case",
        type=int,
        choices=range(1, 181),
        metavar="1-180",
        help="Inspect a single observation",
    )
    args = ap.parse_args()
    folder = Path(__file__).resolve().parent
    data = json.loads((folder / "trial.json").read_text())
    with np.load(folder / "trial.npz", allow_pickle=False) as stored:
        vectors = dict(zip(data["texts"], stored["bank"], strict=True))

    def embed(rows):
        return np.stack([vectors[x] for x in rows])

    w, a = models(folder)
    old = new = answered = right = included = 0
    for i, row in enumerate(data["cases"], 1):
        if args.case and i != args.case:
            continue
        request = {"claim": row["claim"], "passage": row["passage"]}
        first = process(request, w, embed)["candidates"][0]
        second = read(request, w, a, embed)
        truth = row["label"]
        if args.case:
            print("Passage  ", row["passage"])
            print("Claim    ", row["claim"])
            print("Base prediction  ", first["prediction"])
            print(
                "Adapted scores   ",
                {k: round(v, 3) for k, v in second["scores"].items()},
            )
            print("Possible labels  ", ", ".join(second["candidates"]) or "none")
            print("Adapted decision ", second["decision"])
            print("Reference label  ", truth)
            return
        old += first["prediction"] == truth
        new += max(second["scores"], key=second["scores"].get) == truth
        answered += second["decision"] != "abstain"
        right += second["decision"] == truth
        included += truth in second["candidates"]
    n = len(data["cases"])
    print(
        f"Given the assigned passage, base and adapted top scores matched {old}/{n} and {new}/{n} labels."
    )
    print(f"Candidate sets included the reference label {included}/{n} times.")
    print(
        f"Single answers were correct on {right}/{answered}. The model withheld {n - answered} decisions."
    )
    if [old, new, answered, right, included] != data["expected"]:
        raise ValueError("Mismatch with recorded decisions")


if __name__ == "__main__":
    main()
