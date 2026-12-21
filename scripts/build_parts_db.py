#!/usr/bin/env python3
"""Build docs/data/parts_db.json (every part of the three concepts with system, material, mass, size, option slot) and docs/parts.html."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from tef.materials import MATERIALS
DB = {"materials": MATERIALS, "variants": {}}
for c in "AMS":
    d = json.load(open(os.path.join(ROOT, "docs", "data", "TEF-%s.json" % c)))
    rows = []
    for p in d["parts"]:
        b = p["bbox"]
        rows.append(dict(name=p["name"], system=p["sys"], stage=d["stages"][p["stage"]] if isinstance(p["stage"], int) and p["stage"] < len(d["stages"]) else p["stage"],
                         material=p["mat"], mass=p["mass"], size=[round(b[1] - b[0], 3), round(b[3] - b[2], 3), round(b[5] - b[4], 3)],
                         slot=p["slot"], option=p["opt"], default=(p["slot"] is None or d["defaults"].get(p["slot"]) == p["opt"]), desc=p["desc"]))
    DB["variants"][c] = dict(name=d["name"], role=d["role"], parts=rows)
json.dump(DB, open(os.path.join(ROOT, "docs", "data", "parts_db.json"), "w"), separators=(",", ":"))

HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Parts and materials database</title>
<style>
:root{--ink:#1b1f24;--mut:#5a6470;--line:#dfe3e8;--acc:#0b3d91;--soft:#f5f7fa}*{box-sizing:border-box}
body{margin:0;font:15px/1.5 system-ui,sans-serif;color:var(--ink)}header{border-bottom:1px solid var(--line);padding:12px 24px;display:flex;gap:18px;align-items:center;flex-wrap:wrap}
header a{color:var(--mut);text-decoration:none}header b{margin-right:auto}main{max-width:1200px;margin:auto;padding:24px}
h1{font:600 1.6rem Georgia,serif;margin:8px 0}.bar{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0}
select,input{font:inherit;padding:7px 10px;border:1px solid var(--line);border-radius:6px}input{min-width:260px}
table{border-collapse:collapse;width:100%;font-size:13.5px}th,td{padding:6px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{position:sticky;top:0;background:#fff;border-bottom:2px solid var(--ink);cursor:pointer;color:var(--mut)}td.n{text-align:right;font-variant-numeric:tabular-nums}
.tag{display:inline-block;padding:1px 7px;border-radius:10px;background:var(--soft);border:1px solid var(--line);font-size:12px}.opt{background:#fff8e6;border-color:#e0b252}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin:18px 0}.cards div{border:1px solid var(--line);border-radius:8px;padding:12px 14px}
.cards b{display:block}.cards span{color:var(--mut);font-size:13px}.note{color:var(--mut);font-size:13px;margin:8px 0}
</style></head><body><header><b>TEF parts and materials</b><a href="index.html">Research home</a><a href="analysis.html">Analysis</a><a href="assembly.html">CAD studio</a></header>
<main><h1>Parts and materials database</h1>
<p class="note">Every part in the CAD model of the three original concepts: name, system, material, mass, size and function. Parts marked <span class="tag opt">option</span> belong to a configurable slot (radome, nozzle, inlet, canopy, ...). Material values are typical handbook numbers for teaching, not design allowables.</p>
<div class="cards" id="mats"></div>
<div class="bar"><select id="v"></select><select id="sys"><option value="">All systems</option></select><select id="mat"><option value="">All materials</option></select>
<label><input type="checkbox" id="opts" style="min-width:0"> include option parts</label><input id="q" placeholder="Search name or description"></div>
<div class="note" id="sum"></div>
<table><thead><tr id="hd"></tr></thead><tbody id="tb"></tbody></table></main>
<script>
fetch('data/parts_db.json').then(r=>r.json()).then(DB=>{
const $=id=>document.getElementById(id);let key='name',dir=1;
const M=DB.materials;$('mats').innerHTML=Object.entries(M).map(([k,m])=>`<div><b>${k} &middot; ${m.name}</b><span>&rho; ${m.rho} kg/m&sup3; &middot; E ${(m.E/1e9).toFixed(0)} GPa &middot; yield ${(m.sig_y/1e6).toFixed(0)} MPa<br>${m.use}</span></div>`).join('');
for(const c in DB.variants){const o=document.createElement('option');o.value=c;o.textContent='TEF-'+c+' \\u00b7 '+DB.variants[c].role;$('v').appendChild(o)}
const cols=[['name','Part'],['system','System'],['material','Material'],['mass','Mass (kg)'],['size','Size L\\u00d7W\\u00d7H (m)'],['stage','Assembly stage'],['desc','Function / description']];
$('hd').innerHTML=cols.map(c=>`<th data-k="${c[0]}">${c[1]}</th>`).join('');
function fill(){const V=DB.variants[$('v').value].parts;const sy=[...new Set(V.map(p=>p.system))].sort(),ma=[...new Set(V.map(p=>p.material))].sort();
 const keep=(s,l,cur)=>{s.innerHTML=s.options[0].outerHTML+l.map(x=>`<option>${x}</option>`).join('');s.value=l.includes(cur)?cur:''};keep($('sys'),sy,$('sys').value);keep($('mat'),ma,$('mat').value);render()}
function render(){const V=DB.variants[$('v').value].parts,q=$('q').value.toLowerCase();
 let R=V.filter(p=>($('opts').checked||p.default)&&(!$('sys').value||p.system==$('sys').value)&&(!$('mat').value||p.material==$('mat').value)&&(!q||(p.name+' '+p.desc).toLowerCase().includes(q)));
 R.sort((a,b)=>{const x=key=='size'?a.size[0]:a[key],y=key=='size'?b.size[0]:b[key];return (x>y?1:x<y?-1:0)*dir});
 $('sum').textContent=R.length+' parts, total mass '+R.reduce((s,p)=>s+p.mass,0).toFixed(0)+' kg (CAD placeholder masses, not the sizing-model mass)';
 $('tb').innerHTML=R.map(p=>`<tr><td>${p.name}${p.option?` <span class="tag opt">${p.slot}: ${p.option}</span>`:''}</td><td>${p.system}</td><td><span class="tag">${p.material}</span> ${M[p.material]?M[p.material].name:''}</td><td class="n">${p.mass.toFixed(1)}</td><td class="n">${p.size.join(' \\u00d7 ')}</td><td>${p.stage}</td><td>${p.desc}</td></tr>`).join('')}
$('hd').onclick=e=>{const k=e.target.dataset.k;if(!k)return;dir=(key==k)?-dir:1;key=k;render()};
['v'].forEach(i=>$(i).onchange=fill);['sys','mat','opts','q'].forEach(i=>$(i).oninput=render);fill()});
</script></body></html>"""
open(os.path.join(ROOT, "docs", "parts.html"), "w").write(HTML)
print("ok", {c: len(DB["variants"][c]["parts"]) for c in DB["variants"]})
