"""Q58 opt-in source index and conditional verifier, independent of decoder weights.

The index reads all source sentences. Its key deliberately drops roles, amount,
polarity, site and shift. A budget covers citation checks after indexing, not
discovery cost. A day is unambiguous in this grammar. Keep *all* bindings
of a selected day, including unlicensed locations and conflicting accounts.
"""

import json

from q58_ledger import _sentence, read, relation, verify


def _key(parsed):
    day, _, _, *body = parsed[2][0]
    return (day, *body)


def _stop(reason):
    return {"prediction": "defer", "reason": reason, "certificate": None, "indices": []}


class SourceIndex:
    def __init__(self, lines):
        self.lines = tuple(lines)
        self.buckets = {}
        self.error = None
        for i, line in enumerate(self.lines):
            entry = _sentence(line)
            if entry is None:
                self.error = f"unsupported record {i}"
                break
            self.buckets.setdefault(_key(entry), []).append((i, entry[0]))

    def answer(
        self,
        query,
        *,
        candidates=None,
        available=None,
        budget=256,
        policy="conditional",
    ):
        """candidates[i] is the ordered list of proposed captions for source i.
        Use a singleton to check the selected caption only. Omission of candidates
        requests source-only reasoning. available restricts fact citations. Never
        convert a missing list, partial acquisition or rejected caption to silence.
        """
        if self.error:
            return _stop(self.error)
        target = _sentence(query)
        if not target or target[0] != "fact" or len(target[2]) != 1:
            return _stop("invalid query")
        bucket = self.buckets.get(_key(target), [])
        records = [i for i, kind in bucket if kind == "fact"]
        if available is not None and not set(records).issubset(available):
            return _stop("incomplete citations")
        frames = None
        chosen = []
        if candidates is not None:
            from q55b_generate import parse

            frames = []
            for i in records:
                match = None
                for j, caption in enumerate(candidates.get(i, ())):
                    frame = parse(caption)
                    if frame is not None and verify(self.lines[i], frame)["matched"]:
                        match = frame
                        chosen.append(j)
                        break
                if match is None:
                    return _stop("unverified premise")
                frames.append(match)
        indices = [i for i, _ in bucket]
        result = read(
            [self.lines[i] for i in indices], query, policy, budget, proposals=frames
        )
        return dict(result, indices=indices, records=records, chosen=chosen)

    def replay(self, query, answer, **kwargs):
        """Repeat retrieval too, including index positions and candidate choices."""
        if not isinstance(answer, dict) or not answer.get("certificate"):
            return False
        fresh = self.answer(query, **kwargs)
        return json.dumps(fresh, sort_keys=True) == json.dumps(answer, sort_keys=True)


def source_verdict(lines, query, **kwargs):
    return SourceIndex(lines).answer(query, **kwargs)


def pair_status(answer):
    """Two cited fact mentions are required. No relationship label is supplied."""
    if len(answer.get("records", ())) != 2:
        return "defer"
    return relation(answer, 0, 1)
