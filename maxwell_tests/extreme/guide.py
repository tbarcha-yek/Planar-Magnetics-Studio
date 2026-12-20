"""Render a self-contained offline guide from the same data as the AEDT launcher."""
from collections import Counter
from html import escape
import json
from pathlib import Path


def _stack(code, model):
    doc = json.loads((Path(__file__).resolve().parent / "cases" / code / "studio.json")
                     .read_text(encoding="utf-8"))
    coil, stack = doc["coil"], doc["stack"]
    pairs = list(zip(stack["layers"], stack["layer_turns"]))
    count, seen = Counter(pairs), Counter()
    layers = []
    for i, (name, turn) in enumerate(pairs, 1):
        pair = name, turn
        seen[pair] += 1
        if name == "-":
            strip = '<span class="slot blank">Blank</span>'
        else:
            par = f"{seen[pair]}/{count[pair]}" if count[pair] > 1 else ""
            strip = (f'<span class="slot {escape(name)}"><b>{escape(name)}</b>'
                     f'<span>T{int(turn)}</span><span>{par}</span></span>')
        layers.append(f'<li><span>L{i:02d}</span>{strip}</li>')
    vias = coil["margins"]["vias_per_site"]
    via = "1 via/site" if vias == 1 else f"{vias} vias/site"
    gap = float(coil["gap_mm"])
    gap_label = f"{gap:g} mm gap" if gap else "No gap"
    core = escape(coil["core"].split(" (")[0])
    material = escape(coil["material"].split("_")[0])
    params = (f"{core} · {material}<br>{gap_label} · {escape(stack['cu_weight'])} · {via}"
              f'<br>{model["geometry"]["board_mm"]:.3f} mm PCB')
    return f'''<article><div class="eyebrow">{code}</div><h3>{escape(model["title"])}</h3>
<p class="facts">{params}</p><ol class="stack">{"".join(layers)}</ol>
<p class="purpose">{escape(model["purpose"]).replace(" um ", " µm ")}</p>
<a class="jump" href="#inspect" data-case="{code}">Inspect {code} →</a></article>'''


def _row(index, code, name, model):
    drive = model["drives"][name]
    return f'''<tr><td>{index:02d}</td><th scope="row"><a href="#inspect" data-case="{code}"
        data-drive="{escape(name)}">{code} · {escape(name)}</a></th>
        <td>{sum(drive["pcb_mW"]):.4f}</td><td>{sum(drive["leads_mW"]):.4f}</td>
        <td>{drive["total_mW"]:.4f}</td></tr>'''


def render(catalog):
    """Return a single HTML string. The guide has no runtime dependencies."""
    cases = catalog["cases"]
    rows = "".join(_row(i, code, drive, cases[code])
                   for i, (code, drive) in enumerate(catalog["screen"], 1))
    cards = "".join(_stack(code, cases[code]) for code in sorted(cases))
    data = {code: {k: c[k] for k in ("title", "names", "drives", "R_mohm", "L_uH")}
            for code, c in cases.items()}
    payload = json.dumps({"cases": data, "screen": catalog["screen"]}, allow_nan=False,
                         ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    comparison = []
    for name in ("P", "OPP"):
        for code in ("X01", "X03"):
            heat = cases[code]["drives"][name]["total_mW"]
            comparison.append(f'<a href="#inspect" data-case="{code}" data-drive="{name}">{heat:.3f} mW</a>')
    return (_PAGE.replace("@VERSION@", escape(catalog["version"])).replace("@ROWS@", rows)
            .replace("@OPEN@", " → ".join(comparison[:2])).replace("@BAL@", " → ".join(comparison[2:]))
            .replace("@CARDS@", cards).replace("@PAYLOAD@", payload))


_PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Extreme cases · Planar Magnetics Studio @VERSION@</title>
<style>
:root{--ink:#183447;--muted:#476276;--line:#cfdbe0;--teal:#00635d;--paper:#f3f6f5}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,"Segoe UI",sans-serif}
main,.inner{width:min(1180px,94%);margin:auto}
header{background:#102e40;color:white;border-bottom:4px solid #d49360}
.inner{display:flex;justify-content:space-between;align-items:center;padding:28px 0}
.eyebrow{color:var(--teal);font-size:.78rem;font-weight:750;letter-spacing:.11em;text-transform:uppercase}
header .eyebrow{color:#a9ddd4}
h1,h2,h3,p{margin:0}
h1,h2,h3{line-height:1.2}
h1{font-size:clamp(1.8rem,4vw,2.85rem);letter-spacing:-.04em;margin:.25em 0}
h2{font-size:1.35rem;letter-spacing:-.02em}
h3{font-size:1.08rem;margin-top:.3em}
header p{color:#d3e3e9}
nav{display:flex;gap:18px}
nav a{color:white}
a{color:var(--teal);font-weight:650;text-underline-offset:3px}
a:focus-visible,select:focus-visible{outline:3px solid #da8944;outline-offset:2px}
a:hover{text-decoration-thickness:2px}
main{padding:24px 0}
.start{display:grid;grid-template-columns:1fr 1.06fr;gap:18px}
.panel,article{background:white;border:1px solid var(--line);border-radius:9px;padding:21px;min-width:0}
.steps{padding-left:1.4em;margin:1em 0}
.steps li{margin:.72em 0;padding-left:.25em}
.steps li::marker{font-weight:750;color:var(--teal)}
code{background:#eaf1f3;color:#20405a;padding:1px 4px;border-radius:3px;overflow-wrap:anywhere;font:.92em/1.5 Consolas,monospace}
.note,.facts,.purpose{font-size:.9rem;color:var(--muted)}
.note{margin-top:10px}
.settings{padding:.75em 1em;background:#e8f5f1;border-left:3px solid #008c77;font-size:.9rem}
.settings b{color:#005953}
.gap{background:#fff3e7;border-top:3px solid #c9793f;padding:18px 21px;margin-top:18px}
.gap p{margin-top:6px;font-size:.94rem}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:.9rem;white-space:nowrap}
th,td{text-align:right;padding:.31em .45em;border-bottom:1px solid #dde6ea}
thead th{background:#edf3f5;color:#395365;font-size:.86em}
th:first-child,td:first-child,.queue th:nth-child(2){text-align:left}
.queue td:first-child{color:#5f7480}
.queue td:last-child,tfoot td,tfoot th{font-weight:700}
.queue tr:last-child td,.queue tr:last-child th{border-bottom:none}
.scroller{overflow:auto;margin-top:12px;padding:2px 0}
section{scroll-margin-top:14px}
#stacks{margin:28px 0}
#stacks>p{max-width:87ch}
.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-top:16px}
article{padding:16px;display:flex;flex-direction:column;position:relative}
article h3{min-height:2.4em}
.facts{margin:.35em 0 .9em;font-size:.83rem}
.stack{padding:0;margin:0 0 .95em;font-size:.8rem;font-variant-numeric:tabular-nums}
.stack li{display:grid;grid-template-columns:34px auto;align-items:center;margin:3px 0}
.stack li>span:first-child{color:var(--muted);font-size:.95em}
.slot{display:grid;grid-template-columns:1fr 1fr 1fr;border-left:6px solid;padding:2px 9px;line-height:1.35}
.slot span:last-child{text-align:right}
.P1{background:#fce8d5;color:#753911;border-color:#c36427}
.P2{background:#f9e1e6;color:#842f46;border-color:#b34260}
.S1{background:#daf2ef;color:#095951;border-color:#128880}
.S2{background:#deebf9;color:#164e86;border-color:#3278b4}
.blank{display:block;color:#526877;background:#eef1f1;border-left:6px dotted #87999f}
.purpose{margin:0 0 12px}
.jump{margin-top:auto;font-size:.9rem}
#inspect{padding:24px}
.controls{display:flex;gap:14px;flex-wrap:wrap;margin:18px 0;align-items:end}
.controls label{display:grid;gap:5px;font-size:.85em;color:var(--muted);font-weight:600;min-width:0}
select{border:1px solid #92a6b1;border-radius:5px;padding:.55em .7em;color:var(--ink);background:white;font:inherit;font-size:1.1em;max-width:100%;min-width:0}
#inspect h3{margin-top:14px}
.matrices{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}
.matrices table{font-size:.84rem}
tfoot{background:#e9f5f2}
footer{margin:18px 0 5px;font-size:.86rem;color:var(--muted)}
@media(max-width:1040px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.inner{display:block}nav{margin-top:12px}.start{grid-template-columns:1fr 1fr}.panel{padding:15px}.queue{font-size:.83rem}}
@media(max-width:805px){.start,.matrices{grid-template-columns:minmax(0,1fr)}main,.inner{width:94%}header p{font-size:.91rem}#inspect{padding:16px}}
@media(max-width:540px){.cards{grid-template-columns:1fr}article h3{min-height:0}.queue{font-size:.79rem}th,td{padding:.34em .24em}.queue td:first-child,.queue th:first-child{display:none}.controls label{width:100%}.panel{padding:14px}.stack{font-size:.87rem}}
@media print{
@page{margin:12mm}
*{print-color-adjust:exact;-webkit-print-color-adjust:exact}
body{background:white;font-size:10pt}
main,.inner{width:100%;padding:8px 0}
header,header .eyebrow,header p{background:white;color:var(--ink)}
nav,.jump{display:none}h1{font-size:22pt}h2{font-size:13pt}h3{font-size:10pt}
.start{display:block}.panel{padding:10px;margin-bottom:10px}
.steps li{margin:.38em 0}.note,.purpose,.facts,.settings,table,.queue,.matrices table{font-size:9pt}
.gap{padding:8px;margin-top:8px}.gap p{font-size:9pt}
#stacks,#inspect{break-before:page;margin:0}
.cards{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
article{padding:9px;break-inside:avoid}.stack{font-size:8.5pt;margin-bottom:.5em}.stack li{margin:2px 0}
article h3{min-height:0}.slot{padding:1px 8px}.facts{margin-bottom:.4em}.purpose{margin-bottom:0}
.matrices{grid-template-columns:1fr}.scroller{overflow:visible}a{color:inherit;text-decoration:none}
}
</style>
</head>
<body>
<header><div class="inner"><div><div class="eyebrow">Planar Magnetics Studio @VERSION@ &nbsp; / &nbsp; Maxwell 3D</div>
<h1>Extreme-case validation · r4</h1>
<p>8 designs · 9 initial solves · 500 kHz · 100 °C · Peak current phasors</p></div>
<nav aria-label="Sections"><a href="#stacks">Layer maps</a><a href="#inspect">Predictions</a></nav></div></header>
<main>
<div class="start">
<section class="panel">
<h2>Run all nine overnight</h2>
<ol class="steps">
<li>Extract the complete ZIP under a short writable path such as <code>C:\PM</code>. Keep the r4 launcher, campaign.py and native.py together. Allow space for nine field solutions.</li>
<li>In a dedicated AEDT 2026 R1.4 session choose <b>Tools → Run Script</b> and select <code>04_run_overnight.py</code> once. It immediately builds, solves, saves and reads each design, starting with <b>X01 · OPP</b>.</li>
<li>Look for <b>8/8 pending designs verified</b> on a fresh run, then <b>X01 OPP</b> entering <b>SOLVE</b>. Keep AEDT open and the computer awake. The queue runs serially.</li>
<li>Open <code>runs/series_A/p12/overnight/</code>. Use <code>status.csv</code> for progress, <code>overview.txt</code> for grades and <code>reports.zip</code> for the collected results.</li>
</ol>
<div class="settings"><b>Resume</b> &nbsp; Run 04 again. PASS and MISS are skipped. Incomplete or flagged runs get a fresh attempt. Put <code>STOP.txt</code> beside 04 to pause after a case, then remove it before resuming.</div>
<p class="note"><b>Baseline</b> &nbsp; 12 passes · 15% refinement · 0.2% energy target · constant permeability · displacement current off. See README.md for manual operation, individual 16-pass runs and troubleshooting.</p>
</section>
<section class="panel">
<h2>Initial runs in order</h2>
<p class="note">Studio copper-loss predictions in mW. Select a drive to see the peak currents, winding losses and matrices.</p>
<div class="scroller"><table class="queue" aria-label="Initial Studio predictions in milliwatts">
<thead><tr><th>Run</th><th>Case · Drive</th><th>PCB</th><th>Leads</th><th>Total</th></tr></thead>
<tbody>@ROWS@</tbody></table></div>
<p class="note"><b>5% target</b> &nbsp; Check terminal heat, each winding’s heat, PCB total and individual R and L entries. Lead losses are diagnostic. Check pass history before interpreting a miss.</p>
</section>
</div>
<section class="gap">
<h2>One extra solve to test the gap effect</h2>
<p>Compare X01 with X03. Only the center-post gap changes, from 0 to 0.60 mm. With S1 open (P), Studio predicts a large increase in total copper loss (@OPEN@). With the net ampere-turns canceled (OPP), Studio predicts little change (@BAL@).</p>
<p>After the initial runs, use <code>03_build_selected.py</code> for <b>X03 · OPP</b>. Compare both pairs against Maxwell and check the loss drift across passes before interpreting any small difference.</p>
</section>
<section id="stacks">
<h2>Layer maps</h2>
<p class="note">Each stack starts at L01 on top. T denotes the turn within a winding. For parallel copper, 1/2 marks the first of two foils on the same turn. Blank slots retain their spacing. Bar heights are schematic.</p>
<div class="cards">@CARDS@</div>
</section>
<section class="panel" id="inspect">
<h2>Studio predictions by drive</h2>
<noscript>Enable JavaScript for the drive selector. The initial run table and layer maps above work offline without scripts.</noscript>
<div class="controls"><label>Case<select id="case"></select></label><label>Drive<select id="drive"></select></label></div>
<div id="prediction" aria-live="polite"></div>
<p class="note">Both terminal matrices include the external pins. Heat uses peak phasors and a common circulation for all windings. An open winding can still dissipate copper loss. The selector changes only this page.</p>
</section>
<footer>All displayed values are Studio predictions. The AEDT reader compares them with the saved field solution. Values shown here are rounded independently.</footer>
</main>
<script>
"use strict";
const data=@PAYLOAD@;
const cases=document.getElementById("case"), drives=document.getElementById("drive");
const output=document.getElementById("prediction");
function element(parent,tag,text,style) {
 const n=document.createElement(tag);
 if (text!==undefined) n.textContent=text;
 if (style) n.className=style;
 parent.appendChild(n); return n;
}
function row(table,cells,header=false) {
 const tr=element(table,"tr");
 cells.forEach((v,i)=>element(tr,header||i===0?"th":"td",v));
}
function amps([x,y]) {
 if (y===0) return String(x);
 return (x===0?"":String(x)+(y>0?" + ":" − "))+(x===0?y:Math.abs(y))+"j";
}
const fmt=x=>x.toFixed(5);
const sum=xs=>xs.reduce((a,b)=>a+b,0);
function show(){
 const code=cases.value, c=data.cases[code], d=c.drives[drives.value];
 output.textContent="";
 element(output,"h3",code+" · "+drives.value+"  /  Copper loss");
 const heat=element(element(output,"div",undefined,"scroller"),"table");
 row(element(heat,"thead"),["Winding","Peak A","PCB mW","Leads mW","Total mW"],true);
 const body=element(heat,"tbody");
 c.names.forEach((name,i)=>row(body,[name,amps(d.ports[i]),fmt(d.pcb_mW[i]),fmt(d.leads_mW[i]),fmt(d.whole_mW[i])]));
 row(element(heat,"tfoot"),["Total","—",fmt(sum(d.pcb_mW)),fmt(sum(d.leads_mW)),fmt(d.total_mW)]);
 const matrices=element(output,"div",undefined,"matrices");
 for (const [title,key] of [["AC resistance · mΩ","R_mohm"],["Inductance · µH","L_uH"]]){
  const part=element(matrices,"div");
  element(part,"h3",title);
  const m=element(element(part,"div",undefined,"scroller"),"table");
  row(element(m,"thead"),["",...c.names],true);
  const values=element(m,"tbody");
  c[key].forEach((r,i)=>row(values,[c.names[i],...r.map(x=>x.toFixed(6))]));
 }
}
function select(code,drive) {
 cases.value=code; drives.textContent="";
 for(const name of Object.keys(data.cases[code].drives)) drives.add(new Option(name,name));
 drives.value=drive||data.screen.find(([id])=>id===code)[1];
 show();
}
for(const code of Object.keys(data.cases).sort()) cases.add(new Option(code+" · "+data.cases[code].title,code));
cases.addEventListener("change",()=>select(cases.value));
drives.addEventListener("change",show);
document.querySelectorAll("[data-case]").forEach(a=>a.addEventListener("click",()=>select(a.dataset.case,a.dataset.drive)));
select(...data.screen[0]);
</script>
</body></html>
'''
