import {writeFileSync} from 'node:fs'
import {load} from './fusion-study.mjs'

const occ = load('repair/occupations.json')
const fields = load('transitions/skills.json').fields.concat(occ.fields)
const splits = ['original','reverse'].map((name,index)=>({
  titles:occ.rows.filter(row=>(row[2]<0)!==Boolean(index)).map(([code,title])=>[title,code.slice(0,2)]),
  traces:load('fusion/'+name+'.json'),scores:load('fusion/results.json')[name]
}))
const payload = JSON.stringify({fields,splits}).replaceAll('<','\\u003c')
const html = `<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Q30 · Evidence decisions</title>
<style>
*{box-sizing:border-box}body{background:#0b141b;color:#eaf2f5;margin:auto;max-width:1060px;padding:24px 4% 50px;font:16px/1.5 system-ui}
h1,h2,h3{line-height:1.2;margin:.5em 0}h1{font-size:clamp(30px,5vw,46px);letter-spacing:-.04em}
small,p,label{color:#adbfcb}p{max-width:78ch}small{font-size:13px}strong,.accent{color:#7be7c1}
header,section{border-bottom:1px solid #30434e;padding:16px 0}label{font-size:14px;display:block;min-width:0}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}input,select,button{font:inherit;background:#14242f;color:#f5fafb;border:1px solid #436171;border-radius:6px;padding:9px;min-width:0;max-width:100%}input,select{display:block;width:100%;margin-top:4px}
button{margin:4px 6px 4px 0;cursor:pointer}button:hover{border-color:#7be7c1}
table{width:100%;text-align:right;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:14px}td,th{padding:9px 6px;border-bottom:1px solid #243741}
td:first-child,th:first-child{text-align:left}.active{background:#12342f;color:#8ef1ce}
#trace td:nth-child(3),#trace th:nth-child(3){text-align:left}#trace td:nth-child(3){width:45%}
#trace td:nth-child(4){color:#9bd9fa}.bar{height:5px;background:#2f4a57;margin-top:5px}.fill{height:100%;background:#7be7c1}
@media(max-width:600px){.grid{grid-template-columns:1fr}td,th{padding:6px 2px;font-size:12px;overflow-wrap:anywhere}button{font-size:13px}}
</style>
<header><small>yubiOS &nbsp; / &nbsp; Q30 &nbsp; / &nbsp; O*NET 27.0</small>
<h1>When should the reader keep asking?</h1>
<p>Inspect the frozen decisions on occupation titles. Every answer costs one check. The reference labels below entered evaluation only after the choices were locked.</p>
<div class="grid"><label>Grouped split<select id="split"><option>Original · 430 titles</option><option>Reverse · 442 titles</option></select></label>
<label>Budget<select id="budget"><option value="priced">Price .005 per answer</option><option value="pool">Shared pool · 705 checks</option></select></label></div>
</header>
<section><h2>Final recognition</h2><p id="base"></p>
<table><thead><tr><th>Policy</th><th>Correct</th><th>Repairs</th><th>Harms</th><th>Checks</th></tr></thead><tbody id="stats"></tbody></table>
<p id="bound"></p></section>
<section><h2>Follow a decision</h2>
<div id="examples"></div><div class="grid"><label>Find a title<input type="search" placeholder="Type any part of a title" id="search"></label>
<label>Policy<select id="policy"></select></label></div>
<label>Recorded title<select id="title"></select></label>
<h3 id="summary"></h3><p id="note"></p>
<table id="trace"><thead><tr><th>Step</th><th>Plan</th><th>Field</th><th>IM ≥ 3</th><th>Group</th></tr></thead><tbody id="path"></tbody></table>
<p>Plan depth counts the most questions a branch could ask. A follow-up belongs to the previous plan. A new plan can start after any leaf. In the shared pool, the budget can interrupt a plan.</p>
</section><p>Advisory research on occupation records. These groups describe work, not individual people. See the accompanying report for paired uncertainty intervals and limits.</p>
<script>
const {fields,splits}=${payload}
const el=id=>document.getElementById(id)
const names={sphere:'Spherical',mean:'Arithmetic',paired:'Pairs',profile:'Profiles',sphereOne:'Spherical one step',greedy:'Q29 greedy'}
for(const [key,name] of Object.entries(names)) el('policy').add(new Option(name,key))
const current=()=>splits[el('split').selectedIndex]
function row(where,values,active=false){
  const tr=el(where).insertRow()
  if(active) tr.className='active'
  for(const value of values) tr.insertCell().textContent=value
  return tr
}
function render(){
  const {titles,traces,scores}=current(), mode=el('policy').value, kind=el('budget').value
  el('base').textContent='Title alone got '+scores.base+' of '+scores.n+' correct. Bars show the fraction correct.'
  el('stats').replaceChildren()
  for(const [key,name] of Object.entries(names)){
    const r=scores[kind][key], tr=row('stats',[name,r.correct,r.repairs,r.harms,r.spend],key===mode)
    const bar=document.createElement('div'), fill=document.createElement('div')
    bar.className='bar';fill.className='fill';fill.style.width=100*r.correct/scores.n+'%'
    bar.append(fill);tr.cells[1].append(bar)
  }
  el('bound').textContent=el('split').selectedIndex?'No reverse-split ceiling was measured here.':'Separate hindsight calculation under the earlier paired model — 419 of 430 reachable with at most 22 answers per title. This is neither a policy result nor a bound on the fused update.'
  el('path').replaceChildren()
  const i=Number(el('title').value), r=traces[kind][mode]
  if(el('title').selectedIndex<0){el('summary').textContent='No matching titles';el('note').textContent='';return}
  const g=titles[i][1], path=r.paths[i], initial=traces.baseline[i], final=r.final[i]
  el('summary').textContent='Start '+initial+' → Final '+final+' · Recorded '+g
  const zero=r.zero.includes(i)?'Every single field had zero immediate gain. ':''
  el('note').textContent=zero+(path.length?path.length+' checks. ':'No checks. ')+(kind==='pool'?'The shared queue ended at 705.':path.length===22?'Reached the cap.':'The policy stopped.')
  for(const [k,[j,d,c]] of path.entries()){
    row('path',[k+1,d<0?'Follow-up':d===1?'Single':'Up to '+d,fields[Math.abs(j)-1][1],j>0?'Yes':'No',traces.classes[c]],traces.classes[c]===g)
  }
}
function list(target){
  const sel=el('title'), q=el('search').value.toLowerCase()
  sel.replaceChildren()
  current().titles.forEach(([t],i)=>{if(t.toLowerCase().includes(q))sel.add(new Option(i+' · '+t,i))})
  if(target!=null)sel.value=target
  render()
}
function reset(){
 const ids=el('split').selectedIndex?[4,65]:[236,305,10,193]
 el('examples').replaceChildren()
 for(const i of ids){
   const b=document.createElement('button')
   b.textContent=current().titles[i][0]
   b.onclick=()=>{el('search').value='';list(i)}
   el('examples').append(b)
 }
 el('search').value='';list(ids[0])
}
el('search').oninput=()=>list()
el('split').onchange=reset
for(const key of ['policy','budget','title'])el(key).onchange=render
reset()
</script></html>`
writeFileSync(process.argv[2],html,{flag:'wx'})
