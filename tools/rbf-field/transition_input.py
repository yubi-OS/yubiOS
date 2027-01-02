"""Q27 panel extraction and Cloudflare evidence-vector receipt."""
import argparse
import json
from pathlib import Path
from repair_input import ROOT as PREV, SOURCE, digest

ROOT = PREV.parent/"transitions"
WORKBOOK = SOURCE.replace("Work%20Activities.xlsx","Skills.xlsx")


def extract(path):
    from openpyxl import load_workbook
    previous = json.loads((PREV/"occupations.json").read_bytes())
    book = load_workbook(path,read_only=True,data_only=True)
    fields,values,titles = {},{},{}
    for r in book.active.values:
        code,title,key,name,scale,_,value = r[:7]
        if scale!="IM":
            continue
        answers = values.setdefault(code,{})
        if (r[11]!="N" or key in answers or not 1<=value<=5 or
                titles.setdefault(code,title)!=title or fields.setdefault(key,name)!=name):
            raise ValueError("inconsistent skill source")
        answers[key] = str(int(value>=3))
    book.close()
    keys = sorted(fields)
    if len(keys)!=35 or any(titles[a]!=b for a,b,*_ in previous["rows"]):
        raise ValueError("unexpected population")
    return dict(source=WORKBOOK,sha256=digest(path.read_bytes()),threshold=3,
                fields=[[k,fields[k]] for k in keys],
                rows=[[code,"".join(values[code][k] for k in keys)] for code,*_ in previous["rows"]])


def prompts():
    return [v[1] for p in (ROOT/"skills.json",PREV/"occupations.json")
            for v in json.loads(p.read_bytes())["fields"]]


def receipt(raw):
    texts = prompts()
    if len(raw)!=len(texts)*4096:
        raise ValueError("incomplete field embeddings")
    return dict(service="Cloudflare Workers AI",model="@cf/baai/bge-m3",pooling="cls",
                encoding="float32-le",shape=[len(texts),1024],sha256=digest(raw),
                prompts_sha256=digest(json.dumps(texts,ensure_ascii=False).encode()),
                skills_sha256=digest((ROOT/"skills.json").read_bytes()),
                activities_sha256=digest((PREV/"occupations.json").read_bytes()))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(extract(args.workbook),indent=1)+"\n",encoding="utf8")
