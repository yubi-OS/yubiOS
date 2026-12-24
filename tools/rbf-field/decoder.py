"""Direct causal prefix decoder and ordered content decoder for observed unit embeddings."""
import argparse
from collections import Counter
import json
import hashlib
from pathlib import Path
import re
import sys

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

SEED = 34210
WIDTH = 48
LIMIT = 40
PREFIX = 4
SPECIAL = ["<pad>", "<start>", "<end>", "<unk>"]
STOP = set("a an and are as at be by for from in is it of on or that the this to which with can used such type given e g etc example denotes represents indicates".split())


def words(text):
    return re.findall(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*|[^\w\s]", text.lower())


def lift(x, pole, power):
    x = x / np.linalg.norm(x, axis=1, keepdims=True)
    h = x @ pole[:, None]
    w = power * (x - h * pole) / (1 + h)
    u = np.sum(w*w, axis=1, keepdims=True)
    return (2*w + (1-u)*pole)/(1+u)


class Decoder(nn.Module):
    def __init__(self, count, topics, token_limit=LIMIT, input_width=WIDTH):
        super().__init__()
        self.token_limit = token_limit
        self.prefix = nn.Linear(input_width, PREFIX*WIDTH)
        self.tokens = nn.Embedding(count, WIDTH)
        self.position = nn.Embedding(token_limit+PREFIX+2, WIDTH)
        layer = nn.TransformerEncoderLayer(WIDTH, 4, 128, dropout=.1, batch_first=True)
        self.transformer = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
        self.head = nn.Linear(WIDTH, count)
        self.topic = nn.Linear(WIDTH, topics)
        self.length = nn.Linear(WIDTH, 1)
        self.content = nn.Linear(WIDTH, count)

    def forward(self, x, tokens, valid=None):
        prefix = self.prefix(x).reshape(len(x), PREFIX, WIDTH)
        z = torch.cat((prefix, self.tokens(tokens)), dim=1)
        z = z + self.position(torch.arange(z.shape[1]))[None]
        mask = torch.ones(z.shape[1],z.shape[1],dtype=torch.bool).triu(1)
        h = self.transformer(z, mask=mask)
        return self.head(h[:, PREFIX:] if valid is None else h[:, PREFIX:][valid]), h[:, PREFIX-1]


def generate(model, cond, vocab):
    model.eval()
    with torch.no_grad():
        seq = torch.ones((len(cond),1),dtype=torch.long)
        for j in range(model.token_limit):
            scores = model(cond,seq)[0][:,-1].clone()
            scores[:,[0,1,3]] = -torch.inf
            if j < 3:
                scores[:,2] = -torch.inf
            # Avoid repeated trigrams in greedy decoding.
            for i, prior in enumerate(seq.tolist()):
                for k in range(len(prior)-2):
                    if prior[k:k+2] == prior[-2:]:
                        scores[i,prior[k+2]] = -torch.inf
            seq = torch.cat((seq,scores.argmax(-1)[:,None]),1)
            if (seq == 2).any(dim=1).all():
                break
    outputs = []
    for ids in seq[:,1:].tolist():
        ids = ids[:ids.index(2)] if 2 in ids else ids
        outputs.append(re.sub(r"\s+([,.;:!?])",r"\1"," ".join(vocab[i] for i in ids)))
    return outputs


def outlines(z, weight, prior, vocab):
    outputs = []
    scores = (z @ weight + prior).reshape(len(z),3,len(vocab))
    for doc in scores:
        used=set()
        segments=[]
        for segment in doc:
            chosen=[]
            for k in np.argsort(-segment,kind="stable"):
                word=vocab[k]
                if k>=4 and word.isalnum() and len(word)>2 and word not in STOP and word not in used:
                    chosen.append(word)
                    used.add(word)
                    if len(chosen)==3:
                        break
            segments.append(chosen)
        outputs.append(segments)
    return outputs


def input_basis(reference_residuals, coordinates):
    """Map centered lensed vectors to reference-standardized measuring coordinates."""
    if coordinates == "ambient":
        scale = reference_residuals.std(0)
        if np.any(scale == 0):
            raise ValueError("a reference ambient coordinate has zero variance")
        return np.diag(1 / scale)
    _, singular, axes = np.linalg.svd(reference_residuals, full_matrices=False)
    tolerance = max(reference_residuals.shape) * np.finfo(singular.dtype).eps * singular[0]
    rank = int(np.sum(singular > tolerance))
    count = rank if coordinates == "rank" else int(coordinates)
    if not 1 <= count <= rank:
        raise ValueError(f"PCA input width must be between 1 and {rank}, or use ambient")
    basis = axes[:count].T
    return basis / (reference_residuals @ basis).std(0)


def experiment(x, rows, checkpoint="decoder-checkpoint.pt", *, seed=SEED, native=False, all_direct=False, token_limit=LIMIT, chart_coordinates=None, coordinates=WIDTH, resume=None):
    if not 4 <= token_limit <= 1024:
        raise ValueError("token_limit must be from 4 through 1024")
    torch.set_num_threads(1 if resume else 2)
    torch.manual_seed(seed)
    ref=np.array([i for i,r in enumerate(rows) if r["split"]=="reference"])
    field=np.array([i for i,r in enumerate(rows) if r["split"]=="field"])
    if (len(ref),len(field),x.shape)!=(404,254,(658,1024)):
        raise ValueError("expected the question 9 bank")
    x=x.astype(float)
    x/=np.linalg.norm(x,axis=1,keepdims=True)
    pole=x[ref].mean(0)
    pole/=np.linalg.norm(pole)
    h=x[ref]@pole
    power=1.0 if native else np.mean((1-h)/(1+h))**-.5
    y=x if native else lift(x,pole,power)
    center=y[ref].mean(0)
    basis=input_basis(y[ref]-center, coordinates)
    z=((y-center)@basis).astype("float32")
    if chart_coordinates is not None:
        if checkpoint or not all_direct:
            raise ValueError("alternative charts require a direct-only evaluation fit")
        chart = np.asarray(chart_coordinates, dtype=float)
        if chart.shape != (len(rows), 3) or not np.isfinite(chart).all():
            raise ValueError("expected one finite PC-sphere triple per row")
        z = np.zeros_like(z)
        z[:, :3] = (chart-chart[ref].mean(0))/chart[ref].std(0)
    # Question 9 instrument: the frozen RBF values determine 64 dot products.
    # Lift their minimum-norm residual around the reference mean into prefix PCs.
    a=y[ref]
    d2=np.maximum(0,2-2*(a@a.T))
    gamma=1/(2*np.median(d2[np.triu_indices(len(a),1)]))
    kept=[0]
    closest=d2[0].copy()
    while len(kept)<64:
        k=int(np.argmax(closest))
        kept.append(k)
        closest=np.minimum(closest,d2[k])
    landmarks=a[kept]
    profile_basis=np.linalg.pinv(landmarks).T @ basis
    profile_center=center @ landmarks.T
    readings=np.exp(-gamma*np.maximum(0,2-2*(y@landmarks.T)))
    profile_z=((1+np.log(readings)/(2*gamma)-profile_center)@profile_basis).astype("float32")
    docs=[words(rows[i]["text"]) for i in ref]
    df=Counter(w for doc in docs for w in set(doc))
    vocab=SPECIAL+sorted(df)
    index={w:i for i,w in enumerate(vocab)}
    ids=np.zeros((len(ref),token_limit+2),dtype="int64")
    bag=np.zeros((len(ref),len(vocab)),dtype="float32")
    thirds=np.zeros((len(ref),3,len(vocab)),dtype="float32")
    for i,doc in enumerate(docs):
        seq=[index[w] for w in doc[:token_limit]]
        ids[i,:len(seq)+2]=[1]+seq+[2]
        for j,w in enumerate(doc):
            k=index[w]
            bag[i,k]=1
            thirds[i,min(2,3*j//len(doc)),k]=np.log1p(len(ref)/(1+df[w]))
    train=z[ref]
    target=thirds.reshape(len(ref),-1)
    prior=target.mean(0)
    ridge=np.linalg.solve(train.T@train+65*np.eye(train.shape[1]),train.T@(target-prior)).astype("float32")
    # Frozen reference-fitted linear surrogate from token frequencies to embedding PCs.
    freq=np.stack([np.bincount([index[w] for w in doc],minlength=len(vocab))/len(doc) for doc in docs]).astype("float32")
    semantic=torch.tensor(freq.T @ np.linalg.solve(freq@freq.T+.05*np.eye(len(ref)),train),dtype=torch.float32)
    topics=sorted({rows[i]["family"] for i in ref})
    labels=torch.tensor([topics.index(rows[i]["family"]) for i in ref])
    lengths=torch.tensor([np.log1p(len(doc))/4 for doc in docs],dtype=torch.float32)
    weights=torch.tensor([1+float(w.isalnum() and df.get(w,999)<=4) for w in vocab])
    ids,bag,train=map(torch.from_numpy,(ids,bag,train))
    model=Decoder(len(vocab),len(topics),token_limit,train.shape[1])
    opt=torch.optim.AdamW(model.parameters(),lr=.002)
    start_epoch = 0
    if resume:
        from fit_state import compact_loss, restart, snapshot
        start_epoch = restart(resume, model, opt)
    for epoch in range(start_epoch, 50):
        for batch in torch.randperm(len(ref)).split(32):
            sequence = ids[batch]
            if token_limit > LIMIT:
                sequence = sequence[:, :int(sequence.ne(0).sum(dim=1).max())]
            t=sequence[:,1:]
            if resume:
                logits,ctx=model(train[batch],sequence[:,:-1],valid=t.ne(0))
                ce,pred_bag=compact_loss(logits,t,weights)
            else:
                logits,ctx=model(train[batch],sequence[:,:-1])
                ce=F.cross_entropy(logits.flatten(0,1),t.flatten(),weight=weights,ignore_index=0)
                mask=t.ne(0)
                pred_bag=(logits.softmax(-1)*mask[:,:,None]).sum(1)/mask.sum(1)[:,None]
            alignment=1-F.cosine_similarity(pred_bag@semantic,train[batch]).mean()
            loss=(ce+.2*F.cross_entropy(model.topic(ctx),labels[batch])
                  +.1*F.mse_loss(model.length(ctx).squeeze(1),lengths[batch])
                  +.1*F.binary_cross_entropy_with_logits(model.content(ctx),bag[batch])
                  +.2*alignment)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step()
        if resume:
            snapshot(resume, epoch+1, model, opt)
    if checkpoint:
        torch.save(dict(coordinates=str(coordinates),token_limit=token_limit,model=model.state_dict(),vocab=vocab,topics=topics,
                        pole=torch.tensor(pole),power=float(power),center=torch.tensor(center),
                        basis=torch.tensor(basis),gamma=float(gamma),landmark_terms=[rows[ref[k]]["term"] for k in kept],
                        landmarks=torch.tensor(landmarks),profile_basis=torch.tensor(profile_basis),profile_center=torch.tensor(profile_center),ridge=torch.tensor(ridge),prior=torch.tensor(prior)), checkpoint)
    if all_direct:
        outputs = []
        for start in range(0, len(field), 32):
            batch = field[start:start+32]
            texts = generate(model, torch.tensor(z[batch]), vocab)
            outputs.extend(dict(term=rows[i]["term"], text=text) for i, text in zip(batch, texts))
        return outputs
    sample=field[:32]
    direct=generate(model,torch.tensor(z[sample]),vocab)
    compressed=generate(model,torch.tensor(profile_z[sample]),vocab)
    outline=outlines(z[sample],ridge,prior,vocab)
    return [dict(term=rows[i]["term"],gold=rows[i]["text"],direct=d,compressed=c,outline=o) for i,d,c,o in zip(sample,direct,compressed,outline)]


def checkpoint_frame(checkpoint, ck):
    return dict(format="q9-rbf-profile-v1",
                checkpoint_sha256=hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest(),
                gamma=ck["gamma"], landmark_terms=ck["landmark_terms"])


def seal_profile(checkpoint, ck, readings):
    content = dict(**checkpoint_frame(checkpoint, ck), readings=readings)
    encoded = json.dumps(content, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    return dict(**content, payload_sha256=hashlib.sha256(encoded).hexdigest())


def checked_readings(checkpoint, ck, profile):
    if not isinstance(profile, dict) or "readings" not in profile:
        raise ValueError("expected a checkpoint-bound numeric profile")
    k = np.asarray(profile["readings"])
    if k.shape != (64,) or k.dtype.kind not in "ifu" or not np.isfinite(k).all() or np.any((k<=0)|(k>1)):
        raise ValueError("expected 64 finite ordered kernel readings in (0,1]")
    if profile != seal_profile(checkpoint, ck, profile["readings"]):
        raise ValueError("profile checkpoint, landmark order, bandwidth or payload checksum mismatch")
    return k.reshape(1,64)


def export_profile(checkpoint, vector):
    ck = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if "landmarks" not in ck:
        raise ValueError("export needs a checkpoint fitted with stored landmark coordinates")
    x = np.asarray(vector, dtype=float)
    if x.shape != (1024,) or not np.isfinite(x).all() or np.linalg.norm(x) == 0:
        raise ValueError("expected one finite nonzero 1024-coordinate embedding")
    y = lift(x[None], ck["pole"].numpy(), ck["power"])
    readings = np.exp(-ck["gamma"] * np.maximum(0, 2-2*(y @ ck["landmarks"].numpy().T)))[0]
    profile = seal_profile(checkpoint, ck, readings.tolist())
    checked_readings(checkpoint, ck, profile)
    return profile


def decode(checkpoint, vector, profile=False):
    ck=torch.load(checkpoint,map_location="cpu",weights_only=True)
    if profile:
        k=checked_readings(checkpoint, ck, vector)
        z=((1+np.log(k)/(2*ck["gamma"])-ck["profile_center"].numpy())@ck["profile_basis"].numpy()).astype("float32")
    else:
        x=np.asarray(vector,float).reshape(1,1024)
        if not np.isfinite(x).all() or not np.linalg.norm(x)>0:
            raise ValueError("expected one finite nonzero embedding")
        z=((lift(x,ck["pole"].numpy(),ck["power"])-ck["center"].numpy())@ck["basis"].numpy()).astype("float32")
    model=Decoder(len(ck["vocab"]),len(ck["topics"]),ck.get("token_limit",LIMIT),ck["basis"].shape[1])
    model.load_state_dict(ck["model"])
    return dict(direct=generate(model,torch.tensor(z),ck["vocab"])[0],
                outline=outlines(z,ck["ridge"].numpy(),ck["prior"].numpy(),ck["vocab"])[0])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["train","decode","decode-profile","export-profile"])
    parser.add_argument("checkpoint",type=Path)
    parser.add_argument("--max-tokens", type=int, default=256, help="target and generation budget for a new fit")
    parser.add_argument("--coordinates", default=str(WIDTH), help="PCA count, rank, or ambient for a new fit")
    args=parser.parse_args()
    payload=json.load(sys.stdin)
    if args.mode=="train":
        result=experiment(np.asarray(payload["vectors"]),payload["rows"],args.checkpoint,token_limit=args.max_tokens,coordinates=args.coordinates)
    elif args.mode=="export-profile":
        result=export_profile(args.checkpoint,payload)
    else:
        result=decode(args.checkpoint,payload,args.mode=="decode-profile")
    print(json.dumps(result))
