"""Q40 constrained Q39D/E reader. A caller must verify claims upstream."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
from string import Formatter

import numpy as np
import torch
import torch.nn.functional as F

import condition as c
from reciprocal import direction

DATA = c.ROOT / "grounded"


def fingerprint(vector):
    v = np.asarray(vector, dtype="<f4")
    if v.shape != (1024,) or not np.isfinite(v).all() or not v.any():
        raise ValueError("expected one finite nonzero float32 vector")
    return hashlib.sha256(v.tobytes()).hexdigest()


def expand(concepts, templates):
    if (
        not isinstance(concepts, list)
        or not 1 <= len(concepts) <= 16
        or not all(isinstance(s, str) and 0 < len(s.strip()) <= 160 for s in concepts)
    ):
        raise ValueError("invalid concept list")
    if not isinstance(templates, list) or len(templates) != 2:
        raise ValueError("need two templates")
    lines = []
    for t in templates:
        if not isinstance(t, str) or len(t) > 512:
            raise ValueError("invalid template")
        keys = []
        for _, key, spec, conv in Formatter().parse(t):
            if key is not None:
                if spec or conv:
                    raise ValueError("format operators forbidden")
                keys.append(key)
        if sorted(keys) != sorted(map(str, range(len(concepts)))):
            raise ValueError("copy each indexed concept once")
        line = t.format(*concepts)
        if len(c.words(line)) >= c.LIMIT:
            raise ValueError("clause too long")
        lines.append(line)
    if lines[0] == lines[1]:
        raise ValueError("identical alternatives")
    return lines


def amount(value):
    if type(value) not in (int, str) or not re.fullmatch(
        r"[0-9]{1,40}(?:[./][0-9]{1,40})?", str(value)
    ):
        raise ValueError("use a positive integer, decimal string or fraction string")
    try:
        n = Fraction(value)
    except ZeroDivisionError as exc:
        raise ValueError("zero denominator") from exc
    if n <= 0:
        raise ValueError("nonpositive amount")
    return n


def comparisons(a, b):
    # Direction follows reciprocal.direction, positive means B exceeds A.
    sign = int(b > a) - int(b < a)
    hi, lo = ("B", "A") if sign > 0 else ("A", "B")
    clauses = (
        [f"{hi} is larger than {lo}.", f"{lo} is less than {hi}."]
        if sign
        else ["A is the same as B.", "B is the same as A."]
    )
    lines = [f"A equals {a}. B equals {b}. {s}" for s in clauses]
    if any(direction(s) != sign for s in lines):
        raise RuntimeError("serialization changed the comparison")
    return lines


class Grounded:
    def __init__(self, arm):
        if arm not in ("D", "E"):
            raise ValueError("choose D or E")
        self.reader = c.Reader(c.ARCHIVE, arm)
        self.ids = {t: i for i, t in enumerate(self.reader.frame.vocab)}
        self.arm = arm

    def memory(self, concepts):
        tokens = sorted({w for s in concepts for w in c.words(s) if w.isalnum()})
        return [w for w in tokens if w in self.ids], [
            w for w in tokens if w not in self.ids
        ]

    @torch.inference_mode()
    def scores(self, vectors, lines, concepts):
        """Exhaustively score licensed paths. Return matrix [input, candidate]."""
        r = self.reader
        x = r.frame.encode(vectors, True)
        known, _ = self.memory(concepts)
        ev = (
            torch.tensor([[self.ids[w] for w in known]]).expand(len(x), -1)
            if known
            else None
        )
        scores = []
        for line in lines:
            seq = [1] + [self.ids.get(w, 3) for w in c.words(line)] + [2]
            ids = torch.tensor([seq]).expand(len(x), -1)
            tgt = ids[:, 1:]
            logits, _ = r.model(x, ids[:, :-1], evidence=ev)

            def likelihood(z):
                return z.log_softmax(2).gather(2, tgt.unsqueeze(2)).squeeze(2)

            score = likelihood(logits)
            if r.verifier is not None:
                # All finite paths reach C. D breaks no ties and cannot prune the truth.
                logits, ctx = r.verifier(x, ids[:, :-1], evidence=ev)
                support = F.logsigmoid(r.verifier.content(ctx)).gather(1, tgt)
                score = likelihood(logits) + 0.2 * support.masked_fill(tgt.eq(2), 0)
            scores.append(score.mean(1).numpy().astype(float))
        y = np.column_stack(scores)
        if not np.isfinite(y).all():
            raise ValueError("invalid model score")
        return y

    def respond(self, vector, evidence):
        digest = fingerprint(vector)
        if not evidence:
            return dict(status="abstain", reason="missing evidence")
        if (
            not isinstance(evidence, dict)
            or evidence.get("vector_sha256") != digest
            or not isinstance(evidence.get("source"), str)
            or not evidence["source"].strip()
        ):
            raise ValueError("unbound evidence or missing source")
        keys = evidence.keys() - {"source", "vector_sha256"}
        if keys == {"a", "b"}:
            a, b = map(amount, (evidence["a"], evidence["b"]))
            lines = comparisons(a, b)
            concepts = [str(a), str(b)]
            status = "derived"
        elif keys in ({"concepts", "templates"}, {"concepts", "templates", "verified"}):
            concepts = evidence["concepts"]
            lines = expand(concepts, evidence["templates"])
            k = evidence.get("verified")
            if k is None:
                return dict(status="abstain", reason="relationship unverified")
            if type(k) != int or k not in (0, 1):
                raise ValueError("require exactly one verified relation")
            lines = [lines[k]]
            status = "supplied"
        else:
            raise ValueError("ambiguous or incomplete evidence")
        rank = self.scores([vector], lines, concepts)[0]
        known, missing = self.memory(concepts)
        return dict(
            status=status,
            arm=self.arm,
            source=evidence["source"],
            vector_sha256=digest,
            text=lines[int(rank.argmax())],
            scores=rank.tolist(),
            memory=known,
            unseen=missing,
        )


def unique(pairs):
    d = dict(pairs)
    if len(pairs) != len(d):
        raise ValueError("duplicate evidence key")
    return d


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=["D", "E"])
    p.add_argument("request", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    try:
        q = json.loads(args.request.read_text(), object_pairs_hook=unique)
        if (
            not isinstance(q, dict)
            or "vector" not in q
            or q.keys() - {"vector", "evidence"}
        ):
            raise ValueError("expected vector and optional evidence")
        print(
            json.dumps(
                Grounded(args.arm).respond(q["vector"], q.get("evidence")), indent=2
            )
        )
    except (TypeError, ValueError, OverflowError) as exc:
        p.error(str(exc))
