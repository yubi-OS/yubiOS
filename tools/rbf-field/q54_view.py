"""Build the offline Q54 report from the scored, authored panels and aggregates."""

import json
import math
from pathlib import Path


def aggregate(source, keys):
    return {key: source[key] for key in keys.split()}


def build(dst=Path("ssm-q54.html")):
    root = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q54"

    def read(name):
        return json.loads((root / name).read_text(encoding="utf-8"))

    decoder = read("decoder-results.json")
    data = {
        "rows": read("rows.json"),
        "transport": read("transport.json"),
        "decoder": {
            "n": decoder["n_test"],
            "exact": decoder["direct"]["exact"],
            "f1": decoder["direct"]["mean_token_f1"],
            "rotated_f1": decoder["permuted"]["mean_token_f1"],
            "cosine": read("return.json")["captions"]["generated"],
        },
    }
    rows = [aggregate(r, "id skill claim passage y base model") for r in data["rows"]]
    groups = {}
    for r in rows:
        assert all(
            type(r[k]) is int and r[k] in range(3) for k in ("y", "base", "model")
        )
        assert all(
            isinstance(r[k], str) and r[k].strip()
            for k in ("id", "skill", "claim", "passage")
        )
        assert r["id"][0] in "cn"
        groups.setdefault(r["id"], []).append(r)
    assert groups
    for group in groups.values():
        assert len({(r["skill"], r["claim"]) for r in group}) == 1
        assert sorted(r["y"] for r in group) == [0, 1, 2]
    model = {
        "rows": rows,
        "decoder": aggregate(data["decoder"], "exact n f1 rotated_f1 cosine"),
        "transport": aggregate(
            data["transport"], "n exact compact flips compact_cosine"
        ),
    }
    for part in ("transport", "decoder"):
        assert model[part]["n"] > 0 and all(
            math.isfinite(v) for v in model[part].values()
        )
    # Keep untrusted prose inside JSON, then insert it as text nodes in the UI.
    payload = json.dumps(model, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    dst.write_text(TEMPLATE.replace("__PAYLOAD__", payload), encoding="utf-8")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Contradiction or missing evidence? · SSM Q54</title>
<style>
:root{--paper:#f7f6f1;--ink:#162d32;--sub:#516467;--line:#d8deda;--sea:#006d60;--rev:#9f3723;--mono:ui-monospace,"SFMono-Regular",Consolas,"Liberation Mono",monospace;--serif:Georgia,"Times New Roman",serif}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);font:16px/1.48 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}
.wrap{width:min(1176px,92%);margin:auto}
a{color:inherit;text-decoration-thickness:1px;text-underline-offset:4px}
button,select,input{color:inherit;font:inherit;max-width:100%;border:1px solid #b2c2be;background:#fff;min-height:44px;border-radius:6px;padding:8px 11px;cursor:pointer}
button:hover,a:hover,select:hover{color:var(--sea);border-color:var(--sea)}
input{cursor:text}
:focus-visible{outline:3px solid #ca7200;outline-offset:3px}
button[aria-pressed=true]{background:var(--ink);color:#fff;border-color:var(--ink)}
h1,h2,h3,p,blockquote{margin:0}
header{background:var(--ink);color:#f8faf4}
nav,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
nav{min-height:70px;border-bottom:1px solid #456064;padding:12px 0}
nav a{font-size:14px;text-decoration:none;padding-block:8px}
nav a:hover{color:#a0ebd0}
nav .row{gap:24px}
.brand{display:flex;gap:10px;align-items:center;letter-spacing:.03em;font-size:15px;font-weight:600}
.eyebrow,label,.badge{font:600 12px/1.4 var(--mono);letter-spacing:.075em;text-transform:uppercase}
.eyebrow{color:var(--sea)}
header .eyebrow{color:#9ce3cf}
.hero{padding:clamp(28px,4vw,55px) 0}
h1,h2,blockquote{font-family:var(--serif);font-weight:400;letter-spacing:-.037em;line-height:1.09}
h1{font-size:clamp(40px,5.05vw,68px);margin:14px 0 18px}
h2{font-size:clamp(32px,3.4vw,44px);margin:6px 0 12px}
h3{font-size:18px;line-height:1.32;font-weight:650;letter-spacing:-.02em}
.hero p{max-width:810px;font-size:clamp(16px,1.58vw,19px);color:#e2edeb}
section{padding-top:44px;scroll-margin-top:6px}
.deck{color:var(--sub);max-width:800px}
.overview{display:grid;grid-template-columns:1fr 1fr;gap:18px;padding-top:24px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:clamp(16px,2.4vw,30px);min-width:0}
.sub{font-size:14px;color:var(--sub);line-height:1.5}
.big{font:400 clamp(44px,4.8vw,64px)/1.1 var(--serif);letter-spacing:-.05em}
.mainstat{display:flex;align-items:baseline;flex-wrap:wrap;gap:10px;margin:12px 0 0}
.delta{font-size:15px;font-weight:650;color:var(--sea)}
.bad{color:var(--rev)}
.legend{display:flex;gap:14px;color:var(--sub);font-size:13px}
.legend span:before{content:'';display:inline-block;width:10px;height:10px;background:#91a5ae;border-radius:2px;margin-right:5px}
.legend span+span:before{background:var(--sea)}
.metric{margin-top:17px}
.metric .row{font-size:14px;margin:0 0 6px;line-height:1.3;gap:3px 8px}
.track{height:8px;margin-top:4px;background:#edf0ef;border-radius:2px}
.track i{display:block;background:#91a5ae;height:100%;border-radius:2px}
.track+.track i{background:var(--sea)}
.matrix{border-spacing:5px;table-layout:fixed;margin:16px -5px 10px;width:calc(100% + 10px)}
.matrix th{font-size:12px;color:var(--sub);font-weight:600}
.matrix th:first-child{width:22%;text-align:left}
.matrix td{padding:0}
.matrix button{width:100%;background:#f5f5f3;display:grid;gap:0;place-content:center;min-height:74px;border:1px solid transparent;padding:6px 0}
.matrix button.diag{background:#dfefe9;color:#055d51}
.matrix button.focus{background:#fbe7dc;color:#8f3924}
.matrix button:hover{border-color:currentColor}
.matrix strong{font-size:23px;line-height:1.1}
.matrix small{font:12px/1.6 var(--mono);color:var(--sub)}
.filters{display:grid;grid-template-columns:1fr 1fr 1.7fr auto;gap:14px;align-items:end;margin:22px 0 14px}
.filters label{color:var(--sub);display:grid;gap:6px;min-width:0}
.filters select,.filters input{width:100%;font:400 15px system-ui;text-transform:none;letter-spacing:normal;color:var(--ink)}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chips button{font-size:14px}
.chips span{font-family:var(--mono);font-size:13px;margin-left:5px}
#picked{margin:14px 0 0;border-color:#efc497;color:#73391e;background:#fff1d8}
#count{font-size:15px;margin:18px 0}
#browser{padding:0;overflow:hidden}
.claim{padding:22px clamp(14px,2vw,26px);border-bottom:1px solid var(--line);background:#eef2ed}
.pager{display:flex;align-items:center;gap:7px;flex-wrap:wrap;max-width:100%}
.pager select{min-width:0;flex:1;font-size:15px}
.pager button{min-width:44px}
.pager button:disabled{cursor:default;opacity:.5}
blockquote{font-size:clamp(24px,2.25vw,32px);max-width:960px;margin:16px 0 0;line-height:1.23;letter-spacing:-.02em}
#cases article{padding:20px clamp(14px,2vw,26px);display:grid;grid-template-columns:minmax(0,1fr) 35%;align-items:center;gap:24px;border-left:4px solid transparent}
#cases article+article{border-top:1px solid var(--line)}
#cases article.hit{border-left-color:var(--sea);background:#f6fbf9}
.passage{margin-top:8px;font-size:17px;line-height:1.55;overflow-wrap:anywhere}
.badge{display:inline-block;border-radius:4px;font-size:11px;padding:4px 7px;letter-spacing:.04em}
.gain{color:#075846;background:#d9f1e6}
.loss{color:#982f17;background:#fce2d9}
.miss{color:#754714;background:#f9edd2}
.keep{color:#41545a;background:#edf0f2}
.verdict{display:flex;align-items:center;gap:6px;justify-content:space-between;max-width:360px;margin-top:9px;font-size:15px}
.verdict .sub{font-family:var(--mono)}
.result{border-top:1px solid var(--line);padding:13px 22px}
.codec{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:22px 0}
.codec .card{padding:22px}
.codec strong{display:block;font:400 35px/1.2 var(--serif);letter-spacing:-.04em;margin:14px 0 2px}
.codec .sub{margin-top:14px}
footer{border-top:1px solid var(--line);margin-top:38px;padding:22px 0 38px;color:var(--sub);font-size:14px}
[hidden]{display:none!important}
@media(max-width:950px){
.overview{grid-template-columns:1fr 1fr;gap:12px}
.matrix th:first-child{width:24%}
.matrix th{font-size:11px}
#cases article{grid-template-columns:minmax(0,1fr) 292px;gap:16px}
.codec{grid-template-columns:1fr 1fr}
.codec article:last-child{grid-column:1/-1}
}
@media(max-width:800px){
.overview{grid-template-columns:1fr}
.hero{padding:28px 0}
section{padding-top:30px}
.matrix button{min-height:65px}
.filters{grid-template-columns:1fr 1fr;gap:10px}
#cases article{grid-template-columns:1fr}
#cases article .details{display:flex;flex-direction:column}
.verdict{order:-1;margin:0 0 8px}
}
@media(max-width:560px){
nav .row{gap:15px}
nav{gap:0}
.brand{flex-basis:100%}
.card{padding:14px}
.codec{grid-template-columns:1fr}
.codec .card{padding:18px}
.matrix{border-spacing:3px}
.matrix button{min-height:60px}
.matrix strong{font-size:20px}
.matrix small{font-size:11px}
.pager{width:100%;flex-wrap:nowrap}
.filters{grid-template-columns:1fr auto}
.filters label:first-child,.filters label:nth-child(2){grid-column:1/-1}
.filters input,.filters select,.pager select{font-size:16px}
.chips button{font-size:13px;padding:6px 9px}
}
@media(max-width:380px){
.matrix th{font-size:10px;overflow-wrap:anywhere}
.matrix th:first-child{width:23%}
.verdict{font-size:14px}
}
</style>
</head>
<body id="top">
<header>
<div class="wrap">
<nav aria-label="Page">
<div class="brand"><svg aria-hidden="true" width="33" height="28" viewBox="0 0 36 28" fill="none" stroke="currentColor" stroke-width="1.8">
<circle cx="13" cy="14" r="11"/><circle cx="23" cy="14" r="11" stroke="#9ce3cf"/><path d="M2 14H34" stroke="#9ce3cf"/></svg>Small Semantic Model</div>
<div class="row"><a href="#results">Results</a><a href="#evidence">Evidence</a><a href="#codec">Codec</a></div>
</nav>
<div class="hero">
<div class="eyebrow">Q54 &nbsp;/&nbsp; Offline replay &nbsp;·&nbsp; <span id="total"></span></div>
<h1>Contradiction or missing evidence?</h1>
<p>A contradiction rules a claim out. Missing information leaves it open. To test whether SSM can tell the difference, we kept each claim fixed and changed only the evidence it received.</p>
</div>
</div>
</header>
<noscript>Enable JavaScript to explore the saved results. All data stays in this page.</noscript>
<main class="wrap">
<section id="results" class="overview" aria-label="Results on both panels">
<div class="card">
<div class="row"><h3>Conflict and missing information</h3><div class="legend"><span>Q53</span><span>Q54</span></div></div>
<div class="mainstat"><span class="big" id="score"></span><span class="delta" id="delta"></span></div>
<div class="sub" id="rate"></div>
<div id="metrics"></div>
<p class="sub" style="margin-top:18px">The headline score covers conflict and unknown passages. Predicting support on either counts as an error.</p>
</div>
<div class="card">
<h3>Where the decisions went</h3>
<p class="sub">Rows show the reference answer. Columns show SSM’s answer. Each cell gives the Q54 count above the Q53 count.</p>
<table class="matrix" aria-label="Decision counts. Select a cell to inspect Q54 examples.">
<thead><tr><th scope="col">Reference</th><th scope="col">Support</th><th scope="col">Conflict</th><th scope="col">Unknown</th></tr></thead>
<tbody id="matrix"></tbody>
</table>
<p class="sub">Choose a cell to inspect Q54 decisions. Green marks correct answers. Orange marks confusion between conflict and unknown.</p>
</div>
</section>
<section id="evidence">
<div class="eyebrow">01 &nbsp;/&nbsp; Claim explorer</div>
<h2>One claim, three passages</h2>
<p class="deck">SSM saw each passage separately. Compare the Q53 adapter and Q54 on both authored panels. Filters match individual decisions and keep the other passages visible for context.</p>
<div class="filters">
<label>Panel<select id="panel"><option value="">Both panels</option><option value="n">Natural</option><option value="c">Counter</option></select></label>
<label>Skill<select id="skill"><option value="">All skills</option></select></label>
<label>Search<input id="search" type="search" placeholder="Find words or a claim ID"></label>
<button type="button" id="reset">Reset</button>
</div>
<div class="chips" id="chips" aria-label="Outcome" role="group"></div>
<button id="picked" type="button" hidden></button>
<div role="status" id="count"></div>
<div class="card" id="browser">
<div class="claim">
<div class="row">
<div class="eyebrow" id="meta"></div>
<div class="pager">
<button id="prev" aria-label="Previous matching claim">←</button>
<select id="jump" aria-label="Jump to matching claim"></select>
<button id="next" aria-label="Next matching claim">→</button>
</div>
</div>
<blockquote id="claim" aria-live="polite"></blockquote>
</div>
<div id="cases"></div>
<div class="result sub" id="note"></div>
</div>
</section>
<section id="codec">
<div class="eyebrow">02 &nbsp;/&nbsp; Round trips</div>
<h2>What comes back?</h2>
<p class="deck">An SSM1 frame stores the source explicitly. A bare embedding contains no such copy. Each path has a different test for success.</p>
<div class="codec">
<article class="card"><h3>Lossless frame</h3><strong id="lossless"></strong>exact text and vector pairs<p class="sub">The frame carries compressed UTF-8 and the full float32 vector. Both are checked byte for byte after unpacking.</p></article>
<article class="card"><h3>Compact frame</h3><strong id="compact"></strong>exact source texts<p class="sub" id="qdetail"></p></article>
<article class="card"><h3>Bare embedding</h3><strong id="generated"></strong>exact held-out SICK captions<p class="sub" id="gdetail"></p></article>
</div>
<p class="deck">A generated caption can sound plausible and still change the facts. Use the full frame whenever exact recovery of both text and vector matters.</p>
</section>
</main>
<footer class="wrap"><div class="row"><span>Q54 · Stored predictions and aggregate codec results. No live inference.</span><a href="#top">Back to top ↑</a></div></footer>
<script type="application/json" id="data">__PAYLOAD__</script>
<script>
"use strict";
const $ = id=>document.getElementById(id);
const {rows,decoder:d,transport:t}=JSON.parse($("data").textContent);
const names=["Support","Conflict","Unknown"];
const labels={all:"All",gain:"Corrected",loss:"New error",miss:"Still wrong",keep:"Both correct"};
const count=n=>n.toLocaleString("en-US");
const frac=(n,m)=>count(n)+" / "+count(m);
const pct=x=>(100*x).toFixed(1)+"%";
const title=s=>s.replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const plural=(n,t)=>count(n)+" "+t+(n===1?"":"s");
function node(tag,msg,cls){
  const e=document.createElement(tag);
  if(msg!==undefined)e.textContent=msg;
  if(cls)e.className=cls;
  return e;
}
const put=(id,text)=>$(id).textContent=text;
const good=(r,k)=>r.y===r[k];
const outcome=r=>good(r,"base")?(good(r,"model")?"keep":"loss"):(good(r,"model")?"gain":"miss");
const groups=new Map();
for(const r of rows){
  if(!groups.has(r.id))groups.set(r.id,[]);
  groups.get(r.id).push(r);
}
for(const g of groups.values())g.sort((a,b)=>a.y-b.y);
const hard=rows.filter(r=>r.y!==0);
const score=(set,k)=>set.filter(r=>good(r,k)).length;
const n=groups.size;
put("total",plural(n,"claim")+" · "+plural(rows.length,"decision"));
const curr=score(hard,"model"),old=score(hard,"base");
put("score",pct(curr/hard.length));
put("delta",(curr>old?"+":"")+((curr-old)*100/hard.length).toFixed(1)+" percentage points");
if(curr<old)$("delta").classList.add("bad");
put("rate",`Q54 got ${count(curr)} of ${count(hard.length)} correct. Q53 got ${count(old)} (${pct(old/hard.length)}).`);
function metric(label,rule){
  const box=node("div",undefined,"metric");
  const nums=["base","model"].map(k=>[...groups.values()].filter(g=>rule(g,k)).length);
  const head=node("div",undefined,"row");
  head.append(node("span",label),node("strong",`${count(nums[0])} → ${frac(nums[1],n)}`));box.append(head);
  for(const value of nums){
    const track=node("div",undefined,"track"),fill=node("i");
    fill.style.width=(100*value/n)+"%";
    track.append(fill);box.append(track);
  }
  $("metrics").append(box);
}
metric("Conflict and unknown both correct",(g,k)=>[1,2].every(i=>good(g[i],k)));
metric("Support correct",(g,k)=>good(g[0],k));
metric("All three correct",(g,k)=>g.every(r=>good(r,k)));
let active="all",cell=null,matches=[],ids=[],current=null;
names.forEach((name,i)=>{
  const tr=node("tr"),th=node("th",name);th.scope="row";tr.append(th);
  names.forEach((target,j)=>{
    const td=node("td");
    const a=rows.filter(r=>r.y===i && r.base===j).length,b=rows.filter(r=>r.y===i && r.model===j).length;
    const btn=node("button",undefined,i===j?"diag":i*j===2?"focus":"");
    btn.setAttribute("aria-label",`Reference ${name}, prediction ${target}. Q54 ${b}, Q53 ${a}. See Q54 decisions.`);
    btn.append(node("strong",count(b)),node("small","Q53 "+count(a)));
    btn.onclick=()=>{reset([i,j]);$("evidence").scrollIntoView();$("picked").focus({preventScroll:true})};
    td.append(btn);tr.append(td);
  });
  $("matrix").append(tr);
});
function skills(){
  const old=$("skill").value;
  $("skill").length=1;
  const list=[...new Set(rows.filter(r=>r.id.startsWith($("panel").value)).map(r=>r.skill))].sort();
  list.forEach(s=>$("skill").add(new Option(title(s),s)));
  if(list.includes(old))$("skill").value=old;
}
for(const [key,label] of Object.entries(labels)){
  const b=node("button",label);
  b.dataset.key=key;
  b.append(node("span"));
  b.onclick=()=>{active=key;apply()};
  $("chips").append(b);
}
function apply(){
  const query=$("search").value.trim().toLowerCase();
  const subset=rows.filter(r=>
   r.id.startsWith($("panel").value) &&
   (!$("skill").value || r.skill===$("skill").value) &&
   (!cell || (r.y===cell[0] && r.model===cell[1])) &&
   [r.claim,r.passage,r.id,r.skill].some(v=>v.toLowerCase().includes(query)));
  const select=key=>key==="all"?subset:subset.filter(r=>outcome(r)===key);
  for(const b of $("chips").children){
    b.setAttribute("aria-pressed",String(b.dataset.key===active));
    b.querySelector("span").textContent=count(select(b.dataset.key).length);
  }
  $("picked").hidden=!cell;
  if(cell)put("picked",`Reference ${names[cell[0]]} · Q54 ${names[cell[1]]}   × Clear`);
  matches=select(active);
  ids=[...new Set(matches.map(r=>r.id))];
  $("browser").hidden=!ids.length;
  put("count",ids.length?`${plural(matches.length,"decision")} across ${plural(ids.length,"claim")}`:"No matching decisions. Try another filter or reset the search.");
  $("jump").replaceChildren();
  ids.forEach((id,i)=>$("jump").add(new Option(`${id.toUpperCase()}  ·  ${i+1} of ${ids.length}`,id)));
  if(ids.length)show(ids.includes(current)?current:ids[0]);
}
function show(id){
  current=id;
  const group=groups.get(id),r=group[0];
  $("jump").value=id;
  $("prev").disabled=ids.indexOf(id)===0;
  $("next").disabled=ids.indexOf(id)===ids.length-1;
  put("meta",(id[0]==="n"?"Natural":"Counter")+" / "+title(r.skill));
  put("claim",r.claim);
  const total=group.filter(row=>matches.includes(row)).length;
  $("cases").replaceChildren();
  for(const row of group){
    const selected=matches.includes(row),mark=outcome(row);
    const article=node("article",undefined,selected && total<3?"hit":"");
    const text=node("div"),details=node("div",undefined,"details");
    text.append(node("div",`Reference · ${names[row.y]}`+(total<3?(selected?" · Match":" · Context"):""),"eyebrow"),node("p",row.passage,"passage"));
    const verdict=node("div",undefined,"verdict");
    for(const [key,name] of [["base","Q53"],["model","Q54"]]){
      const a=node("div");a.append(node("div",name,"sub"),node("strong",names[row[key]],good(row,key)?"":"bad"));
      if(key==="model")verdict.append(node("span","→","sub"));
      verdict.append(a);
    }
    details.append(node("span",labels[mark],"badge "+mark),verdict);
    article.append(text,details);$("cases").append(article);
  }
  put("note",`Correct for this claim across all three passages   ·   Q53 ${score(group,"base")} of 3   →   Q54 ${score(group,"model")} of 3`);
}
function reset(pair=null){
  cell=pair;active="all";current=null;$("panel").value="";$("skill").value="";$("search").value="";
  skills();apply();
}
$("panel").onchange=()=>{skills();apply()};
$("skill").onchange=apply;$("search").oninput=apply;
$("reset").onclick=()=>reset();
$("picked").onclick=()=>{cell=null;apply();$("panel").focus()};
$("jump").onchange=e=>show(e.target.value);
$("prev").onclick=()=>show(ids[ids.indexOf(current)-1]);
$("next").onclick=()=>show(ids[ids.indexOf(current)+1]);
put("lossless",frac(t.exact,t.n));put("compact",frac(t.compact,t.n));put("generated",frac(d.exact,d.n));
put("qdetail",`A 4,096-byte frame rounds the vector to 16-bit values. Mean cosine with the original was ${t.compact_cosine.toFixed(10)}. Quantization changed ${count(t.flips)} of ${count(rows.length)} decisions.`);
put("gdetail",`The decoder’s token F1 averaged ${pct(d.f1)} against the source and ${pct(d.rotated_f1)} with rotated inputs. Re-embedding the first 128 generated captions gave mean cosine ${d.cosine.toFixed(4)} with the originals.`);
reset();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    build()
