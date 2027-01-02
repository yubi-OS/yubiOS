"""Q1/4/5 curve projections and Q7 spectral spread on the archived Q13 bank."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist
from scipy.sparse.csgraph import connected_components

from full_circle import normalize, project, readout

SEED=34215
DATA=Path(__file__).resolve().parents[2]/"papers/data/rbf-field"


def prefix_votes(train, test, labels):
    threshold=np.median(train,axis=0)
    bits=train>threshold
    count=1
    depth=0
    for d in range(1,train.shape[1]+1):
        new=len(np.unique(bits[:,:d],axis=0))
        if np.log2(new/count)<.5:
            break
        depth,count=d,new
    cells=defaultdict(Counter)
    for row,label in zip(bits[:,:depth],labels):
        cells[tuple(row)][label]+=1
    votes=[]
    for code in (test>threshold)[:,:depth]:
        group=cells.get(tuple(code))
        votes.append(min(group,key=lambda c:(-group[c],c)) if group else None)
    return depth,votes


def fitted(points, refs, field, labels, chart_center, chart_axes):
    center=points[refs].mean(0)
    _,singular,axes=np.linalg.svd(points[refs]-center,full_matrices=False)
    pc=(points-center)@axes[:48].T
    t=pc[:,0]
    u=(t-t[refs].min())/np.ptp(t[refs])
    w=np.exp(-.5*((u[field,None]-u[refs])/.1)**2)
    fit=normalize(w@points[refs])
    baseline=normalize(center+t[field,None]*axes[0])
    chord=lambda x: np.linalg.norm(points[field]-x,axis=1).mean()
    # Cached chord matrix gives the exact same null as permuting predictions.
    distances=cdist(points[field],fit)
    observed=distances.diagonal().mean()
    rng=np.random.default_rng(SEED)
    index=np.arange(len(field))
    null=np.array([distances[index,rng.permutation(index)].mean() for _ in range(999)])
    order_p=(1+int(np.sum(null<=observed)))/1000
    full=np.vstack([points,fit])
    ids=np.arange(len(points),len(full))
    actual,observed_keys,_,_=readout(points,refs,field,labels)
    generated,fit_keys,_,_=readout(full,refs,ids,labels)
    combined=np.vstack([pc[field],(fit-center)@axes[:48].T])
    depth,votes=prefix_votes(pc[refs],combined,labels[refs])
    p=(fit-chart_center)@chart_axes.T
    q=(points[field]-chart_center)@chart_axes.T
    projections={}
    for label,sl,sphere in [('plane12',slice(0,2),False),('plane34',slice(2,4),False),
                            ('sphere123',slice(0,3),True),('sphere456',slice(3,6),True)]:
        f,s=p[:,sl],q[:,sl]
        if sphere:
            f,s=normalize(f),normalize(s)
        projections[label]=(f,s)
    details=[]
    for j,i in enumerate(field):
        details.append(dict(source_family=labels[i],original_vote=actual[j],curve_vote=generated[j],
                           original_prefix_vote=votes[j],curve_prefix_vote=votes[j+len(field)],
                           curve_charts={k:v[0][j].tolist() for k,v in projections.items()}))
    summary=dict(held_out=len(field),pc1_pc2_variance_share=float(sum(singular[:2]**2)/sum(singular**2)),
                 rbf_chord=float(chord(fit)),rank_one_chord=float(chord(baseline)),
                 permuted_mean_chord=float(null.mean()),address_p=order_p,p_adjusted=min(1,2*order_p),
                 original_family_correct=sum(a==b for a,b in zip(actual,labels[field])),
                 curve_family_correct=sum(a==b for a,b in zip(generated,labels[field])),
                 same_pattern=sum(a==b for a,b in zip(observed_keys,fit_keys)),focal_depth=depth,
                 source_prefix_correct=sum(a==b for a,b in zip(votes[:len(field)],labels[field])),
                 fitted_prefix_correct=sum(a==b for a,b in zip(votes[len(field):],labels[field])),
                 projection_mean_error={k:float(np.linalg.norm(f-s,axis=1).mean()) for k,(f,s) in projections.items()})
    return summary,details


def family_spectra(gram,labels):
    result={}
    for name in sorted(set(labels)):
        group=np.flatnonzero(labels==name)
        sim=gram[np.ix_(group,group)].copy()
        np.fill_diagonal(sim,-np.inf)
        nb=np.argsort(-sim,axis=1,kind="stable")[:,:8]
        adj=np.zeros(sim.shape,bool)
        adj[np.arange(len(group))[:,None],nb]=True
        adj=adj|adj.T
        _,cc=connected_components(adj,directed=False)
        keep=cc==np.argmax(np.bincount(cc))
        adj=adj[np.ix_(keep,keep)]
        n=len(adj)
        values=np.linalg.eigvalsh(np.diag(adj.sum(1))-adj.astype(float))
        ranks=np.unique(np.floor(np.geomspace(max(2,n//8),n//2,8)+.5).astype(int))
        x=np.log(values[ranks-1])
        y=np.log(ranks)
        slope=np.polyfit(x,y,1)[0]
        result[name]=dict(component=n,ds=float(2*slope),r2=float(np.corrcoef(x,y)[0,1]**2))
    return result


def run(work,out):
    raw=(work/'vectors.f32').read_bytes()
    row_bytes=(work/'rows.json').read_bytes()
    receipt=json.loads((DATA/'width/archive-receipts.json').read_bytes())['arms']['ambient']
    for b,k in [(raw,'bank_sha256'),(row_bytes,'rows_sha256')]:
        if hashlib.sha256(b).hexdigest()!=receipt[k]:
            raise ValueError('expected Q13 source bank')
    rows=json.loads(row_bytes)
    x=normalize(np.frombuffer(raw,dtype='<f4').reshape(-1,1024).astype(float))
    mask=np.array([r['split']=='reference' for r in rows])
    labels=np.array([r['family'] for r in rows])
    refs,field=np.flatnonzero(mask),np.flatnonzero(~mask)
    charts,_,_,_=project(x,mask)
    center=x[refs].mean(0)
    _,_,axes=np.linalg.svd(x[refs]-center,full_matrices=False)
    axes=axes[:6]
    axes*=np.sign(axes[np.arange(6),np.abs(axes).argmax(axis=1)])[:,None]
    result={'bank_sha256':receipt['bank_sha256'],'curve':{}}
    details=[dict(term=rows[i]['term']) for i in field]
    for name,points in charts.items():
        result['curve'][name],arm=fitted(points,refs,field,labels,center,axes)
        for r,s in zip(details,arm,strict=True):
            r[name]=s
    ref=charts['powered'][refs]
    gram=ref@ref.T
    fam=labels[refs]
    spectra=family_spectra(gram,fam)
    spread=lambda s: float(np.std([v['ds'] for v in s.values()],ddof=1))
    observed=spread(spectra)
    rng=np.random.default_rng(SEED)
    null=[spread(family_spectra(gram,rng.permutation(fam))) for _ in range(199)]
    result['spectral_spread']=dict(by_family=spectra,sd=observed,draws=len(null),null_mean=float(np.mean(null)),
                                  p=(1+sum(s>=observed for s in null))/(1+len(null)))
    out.mkdir(parents=True,exist_ok=True)
    (out/'geometry.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'curve-terms.jsonl').write_text(''.join(json.dumps(d)+'\n' for d in details))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bank',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    run(a.bank,a.output)
