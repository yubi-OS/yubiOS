"""Generate an offline, row-level comparison from the Q56 public record."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from q55_frames import FIELDS
from q55b_generate import parse

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "papers/data/rbf-field/q56"
METHODS = ("first", "cosine", "q56")


def prepare(rows):
    if Counter(r["panel"] for r in rows) != {
        "fresh": 96,
        "development": 80,
        "controlled": 256,
    }:
        raise ValueError("expected the full comparison")
    pairs = defaultdict(list)
    cases = []
    seen = set()
    for row in rows:
        gold = row["gold"]
        if set(gold) != set(FIELDS) or row["id"] in seen:
            raise ValueError("missing fields or repeated ID")
        seen.add(row["id"])
        options = row["options"]
        if not (1 <= len(options) <= 9 and row["first"] == options[0]):
            raise ValueError("unexpected candidate list")
        frames = [parse(s) for s in options]
        correct = [i for i, frame in enumerate(frames) if frame == gold]
        if bool(correct) != row["available"]:
            raise ValueError("inconsistent coverage")
        ids = {k: options.index(row[k]) for k in METHODS}
        case = {
            **{k: row[k] for k in ("id", "text", "panel", "gold", "options")},
            "index": ids,
            "decoded": {k: frames[i] for k, i in ids.items()},
            "correct": correct,
        }
        cases.append(case)
        if row["panel"] == "fresh":
            pairs[frozenset((gold["actor"], gold["recipient"]))].append(case)
    if Counter(map(len, pairs.values())) != {1: 32, 2: 32}:
        raise ValueError("expected 32 matched swaps and 32 singletons")
    for group in pairs.values():
        if len(group) == 2:
            x, y = group
            a, b = x["gold"]["actor"], x["gold"]["recipient"]
            if {**x["gold"], "actor": b, "recipient": a} != y["gold"] or x[
                "text"
            ].replace(a, "@").replace(b, a).replace("@", b) != y["text"]:
                raise ValueError("unexpected swap")
            x["other"], y["other"] = y["id"], x["id"]
    return cases


def build():
    rows = json.loads((DATA / "rows.json").read_text(encoding="utf-8"))
    packed = json.dumps(prepare(rows), separators=(",", ":"), allow_nan=False)
    path = BASE / "work56/ssm-q56.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        HTML.replace("@@ROWS@@", packed.replace("<", r"\u003c")), encoding="utf-8"
    )


HTML = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>SSM Q56 · Direction under selection</title>
<style>
*{box-sizing:border-box}
:root{--ink:#132d36;--muted:#51646a;--rule:#c9d6d5;--paper:#f6f7f3;--blue:#214cc5;--teal:#056957;--loss:#9b321c}
body{margin:0;color:var(--ink);background:var(--paper);font:15px/1.46 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1200px,94%);margin:auto;padding:24px 0 40px}
header,.flex,nav,.controls,.legend{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
header,.flex{justify-content:space-between}
header,.label{font:600 12px/1.45 ui-monospace,monospace;letter-spacing:.07em;text-transform:uppercase}
header{padding-bottom:12px;border-bottom:2px solid}
h1,h2,h3,p{margin:0}h1,h2{font:normal clamp(36px,5vw,61px)/1.08 Georgia,serif;letter-spacing:-.04em}
h1{margin:24px 0 9px}h2{font-size:29px;letter-spacing:-.03em}
.intro{max-width:770px;color:var(--muted);font-size:16px}
nav{margin:21px 0 12px}button,input,select{font:inherit;color:inherit;background:white;min-height:40px;max-width:100%;border:1px solid #a6b6b9;border-radius:6px;padding:7px 12px}
button,select,summary{cursor:pointer}button:disabled{opacity:.5;cursor:auto}
button:enabled:hover,button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}
:focus-visible{outline:3px solid #c46208;outline-offset:4px}
.stats{background:var(--ink);color:white;border-radius:12px;display:grid;grid-template-columns:1fr 1fr 1fr;padding:24px 0}
.stats article{padding:0 24px;border-left:1px solid #3c545e}.stats article:first-child{border:none}
.stats .label{color:#a4d9cd}.score{font:500 clamp(36px,4vw,51px)/1.26 system-ui;letter-spacing:-.05em}
.delta{font-size:13px;color:#d2e6e4}.track{height:7px;margin:10px 0;border-radius:10px;background:#39545a;position:relative}
.track i{display:block;background:#92e0c3;height:100%;border-radius:10px}
.track b{position:absolute;top:-3px;height:13px;width:2px;background:#fff}
aside{margin:12px 0 26px;border-left:3px solid #bf7d44;padding-left:10px;color:var(--muted);font-size:14px}
.layout{display:grid;grid-template-columns:1fr 1.14fr;align-items:start;gap:24px}
.layout>*{min-width:0}.controls{margin:15px 0 9px;display:grid;grid-template-columns:1fr 1fr}
label{font-size:13px;color:var(--muted)}input,select{display:block;width:100%;font-size:14px;color:var(--ink);margin-top:4px}
.wide{grid-column:1/-1}
.legend{font-size:13px;margin:14px 0;color:var(--muted);gap:7px 12px}
.legend i{display:inline-block;width:20px;text-align:center;border-radius:4px;margin-right:5px;font-style:normal;font-weight:bold}
.kept{background:#dceae4;color:#245243}.fixed{background:#087563;color:white}.broke{background:#ab391f;color:white}.miss{background:#f9dfc1;color:#733d0c}
#grid{display:grid;grid-template-columns:repeat(12,1fr);gap:5px}
#grid button{font-size:15px;display:grid;place-items:center;font-weight:600;aspect-ratio:1.1;width:100%;min-height:0;padding:0;border-radius:4px;border:0}
#grid [aria-current=true]{outline:2px solid var(--blue);outline-offset:1px;box-shadow:inset 0 0 0 2px white}
#grid button:focus-visible{outline:3px solid #9c4a00;outline-offset:1px}
#grid button:enabled:hover{background:var(--ink);color:white}
.quiet{font-size:13px;color:var(--muted)}#count{margin:13px 0}
#detail{background:white;border:1px solid var(--rule);padding:20px;border-radius:10px;min-height:140px}
#detail .label{color:var(--muted)}
#detail button{font-size:14px;padding:5px 10px;min-height:35px}
#source{font:normal 23px/1.28 Georgia,serif;letter-spacing:-.02em;margin:13px 0}
#outcome{font-size:14px;color:var(--muted);margin:9px 0 15px}
#sentences p{font-size:14px;display:grid;grid-template-columns:95px 1fr;border-top:1px solid #e7ebe9;padding:7px 0;gap:7px}
table{margin:9px 0;border-collapse:collapse;width:100%;font-size:13px;table-layout:fixed;text-align:left}
th,td{padding:6px 5px;border-bottom:1px solid #dfe5e4;overflow-wrap:anywhere}
thead{background:#eef3f1}.wrong{color:var(--loss);background:#fff1e9;font-weight:600}
summary{font-size:14px;font-weight:600;margin:14px 0;padding:9px 0 0;border-top:1px solid var(--rule)}
ol{padding-left:25px;font-size:14px}li{padding:6px 0;border-bottom:1px solid #eef1ef}
.chip{display:inline-block;font-size:12px;padding:1px 6px;background:#e6eef1;color:#264955;border-radius:4px;margin:3px 0 1px 6px}
.chip.yes{background:#d7f3e7;color:var(--teal)}.chip.current{background:#e0ebff;color:#173d9f}
#other{margin-top:13px;padding:13px;background:#f1f5fa;border-radius:6px;font-size:14px}
#other p{margin-top:6px}footer{border-top:1px solid var(--rule);margin-top:24px;padding-top:12px}
@media(max-width:925px){.layout{grid-template-columns:1fr}.stats article{padding:0 15px}#grid{grid-template-columns:repeat(16,1fr)}}
@media(max-width:680px){.stats{grid-template-columns:1fr;padding:3px 15px}.stats article{padding:12px 0;border-left:0;border-top:1px solid #39545a}
.stats .score{font-size:32px}.stats .track{margin:6px 0;height:5px}.track b{height:11px}nav{gap:5px}nav button{flex:1;padding:6px;font-size:13px}
#grid{grid-template-columns:repeat(10,1fr)}#detail{padding:12px}
#source{font-size:21px}th,td{font-size:12px;padding:5px 2px}th:first-child{width:22%}#sentences p{grid-template-columns:77px 1fr}
#grid button{font-size:13px}select{padding:7px}header{font-size:11px}}
@media(max-width:390px){.controls{grid-template-columns:1fr}#grid{grid-template-columns:repeat(8,1fr)}}
</style></head>
<body><main>
<header><span>SSM &nbsp; / &nbsp; Q56</span><span>Selector audit · PR 342</span></header>
<h1>Who acted on whom?</h1>
<p class="intro">The two selectors chose from identical lists. Compare their choices against the intended actor, recipient, action, quantity, item and polarity. All examples use a fixed event vocabulary.</p>
<nav aria-label="Evaluation panel">
<button data-panel="fresh" aria-pressed="true">Fresh</button>
<button data-panel="development" aria-pressed="false">Development</button>
<button data-panel="controlled" aria-pressed="false">Controlled</button>
</nav>
<section id="stats" class="stats" aria-label="Q56 full-panel scores"></section>
<aside id="note"></aside>
<div class="layout">
<section aria-label="Case map">
<div class="flex"><h2>Case map</h2><button id="clear">Reset filters</button></div>
<div class="controls">
<label>Scoring rule<select id="metric"><option value="fact">Complete fact</option><option value="role">Directed roles</option></select></label>
<label>Selection result<select id="filter">
<option value="all">All cases</option><option value="fixed">Fixed</option><option value="broke">Lost</option>
<option value="kept">Kept correct</option><option value="miss">Both wrong</option>
<option value="reverse">Q56 reversed roles</option><option value="offered">Correct fact passed over</option><option value="absent">Correct fact absent</option>
<option id="paired" value="paired">Matched swaps</option>
</select></label>
<label class="wide">Search input or selected text<input id="search" type="search" placeholder="Name, word or case ID"></label>
</div>
<div id="legend" class="legend"></div>
<p class="quiet">Each tile represents one sentence. Symbols show how Q56 compares with cosine on this scoring rule. Scores above use the entire panel.</p>
<div id="count" role="status" class="quiet"></div>
<div id="grid" role="group" aria-label="Matching examples"></div>
</section>
<section id="detail" aria-label="Selected case"></section>
</div><footer class="quiet">Offline review of frozen selections. The white tick on each bar marks the cosine result. Directed roles require both names in the correct order. Complete facts require all six fields. A generated statement remains unverified.</footer>
</main>
<script id="rows" type="application/json">@@ROWS@@</script>
<script>
"use strict";
const $=id=>document.getElementById(id);
const rows=JSON.parse($("rows").textContent), byId=new Map(rows.map(r=>[r.id,r]));
const fields={actor:"Actor",recipient:"Recipient",verb:"Action",count:"Count",item:"Item",negative:"Negated"};
const labels={first:"First",cosine:"Cosine",q56:"Q56"};
const legend={fixed:["+","Fixed"],broke:["−","Lost"],kept:["✓","Kept"],miss:["×","Both wrong"]};
const n=(tag,t,cls)=>{let e=document.createElement(tag);if(t!==undefined)e.textContent=t;if(cls)e.className=cls;return e};
const count=(list,f)=>list.filter(f).length;
const role=(r,k)=>r.gold.actor===r.decoded[k]?.actor&&r.gold.recipient===r.decoded[k]?.recipient;
const fact=(r,k)=>r.correct.includes(r.index[k]);
const reverse=r=>r.gold.actor===r.decoded.q56?.recipient&&r.gold.recipient===r.decoded.q56?.actor;
const ratio=(val,total)=>val+" / "+total;
const text=(r,k)=>r.options[r.index[k]];
let panel="fresh",current=[],shown=[],active;
const score=()=> $("metric").value==="role"?role:fact;
function state(r,fn=score()){
 const base=fn(r,"cosine"),now=fn(r,"q56");
 return now?(base?"kept":"fixed"):(base?"broke":"miss");
}
function summary(){
 const pairs=current.filter(r=>r.other&&r.id<r.other), available=count(current,r=>r.correct.length);
 $("stats").replaceChildren();
 const metrics=[["Directed roles",current,role],["Complete facts",current,fact]];
 if(pairs.length)metrics.push(["Both facts in a swap",pairs,(r,k)=>fact(r,k)&&fact(byId.get(r.other),k)]);
 else metrics.push(["Exact wording",current,(r,k)=>text(r,k)===r.text]);
 for(const [title,list,test] of metrics){
  const total=list.length,points=k=>count(list,r=>test(r,k)),cos=points("cosine"),q56=points("q56");
  const a=n("article"),bar=n("div",undefined,"track"),fill=n("i"),tick=n("b");
  fill.style.width=q56/total*100+"%";tick.style.left="calc("+cos/total*100+"% - 1px)";
  bar.append(fill,tick);a.append(n("p","Q56 · "+title,"label"),n("p",ratio(q56,total),"score"),bar,
   n("p","Cosine "+cos+" · First "+points("first")+" · "+(q56>cos?"+":"")+(q56-cos)+" vs cosine","delta"));
  $("stats").append(a);
 }
 const info={fresh:"Fresh wording covers 64 name pairs. For 32 pairs, only the names trade places. Each sentence was scored separately.",
 development:"The historical Q55b examples informed method selection. Treat these scores as development results.",
 controlled:"The corrected Q55b factorial tests combinations of role, negation, count and voice. This is a regression check."};
 $("note").textContent=info[panel]+" A correct fact was available in "+available+" of "+current.length+" lists.";
}
function matches(r){
 const q=$("search").value.toLowerCase().trim();
 return [r.id,r.text,...Object.keys(labels).map(k=>text(r,k))].join(" ").toLowerCase().includes(q)
}
function render(){
 const query=current.filter(matches),f=$("filter").value;
 $("legend").replaceChildren();
 for(const [key,[symbol,label]] of Object.entries(legend)){
  let item=n("span");item.append(n("i",symbol,key),label+" "+count(query,r=>state(r)===key));$("legend").append(item);
 }
 shown=query.filter(r=>f==="all"||state(r)===f||(f==="reverse"&&reverse(r))||
   (f==="offered"&&r.correct.length&&!fact(r,"q56"))||(f==="absent"&&!r.correct.length)||(f==="paired"&&r.other));
 if(!shown.includes(active))active=shown.find(r=>state(r)==="fixed")||shown[0];
 $("grid").replaceChildren();
 for(const r of shown){
  const k=state(r),[symbol,label]=legend[k],button=n("button",symbol,k);
  button.title=r.id+" · "+label+" · "+r.text;
  button.setAttribute("aria-label",button.title);button.dataset.id=r.id;
  button.onclick=()=>{active=r;inspect();if(innerWidth<926)$("detail").scrollIntoView({block:"start"})};
  $("grid").append(button)
 }
 inspect();
}
function inspect(){
 const detail=$("detail");detail.replaceChildren();
 const i=shown.indexOf(active),r=active;
 $("count").textContent=shown.length+" of "+current.length+" cases"+(r?" · Selected "+r.id:"");
 if(!r){detail.append(n("p","No matching cases. Change the search or clear the filters."));return}
 for(const e of $("grid").children)e.setAttribute("aria-current",String(e.dataset.id===r.id));
 const top=n("div",undefined,"flex"),moves=n("div",undefined,"flex");
 for(const [label,j] of [["Previous",i-1],["Next",i+1]]){
  const b=n("button",label);b.disabled=!shown[j];
  b.onclick=()=>{active=shown[j];inspect();const btn=$("detail").querySelectorAll("button")[label==="Next"?1:0];if(!btn.disabled)btn.focus({preventScroll:true})};moves.append(b);
 }
 top.append(n("span",r.id+" · "+legend[state(r)][1],"label"),moves);
 const source=n("p",r.text);source.id="source";
 const statuses=[role(r,"q56")?"Roles correct":reverse(r)?"Roles reversed":"Roles unresolved",fact(r,"q56")?"Complete fact":r.correct.length?"Correct fact passed over":"Correct fact absent"];
 const outcome=n("p",statuses.join(" · "));outcome.id="outcome";
 const sentences=n("div");sentences.id="sentences";
 for(const [k,label] of Object.entries(labels)){
  const p=n("p");p.append(n("strong",label+" #"+(r.index[k]+1)),n("span",text(r,k)));sentences.append(p)
 }
 const table=n("table"),head=table.createTHead().insertRow();table.setAttribute("aria-label","Field comparison");
 for(const title of ["Field","Target",...Object.values(labels)])head.append(n("th",title));
 const body=table.createTBody();
 for(const [key,title] of Object.entries(fields)){
  const row=body.insertRow();row.append(n("th",title));
  for(const obj of [r.gold,...Object.keys(labels).map(k=>r.decoded[k])]){
   const raw=obj?.[key],bad=raw!==r.gold[key],v=raw===undefined?"—":key==="negative"?(raw?"Yes":"No"):raw;
   row.append(n("td",(bad?"× ":"")+v,bad?"wrong":""));
  }
 }
 detail.append(top,source,outcome,sentences,table);
 if(r.other){
  const other=byId.get(r.other),box=n("div");box.id="other";
  const h=n("div",undefined,"flex"),b=n("button","Inspect "+other.id);
  b.onclick=()=>{if(!shown.includes(other)){$("search").value="";$("filter").value="paired"}active=other;render()};
  h.append(n("strong","Matched swap"),b);
  const dual=(fn,k)=>Number(fn(r,k))+Number(fn(other,k));
  box.append(h,n("p",other.text),n("p","Q56 chose “"+text(other,"q56")+"”"),
   n("p","Directed roles · Cosine "+dual(role,"cosine")+"/2 · Q56 "+dual(role,"q56")+"/2","quiet"),
   n("p","Complete facts · Cosine "+dual(fact,"cosine")+"/2 · Q56 "+dual(fact,"q56")+"/2","quiet"));
  detail.append(box);
 }
 const details=n("details"),ol=n("ol");details.append(n("summary","View all "+r.options.length+" frozen candidates"));
 r.options.forEach((s,j)=>{
  const li=n("li",s);
  if(r.correct.includes(j))li.append(n("span","Correct fact","chip yes"));
  for(const [k,label] of Object.entries(labels))if(j===r.index[k])li.append(n("span",label,k==="q56"?"chip current":"chip"));
  ol.append(li)
 });
 details.append(ol);detail.append(details);
}
function reset(){
 $("filter").value="all";$("metric").value="fact";$("search").value="";active=null;render();
}
function choose(name){
 panel=name;current=rows.filter(r=>r.panel===panel);$("paired").disabled=panel!=="fresh";
 for(const e of document.querySelectorAll("[data-panel]"))e.setAttribute("aria-pressed",String(e.dataset.panel===panel));
 summary();reset()
}
for(const e of document.querySelectorAll("[data-panel]"))e.onclick=()=>choose(e.dataset.panel);
$("filter").onchange=$("metric").onchange=$("search").oninput=render;
$("clear").onclick=reset;choose("fresh");
</script></body></html>
"""

if __name__ == "__main__":
    build()
