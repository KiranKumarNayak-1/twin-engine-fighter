#!/usr/bin/env python3
"""Builds docs/downloads.html: every CAD, solver-deck and data file in the repository, with download links."""
import os, html
ROOT = os.path.join(os.path.dirname(__file__), "..")
D = os.path.join(ROOT, "docs")
CSS = open(os.path.join(D, "index.html")).read().split("<style>")[1].split("</style>")[0] + """
details{border:1px solid var(--line);border-radius:8px;margin:10px 0;padding:6px 14px;font:14px system-ui,sans-serif}summary{cursor:pointer;font-weight:600;padding:4px 0}
ul.f{columns:2;column-gap:28px;list-style:none;padding:0;margin:8px 0;font:13px/1.8 system-ui,sans-serif}ul.f li{break-inside:avoid;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
@media(max-width:700px){ul.f{columns:1}}"""
def size(p):
    n = os.path.getsize(p); return f"{n/1e6:.1f} MB" if n > 1e6 else f"{n/1e3:.0f} KB"
def links(base, names):
    return '<ul class="f">' + "".join(f'<li><a href="{html.escape(os.path.relpath(os.path.join(base, n), D))}" download>{html.escape(n)}</a> <span style="color:var(--mut)">{size(os.path.join(base, n))}</span></li>' for n in sorted(names)) + "</ul>"
body = ""
total = 0
for c in "AMS":
    b = os.path.join(D, "cad", f"TEF-{c}")
    if not os.path.isdir(b): continue
    main = [f for f in os.listdir(b) if os.path.isfile(os.path.join(b, f))]
    nfile = sum(len(fs) for _, _, fs in os.walk(b)); total += nfile
    body += f'<h2 id="tef-{c.lower()}">TEF-{c}: {nfile} CAD files</h2>'
    body += f'<details open><summary>Assembly, full body and bill of materials ({len(main)} files)</summary>{links(b, main)}</details>'
    pb = os.path.join(b, "parts")
    if not os.path.isdir(pb): body += '<p class="by">Individual part and option files are not included in this download. Create them with <code>PYTHONPATH=src python3 scripts/build_cad.py A M S</code> (about 3 minutes), or unzip the separate part and option archives into this folder.</p>'
    for sysd in sorted(os.listdir(pb)) if os.path.isdir(pb) else []:
        fs = os.listdir(os.path.join(pb, sysd)); body += f'<details><summary>Parts: {html.escape(sysd)} ({len(fs)} files)</summary>{links(os.path.join(pb, sysd), fs)}</details>'
    ob = os.path.join(b, "options")
    for slot in (sorted(os.listdir(ob)) if os.path.isdir(ob) else []):
        for opt in sorted(os.listdir(os.path.join(ob, slot))):
            p = os.path.join(ob, slot, opt); fs = [f for f in os.listdir(p) if os.path.isfile(os.path.join(p, f))]
            body += f'<details><summary>Option: {html.escape(slot)} / {html.escape(opt)} ({len(fs)} files)</summary>{links(p, fs)}</details>'
extra = ""
for title, rel in (("Solver decks (Abaqus, ANSYS, MATLAB, OpenFOAM)", "decks"),):
    pass
open(os.path.join(D, "downloads.html"), "w").write(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Downloads: CAD files</title><style>{CSS}</style></head><body>
<header class="top"><nav><b>Downloads</b><a href="index.html">Research portal</a><a href="assembly.html">CAD assembly studio</a><a href="parts.html">Parts database</a><a href="learn.html">Learning hub</a><a href="assistant.html">Project assistant</a><a href="#tef-a">TEF-A</a><a href="#tef-m">TEF-M</a><a href="#tef-s">TEF-S</a></nav></header><main>
<h1>CAD files</h1>
<p class="by">{total} files. STEP files open in any CAD program (FreeCAD, Fusion, SolidWorks, CATIA and others); STL files are for 3-D printing and meshing; GLB opens in web and 3-D viewers. The assembly studio shows the same parts in the browser.</p>
<div class="warn"><p>Original concept geometry created for this study; not a copy of any real aircraft. The whole repository (source code, tests, paper source) is on the GitHub page for this project.</p></div>
{body}
<footer>Educational research material.</footer></main></body></html>""")
print("docs/downloads.html", total, "files")
