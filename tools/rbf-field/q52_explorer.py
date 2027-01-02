"""Build a standalone player from the completed Q52 ledgers, without running inference."""

import json
import sys
from pathlib import Path


def build(root, path):
    """Write a self-contained HTML trace for the first family of each panel."""
    root = Path(root)

    def load(name):
        return json.loads((root / name).read_text(encoding="utf-8"))

    from q52_data import block

    receipts = load("receipts.json")
    retry = load("retry.json")
    groups = {(i, u): (old, new) for i, u, old, new in load("groups.json")}
    if len(groups) != retry["messages"]:
        raise ValueError("Incomplete re-embedding index")
    changes = {
        (i, u, key): (before, after)
        for i, u, key, before, after, *_ in retry["changes"]
    }
    panels = []
    arms = ("nearest", "selector")
    for number, (name, i) in enumerate([("primary", 0), ("replication", 96)]):
        report = load(name + ".json")
        totals = report["totals"]["mixed"]
        metrics = []
        for label, key, old, new in [
            ("Oriented", "orientation", "oriented", "oriented"),
            ("Verified", "verified", "verified", "verified"),
            ("Delivered", "delivery", "nearest", "shrink"),
        ]:
            a, b = totals["nearest"][old], totals["selector"][new]
            delta = report["deltaAnd95"]["mixed"][key]
            if b - a != delta[0]:
                raise ValueError("Inconsistent panel counts")
            metrics.append([label, a, b, *delta])
        texts, pools, events, _, ids, _ = block(i)
        if texts != load(f"{i}.json"):
            raise ValueError("Observation ledger mismatch")
        blind = load(f"{i}.blind")
        checks = {}
        for arm in arms:
            log = receipts[i][f"mixed/{arm}/{arm}"]
            if [r[0] for r in log] != blind["plans"]["mixed"][arm]:
                raise ValueError("Purchase ledger mismatch")
            checks[arm] = {j: (slot, status) for j, slot, status, _ in log}
        mixed = pools["mixed"]
        if len(mixed) != 16:
            raise ValueError("Expected 16 observations")

        def claim(slot, ids=ids, events=events):
            if slot == -1:
                return "Abstained"
            if not 0 <= slot < 10:
                raise ValueError("Unknown slot")
            return " ".join(events[ids[slot]])

        rows = []
        for j in mixed:
            row = {
                "index": j,
                "input": texts[100 + j],
                "switch": blind["switched"][j],
                "confidence": blind["confidence"][j],
                "abstain": blind["slots"]["selector"][j] == -1,
            }
            for label, pos, arm in [
                ("nearest", 0, "nearest"),
                ("safe", 0, "nearest"),
                ("selector", 1, "selector"),
            ]:
                slot = blind["slots"][arm][j]
                asked, reply = checks[arm].get(j, (slot, "skipped"))
                if asked != slot:
                    raise ValueError("Checked claim differs from proposal")
                item = {"claim": claim(slot), "reply": reply}
                if reply == "yes":
                    if not groups[i, slot][pos] or slot == -1:
                        raise ValueError("Missing verified message")
                    key = "nearest" if label == "nearest" else "shrink"
                    first = blind["read"][key][slot]
                    before, second = changes.get((i, slot, key), (first, first))
                    if before != first:
                        raise ValueError("Readback ledger mismatch")
                    item.update(
                        text=texts[158 + slot],
                        sealed=first == slot,
                        second=second == slot,
                        decoded=claim(second),
                    )
                row[label] = item
            rows.append(row)
        panels.append(
            {
                "name": name.title(),
                "block": i,
                "n": report["n"],
                "eligible": totals["selector"]["eligible"],
                "checks": totals["selector"]["checks"],
                "metrics": metrics,
                "safeMetrics": [[label, a, a, 0, 0, 0] for label, a, *_ in metrics[:2]]
                + [
                    [
                        "Delivered",
                        totals["nearest"]["nearest"],
                        totals["nearest"]["shrink"],
                        *report["deltaAnd95"]["mixed"]["reader"],
                    ]
                ],
                "safeSecond": retry["counts"][number][0],
                "rows": rows,
                "second": [retry["counts"][number][j][j] for j in (0, 1)],
            }
        )
    payload = json.dumps(
        panels, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", r"\u003c")
    Path(path).write_text(HTML.replace("@@PANELS@@", payload), encoding="utf-8")


HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SSM · Direction and delivery</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f5ef;color:#152f32;font:15px/1.5 system-ui,sans-serif}
main,header>div{width:min(1180px,94%);margin:auto}header{background:#102e32;color:white}
header>div,.flex,.bar{display:flex;justify-content:space-between;align-items:center;gap:12px}
header>div{min-height:61px}strong{font-weight:640}header strong{display:flex;align-items:center;gap:12px}
.tag,small,th{font:600 11px/1.45 ui-monospace,monospace;letter-spacing:.075em;text-transform:uppercase}
header .tag{color:#9ce9cf}main{padding:28px 0 42px}h1,h2,h3,p{margin:0}
h1{font:normal clamp(34px,4vw,56px)/1.08 Georgia,serif;letter-spacing:-.04em}h2{font-size:18px}
p,.muted,small,th{color:#4e6566}p{font-size:14px}.lead{margin:6px 0 21px}
.grid,.choice{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
button{cursor:pointer;color:inherit;background:white;border:1px solid #ccd6d1;text-align:left;font:inherit;border-radius:9px}
button:hover{background:#eef6f1}button:focus-visible{outline:3px solid #d88a23;outline-offset:2px}
.panel{padding:15px 20px;display:block;width:100%;font-variant-numeric:tabular-nums}
.panel[aria-pressed=true]{box-shadow:inset 0 0 0 1px #087260;border-color:#087260;background:#f8fffb}
.panel .flex b{font-size:18px}.panel[aria-pressed=true] .pick{color:#006253}
table{width:100%;border-collapse:collapse;margin:9px 0 6px;font-size:14px}
th,td{text-align:right;padding:3px 0}th:first-child,td:first-child{text-align:left}
td{border-top:1px solid #e1e6e2}td:nth-child(3){color:#006253;font-weight:700}
.panel p{font-size:12px}.note{margin:10px 0 24px;font-size:13px}
.modes{display:flex;gap:8px}.modes button{padding:8px 13px;font-weight:650;font-size:14px}.modes button[aria-pressed=true]{background:#102e32;color:white}#summary{margin:10px 0 18px;color:#173e3a}.bar{margin-bottom:12px;flex-wrap:wrap}.bar button{padding:6px 14px;border-radius:6px}
.bar nav{display:flex;gap:7px;align-items:center}button:disabled{cursor:default;opacity:.4}
#position{font:13px ui-monospace,monospace;min-width:64px;text-align:center}
.work{display:grid;grid-template-columns:minmax(240px,31%) minmax(0,1fr);background:white;border:1px solid #cfd9d4;border-radius:12px;overflow:hidden}
#list{border-right:1px solid #d6dfda;overflow-y:auto;max-height:570px;scrollbar-width:thin}
#list button{border:0;border-radius:0;border-bottom:1px solid #e3e9e5;padding:13px 17px;width:100%;display:block}
#list button[aria-pressed=true]{background:#e1f4ec;box-shadow:inset 4px 0 #087260}
.clip{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:13px;margin-top:6px}
article{padding:22px 25px;min-width:0}.quote{font:normal clamp(21px,2.1vw,29px)/1.3 Georgia,serif;margin:9px 0 19px;overflow-wrap:anywhere}
.pill{display:inline-block;padding:3px 8px;background:#edf0ee;color:#506061;border-radius:5px;font-size:12px;font-weight:600}
.good{background:#d8f2e7;color:#005746}.bad{background:#fff0dd;color:#8b4109}
.choice{gap:0;border:1px solid #d8e2dd;border-radius:8px;overflow:hidden}
.side{padding:15px 17px;overflow-wrap:anywhere;min-width:0}
.side+ .side{border-left:1px solid #d8e2dd;background:#f6fbf9}
h3{font-size:15px;margin-bottom:7px}.stage{border-top:1px solid #dce4df;margin-top:11px;padding-top:9px}
.stage>div{margin-top:5px}.stage .muted{font-size:13px}.out{font-family:Georgia,serif;font-size:17px}
.status{display:flex;gap:9px;align-items:center;justify-content:space-between;margin-top:4px;font-size:13px}
.explain{padding:18px 0 0;font-size:13px}details{margin-top:18px;font-size:14px}
summary{cursor:pointer;font-weight:650}details p{margin-top:8px;max-width:860px}
@media(max-width:850px){.grid,.work{grid-template-columns:1fr}#list{display:flex;max-height:none;overflow-x:auto;border-bottom:1px solid #d6dfda;border-right:0}
#list button{flex:0 0 220px;border-right:1px solid #d6dfda}.grid{gap:10px}.panel{padding:12px}}
@media(max-width:540px){main{padding:19px 0}header strong{font-size:13px}header .tag{font-size:10px}
.choice{grid-template-columns:1fr}.side+ .side{border-left:0;border-top:1px solid #d8e2dd}
article{padding:15px}table{font-size:12px}th{font-size:9px;letter-spacing:0}.side{padding:12px}
.bar nav{width:100%;justify-content:space-between}.panel .flex b{font-size:16px}}
</style></head><body>
<header><div><strong><svg width="30" height="30" viewBox="0 0 32 32" fill="none" aria-hidden="true">
<circle cx="8" cy="10" r="4" stroke="#9ce9cf" stroke-width="2"/><circle cx="24" cy="22" r="4" stroke="#9ce9cf" stroke-width="2"/>
<path d="M12 10h15l-4-4m-3 16H5l4 4" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
Small Semantic Model</strong><span class="tag">Q52 · Offline replay</span></div></header>
<main><h1>Direction and delivery</h1>
<p class="lead">Compare two ways to preserve who did what to whom. Choose a policy and follow a recorded observation from proposal to readback.</p>
<div class="modes"><button id="safe">Default reader</button><button id="selector">Experimental selector</button></div>
<p id="summary" aria-live="polite"></p>
<div class="grid" id="panels" aria-label="Choose a test panel"></div>
<p class="note">Full mixed panels · Sealed counts of eligible directions. Changes and 95% intervals use paired family resampling. The second pass re-embedded verified messages separately.</p>
<div class="bar"><h2 id="heading"></h2><nav aria-label="Browse observations"><button id="prev">← Previous</button><span id="position"></span><button id="next">Next →</button></nav></div>
<section class="work"><div id="list" role="group" aria-label="Observations in recorded order"></div>
<article id="trace" aria-live="polite"></article></section>
<details><summary>How to read this experiment</summary>
<p>Each example family contains twelve directed statements and four controls. Six directions are eligible. Each policy can purchase eight source checks. An unchecked proposal has no verification outcome.</p>
<p>The selector can switch from nearest to a grammatical estimate when the two disagree and the trust checks pass. Its score ranks orientation confidence. Only a matching positive record from the simulated source can authorize the short passive sentence.</p>
<p>The sealed receiver used the first embedding bank. The second pass used an independent embedding of the same emitted sentence. A match means the receiver recovered the verified direction. All examples are stored results. This page runs no live model and sends no requests.</p></details>
</main>
<script type="application/json" id="records">@@PANELS@@</script>
<script>
const source=JSON.parse(document.getElementById('records').textContent), $=id=>document.getElementById(id);
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const sign=x=>x>0?'+'+x:String(x).replace('-','−');
const pill=(s,c='')=>'<span class="pill '+c+'">'+esc(s)+'</span>';
const labels={yes:'Verified',no:'Rejected',unknown:'Unknown',conflict:'Conflict',skipped:'Unchecked'};
const color=s=>s==='yes'?'good':s==='skipped'?'':'bad';
let p=0,j=0,panels=[],policy='safe';
function change(mode){
 policy=mode;
 const safe=mode==='safe', previous=j;
 panels=source.map(a=>({...a,metrics:safe?a.safeMetrics:a.metrics,second:safe?a.safeSecond:a.second,rows:a.rows.map(r=>safe?{...r,selector:r.safe,switch:false,abstain:r.nearest.claim==='Abstained'}:r)}));
 for(const id of ['safe','selector'])$(id).setAttribute('aria-pressed',id===mode);
 $('summary').textContent=safe?'Changing only the passive reader preserved 10 more directions on the primary panel and 18 more on replication. Both policies checked the same observations.':'The selector changed proposals and purchases. Delivery rose on both panels, but it oriented five fewer directions on replication.';
 $('panels').replaceChildren();panels.forEach(panel);choose(p);show(previous);
}
function panel(a,i){
 const b=document.createElement('button');b.className='panel';
 b.innerHTML=`<span class="flex"><b>${a.name}</b><span class="tag pick"></span></span>
 <p>${a.n} families · ${a.eligible} eligible directions · ${a.checks} checks per policy</p>
 <table><thead><tr><th>Sealed</th><th>Nearest</th><th>SSM</th><th>Change</th><th>95% interval</th></tr></thead><tbody>${a.metrics.map(([label,x,y,d,lo,hi])=>`<tr><td>${label}</td><td>${x}</td><td>${y}</td><td>${sign(d)}</td><td>[${sign(lo)}, ${sign(hi)}]</td></tr>`).join('')}</tbody></table>
 <p>Second pass delivered &nbsp; <b>${a.second[0]}</b> nearest &nbsp;·&nbsp; <b>${a.second[1]}</b> SSM</p>`;
 b.onclick=()=>choose(i);$('panels').append(b);
}
function choose(i){
 p=i;const a=panels[p];[...$('panels').children].forEach((b,n)=>{b.setAttribute('aria-pressed',n===p);b.querySelector('.pick').textContent=n===p?'Selected':'Explore →'});
 $('heading').textContent=a.name+' · Example family '+a.block;
 $('list').replaceChildren();
 a.rows.forEach((r,n)=>{const b=document.createElement('button');b.innerHTML=`<span class="flex"><small>Row ${String(n+1).padStart(2,'0')}</small>${pill(labels[r.selector.reply],color(r.selector.reply))}</span><span class="clip">${esc(r.input)}</span>`;b.onclick=()=>show(n);$('list').append(b)});
 show(0);
}
function side(x,title){
 const match=v=>pill(v?'Match':'Miss',v?'good':'bad');
 return `<section class="side"><h3>${title}</h3><small>Proposed direction</small><div>${esc(x.claim)}</div>
 <div class="stage"><small>Source check</small><div>${pill(labels[x.reply],color(x.reply))}</div></div>
 ${x.reply==='yes'?`<div class="stage"><small>Emitted text</small><div class="out">${esc(x.text)}</div></div>
 <div class="stage"><small>Receiver</small><div class="status">Sealed bank ${match(x.sealed)}</div>
 <div class="status">Second pass ${match(x.second)}</div><div class="muted">Read as “${esc(x.decoded)}”</div></div>`:
 '<div class="stage"><small>Output withheld</small><div class="muted">No text emitted or read back.</div></div>'}</section>`
}
function show(n){
 j=n;const a=panels[p],r=a.rows[j];$('prev').disabled=j===0;$('next').disabled=j===a.rows.length-1;
 $('position').textContent=(j+1)+' / '+a.rows.length;
 const list=$('list');[...list.children].forEach((b,k)=>b.setAttribute('aria-pressed',k===j));
 const b=list.children[j],rect=b.getBoundingClientRect(),box=list.getBoundingClientRect();
 if(rect.bottom>box.bottom||rect.top<box.top)list.scrollTop+=rect.top-box.top;
 if(rect.right>box.right||rect.left<box.left)list.scrollLeft+=rect.left-box.left;
 $('trace').innerHTML=`<div class="flex"><small>Observation · index ${r.index}</small>${pill(r.abstain?'Abstained':r.switch?'Switched direction':'Kept nearest',r.switch?'bad':'')}</div>
 <div class="quote">${esc(r.input)}</div><div class="choice">${side(r.nearest,'Nearest baseline')}${side(r.selector,policy==='safe'?'SSM · default reader':r.abstain?'SSM · abstained':r.switch?'SSM · grammatical':'SSM · nearest')}</div>
 <p class="explain">${policy==='safe'?'The default keeps the baseline claim, source check and text. It changes how the independently embedded passive sentence is read.':'Experimental orientation score '+r.confidence.toFixed(3)+' · Each policy chooses its own checks. SSM uses the corrected passive reader.'}</p>`;
}
$('safe').onclick=()=>change('safe');$('selector').onclick=()=>change('selector');$('prev').onclick=()=>show(j-1);$('next').onclick=()=>show(j+1);change('safe');
</script></body></html>"""


if __name__ == "__main__":
    build(*sys.argv[1:])
