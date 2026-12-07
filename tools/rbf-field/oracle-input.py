"""Build Q7 class-centroid rasters from the archived Q13 reference vectors."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

from full_circle import normalize, project, readout
from measure import centers, code, ladder

DATA = Path(__file__).resolve().parents[2]/"papers/data/rbf-field"
SIDE = 64


def centroids(keys, directions):
    members = defaultdict(list)
    for key, point in zip(keys, directions, strict=True):
        members[key].append(point)
    return normalize(np.stack([np.mean(group, axis=0) for group in members.values()]))


def raster(points, zoom):
    image = np.zeros((SIDE,SIDE), dtype=np.uint8)
    yy, xx = np.ogrid[:SIDE,:SIDE]
    plotted = 0
    for x,y,z in points:
        if 1-z <= 1e-12:
            continue
        cx,cy = (SIDE-1)/2 * (1 + zoom*np.array([x,-y])/(2*(1-z)))
        if not (0<=cx<SIDE and 0<=cy<SIDE):
            continue
        plotted += 1
        image[(xx-cx)**2 + (yy-cy)**2 <= 9] = 255
    return image.tobytes(), plotted


def build(bank, out):
    receipt=json.loads((DATA/"width/archive-receipts.json").read_bytes())["arms"]["ambient"]
    raw=(bank/"vectors.f32").read_bytes()
    rows_raw=(bank/"rows.json").read_bytes()
    for content,key in [(raw,"bank_sha256"),(rows_raw,"rows_sha256")]:
        if hashlib.sha256(content).hexdigest()!=receipt[key]:
            raise ValueError("wrong Q13 bank or row order")
    rows=json.loads(rows_raw)
    mask=np.array([r["split"]=="reference" for r in rows])
    refs=np.flatnonzero(mask)
    x=normalize(np.frombuffer(raw,dtype="<f4").reshape(len(rows),1024).astype(float))
    charts,pcs,power,_=project(x,mask)
    threshold=np.median(pcs["native"][refs],axis=0)
    _,depth=ladder((pcs["native"][refs]>threshold).astype(int))
    out.mkdir(parents=True,exist_ok=True)
    result=dict(bank_sha256=receipt["bank_sha256"],rows_sha256=receipt["rows_sha256"],
                references=len(refs),ambient_power=round(float(power),12),focal_bits=depth,images=[])
    # Only the landmark keys from readout are used. Family labels never enter an image.
    dummy=np.full(len(x),"unused")
    for chart,points in charts.items():
        _,keys,_,_=readout(points,refs,refs,dummy)
        sphere=normalize(pcs[chart][refs,:3])
        bits=(pcs[chart][refs]>threshold).astype(int)
        sites=centers(sphere,0.095)
        assignment=cdist(sphere,sphere[sites]).argmin(1)
        groups=dict(prefix=centroids(code(bits[:,:depth]),sphere),
                    bits=centroids(code(bits),sphere),sphere=centroids(assignment,sphere))
        inventories={"q9":{"landmark_pair":centroids(map(tuple,keys),sphere)},"map_classes":groups}
        for name,classes in inventories.items():
            cent=np.vstack(list(classes.values()))
            for zoom in (0.78,1.38):
                raw_image,plotted=raster(cent,zoom)
                filename=f"{chart}-{name}-{zoom:.2f}.gray"
                (out/filename).write_bytes(raw_image)
                result["images"].append(dict(file=filename,width=SIDE,height=SIDE,chart=chart,
                    inventory=name,zoom=zoom,classes={k:len(v) for k,v in classes.items()},
                    plotted_centers=plotted,offscreen_centers=len(cent)-plotted,
                    ink_pixels=raw_image.count(255),sha256=hashlib.sha256(raw_image).hexdigest()))
    (out/"inputs.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    build(args.bank,args.output)
