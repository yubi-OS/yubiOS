"""Extract the Q26 O*NET title bank. Workbook access is only needed for rebuilding."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]/"papers/data/rbf-field/repair"
REV = "17b799c9fdaca78af212a673e9d1421a3b39fb85"
SOURCE = "https://github.com/hannahgtsui/Project-Econ-326/blob/"+REV+"/Econ326_Data/db_27_0_excel/Work%20Activities.xlsx"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def group(code):
    return code.replace("-","")[:5]


def split(codes):
    parts = {}
    groups = {group(c) for c in codes}
    for family in sorted({c[:2] for c in codes}):
        order = sorted((g for g in groups if g.startswith(family)),
                       key=lambda g:digest(("Q26/"+g).encode()))
        for i,g in enumerate(order):
            parts[g] = -1 if i%2 else (i//2)%4
    return [parts[group(c)] for c in codes]


def extract(path):
    from openpyxl import load_workbook
    fields,titles,answers,excluded = {},{},defaultdict(dict),set()
    book = load_workbook(path,read_only=True,data_only=True)
    for row in book.active.values:
        code,title,key,activity,scale,_,value = row[:7]
        if scale!="IM":
            continue
        if row[11]=="Y":
            excluded.add(code)
        if (key in answers[code] or fields.setdefault(key,activity)!=activity
                or titles.setdefault(code,title)!=title or not 1<=value<=5):
            raise ValueError("inconsistent source row")
        answers[code][key] = int(value>=3)
    book.close()
    keys = sorted(fields)
    codes = sorted((c for c in answers if c not in excluded and len(answers[c])==len(keys)),
                   key=lambda c:digest(("row/"+c).encode()))
    if len(keys)!=41 or len(codes)!=872 or len(set(titles[c].casefold() for c in codes))!=len(codes):
        raise ValueError("unexpected source population")
    return dict(source=SOURCE,workbook_sha256=digest(path.read_bytes()),threshold=3,
                fields=[[k,fields[k]] for k in keys],
                rows=[[c,titles[c],fold,"".join(str(answers[c][k]) for k in keys)]
                      for c,fold in zip(codes,split(codes))])


def receipt(manifest,raw):
    texts = [r[1] for r in manifest["rows"]]
    if len(raw)!=len(texts)*4096:
        raise ValueError("incomplete CLS bank")
    return dict(model="@cf/baai/bge-m3",pooling="cls",encoding="float32-le",
                shape=[len(texts),1024],sha256=digest(raw),
                inputs_sha256=digest(json.dumps(texts,ensure_ascii=False).encode()),
                manifest_sha256=digest((ROOT/"occupations.json").read_bytes()))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    data = extract(args.workbook)
    args.out.write_text(json.dumps(data,indent=1,ensure_ascii=False)+"\n",encoding="utf8")
