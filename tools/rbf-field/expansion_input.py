"""Extract an independent preset taxonomy from a pinned iD tagging schema checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

REV = "3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8"
BASE = Path(__file__).resolve().parents[2]/"papers/data/rbf-field/expansion"
FAMILIES = "amenity barrier highway landuse leisure man_made natural".split()
# Exact groups in compiled editor metadata. The prompt is the only group text embedded.
PRIMARY = [
    ("name", "This feature has a proper name.", "name"),
    ("operator", "An operator runs or maintains this feature.", "operator operator/type"),
    ("address", "The feature has a street address.", "address"),
    ("hours", "There are specified opening hours.", "opening_hours"),
    ("building", "The feature occupies a building.", "building_area_yes building_area"),
    ("access", "Entry or access may be restricted.", "access access_simple"),
    ("height", "The object has a measured height.", "height"),
    ("fee", "Use may involve a fee or payment.", "fee charge_fee payment_multi payment_multi_fee"),
    ("surface", "The ground or pavement has a surface type.", "surface"),
    ("reference", "There is a reference number or identifier.", "ref ref_road_number"),
    ("material", "The object is constructed from a material.", "material"),
    ("structure", "The route may be a bridge, a tunnel or another structure.", "structure tunnel/name"),
    ("contact", "A phone number or website provides contact information.", "phone website"),
    ("traffic", "Traffic has a direction, speed limit or lanes.", "oneway oneway_yes maxspeed lanes"),
    ("width", "The feature has a measured width.", "width"),
    ("elevation", "The location has an elevation above sea level.", "ele_node ele")
]
RESERVE = [
    ("point","geometry","point"), ("area","geometry","area"),
    ("line","geometry","line"), ("vertex","geometry","vertex"),
    ("gazetteer","moreFields","gnis/feature_id-US"),
    ("mail","moreFields","email fax mobile"),
    ("level","moreFields","level indoor"), ("mobility","moreFields","wheelchair"),
    ("social","moreFields","contact/facebook contact/instagram contact/mastodon"),
    ("lighting","moreFields","lit"), ("manufacturer","moreFields","manufacturer"),
    ("roof","moreFields","covered covered_no"), ("brand","moreFields","brand branch_brand"),
    ("cooling","moreFields","air_conditioning"), ("smoking","moreFields","smoking"),
    ("bridge","moreFields","bridge/ref bridge/name")
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def extract(root):
    if subprocess.check_output(["git","-C",root,"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError("wrong iD schema revision")
    compiled = (root/"dist/presets.json").read_bytes()
    catalog = json.loads(compiled)
    names = set()
    rows = []
    for family in FAMILIES:
        files = (root/"data/presets"/family).glob("*.json")
        rank = 0
        for f in sorted(files,key=lambda p:digest(f"34222/{family}/{p.stem}".encode())):
            raw = json.loads(f.read_bytes())
            key = f"{family}/{f.stem}"
            record = catalog.get(key,{})
            title = " ".join(raw.get("name","").split())
            if (not title or title.startswith("{") or title.casefold() in names or
                    not raw.get("searchable",True) or raw.get("replacement") or not record.get("fields")):
                continue
            names.add(title.casefold())
            split = "ref" if rank<8 else "dev" if rank<14 else "test"
            rank += 1
            def bits(rules):
                return "".join("1" if set(fields.split()).intersection(record.get(source,[])) else "0"
                               for _,source,fields in rules)
            primary = bits([(name,"fields",keys) for name,_,keys in PRIMARY])
            rows.append([key,title,split,primary,bits(RESERVE)])
    return dict(revision=REV,compiled_sha256=digest(compiled),primary=PRIMARY,reserve=RESERVE,rows=rows)


def inputs(data):
    return [r[1] for r in data["rows"]] + [p[1] for p in data["primary"]]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    data=extract(args.checkout)
    args.out.write_text(json.dumps(data,ensure_ascii=False,indent=1)+"\n",encoding="utf8")
