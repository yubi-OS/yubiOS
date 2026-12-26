"""Build a standalone Q55b semantic audit viewer from the public PR artifacts."""

import json
from pathlib import Path

from q55b_generate import parse

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "papers/data/rbf-field/q55"


def read(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))


def build():
    rows = read("replication-rows")
    summary = read("replication-results")
    open_results = read("regression")["open_judgments"]
    for r in rows:
        r["panel"] = "blind" if r["id"].startswith("b") else "controlled"
        r["decoded"] = {key: parse(r[key]) for key in ("initial", "first", "revision")}
        assert all(r["decoded"].values())
    for panel in ("blind", "controlled"):
        subset = [r for r in rows if r["panel"] == panel]
        stats = summary[panel]
        assert len(subset) == stats["n"]
        for name, field in (
            ("initial", "initial"),
            ("first", "revision_first"),
            ("revision", "revision"),
        ):
            assert (
                sum(r["decoded"][name] == r["gold"] for r in subset)
                == stats[field]["frame"]
            )
    bundle = {
        "rows": rows,
        "results": {key: summary[key] for key in ("controlled", "blind")},
        "open": {
            "n": open_results["source"]["agreement"],
            "correct": open_results["q55"]["gold"],
            "agreement": open_results["q55"]["agreement"],
        },
    }
    packed = json.dumps(bundle, separators=(",", ":"), allow_nan=False).replace(
        "<", r"\u003c"
    )
    path = BASE / "work55/ssm-q55.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(HTML.replace("@@DATA@@", packed), encoding="utf-8")


HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>Q55b · Recovering the event</title>
<style>
*{box-sizing:border-box}
:root{--paper:#f7f7f2;--ink:#142d33;--green:#076757;--muted:#506165;--line:#d4dbd6;--red:#942f28;--salmon:#ffe7df;--teal:#d7f2e7}
body{background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,sans-serif;margin:0;font-variant-numeric:tabular-nums}
main{width:min(1100px,94%);margin:auto;padding:28px 0 50px}
header,.flex,.label,.pager,.status{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
header,.label,.small{font:600 12px/1.45 ui-monospace,monospace;letter-spacing:.055em;text-transform:uppercase}
header{border-bottom:2px solid;padding-bottom:14px}h1{font:normal clamp(35px,6vw,63px)/1.04 Georgia,serif;letter-spacing:-.04em;margin:28px 0 12px}
h2{font:normal 29px/1.2 Georgia,serif;margin:0}
p{margin:0} .intro{max-width:760px;font-size:16px;color:var(--muted)}
.tabs{display:flex;margin:22px 0 0;gap:6px}button,select,input{background:white;color:inherit;font:inherit;border:1px solid #a5b3af;border-radius:6px;min-height:42px;padding:8px 12px;max-width:100%}
button,select,summary{cursor:pointer}button:disabled{opacity:.5;cursor:auto}
button[aria-pressed="true"],button:enabled:hover{background:var(--ink);color:white;border-color:var(--ink)}
:focus-visible{outline:3px solid #af5a0b;outline-offset:3px}
.dash{display:grid;grid-template-columns:1fr 1.35fr;gap:23px;background:var(--ink);color:white;padding:24px;margin:12px 0 16px;border-radius:11px}
.dash strong{font-size:clamp(42px,6vw,64px);letter-spacing:-.06em;font-weight:500;line-height:1.3}
.dash .small{color:#a8dacf}.note{color:#deede9;max-width:32em}
.bar{height:6px;background:#355059;border-radius:9px;margin:5px 0 11px;overflow:hidden}
.bar i{display:block;height:100%;background:#a4c3c5}.bar:last-child i{background:#84e4b9}
aside{border-left:3px solid #b37333;padding:4px 0 4px 14px;font-size:14px}
.tools{display:flex;gap:10px;margin:16px 0 10px;flex-wrap:wrap;align-items:end}
.tools label{flex:1 1 205px;color:var(--muted);font-size:13px}
input,select{display:block;width:100%;color:var(--ink);font-size:15px;margin-top:4px}
section{margin-top:30px}.status{font-size:14px;color:var(--muted);margin:16px 0 10px}
details{background:white;border:1px solid var(--line);border-radius:9px;margin-bottom:9px}
summary{padding:14px 16px;display:grid;grid-template-columns:70px 1fr auto 13px;align-items:center;gap:14px;list-style:none}
summary::-webkit-details-marker{display:none}
summary:after{content:"+";font-size:21px;color:var(--muted)}details[open] summary:after{content:"−"}
details[open] summary{border-bottom:1px solid var(--line)}
.verdict{font-size:13px;font-weight:650;padding:4px 9px;border-radius:5px;background:var(--teal);color:var(--green)}
.bad{background:var(--salmon);color:var(--red);font-weight:650}
.inside{padding:16px}.texts{display:grid;gap:8px;margin-bottom:18px}
.texts p{display:grid;grid-template-columns:170px auto;gap:8px}
.texts span:first-child{font-size:13px;color:var(--muted)}
table{border-collapse:collapse;font-size:14px;width:100%;text-align:left;table-layout:fixed}
td,th{padding:7px 10px;border-top:1px solid var(--line);overflow-wrap:anywhere}
thead th{border-top:0;background:#edf2ee}td.bad:before{content:"× "}.legend{font-size:13px;color:var(--muted);margin-top:10px}
.pager{margin-top:16px}footer{margin-top:26px;border-top:1px solid var(--line);padding-top:12px;color:var(--muted);font-size:13px}
@media(max-width:700px){.dash{grid-template-columns:1fr;padding:18px;gap:14px}.tools label{flex-basis:100%}.tabs button{flex:1;padding:8px;font-size:14px}
summary{grid-template-columns:1fr 1fr 14px;padding:12px;gap:9px}
summary .sentence{grid-column:1/-1;grid-row:2}.verdict{white-space:nowrap;justify-self:end}
.inside{padding:10px}.texts p{grid-template-columns:1fr;gap:0}td,th{font-size:12px;padding:6px 3px}
th:first-child{width:21%}header{font-size:11px}.pager button{padding:8px;font-size:14px}}
</style></head>
<body><main><header><span>SSM &nbsp; / &nbsp; Q55b</span><span>Decoder audit · PR 342</span></header>
<h1>Who did what to whom?</h1>
<p class="intro">Compare the original sentence with the first draft and the sentence chosen after re-embedding. A complete recovery requires all six event fields to match, even if the wording changes.</p>
<div class="tabs" role="group" aria-label="Evaluation set"><button id="blind" aria-pressed="true">Independent paraphrases</button><button id="controlled" aria-pressed="false">Controlled sentences</button></div>
<div class="dash"><div><div class="small">Complete facts recovered</div><strong id="total"></strong><p id="note" class="note"></p></div><div id="bars"></div></div>
<aside id="limits"></aside>
<section aria-label="Sentence inspector"><div class="flex"><h2>Inspect the evidence</h2><span class="small" id="changes"></span></div>
<div class="tools">
<label>Selected result<select id="filter"><option value="all">All examples</option><option value="bad">Any error</option><option value="swap">Roles reversed</option><option value="verb">Incorrect action</option><option value="good">Complete recovery</option><option value="fix">Feedback fixed the draft</option><option value="lost">Feedback broke the draft</option></select></label>
<label>Search the input or output<input type="search" id="query" placeholder="Name, word or example ID"></label>
<button id="clear">Clear filters</button></div>
<div class="status"><span id="count" role="status"></span><span>Open a sentence to compare all six fields.</span></div>
<div id="list"></div><div class="pager"><button id="prev">Previous</button><span id="page"></span><button id="next">Next</button></div>
</section><footer>Offline review of frozen results. Baseline uses the corrected original generator and the same selector. First draft and selected text come from the revised generator. All inputs use the same limited event vocabulary. An inferred event is unverified.</footer></main>
<script type="application/json" id="data">@@DATA@@</script>
<script>
"use strict";
const data=JSON.parse(document.getElementById("data").textContent),$=id=>document.getElementById(id);
const fields={actor:"Actor",recipient:"Recipient",verb:"Action",count:"Count",item:"Item",negative:"Polarity"};
let panel="blind",page=0;
const size=8;
function node(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
const equal=(r,k)=>Object.keys(fields).every(f=>r.decoded[k][f]===r.gold[f]);
const swap=r=>r.gold.actor===r.decoded.revision.recipient&&r.gold.recipient===r.decoded.revision.actor;
function keep(r){
 const good=equal(r,"revision"),first=equal(r,"first"),q=$("query").value.trim().toLowerCase();
 const f={all:true,bad:!good,swap:swap(r),verb:r.gold.verb!==r.decoded.revision.verb,good,fix:good&&!first,lost:first&&!good};
 return r.panel===panel&&f[$("filter").value]&&[r.id,r.text,r.first,r.initial,r.revision].join(" ").toLowerCase().includes(q);
}
function example(r,open){
 const d=node("details");d.open=open;
 const result=equal(r,"revision"),s=node("summary");
 s.append(node("span",r.id,"small"),node("span",r.text,"sentence"),node("span",result?"All fields match":swap(r)?"Roles reversed":"Field mismatch",result?"verdict":"verdict bad"));
 const body=node("div",undefined,"inside"),txt=node("div",undefined,"texts");
 for(const [id,name] of [["initial","Baseline selected"],["first","Revised first draft"],["revision","Revised selected"]]){
  const p=node("p");p.append(node("span",name),node("span",r[id]));txt.append(p);
 }
 const t=node("table");t.setAttribute("aria-label","Field comparison for "+r.id);
 const head=t.createTHead().insertRow();
 for(const name of ["Field","Gold","Baseline","First draft","Selected"]){const th=node("th",name);th.scope="col";head.append(th)}
 const b=t.createTBody();
 for(const [key,name] of Object.entries(fields)){
  const tr=b.insertRow(),th=node("th",name);th.scope="row";tr.append(th);
  for(const o of [r.gold,r.decoded.initial,r.decoded.first,r.decoded.revision]){
    tr.append(node("td",key==="negative"?(o[key]?"Denied":"Affirmed"):o[key],o[key]!==r.gold[key]?"bad":""));
  }
 }
 body.append(txt,t,node("p","× marks a field that differs from the gold annotation. A role reversal may also involve an action error.","legend"));d.append(s,body);return d;
}
function render(){
 const stats=data.results[panel],r=stats.revision,change=stats.vs_revision_first;
 for(const k of ["blind","controlled"])$(k).setAttribute("aria-pressed",String(panel===k));
 $("total").textContent=r.frame+" / "+stats.n;
 $("note").textContent=r.swapped+" role reversals. "+(stats.n-r.fields.verb)+" action errors. "+r.exact_text+" verbatim matches.";
 $("changes").textContent=change.rescues+" fixed · "+change.losses+" lost vs draft";
 $("bars").replaceChildren();
 for(const [title,n] of [["Corrected baseline",stats.initial.frame],["First draft",stats.revision_first.frame],["Exact fact among candidates",r.available],["Selected after feedback",r.frame]]){
  const label=node("div",undefined,"flex");label.append(node("span",title),node("b",n+" / "+stats.n));
  const bar=node("div",undefined,"bar"),fill=node("i");fill.style.width=(n/stats.n*100)+"%";bar.append(fill);$("bars").append(label,bar)
 }
 const o=data.open;
 $("limits").textContent="Conservative mode accepted "+r.eligible+" of "+stats.n+" examples in this set. On separate unrestricted prose, the reader retained "+o.agreement+" of "+o.n+" original decisions and answered "+o.correct+" of "+o.n+" correctly.";
 const rows=data.rows.filter(keep),last=Math.max(1,Math.ceil(rows.length/size));
 page=Math.min(last-1,page);
 $("list").replaceChildren(...rows.slice(page*size,(page+1)*size).map((r,i)=>example(r,i===0)));
 $("count").textContent=rows.length?((page*size+1)+"–"+Math.min((page+1)*size,rows.length)+" of "+rows.length+" examples"):"No matching examples";
 $("page").textContent="Page "+(page+1)+" of "+last;
 $("prev").disabled=!page;$("next").disabled=page+1>=last;
}
function reset(){page=0;$("query").value="";$("filter").value="all";render()}
for(const k of ["blind","controlled"])$(k).onclick=()=>{panel=k;reset()};
$("filter").onchange=$("query").oninput=()=>{page=0;render()};
$("clear").onclick=reset;
function move(delta){page+=delta;render();$("filter").focus();$("count").scrollIntoView({block:"center"})}
$("prev").onclick=()=>move(-1);$("next").onclick=()=>move(1);
render()
</script></body></html>"""

if __name__ == "__main__":
    build()
