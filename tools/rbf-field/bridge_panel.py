"""Held-out generation, independent of protected rendering and gold scoring."""

import argparse, hashlib, importlib, json
from pathlib import Path
import numpy as np
import torch
from integration_data import c, get, save, unit
from subword_bridge import Corrector, improve
from paired_training import tokens
from external_readers import records
from grounded import expand
from review_bank import record
from vector_codec import encode, decode

f1 = importlib.import_module("decoder-ablation").token_f1


def panel(root):
    rows, x, _, test = c.bank()
    by_name = {rows[i]["term"]: i for i in test}
    cards = get("grounded/cards.json")
    ids = [by_name[t["term"]] for t in cards]
    word = np.fromfile(root / "word.f32", "<f4").reshape(68, 1024)[-24:]
    role = np.fromfile(root / "external.f32", "<f4").reshape(-1, 1024)[:12]
    return np.vstack([x[test[:12]], x[ids], word, role])


def gold(root):
    rows, _, _, test = c.bank()
    lookup = {rows[i]["term"]: rows[i]["text"] for i in test}
    y = [rows[i]["text"] for i in test[:12]]
    y += [lookup[t["term"]] for t in get("grounded/cards.json")]
    y += json.loads((root / "word.json").read_text())[-24:]
    return y + [r[0] for r in records(root / "ewt")]


def chosen(dest, x, n):
    prev = [None] * len(x)
    for i in range(n):
        choices = json.loads((dest / f"beams{i}.json").read_text())
        seq = json.loads((dest / f"return{i}.json").read_text())
        y = np.fromfile(dest / f"return{i}.f32", "<f4").reshape(-1, 1024)
        bank = dict(zip(seq, y, strict=True))
        prev = [
            improve(a, b, v, lambda ss: [bank[q] for q in ss])
            for a, b, v in zip(prev, choices, x, strict=True)
        ]
    return prev


@torch.inference_mode()
def generate(model, x, prev):
    drafts = []
    for i in range(0, len(x), 8):
        batch = x[i : i + 8]
        current = prev[i : i + len(batch)]
        # Empty beams use a fresh first-stage proposal for that row.
        if any(r is None for r in current) and not all(r is None for r in current):
            drafts.extend(model.beam(z, a) for z, a in zip(batch, current, strict=True))
            continue
        args = (
            model.memory(batch)
            if current[0] is None
            else model.memory(
                batch, np.stack([r[1] for r in current]), [r[0] for r in current]
            )
        )
        ids = model.lm.generate(
            **args,
            num_beams=4,
            num_return_sequences=4,
            max_new_tokens=40,
            no_repeat_ngram_size=3,
        )
        words = model.tok.batch_decode(ids, skip_special_tokens=True)
        drafts.extend(
            [
                [s.strip() for s in words[j : j + 4] if s.strip()]
                for j in range(0, len(words), 4)
            ]
        )
    return drafts


def score(root, dest, x):
    cards = get("grounded/cards.json")
    lines = gold(root)
    roles = records(root / "ewt")
    out = []
    for k in range(4):
        chosen_rows = chosen(dest, x, k + 1)
        text = [r[0] if r else "" for r in chosen_rows]
        value = [r[2] if r else None for r in chosen_rows]
        item = {}
        for label, a, b in [
            ("pilot", 0, 12),
            ("cards", 12, 36),
            ("wordnet", 36, 60),
            ("roles", 60, 72),
        ]:
            sims = [v for v in value[a:b] if v is not None]
            item[label] = dict(
                n=b - a,
                returned=len(sims),
                meanCosine=np.mean(sims) if sims else None,
                tokenF1=np.mean([f1(lines[i], text[i]) for i in range(a, b)]),
                exact=sum(lines[i] == text[i] for i in range(a, b)),
            )

        def contains(line, phrase):
            return (
                " " + " ".join(tokens(phrase)) + " "
                in " " + " ".join(tokens(line)) + " "
            )

        item["cards"].update(
            allSlots=sum(
                all(contains(line, s) for s in card["concepts"])
                for line, card in zip(text[12:36], cards, strict=True)
            ),
            clause=sum(
                contains(
                    line, expand(card["concepts"], card["templates"])[card["verified"]]
                )
                for line, card in zip(text[12:36], cards, strict=True)
            ),
        )
        item["roles"]["activeTriple"] = sum(
            contains(line, f"{a} {v} {b}")
            for line, (_, a, v, b, _) in zip(text[60:], roles, strict=True)
        )
        item["roles"]["inverted"] = sum(
            contains(line, f"{b} {v} {a}")
            for line, (_, a, v, b, _) in zip(text[60:], roles, strict=True)
        )
        if k:
            assert all(
                a is None or (b is not None and b >= a)
                for a, b in zip(out[-1]["cosine"], value, strict=True)
            )
        out.append(
            dict(
                groups=item,
                cosine=value,
                text=text,
                receipt=record(dest / f"return{k}.json", True),
            )
        )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("arm", choices=["base", "scaled"])
    p.add_argument("step", choices=["0", "1", "2", "3", "score"])
    a = p.parse_args()
    root = a.root
    dest = root / ("series-" + a.arm)
    dest.mkdir(exist_ok=True)
    ck = (root if a.arm == "base" else root / "scaled") / "bridge.pt"
    raw = panel(root)
    payload = encode(raw, "float")
    y = decode(payload)
    assert y.tobytes() == raw.tobytes()
    x = unit(y.astype(float))
    if a.step == "score":
        save(
            "panel-" + a.arm + ".json",
            dict(
                checkpoint=hashlib.sha256(ck.read_bytes()).hexdigest(),
                input=hashlib.sha256(raw.tobytes()).hexdigest(),
                stages=score(root, dest, x),
            ),
        )
    else:
        model = Corrector(root / "flan")
        model.bridge.load_state_dict(
            torch.load(ck, weights_only=True, map_location="cpu")
        )
        model.bridge.eval()
        choices = generate(model, x, chosen(dest, x, int(a.step)))
        (dest / f"beams{a.step}.json").write_text(json.dumps(choices))
        (dest / f"return{a.step}.json").write_text(
            json.dumps(list(dict.fromkeys(t for row in choices for t in row)))
        )
