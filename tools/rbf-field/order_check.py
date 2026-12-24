"""Independent mention-order check. Parse text without the generator or factorial indices."""
import json
from math import fsum, isclose, sqrt
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile

# Each rule gives the construction, the voice and the index of the actor in mention order.
RULES = {
    'X was the one who V X': ('relative', 'active', 0),
    'X was the one whom X V': ('relative', 'active', 1),
    'X was the one by whom X was V': ('relative', 'passive', 0),
    'X was the one who was V by X': ('relative', 'passive', 1),
    'the person whom X V was X': ('pseudocleft', 'active', 0),
    'the person who V X was X': ('pseudocleft', 'active', 1),
    'the person V by X was X': ('pseudocleft', 'passive', 0),
    'the person by whom X was V was X': ('pseudocleft', 'passive', 1),
}


def parse(text):
    opening, clause = re.fullmatch(r'(During the festival, |The organizer confirms that )(.+)\.', text).groups()
    people = re.findall(r'\b[A-Z][a-z]+\b', clause)
    assert len(set(people)) == len(people) == 2
    action, = re.findall(r'\b[a-z]+ed\b', clause)
    skeleton = re.sub(r'\b[A-Z][a-z]+\b', 'X', clause).replace(action, 'V')
    kind, voice, last = RULES[skeleton]
    pair = tuple(sorted(people))
    return (kind, action, pair, opening, voice), (last, pair.index(people[last]))


def dot(a, b):
    return fsum(u*v for u, v in zip(a, b, strict=True))


def check(path):
    by_kind = {}
    with ZipFile(path) as archive:
        for fname in sorted(n for n in archive.namelist() if n.endswith('.json')):
            vectors = struct.iter_unpack('<1024f', archive.read(fname[:-5]+'.f32'))
            groups = {}
            for sentence, row in zip(json.loads(archive.read(fname)), vectors, strict=True):
                key, cell = parse(sentence)
                cells = groups.setdefault(key, {})
                assert cell not in cells
                length = sqrt(dot(row, row))
                cells[cell] = [v/length for v in row]
            assert len(groups) == 40
            for (kind, *_), cells in groups.items():
                # Orient each contrast by alphabetical actor identity. Work in the
                # Gram matrix of the four rows, without subtracting embeddings.
                a, b, c, d = [cells[i, j] for i in (0, 1) for j in (0, 1)]
                cross = dot(a, c)+dot(b, d)-dot(a, d)-dot(b, c)
                total = 2-dot(a, b)-dot(c, d)
                by_kind.setdefault(kind, []).append((cross, total))
    target = json.loads((Path(__file__).resolve().parents[2] /
                         'papers/data/rbf-field/order/results.json').read_text())
    assert set(by_kind) == {'relative', 'pseudocleft'}
    for kind, data in by_kind.items():
        ref = target[kind]['mention']
        neg = sum(c < 0 for c, _ in data)
        share = (1-fsum(c for c, _ in data)/fsum(t for _, t in data))/2
        assert len(data) == ref['n'] == 720 and neg == ref['negative']
        assert isclose(share, ref['oddShare'], abs_tol=1e-12, rel_tol=0)
        print(kind, neg, len(data), share)


if __name__ == '__main__':
    check(sys.argv[1])
