"""Replay the seven workbook ladders without Excel or an embedding service."""
import argparse
import csv
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

from openpyxl import load_workbook


def number(value):
    # Workbook inputs are literals or single literal divisions.
    return Fraction(str(value).removeprefix("="))


def inspect(book):
    wb = load_workbook(book, read_only=True)
    cache = load_workbook(book, read_only=True, data_only=True)
    rows, approximations, sheet_counts = [], [], {}
    cached = 0
    for ws in wb:
        start = len(rows)
        for line, (cells, values) in enumerate(zip(ws.values, cache[ws.title].values, strict=True), 1):
            if all(v is None for v in cells):
                continue
            a, b = map(number, cells[:2])
            assert a > 0 and b > 0 and cells[2] is None
            formulas = [f"=A{line}*B{line}", f"=A{line}/B{line}", f"=B{line}/A{line}"]
            assert list(cells[3:6]) == formulas
            for expected, active in zip([a,b,a*b,a/b,b/a], [*values[:2],*values[3:6]], strict=True):
                if active is not None:
                    assert math.isclose(float(expected), active, rel_tol=1e-12)
                    cached += 1
            canonical = a.limit_denominator(10000)
            if a != canonical:
                assert math.isclose(float(a), float(canonical), rel_tol=1e-12)
                approximations.append(dict(cell=f"{ws.title}!A{line}",stored=str(a),intended=str(canonical),
                                           literal_ratio=str(b/a),absolute_ratio_error=float(abs(b/a-b/canonical))))
            a = canonical
            rows.append((ws.title, line, a, b))
        sheet_counts[ws.title] = len(rows)-start
    assert list(sheet_counts) == [f"Set {i}" for i in range(1,8)]
    wb.close()
    cache.close()
    return rows, approximations, sheet_counts, cached


def run(book, out):
    rows, rounded, counts, caches = inspect(book)
    ladders = {sheet: [(a,b) for s,_,a,b in rows if s==sheet] for sheet in counts}
    schedule_matches = [list(zip(*ladders[f"Set {i}"]))[1] == list(zip(*ladders[f"Set {i+3}"]))[1] for i in (1,2,3)]
    assert all(schedule_matches)
    sheets = {}
    for k, points in ladders.items():
        m = {b/a for a,b in points}
        fixed = {a for a,b in points}
        sheets[k] = dict(rows=len(points), constant_A=str(next(iter(fixed))) if len(fixed)==1 else None,
                         constant_B_over_A=str(next(iter(m))) if len(m)==1 else None,
                         B=[str(b) for a,b in points])
    for i, factor in enumerate((8,24,12), 1):
        assert all(b == factor*a for a,b in ladders[f"Set {i}"])
        assert all(a == factor for a,b in ladders[f"Set {i+3}"])
    doubles = ladders["Set 7"]
    assert all(b == 4*a for a,b in doubles)
    assert all((c,d) == (2*a,2*b) for (a,b),(c,d) in zip(doubles,doubles[1:]))
    pairs = {(a,b) for _,_,a,b in rows}
    assert {(1,8),(8,1)} <= pairs
    swapped = [(math.log2(a*b),math.log2(b/a)) for a,b in [(1,8),(8,1)]]
    features = {"B_only":lambda a,b:(b,), "scale":lambda a,b:(a*b,), "balance":lambda a,b:(b/a,),
                "scale_and_balance":lambda a,b:(a*b,b/a), "original_log_axes":lambda a,b:(a,b)}
    signs = [(b>a)-(b<a) for _,_,a,b in rows]
    details, views = [], {}
    for name, fn in features.items():
        keys = [fn(a,b) for _,_,a,b in rows]
        coords = [tuple(math.log2(v)/(math.sqrt(2) if name=="scale_and_balance" else 1) for v in key) for key in keys]
        groups = defaultdict(list)
        for j,k in enumerate(keys):
            groups[k].append(j)
        opposite = sum(len({signs[j] for j in group})>1 for group in groups.values())
        mixed_tabs = sum(len({rows[j][0] for j in group})>1 for group in groups.values())
        packed = []
        for v in coords:
            if all(math.dist(v,c)>=1-1e-12 for c in packed):
                packed.append(v)
        sign_hits = tab_hits = law_hits = 0
        for j,(tab,line,a,b) in enumerate(rows):
            train = [i for i,r in enumerate(rows) if r[3]!=b]
            ds = [(math.dist(coords[j],coords[i]),i) for i in train]
            best = min(d for d,_ in ds)
            neighbor = next(i for d,i in ds if d<=best+1e-12)
            assert rows[neighbor][3]!=b
            sign_hits += signs[neighbor]==signs[j]
            tab_hits += rows[neighbor][0]==tab
            # Known sheet and B supply extra information; fit the sheet law using training rows.
            training = [rows[i][2:] for i in train if rows[i][0]==tab]
            fixed = {x for x,_ in training}
            ratios = {y/x for x,y in training}
            estimate = next(iter(fixed)) if len(fixed)==1 else b/next(iter(ratios)) if len(ratios)==1 else None
            law_hits += estimate==a
            details.append(dict(view=name,sheet=tab,row=line,A=str(a),B=str(b),key=",".join(map(str,keys[j])),
                                true_sign=signs[j],neighbor_sheet=rows[neighbor][0],neighbor_row=rows[neighbor][1],
                                predicted_sign=signs[neighbor],known_sheet_predicted_A=str(estimate)))
        views[name]=dict(distinct=len(groups),colliding_keys=sum(len(v)>1 for v in groups.values()),
                         mixed_sign_keys=opposite,mixed_sheet_keys=mixed_tabs,packing_at_one= len(packed),
                         held_B_out_correct_sign=sign_hits,held_B_out_correct_sheet=tab_hits)
    max_error=0.
    for _,_,a,b in rows:
        s,r=math.log2(a*b),math.log2(b/a)
        max_error=max(max_error,abs(2**((s-r)/2)/float(a)-1),abs(2**((s+r)/2)/float(b)-1))
    report=dict(workbook_sha256=hashlib.sha256(book.read_bytes()).hexdigest(),rungs=len(rows),sheets=sheets,
                cached_values_checked=caches,rounded_inputs=rounded,paired_B_schedules=schedule_matches,
                swapped_pair_scale_balance=swapped, verified_doubling_transitions=len(doubles)-1,
                distinct_B=len({b for _,_,_,b in rows}),views=views,known_sheet_and_B_recovered_A=law_hits,
                max_relative_inverse_error=max_error,raw_unique_pairs=len({(a,b) for _,_,a,b in rows}))
    out.mkdir(parents=True,exist_ok=True)
    (out/'calibration.json').write_text(json.dumps(report,indent=2)+'\n')
    with (out/'held-out-rungs.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=details[0]);w.writeheader();w.writerows(details)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("book",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args();run(args.book,args.output)
