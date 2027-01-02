"""OMN-274. Replay generation from a fixed local BGE-M3 feature cache."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import Generator, parse
from q66c_scenarios import NOVEL, UNLISTED
from q66d_lexical import Evidence, pack, unpack
from q66d_residual import LEX, ROWS, TRIAL, readback
from q66d_span_study import literal, receive

BASE = TRIAL.parents[1] / "followup/lexical"
REV = "5617a9f61b028005a4858fdac845db406aefb181"
VOCAB = {
    "names": sorted(set(PEOPLE) | set(NOVEL)),
    "items": sorted(ITEMS),
    "numbers": sorted(map(str, NUMBERS)),
    "positive": sorted(set(LEX.values()) | set(UNLISTED)),
    "negative": sorted(LEX),
    "marker": ["not"],
}
MODES = ("weighted", "positive", "all", "ordered", "full")
F = ("actor", "recipient", "verb", "count", "item", "negative")


def read(path):
    return json.loads(path.read_bytes())


def observations():
    texts = read(TRIAL / "reports.json") + read(TRIAL / "open.json")
    return [texts[i] for i in ROWS]


def sentence(f):
    return "{} {}{} {} {} to {}.".format(
        f["actor"],
        "did not " if f["negative"] else "",
        f["verb"],
        f["count"],
        f["item"],
        f["recipient"],
    )


def clause(text):
    """Bounded source control. Preserve inflection instead of guessing a lemma."""
    raw = text.removeprefix("According to the register, ")
    match = re.fullmatch(
        r"([A-Z][a-z]+) (did not )?([a-z]+) ([0-9]+) ([a-z]+) to ([A-Z][a-z]+)\.?", raw
    )
    if not match:
        return None
    a, neg, v, n, item, b = match.groups()
    if a == b:
        return None
    return dict(zip(F, (a, b, v, int(n), item, bool(neg)), strict=True))


def candidates(tokens, mode, vocab, pieces):
    """No query string, labels or per-query menu. Only the ordered arms use positions."""
    if mode not in MODES:
        raise ValueError("unknown arm")
    if mode in ("ordered", "full"):
        text = "".join(pieces[str(k)] for k, w in tokens if w > 0 or mode == "full")
        f = clause(text.replace("▁", " ").strip())
        return [f] if f else []
    weights = {}
    for k, w in tokens:
        if w > 0 or mode == "all":
            weights[k] = max(weights.get(k, 0), w if mode == "weighted" else 1)

    def top(field, count=1):
        scores = []
        for word in VOCAB[field]:
            ids = vocab[word]
            score = sum(weights.get(k, 0) for k in ids) / len(ids) ** 0.5
            if score > 0:
                scores.append((-score, word))
        return [word for _, word in sorted(scores)[:count]]

    negative = bool(top("marker"))
    names, verbs = top("names", 2), top("negative" if negative else "positive")
    amounts, items = top("numbers"), top("items")
    if len(names) != 2 or not (verbs and amounts and items):
        return []
    f = dict(
        zip(
            F,
            (names[0], names[1], verbs[0], int(amounts[0]), items[0], negative),
            strict=True,
        )
    )
    return [f, {**f, "actor": names[1], "recipient": names[0]}]


def unit(rows):
    x = np.asarray(rows, dtype=np.float64)
    if x.shape[-1] != 1024 or not np.isfinite(x).all():
        raise ValueError("CLS")
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    if np.any(n == 0):
        raise ValueError("zero CLS")
    return x / n


def select(text, mode, bank, recorded):
    """The cache key models the encoder call. Scoring sees only the resulting features."""
    x, terms = bank[text]
    opts = candidates(terms, mode, recorded["vocab"], recorded["pieces"])
    if not opts:
        return None, [], []
    keys = [sentence(f) for f in opts]
    sims = unit([bank[t][0] for t in keys]) @ unit(x)
    return opts[int(np.argmax(sims))], keys, np.round(sims - sims.max(), 10).tolist()


def acquire(model_dir, output, texts=None):
    """Optional regeneration. Downloading, installing or executing hub code is unnecessary."""
    import torch
    from followup_lexical_model import FILES
    from transformers import AutoTokenizer, XLMRobertaConfig, XLMRobertaModel

    output.mkdir(parents=True, exist_ok=False)
    for name, expected in FILES.items():
        with (model_dir / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(name)
    torch.set_num_threads(1)
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    config = XLMRobertaConfig.from_pretrained(model_dir, local_files_only=True)
    model = XLMRobertaModel(config).eval()
    state = torch.load(
        model_dir / "pytorch_model.bin",
        map_location="cpu",
        mmap=True,
        weights_only=True,
    )
    model.load_state_dict(state, strict=True, assign=True)
    head = torch.nn.Linear(1024, 1).eval()
    head.load_state_dict(
        torch.load(
            model_dir / "sparse_linear.pt", map_location="cpu", weights_only=True
        )
    )
    vocab = {
        word: sorted(set(tokenizer.encode(word, add_special_tokens=False)))
        for word in sorted({v for s in VOCAB.values() for v in s})
    }
    pieces, bank, batches = {}, {}, []
    record = {"model": REV, "vocab": vocab, "pieces": pieces, "batches": batches}
    specials = set(tokenizer.all_special_ids)

    @torch.inference_mode()
    def encode(texts):
        missing = sorted(set(texts) - bank.keys())
        batches.append(len(missing))
        for start in range(0, len(missing), 16):
            rows = missing[start : start + 16]
            inp = tokenizer(rows, padding=True, return_tensors="pt")
            hidden = model(**inp).last_hidden_state
            values = torch.relu(head(hidden)).squeeze(-1)
            for text, ids, vals, vector in zip(
                rows,
                inp.input_ids.tolist(),
                values.tolist(),
                hidden[:, 0].numpy(),
                strict=True,
            ):
                terms = []
                for k, w in zip(ids, vals, strict=True):
                    if k not in specials:
                        pieces[str(k)] = tokenizer.convert_ids_to_tokens(k)
                        terms.append([k, w])
                bank[text] = (vector.copy(), terms)
        print("new BGE-M3 rows", len(missing), flush=True)

    inputs = observations() if texts is None else texts
    for _ in range(2):
        encode(inputs)
        offers = [
            sentence(f)
            for x in inputs
            for m in MODES
            for f in candidates(bank[x][1], m, vocab, pieces)
        ]
        encode(offers)
        inputs = sorted(
            {
                sentence(f)
                for x in inputs
                for m in MODES
                if (f := select(x, m, bank, record)[0])
            }
        )
    # Store raw hidden CLS rows, token IDs and sparse activations. Only model
    # outputs are published. CPU replay needs no model downloads or HF token.
    ordered = list(bank)
    record["rows"] = [[s, bank[s][1]] for s in ordered]
    (output / "cache.json").write_text(
        json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    data = np.array([bank[s][0] for s in ordered], dtype="<f4")
    for i in range(0, len(data), 320):
        data[i : i + 320].tofile(output / f"cls-{i // 320:02d}.f32")


def inputs(folder):
    recorded = read(folder / "cache.json")
    rows = recorded["rows"]
    vectors = np.concatenate(
        [np.fromfile(p, "<f4") for p in sorted(folder.glob("cls-*.f32"))]
    ).reshape(len(rows), 1024)
    if recorded["model"] != REV or sum(recorded["batches"]) != len(rows):
        raise ValueError("invalid encoder record")
    bank = {}
    for (text, terms), vector in zip(rows, vectors, strict=True):
        if (
            text in bank
            or not terms
            or any(w < 0 or not np.isfinite(w) for k, w in terms)
        ):
            raise ValueError("invalid lexical cache")
        evidence = Evidence(
            "BAAI/bge-m3/" + REV,
            "xlmr/" + REV,
            tuple((k, w) for k, w in terms if w > 0),
        )
        src, vector2, lex = unpack(pack(text, vector, lexical=evidence))
        if src != text or vector.tobytes() != vector2.tobytes() or lex != evidence:
            raise ValueError("SSM1 lexical round trip")
        # Retain zero-weight positions only for the all-token controls.
        bank[text] = (vector2, terms)
    return bank, recorded


def closed(gen, vector):
    f = parse(readback(gen, vector))
    if f and not f["negative"]:
        f["verb"] = PAST[f["verb"]]
    return f


def infer(bank, recorded, texts=None):
    gen = Generator(TRIAL.parents[1] / "weights")
    trace = []
    for text in observations() if texts is None else texts:
        source = clause(text)
        typed = receive(literal({**source, "day": None})) if source else None
        if typed:
            typed.pop("day")
        decisions = {"typed": {"choice": source, "expanded": typed}}
        for mode in MODES:
            direct, opts, ds = select(text, mode, bank, recorded)
            back, again, db = None, [], []
            original = None
            if direct:
                key = sentence(direct)
                original = closed(gen, bank[key][0])
                back, again, db = select(key, mode, bank, recorded)
            decisions[mode] = {
                "choice": direct,
                "offers": opts,
                "delta": ds,
                "closed": original,
                "expanded": back,
                "return_offers": again,
                "return_delta": db,
            }
        trace.append(decisions)
    return trace


def truth():
    rows = read(TRIAL / "reports-gold.json") + read(TRIAL / "open-gold.json")
    for i in ROWS:
        r = rows[i]
        f = r["fact"].copy()
        if not f["negative"]:
            f["verb"] = r.get("action") or PAST[f["verb"]]
        yield r["kind"], f


def errors(f, gold, prefix):
    if not f:
        return {prefix + "missing": 1}
    a, b = gold["actor"], gold["recipient"]
    x, y = f["actor"], f["recipient"]
    return {
        prefix + "reversed": int((x, y) == (b, a)),
        prefix + "substituted_names": int({x, y} != {a, b}),
        prefix + "wrong_predicate": int(f["verb"] != gold["verb"]),
        prefix + "wrong_sign": int(f["negative"] != gold["negative"]),
        prefix + "wrong_amount_or_item": int(
            (f["count"], f["item"]) != (gold["count"], gold["item"])
        ),
    }


def recount(trace, labels=None):
    summary = {}
    for (kind, gold), choices in zip(
        truth() if labels is None else labels, trace, strict=True
    ):
        for group in ["total", kind]:
            panel = summary.setdefault(group, {})
            for mode, row in choices.items():
                bucket = panel.setdefault(mode, Counter())
                direct = row["choice"] == gold
                s = sentence(gold)
                bucket.update(
                    n=1,
                    direct=int(direct),
                    offered=int(
                        s in row.get("offers", []) if mode != "typed" else direct
                    ),
                    slots=len(row.get("offers", [])),
                    readback_slots=len(row.get("return_offers", [])),
                    out_of_native=int(
                        gold["actor"] not in PEOPLE
                        or gold["recipient"] not in PEOPLE
                        or gold["verb"]
                        not in (PAST if gold["negative"] else PAST.values())
                    ),
                )
                bucket.update(errors(row["choice"], gold, "direct_"))
                for receiver in ("expanded", "closed"):
                    if receiver not in row:
                        continue
                    back = row[receiver]
                    bucket.update(
                        {
                            receiver + "_faithful": int(direct and back == gold),
                            receiver + "_accidental": int(not direct and back == gold),
                            receiver + "_stable_wrong": int(
                                not direct
                                and back is not None
                                and back == row["choice"]
                            ),
                            receiver + "_loss": int(direct and back != gold),
                        }
                    )
                    bucket.update(errors(back, gold, receiver + "_"))
                if mode != "typed":
                    for ref in ("positive", "all", "weighted"):
                        previous = (
                            choices[ref]["choice"] == gold
                            and choices[ref]["expanded"] == gold
                        )
                        final = direct and row["expanded"] == gold
                        bucket.update(
                            {
                                ref + "_repairs": int(final and not previous),
                                ref + "_harms": int(previous and not final),
                            }
                        )
    return summary


def verify(write=False):
    bank, recorded = inputs(BASE / "inputs")
    trace = infer(bank, recorded)
    scores = recount(trace)
    for file, data in [("choices.json", trace), ("scores.json", scores)]:
        p = BASE / file
        if write:
            with p.open("x") as out:
                json.dump(data, out, sort_keys=True, separators=(",", ":"))
                out.write("\n")
        if read(p) != data:
            raise ValueError(file)
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--acquire", type=Path, metavar="MODEL_DIR")
    action.add_argument("--write", action="store_true")
    parser.add_argument("--output", type=Path, default=BASE / "inputs")
    args = parser.parse_args()
    if args.acquire:
        acquire(args.acquire, args.output)
    else:
        for name, c in verify(args.write)["total"].items():
            print(
                name,
                c["offered"],
                c["direct"],
                c.get("closed_faithful", "n/a"),
                c["expanded_faithful"],
            )
