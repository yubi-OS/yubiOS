"""Frozen mention-order replication. Run to emit the ordered Cloudflare text batches."""
import hashlib
import json
from itertools import product
from pathlib import Path
from random import Random
import sys

OUT = Path(__file__).resolve().parents[2] / 'papers/data/rbf-field/order'
VERBS = """advised applauded appointed approached blamed challenged congratulated
consulted convinced corrected dazzled dismissed escorted endangered admired
enticed honored impressed invited joined thanked mentored nominated opposed
summoned persuaded photographed promoted punished recognized recruited reminded
selected represented saluted sponsored""".split()
OPENINGS = ("During the festival, ", "The organizer confirms that ")
PANELS = ("relative", "pseudocleft")


def names():
    people = [x+y for x, y in product(
        "Ari Brin Cyra Delo Evi Feli Goro Hela Ino Juna Kivo Leni Mero Nalu Orvi Pira Quo Rena Sori Tavi".split(),
        "ban cek dim fey gon han jor kim lar mun noy pov ral sen tos vek wyl xan yoz zul".split())]
    Random(480726).shuffle(people)
    assert len(set(people)) == 400
    return people


def sentence(panel, a, b, v, opening, passive, last):
    if panel == "relative":
        if passive:
            phrase = (f"{b} was the one who was {v} by {a}" if last else
                      f"{a} was the one by whom {b} was {v}")
        else:
            phrase = (f"{b} was the one whom {a} {v}" if last else
                      f"{a} was the one who {v} {b}")
    elif panel == "pseudocleft":
        if passive:
            phrase = (f"the person by whom {b} was {v} was {a}" if last else
                      f"the person {v} by {a} was {b}")
        else:
            phrase = (f"the person who {v} {b} was {a}" if last else
                      f"the person whom {a} {v} was {b}")
    else:
        raise ValueError(panel)
    assert (phrase.index(a) > phrase.index(b)) == bool(last)
    return OPENINGS[opening]+phrase+"."


def rows(i):
    pool = names()[10*i:10*i+10]
    for panel, event, rev, op, voice, last in product(PANELS, range(5), *([range(2)]*4)):
        a, b = pool[2*event:2*event+2]
        if rev:
            a, b = b, a
        yield sentence(panel, a, b, VERBS[i], op, voice, last)


def payload(i):
    return json.dumps(list(rows(i)), separators=(',', ':')).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


if __name__ == '__main__':
    from q48_data import FAMILIES, names as old_names, rows as old_rows
    assert len(set(VERBS)) == len(VERBS) == 36
    assert not set(VERBS).intersection(' '.join(FAMILIES).replace('|', ' ').split())
    assert not set(names()).intersection(old_names())
    fresh = {s for i in range(36) for s in rows(i)}
    assert len(fresh) == 5760
    assert fresh.isdisjoint(s for i in range(54) for s in old_rows(i))
    dest = Path(sys.argv[1])
    dest.mkdir(exist_ok=True, parents=True)
    for i in range(36):
        (dest/f'{i}.json').write_bytes(payload(i))
    print('5,760 unique rows, disjoint from Q48 names, predicates and sentences')
