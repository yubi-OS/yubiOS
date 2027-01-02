"""Experimental, opt-in SSM1 lexical extension. Original packet bytes stay intact.

Lexical evidence is sensitive, source-derived metadata. Never publish packets.
Neither the outer checksum nor an asserted model name verifies the source.
"""

import hashlib
import math
import re
import struct
from collections import Counter
from typing import NamedTuple

import ssm_codec as legacy

VERSION = 1
MAX_TERMS = 4096
MAX_NAME = 128
HEADER = struct.Struct("<4sBBIHHI")
TERM = struct.Struct("<If")
MAX_PACKET = (
    HEADER.size + legacy.MAX_PACKET + 2 * MAX_NAME + MAX_TERMS * TERM.size + legacy.TAG
)
NAME = re.compile(r"[a-zA-Z0-9@][a-zA-Z0-9_.:/@+-]{0,127}")


class Evidence(NamedTuple):
    model: str
    tokenizer: str
    terms: tuple[tuple[int, float], ...]


def _name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError("invalid lexical producer or tokenizer identity")
    return value.encode("ascii")


def _terms(terms):
    if not isinstance(terms, tuple) or len(terms) > MAX_TERMS:
        raise ValueError("expected bounded tuple of token occurrences")
    out = bytearray()
    for pair in terms:
        if not isinstance(pair, tuple) or len(pair) != 2:
            raise ValueError("malformed token occurrence")
        index, weight = pair
        if type(index) is not int or not 0 <= index < 2**32:
            raise ValueError("invalid token identifier")
        if (
            type(weight) is not float
            or not math.isfinite(weight)
            or not 0 < weight <= 3.4028234663852886e38
        ):
            raise ValueError("expected positive finite float32 weight")
        packed = TERM.pack(index, weight)
        if TERM.unpack(packed)[1] != weight:
            raise ValueError("weight must be binary32-exact")
        out.extend(packed)
    return out


def pack(text, vector, compact=False, *, lexical=None):
    """With missing evidence, emit the exact legacy frame. Empty is distinct."""
    if lexical is None:
        return legacy.pack(text, vector, compact)
    if not isinstance(lexical, Evidence):
        raise TypeError("expected lexical evidence")
    model = _name(lexical.model)
    tokenizer = _name(lexical.tokenizer)
    terms = _terms(lexical.terms)
    frame = legacy.pack(text, vector, compact)
    head = HEADER.pack(
        legacy.MAGIC,
        2 + compact,
        VERSION,
        len(frame),
        len(model),
        len(tokenizer),
        len(lexical.terms),
    )
    body = head + frame + model + tokenizer + terms
    return body + hashlib.sha256(body).digest()


def unpack(packet):
    """Read SSM1, SSM1 lexical v1, or legacy single-row RBF1 (raw or armored)."""
    if isinstance(packet, str):
        return None, legacy.unarmor(packet), None
    if not isinstance(packet, bytes) or not 5 <= len(packet) <= MAX_PACKET:
        raise ValueError("invalid packet size")
    if packet.startswith(b"RBF1"):
        return None, legacy._exact(packet), None
    if packet[:4] != legacy.MAGIC:
        raise ValueError("unrecognized packet")
    if packet[4] < 2:
        return (*legacy.unpack(packet), None)
    if len(packet) < HEADER.size + legacy.TAG:
        raise ValueError("truncated extension")
    _, mode, version, n, m, t, k = HEADER.unpack_from(packet)
    start = HEADER.size
    end = start + n
    if (
        mode not in (2, 3)
        or version != VERSION
        or not legacy.HEADER.size + legacy.TAG <= n <= legacy.MAX_PACKET
        or not (1 <= m <= MAX_NAME and 1 <= t <= MAX_NAME)
        or k > MAX_TERMS
        or end + m + t + k * TERM.size + legacy.TAG != len(packet)
    ):
        raise ValueError("invalid extension header")
    body, tag = packet[: -legacy.TAG], packet[-legacy.TAG :]
    if hashlib.sha256(body).digest() != tag or packet[start + 4] != mode - 2:
        raise ValueError("damaged or inconsistent extension")
    model = body[end : end + m].decode("ascii")
    tokenizer = body[end + m : end + m + t].decode("ascii")
    _name(model)
    _name(tokenizer)
    terms = tuple(TERM.iter_unpack(body[end + m + t :]))
    _terms(terms)
    return (*legacy.unpack(body[start:end]), Evidence(model, tokenizer, terms))


def proxy(text):
    """Local ASCII word occurrences. Never interpret as learned BGE sparse output."""
    tokens = re.findall(rb"[a-z0-9]+", text.encode("utf-8").lower())
    if len(tokens) > MAX_TERMS:
        raise ValueError("proxy token limit exceeded")
    freq = Counter(tokens)
    ids = {
        word: int.from_bytes(hashlib.sha256(word).digest()[:4], "little")
        for word in freq
    }
    if len(set(ids.values())) != len(ids):
        raise ValueError("token identifier collision")
    weights = {
        w: legacy.PEAK.unpack(legacy.PEAK.pack(1 / math.sqrt(n * len(tokens))))[0]
        for w, n in freq.items()
    }
    return Evidence(
        "local/sqrt-tf-v1",
        "ascii-alnum-lower-sha256le32-v1",
        tuple((ids[w], weights[w]) for w in tokens),
    )


def similarity(left, right):
    """Cosine on summed occurrences. Missing and empty never imply dissimilarity."""
    if left is None or right is None:
        return None
    if left[:2] != right[:2]:
        raise ValueError("incompatible lexical identities")
    if not left.terms or not right.terms:
        return None

    def aggregate(evidence):
        totals = Counter()
        for k, w in evidence.terms:
            totals[k] += w
        return totals

    a, b = aggregate(left), aggregate(right)
    norm = math.hypot(*a.values()) * math.hypot(*b.values())
    return math.fsum(v * b[k] for k, v in a.items()) / norm
