"""Build the local Q56 validation explorer solely from the published case rows."""

import json
from collections import Counter
from pathlib import Path

from q55b_generate import parse

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "papers/data/rbf-field/q56v/rows.json"
OUTPUT = BASE / "work56v/ssm-q56-validation.html"
ARMS = ("first", "cosine", "no_voice", "q56", "hard")
FIELDS = ("actor", "recipient", "verb", "count", "item", "negative")


def prepare(rows):
    """Read back controlled strings. Retain any unparsed row as an error."""
    if Counter(r["panel"] for r in rows) != {"primary": 96, "factor": 256}:
        raise ValueError("incomplete validation")
    seen = set()
    cases = []
    for row in rows:
        gold = row["gold"]
        key = (row["panel"], row["id"])
        if key in seen or set(gold) != set(FIELDS):
            raise ValueError("invalid case")
        seen.add(key)
        voice = row.get("voice")
        if row["panel"] == "factor" and voice not in ("active", "passive"):
            raise ValueError("missing controlled voice")
        actor_first = row["text"].index(gold["actor"]) < row["text"].index(
            gold["recipient"]
        )
        if row["order"] != ("actor_first" if actor_first else "recipient_first"):
            raise ValueError("inconsistent mention order")
        frames = {arm: parse(row[arm]) for arm in ARMS}
        if not row["available"] and gold in frames.values():
            raise ValueError("correct fact marked absent")
        case = {
            k: row[k]
            for k in (
                "panel",
                "id",
                "text",
                "gold",
                "order",
                "agree",
                "gap",
                "available",
                *ARMS,
            )
        }
        cases.append({**case, "voice": voice, "frames": frames})
    return cases


def build():
    rows = prepare(json.loads(DATA.read_text(encoding="utf-8")))
    payload = json.dumps(
        rows, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(
        HTML.replace("@@ROWS@@", payload.replace("<", r"\u003c")), encoding="utf-8"
    )


HTML = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline'">
<title>SSM · Direction and mutual exclusion</title>
<style>
*{box-sizing:border-box}
:root{--ink:#132e35;--pale:#f4f6f2;--paper:white;--line:#cbd6d3;--dim:#4b636a;--jade:#0b6e5c;--amber:#87330a}
body{margin:0;background:var(--pale);font:15px/1.45 system-ui,sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}
main{width:min(94%,1160px);margin:0 auto;padding:20px 0 32px}
header,nav,.row,.legend,.pair{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
header,.row{justify-content:space-between}
header{border-bottom:2px solid;padding-bottom:12px}
header,.label{font:600 12px/1.35 ui-monospace,monospace;text-transform:uppercase;letter-spacing:.06em}
h1,h2,p{margin:0}
h1,h2{font:normal clamp(34px,5vw,58px)/1.08 Georgia,serif;letter-spacing:-.038em}
h1{margin:20px 0 9px}
h2{font-size:28px;letter-spacing:-.027em}
.intro{font-size:16px;color:var(--dim);max-width:790px}
button,select,input{font:inherit;min-height:39px;border:1px solid #9aadaf;background:white;border-radius:6px;padding:7px 11px;color:var(--ink);max-width:100%}
button,select,summary{cursor:pointer}
button[aria-pressed=true],button:enabled:hover{background:var(--ink);color:white;border-color:var(--ink)}
button:disabled{opacity:.45;cursor:auto}
:focus-visible{outline:3px solid #863dad;outline-offset:3px}
nav{margin:20px 0 10px}
aside{color:var(--dim);border-left:3px solid #ba7438;padding-left:10px;margin-bottom:16px}
.controls{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0}
.filters{grid-template-columns:1fr 1fr 1fr;margin-bottom:14px}
label,.small,aside,footer{font-size:13px;color:var(--dim)}
select,input{width:100%;display:block;font-size:14px;margin-top:4px}
[hidden]{display:none!important}
.scores{border-radius:10px;background:#143238;color:white;padding:17px;display:grid;grid-template-columns:repeat(4,1fr);gap:20px}
.scores .label{color:#addccc}
.score{font-size:clamp(25px,3vw,38px);line-height:1.3;letter-spacing:-.045em;margin-top:5px}
.bar{height:7px;background:#405f65;border-radius:3px;overflow:hidden;margin:7px 0}
.bar span{display:block;height:100%;background:#93dfbf}
.scores .small{color:#cfe3e0}
#scope{margin:9px 0 17px}
#orderBreakdown{margin:12px 0 20px;border-top:1px solid var(--line);padding-top:10px}
#orderBreakdown span{display:block;color:var(--dim);margin-top:4px;font-size:14px}
.layout{display:grid;grid-template-columns:1fr 1.1fr;gap:22px;align-items:start}
.layout>*{min-width:0}
.legend{font-size:13px;margin:10px 0;gap:6px}
.legend span{border-radius:4px;padding:4px 8px}
.repair{background:var(--jade);color:white}.loss{background:#a63c20;color:white}
.kept{color:#225644;background:#d6e9e1}.miss{color:#6c3c0f;background:#f5dfc3}
#grid{display:grid;grid-template-columns:repeat(10,1fr);gap:5px;margin:11px 0}
#grid button{aspect-ratio:1.1;font-size:16px;padding:0;min-height:26px;line-height:1;display:grid;place-items:center;border:0;font-weight:700;border-radius:4px}
#grid [aria-current=true]{outline:2px solid #335acd;box-shadow:inset 0 0 0 2px white;outline-offset:1px}
#grid button:focus-visible{outline:3px solid #863dad}
#detail{background:var(--paper);border:1px solid var(--line);border-radius:10px;padding:19px}
#detail .label{color:var(--dim)}
#text{font:normal 23px/1.3 Georgia,serif;letter-spacing:-.02em;margin:12px 0}
#diagnosis{font-size:14px;color:var(--dim)}
#predictions{margin-top:12px}
#predictions div{display:grid;grid-template-columns:105px 1fr;gap:7px;border-top:1px solid #d5dedc;padding:8px 0;font-size:14px}
#predictions span{font-weight:550}
table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:13px;text-align:left;margin:12px 0}
th,td{border-bottom:1px solid #d5dedc;padding:6px 4px;overflow-wrap:anywhere}
thead tr{background:#edf2ef}
.wrong{font-weight:600;color:var(--amber);background:#fff1e9}
summary{font-weight:600;font-size:14px;padding:5px 0}
details p{font-size:14px;margin:8px 0}
footer{margin-top:25px;border-top:1px solid var(--line);padding-top:12px}
@media(max-width:900px){.layout{grid-template-columns:1fr}#grid{grid-template-columns:repeat(16,1fr)}.scores{gap:14px}}
@media(max-width:680px){.scores{grid-template-columns:1fr 1fr;padding:15px}
#grid{grid-template-columns:repeat(10,1fr)}#detail{padding:13px}
.filters{grid-template-columns:1fr 1fr}.filters label:first-child{grid-column:1/-1}
th,td{font-size:12px;padding:5px 2px}
nav button{flex:1;padding:6px}header{font-size:11px}select{padding:6px}#predictions div{grid-template-columns:85px 1fr}}
@media(max-width:420px){.controls{grid-template-columns:1fr}#grid{grid-template-columns:repeat(8,1fr)}.scores .label{font-size:11px}.scores .small{font-size:12px}}
</style></head><body><main>
<header><span>SSM &nbsp; / &nbsp; Q56 validation</span><span>PR 342 · Case review</span></header>
<h1>Which direction survives?</h1>
<p class="intro">Compare cosine, Q56 and a hard role lock on identical candidate lists. Each choice uses a single observation. The separate experiment using known pairs is outside this viewer.</p>
<nav aria-label="Choose an evaluation">
<button data-panel="primary" aria-pressed="true">Independent descriptions · 96</button>
<button data-panel="factor" aria-pressed="false">Grammar controls · 256</button>
</nav>
<aside id="note"></aside>
<div class="controls filters">
<label>Correctness<select id="metric"><option value="roles">Actor and recipient</option><option value="fact">All six fields</option></select></label>
<label>Mention order<select id="order"><option value="">Both orders</option><option value="actor_first">Actor first</option><option value="recipient_first">Recipient first</option></select></label>
<label id="voiceFilter" hidden>Voice<select id="voice"><option value="">Both voices</option><option value="active">Active</option><option value="passive">Passive</option></select></label>
</div>
<section id="scores" class="scores" aria-label="Accuracy and coverage" aria-live="polite"></section>
<p id="scope" class="small"></p>
<details id="orderBreakdown" open><summary>Results by mention order</summary><div id="orders"></div></details>
<div class="layout">
<section aria-label="Case selection">
<div class="row"><h2>Case map</h2><button id="reset">Reset filters</button></div>
<div class="controls">
<label>Compare<select id="versus"><option value="q56">Q56 vs cosine</option><option value="hard">Hard lock vs Q56</option><option value="voice">Q56 vs no voice term</option></select></label>
<label>Change<select id="outcome"><option value="">All cases</option><option value="repair">Repairs</option><option value="loss">Losses</option><option value="kept">Both right</option><option value="miss">Both wrong</option></select></label>
<label>Candidate and gate<select id="condition"><option value="">All cases</option><option value="agree">Accepted by agreement</option><option value="defer">Deferred by agreement</option><option value="absent">Correct fact absent</option><option value="missed">Q56 passed over correct fact</option></select></label>
<label>Search<input id="query" placeholder="Name, phrase or ID" type="search"></label>
</div>
<div id="legend" class="legend"></div>
<div id="count" class="small" aria-live="polite"></div>
<div id="grid"></div>
<p class="small">Choose a square to see the source and decoded text. The map filters leave the accuracy summary above unchanged.</p>
</section>
<section id="detail" aria-label="Selected example">
<div class="row"><span id="identity" class="label"></span><span class="pair">
<button id="prev" aria-label="Previous case">←</button><button id="next" aria-label="Next case">→</button></span></div>
<div id="body">
<p id="text"></p><p id="diagnosis"></p>
<div id="predictions"></div>
<table aria-label="Compare six fields"><thead><tr><th>Field</th><th>Intended</th><th>Cosine</th><th>Q56</th><th>Hard lock</th></tr></thead><tbody id="fields"></tbody></table>
<details><summary>First proposal and voice control</summary><p id="first"></p><p id="ablation"></p></details>
</div>
</section>
</div>
<footer>
<p>Q56 combines the signed role evidence with cosine similarity. The experimental hard lock uses the best cosine within the direction favored by the role score, with a near-match exception. The agreement gate keeps a Q56 output only when cosine and the role score favor the same direction. Coverage is the share kept. The score gap compares the Q56 choice to the best opposing direction, in ranking units.</p>
</footer>
</main>
<script>
"use strict";
const records=@@ROWS@@;
const $=id=>document.getElementById(id);
const fields=["actor","recipient","verb","count","item","negative"];
const labels=["Actor","Recipient","Action","Count","Item","Negated"];
const names={cosine:"Cosine",q56:"Q56",hard:"Hard lock",no_voice:"No voice term"};
const statuses={repair:["+", "Repaired"],loss:["−", "Lost"],kept:["✓","Both right"],miss:["×","Both wrong"]};
const orderName={actor_first:"Actor first",recipient_first:"Recipient first"};
let panel="primary", cases=[], current=0;
function add(root,tag,value="",style=""){
    const el=document.createElement(tag);el.textContent=value;el.className=style;root.appendChild(el);return el;
}
function right(r,arm,metric=$("metric").value){
    const f=r.frames[arm];return !!f && fields.slice(0,metric==="fact"?6:2).every(k=>f[k]===r.gold[k]);
}
function change(r){
    const [before,after]={q56:["cosine","q56"],hard:["q56","hard"],voice:["no_voice","q56"]}[$("versus").value];
    return right(r,before)?(right(r,after)?"kept":"loss"):(right(r,after)?"repair":"miss");
}
function score(rows,arm){return rows.filter(r=>right(r,arm)).length}
function percentage(n,d){return d?(100*n/d).toFixed(1)+"%":"—"}
function summary(){
    document.querySelectorAll("[data-panel]").forEach(b=>b.setAttribute("aria-pressed",b.dataset.panel===panel));
    const main=panel==="primary";
    $("voiceFilter").hidden=main;
    $("note").textContent=main?"96 descriptions use familiar words in new events across 64 name pairs. Accuracy counts individual descriptions.":"64 distinct events each appear in four forms. The active contrast moves the recipient phrase to the front. The passive contrast swaps two phrases. Four descriptions of an event share a meaning.";
    const base=records.filter(r=>r.panel===panel && (!$("voice").value || r.voice===$("voice").value));
    const selected=base.filter(r=>!$("order").value || r.order===$("order").value);
    const scores=$("scores");scores.replaceChildren();
    for (const arm of ["cosine","q56","hard","agree"]){
        const gate=arm==="agree", sub=gate?selected.filter(r=>r.agree):selected;
        const hit=score(sub,gate?"q56":arm), tile=add(scores,"article");
        add(tile,"div",gate?"Agreement gate":names[arm],"label");
        add(tile,"div",hit+" / "+sub.length,"score");
        const bar=add(tile,"div","","bar");
        add(bar,"span").style.width=(100*hit/(sub.length||1))+"%";
        add(tile,"div",percentage(hit,sub.length)+" correct","small");
        add(tile,"div",sub.length+" of "+selected.length+" kept · "+percentage(sub.length,selected.length),"small");
    }
    const accepted=selected.filter(r=>r.agree);
    $("scope").textContent="Fractions show correct outputs among those kept. Agreement defers "+(selected.length-accepted.length)+" cases, including "+(score(selected,"q56")-score(accepted,"q56"))+" correct Q56 choices.";
    const rows=$("orders");rows.replaceChildren();
    for (const order of Object.keys(orderName)){
        const sub=base.filter(r=>r.order===order);
        if(!$("order").value||$("order").value===order){
            add(rows,"span",orderName[order]+" · "+sub.length+" rows · "+["cosine","q56","hard"].map(a=>names[a]+" "+score(sub,a)+"/"+sub.length).join(" · "));
        }
    }
    return selected;
}
function detail(i){
    current=i;
    const r=cases[i], buttons=$("grid").children;
    for(let j=0;j<buttons.length;j++)buttons[j].setAttribute("aria-current",j===i?"true":"false");
    $("body").hidden=!r;
    $("identity").textContent=r?[r.id,orderName[r.order],r.voice].filter(Boolean).join(" · "):"No match";
    $("prev").disabled=!r||i===0;
    $("next").disabled=!r||i>=cases.length-1;
    if(!r)return;
    $("text").textContent=r.text;
    $("diagnosis").textContent=[r.available?"Correct fact offered":"Correct fact absent",r.agree?"Agreement accepts":"Agreement defers",r.gap===null?"No gap available":"Score gap "+r.gap.toFixed(4)].join(" · ");
    const outputs=$("predictions");outputs.replaceChildren();
    for(const arm of ["cosine","q56","hard"]){
        const line=add(outputs,"div");
        add(line,"span",names[arm]+(right(r,arm)?" ✓":" ×"));
        add(line,"p",r[arm]);
    }
    const body=$("fields");body.replaceChildren();
    fields.forEach((k,j)=>{
        const tr=add(body,"tr");
        add(tr,"th",labels[j]);
        for(const frame of [r.gold,r.frames.cosine,r.frames.q56,r.frames.hard]){
            const v=frame?frame[k]:null;
            add(tr,"td",v===null?"—":k==="negative"?(v?"Yes":"No"):String(v),v===r.gold[k]?"":"wrong");
        }
    });
    $("first").textContent="First · "+r.first;
    $("ablation").textContent="No voice term · "+r.no_voice;
}
function render(){
    const rows=summary(), condition=$("condition").value;
    const q=$("query").value.trim().toLowerCase();
    const sub=rows.filter(r=>{
        const pass=(!condition || ({agree:r.agree,defer:!r.agree,absent:!r.available,missed:r.available&&!right(r,"q56","fact")})[condition]);
        return pass && [r.id,r.text,r.q56,r.hard,r.cosine].join(" ").toLowerCase().includes(q);
    });
    const legend=$("legend");legend.replaceChildren();
    for(const [k,[symbol,name]] of Object.entries(statuses)){
        add(legend,"span",symbol+" "+name+" "+sub.filter(r=>change(r)===k).length,k);
    }
    const filter=$("outcome").value;
    cases=sub.filter(r=>!filter||change(r)===filter);
    $("count").textContent=cases.length+" of "+rows.length+" cases · "+$("versus").selectedOptions[0].textContent;
    const grid=$("grid");grid.replaceChildren();
    cases.forEach((r,i)=>{
        const key=change(r), [symbol,name]=statuses[key];
        const b=add(grid,"button",symbol,key);
        b.title=r.id+" · "+name+" · "+r.text;
        b.setAttribute("aria-label",b.title);b.onclick=()=>detail(i);
    });
    detail(0);
}
function reset(){
    for(const id of ["order","voice","query","outcome","condition"])$(id).value="";
    $("versus").value="q56";
    render();
}
for (const b of document.querySelectorAll("[data-panel]"))b.onclick=()=>{panel=b.dataset.panel;reset()};
for (const el of document.querySelectorAll("select"))el.onchange=render;
$("query").oninput=render;
$("prev").onclick=()=>detail(current-1);$("next").onclick=()=>detail(current+1);
$("reset").onclick=reset;
render();
</script></body></html>
"""


if __name__ == "__main__":
    build()
