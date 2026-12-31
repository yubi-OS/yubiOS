"""Q66b development diagnostic. Test the Q66 generator without scoring a new reader."""

import argparse
import re

from pathlib import Path

from q53_data import load, save, sha

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
OLD = DATA / "q66"
ROOT = DATA / "q66b"


def edits():
    """Reuse the dated Q66 frames. A matched edit changes just one slot at a time."""
    for i, (s, row) in enumerate(
        zip(load(OLD / "sources.json"), load(OLD / "gold.json"), strict=True)
    ):
        if row["group"] not in ("dated", "also", "not"):
            continue
        day = row["day"]
        f = row["fact"]
        n = f["count"]
        stamp = " on " + day
        token = rf"\b{n}(?= {re.escape(f['item'])}\b)"
        if s.count(stamp) != 1 or len(re.findall(token, s)) != 1:
            raise ValueError("cannot isolate the two fields")
        yield i, "original", s, f, int(day[-2:])
        yield i, "day24", s.replace(day, "2026-11-24"), f, 24
        if row["group"] == "dated":
            yield i, "removed", s.replace(stamp, ""), f, None
            for count in (3, 7):
                for d in (4, 9, 24):
                    changed = re.sub(token, str(count), s).replace(
                        day, f"2026-11-{d:02d}"
                    )
                    yield i, f"c{count}d{d}", changed, dict(f, count=count), d


def requests():
    return list(dict.fromkeys(s for _, _, s, _, _ in edits()))


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("folder", type=Path)
    args = a.parse_args()
    save(args.folder / "dayprobe.json", requests())
    print(len(list(edits())), len(requests()))
