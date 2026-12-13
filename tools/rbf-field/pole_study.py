"""Q21. Offline replay of the S7 ideal, chart controls and signed completion."""
import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
import direction as q
from direction_transfer import EXTRA, inputs
from pole import certificate

ROOT = q.DATA / "pole"
COMMON = q.load(q.HERE/"controls.json")["common"]


def new_probes():
    raw = (ROOT/"probes.f32").read_bytes()
    meta = q.load(ROOT/"receipt.json")
    if (meta != dict(service="Cloudflare Workers AI", model=q.MODEL, pooling="cls",
                     encoding="float32-le", shape=[16,1024], order=q.NAMES,
                     inputs_sha256=q.digest((ROOT/"prompts.json").read_bytes()),
                     sha256=q.digest(raw)) or list(q.load(ROOT/"prompts.json")) != q.NAMES):
        raise ValueError("wrong probe order, model or bytes")
    return q.checked_vectors(np.frombuffer(raw, "<f4").reshape(-1,1024),16)


def cohorts():
    rows, _, req = q.experiment()
    answers = q.load(q.HERE/"answers.json")
    gold = {r["id"]:r["label"] for r in q.load(q.QUERIES)}
    mat = np.array([[k in answers[r["id"]] for k in q.NAMES] for r in rows])
    yield "primary", (rows, req, q.evidence_vectors(), mat, np.array([gold[r["id"]] for r in rows]))
    rows, _, req, mat, truth = inputs()  # verifies each shard before use
    raw = b"".join((EXTRA/p["file"]).read_bytes() for p in q.load(EXTRA/"receipt.json")["parts"])
    yield "nested", (rows, req, np.frombuffer(raw, "<f4").reshape(-1,1024), mat, truth)


def placement(fit, test):
    args = [a.astype(int).tolist() for a in (fit, test)]
    job = subprocess.run(["node", Path(__file__).with_name("pole-placement.mjs")],
                         input=json.dumps(args), text=True, check=True, capture_output=True)
    frame = json.loads(job.stdout)
    points = frame.pop("points")
    gap = np.array([p["gap"] for p in points])
    count = test.sum(1)
    steps = np.array([p["steps"] for p in points],float)
    sd = fit.std(0)
    s = np.linalg.svd((fit-fit.mean(0))/np.where(sd>0,sd,1),compute_uv=False)
    frame.update(variance2=float(s[:2]@s[:2]/(s@s)), unique_rows=int(len(np.unique(test,axis=0))),
                 rows=len(test), all_positive=int(test.all(1).sum()), all_negative=int((count==0).sum()),
                 flips=int((~test).sum()), farther=int((steps>1e-10).sum()),
                 closer=int((steps < -1e-10).sum()), tied=int((abs(steps)<=1e-10).sum()),
                 any_closer=int((steps < -1e-10).any(1).sum()),
                 by_count={str(k):dict(n=int((count==k).sum()),min=float(gap[count==k].min()),
                                       max=float(gap[count==k].max())) for k in np.unique(count)})
    return frame,points


def walk(prior, weights, get, ordered=True):
    """get is called only for the next disclosed property."""
    seen, trace = {}, []
    while True:
        state = certificate(prior, weights, seen, by_weight=ordered)
        key = state["next_question"]
        trace.append([state["lower"],state["upper"],key])
        if key is None:
            return state["side"], trace
        seen[key] = get(key)


def panels(d):
    w = d["weights"]["full"]
    return dict(directional=q.select(w),
                common=np.tile([q.NAMES.index(k) for k in COMMON],(len(w),1)),
                all16=np.tile(np.arange(len(q.NAMES)),(len(w),1)))


def cost(d, ans, truth, js, audit):
    w = d["weights"]["full"]
    mask = np.zeros_like(w)
    np.put_along_axis(mask, js, 1., axis=1)
    scores = d["prior"] + (mask*w*ans).sum(1)
    pred = d["pair"][np.arange(len(w)), (scores>0).astype(int)]
    lengths, ordered, errors, traces = [], [], 0, []
    for i, row in enumerate(js):
        weights = {q.NAMES[j]:float(w[i,j]) for j in row}
        def reveal(k):
            return bool(ans[i,q.NAMES.index(k)])
        side, trace = walk(float(d["prior"][i]), weights, reveal)
        alt, control = walk(float(d["prior"][i]), weights, reveal, False)
        errors += int(side != int(scores[i]>0) or alt != side)
        lengths.append(len(trace)-1)
        ordered.append(len(control)-1)
        if audit:
            traces.append(dict(weights=weights, path=trace, prediction=pred[i], score=float(scores[i])))
    if errors:
        raise AssertionError("early exit changed a full-panel decision")
    a = d["pair"][:,0]
    return dict(**q.paired(a==truth,pred==truth), full=int(js.size), used=sum(lengths),
                input_order=sum(ordered), saved=int(js.size-sum(lengths)),
                early=sum(k<js.shape[1] for k in lengths), changed=errors,
                histogram={str(k):v for k,v in sorted(Counter(lengths).items())},
                zero_correct=int(((np.array(lengths)==0)&(pred==truth)).sum())), traces


def evaluate(data, model, ref, audit=False, costs=True):
    rows, req, x, ans, truth = data
    np.testing.assert_array_equal(model["pair"],ref["pair"])
    np.testing.assert_allclose(model["prior"],ref["prior"],atol=1e-10)
    pred = q.decision(model,ans)[0]
    baseline = q.decision(ref,ans)[0]
    def sets(d):
        return np.sort(q.select(d["weights"]["full"]),axis=1)
    stats = dict(power=model["scale"], correct=int((pred==truth).sum()),
                 changed_sets=int(np.any(sets(model)!=sets(ref),1).sum()),
                 changed_predictions=int((pred!=baseline).sum()),
                 relative_to_mean=q.paired(baseline==truth,pred==truth))
    records = []
    if costs:
        stats["panels"] = {}
        for panel, js in panels(model).items():
            report,traces = cost(model,ans,truth,js,audit and panel=="directional")
            stats["panels"][panel] = report
            if traces:
                if q.sealed([r["id"] for r in rows],model)!=req:
                    raise AssertionError("Q20 requests changed")
                for i,(row,trace) in enumerate(zip(rows,traces,strict=True)):
                    records.append(dict(id=row["id"],block=row["block"],truth=truth[i],
                                        pair=model["pair"][i].tolist(),prior=float(model["prior"][i]),
                                        yes=[k for k,v in zip(q.NAMES,ans[i]) if v], **trace))
    return stats, records


def study():
    bank, labels, _, _ = q.datasets()
    groups = dict(cohorts())
    frame,points = placement(groups["primary"][3],groups["nested"][3])
    result = dict(s7=frame, common=COMMON, cohorts={})
    records = {}
    x = np.vstack([v[2] for v in groups.values()])
    ones = np.ones(bank.shape[1])
    result["axis_cosine"] = float(q.unit(q.normalize(bank).mean(0)) @ q.unit(ones))
    for name, data in groups.items():
        result["cohorts"][name] = dict(n=len(data[0]))
    for wording, probes in [("original",q.probe_bank()),("fresh",new_probes())]:
        def fit(**kw):
            model = q.direction(bank, labels, x, probes, chart_options=kw)
            offset = 0
            out = {}
            for name,data in groups.items():
                sl = slice(offset,offset+len(data[0]))
                out[name] = dict(pair=model["pair"][sl],prior=model["prior"][sl],scale=model["scale"],
                                 weights={"full":model["weights"]["full"][sl]})
                offset = sl.stop
            return out
        mean = fit()
        power = mean["primary"]["scale"]
        for name,data in groups.items():
            a = mean[name]["pair"][:,0]
            result["cohorts"][name].update(baseline=int((a==data[4]).sum()))
            result["cohorts"][name][wording] = {}
        for axis,model in [("mean",mean),("ones_rms",fit(chart_pole=ones)),
                           ("ones_matched",fit(chart_pole=ones,power=power))]:
            for name,data in groups.items():
                stats, rows = evaluate(data,model[name],mean[name],wording=="original" and axis=="mean")
                result["cohorts"][name][wording][axis] = stats
                if rows:
                    records[name] = rows
        if wording=="original":
            rng = np.random.default_rng(34221)
            controls = {k:[] for k in groups}
            for _ in range(32):
                alt = fit(chart_pole=rng.choice([-1.,1.],size=len(ones)),power=power)
                for name,data in groups.items():
                    report,_ = evaluate(data,alt[name],mean[name],costs=False)
                    controls[name].append([report[k] for k in ("correct","changed_sets","changed_predictions")])
            for name, scores in controls.items():
                result["cohorts"][name]["sign_controls"] = scores
    for row,point in zip(records["nested"],points,strict=True):
        row["s7"] = point
    return result,records


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    out = p.parse_args().out
    out.mkdir(parents=True)
    summary,rows = study()
    q.write(out/"results.json",summary)
    q.write(out/"readings.json",rows)
    template = Path(__file__).with_name("pole.html").read_text(encoding="utf8")
    payload = json.dumps(dict(rows=rows,summary=summary,names=q.NAMES),allow_nan=False)
    (out/"audit.html").write_text(template.replace("__DATA__",payload.replace("<","\\u003c")),encoding="utf8")
