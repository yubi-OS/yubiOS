"""Rebuild Q37 with the pinned source workbooks. Usage in FOUR.md."""
from pathlib import Path
from collections import Counter
import json, hashlib, sys, base64, struct, zlib
import openpyxl

ROOT = Path(__file__).resolve().parents[2]/'papers/data/rbf-field'
OUT = ROOT/'quaternary'
def read(path):
    return json.loads((ROOT/path).read_bytes())

skills, acts = read('transitions/skills.json'), read('repair/occupations.json')
fields = [x[0] for x in skills['fields']+acts['fields']]
assert len(set(fields)) == 76
hashes = [skills['sha256'], acts['workbook_sha256'],
    'fc83b2fb8807bebef4bf657d2bbc4bd63ddcb00e0fd2d14af8f0128827b907cb',
    'ac0381d7640f32b6c2b71df00992e599f69ac0cc07a819f71b0a428a7754a3ab',
    'f3db7579be8373f37bdecb34bc14af3f0e0b66ad424c6984a4df1ac5ebb8fda5']
def extract(paths,digests):
    data, titles = {}, {}
    for p,h in zip(paths,digests,strict=True):
        assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
        wb=openpyxl.load_workbook(p,read_only=True,data_only=True)
        for r in wb.active.iter_rows(min_row=2,values_only=True):
            code,title,j,_,scale,_,v=r[:7]
            assert j in fields and scale in ('IM','LV')
            assert titles.setdefault(code,title)==title
            key=(j,scale)
            row=data.setdefault(code,{})
            assert key not in row
            if r[11]=='Y' or (scale=='LV' and r[12]=='Y') or v is None:
                row[key]=65535
            else:
                assert (1<=v<=5 if scale=='IM' else 0<=v<=7)
                assert abs(100*v-round(v*100))<1e-6
                row[key]=round(100*v)
        wb.close()
    return {c:(titles[c],[row[j,k] for j in fields for k in ['IM','LV']]) for c,row in data.items()}

def save(name,x):
    (OUT/(name+'.json')).write_text(json.dumps(x,indent=2)+'\n')
def pack(name,profiles):
    raw=b''.join(struct.pack('<152H',*p) for p in profiles)
    save(name,dict(sha256=hashlib.sha256(raw).hexdigest(),n=len(profiles),
                   data=base64.b64encode(zlib.compress(raw,9)).decode()))
def main(args):
    old=extract(args[:2],hashes[:2])
    new=extract(args[2:],hashes[2:])
    stats=Counter()
    before,after=[],[]
    for i,(c,title,_,bits) in enumerate(acts['rows']):
        t,base=old[c]
        assert title==t and skills['rows'][i][0]==c
        assert 65535 not in base[::2]
        assert ''.join(str(int(x>=300)) for x in base[::2])==skills['rows'][i][1]+bits
        before.append(base)
        stats['oldMissingLevel']+=base[1::2].count(65535)
        reason='eligible'
        if c not in new: reason='absent'
        elif new[c][0]!=title: reason='renamed'
        elif 65535 in new[c][1][::2]: reason='incompleteImportance'
        elif not any(x!=z and 65535 not in (x,z) for x,z in zip(base,new[c][1])): reason='unchanged'
        stats[reason]+=1
        latest=new[c][1] if reason=='eligible' else [65535]*152
        if reason=='eligible':
            stats['newMissingLevel']+=latest[1::2].count(65535)
        after.append(latest)
    pack('reference',before)
    pack('delta',after)
    print(stats)
    save('source',dict(hashes=hashes,counts=stats))
if __name__=='__main__':
    main(sys.argv[1:])
