"""Export the part library: STEP / STL / GLB / BOM and the compact mesh payload for the web viewer."""
import base64
import csv
import json
import os
import re
import numpy as np
import cadquery as cq
import trimesh

from . import cadparts as P
from .cadparts import RHO, SLOTS

COLORS = dict(skin=(0.62, 0.66, 0.72), struct=(0.78, 0.62, 0.30), engine=(0.42, 0.44, 0.50), systems=(0.25, 0.55, 0.70),
              gear=(0.30, 0.31, 0.34), weapon=(0.70, 0.22, 0.20), glass=(0.45, 0.70, 0.85), radome=(0.80, 0.72, 0.55),
              control=(0.50, 0.58, 0.68))

DEFAULTS = {
    "A": dict(radome="ogive", antenna="mech_dish", canopy="bubble", nozzle="axisym", inlet="ramp3", wingtip="plain", fintip="plain",
              tailcone="stinger", wing_te="conventional", gear="standard", loadout="air_to_air"),
    "M": dict(radome="ogive", antenna="aesa_flat", canopy="tandem", nozzle="vector_2d", inlet="ramp3", wingtip="rail", fintip="plain",
              tailcone="flush", wing_te="conventional", gear="heavy", loadout="strike"),
    "S": dict(radome="conical", antenna="aesa_flat", canopy="low_profile", nozzle="serrated", inlet="ramp2", wingtip="plain",
              fintip="plain", tailcone="flush", wing_te="full_span", gear="standard", loadout="air_to_air"),
}


def safe(s):
    s = re.sub(r"[^A-Za-z0-9 ._-]", "", s.replace("/", "-"))
    return re.sub(r"\s+", " ", s).strip()


def active(parts, opts):
    return [p for p in parts if p.slot is None or opts.get(p.slot) == p.opt]


def props(p):
    sh = p.shape
    vol = sh.Volume() * 1e-9  # m3
    mass = p.mass if p.mass is not None else vol * RHO[p.mat] * p.fill
    bb = sh.BoundingBox()
    c = sh.Center()
    return dict(vol=vol, mass=float(mass), bbox=[bb.xmin / 1e3, bb.xmax / 1e3, bb.ymin / 1e3, bb.ymax / 1e3, bb.zmin / 1e3, bb.zmax / 1e3],
                cen=[c.x / 1e3, c.y / 1e3, c.z / 1e3])


def tess(shape, tol=4.0, ang=0.3):
    V, T = shape.tessellate(tol, ang)
    V = np.array([[v.x, v.y, v.z] for v in V], float) / 1e3
    return V, np.array(T, dtype=np.int64)


def pack(V, T, lo, size):
    q = np.clip(np.round((V - lo) / size * 65535.0), 0, 65535).astype(np.uint16)
    idt = np.uint16 if len(V) < 65535 else np.uint32
    return dict(p=base64.b64encode(q.tobytes()).decode(), i=base64.b64encode(T.astype(idt).tobytes()).decode(),
                w=4 if idt == np.uint32 else 2, nv=int(len(V)), nt=int(len(T)))


def spread(parts, infos, L):
    """Add a longitudinal spread to the explode vectors so that parts sharing a direction separate."""
    out = []
    for p, inf in zip(parts, infos):
        ex = np.array(p.ex, float)
        ex[0] += 0.22 * (inf["cen"][0] - 0.5 * L)
        out.append(ex.tolist())
    return out


def to_step_assembly(parts, name, path):
    asm = cq.Assembly(name=name)
    used = {}
    for p in parts:
        nm = safe(p.name)
        used[nm] = used.get(nm, 0) + 1
        if used[nm] > 1:
            nm = "%s %d" % (nm, used[nm])
        r, g, b = COLORS.get(p.key, (0.6, 0.6, 0.6))
        asm.add(p.shape, name=nm, color=cq.Color(r, g, b))
    asm.save(path)


def write_stl(shape, path):
    V, T = tess(shape, 0.8, 0.2)
    trimesh.Trimesh(vertices=V * 1e3, faces=T, process=False).export(path)


def export_variant(code, lib, outdir, quick=False, log=print):
    base = os.path.join(outdir, "TEF-" + code)
    os.makedirs(base, exist_ok=True)
    opts = DEFAULTS[code]
    parts = lib.parts
    cfg = active(parts, opts)
    infos = {id(p): props(p) for p in parts}
    # unique names inside the default configuration
    # --- BOM
    rows = []
    for k, p in enumerate(cfg):
        i = infos[id(p)]
        rows.append([k + 1, p.name, p.sys, P.STAGES[p.stage], p.mat, round(i["mass"], 2), round(i["vol"] * 1e6, 1),
                     round(i["bbox"][1] - i["bbox"][0], 3), round(i["bbox"][3] - i["bbox"][2], 3), round(i["bbox"][5] - i["bbox"][4], 3), p.desc])
    with open(os.path.join(base, "BOM_default_configuration.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["No", "Part", "System", "Assembly stage", "Material", "Mass kg", "Volume cm3", "Length m", "Width m", "Height m", "Description"])
        w.writerows(rows)
    m_tot = sum(infos[id(p)]["mass"] for p in cfg)
    xcg = sum(infos[id(p)]["mass"] * infos[id(p)]["cen"][0] for p in cfg) / m_tot
    log("%s: %d parts in default config, %d total incl. options, CAD mass %.0f kg, x_cg %.2f m" % (code, len(cfg), len(parts), m_tot, xcg))
    summary = dict(code=code, n_default=len(cfg), n_total=len(parts), mass=m_tot, xcg=xcg, defaults=opts)
    if quick:
        return summary, cfg, infos
    # --- per-part files (default configuration)
    pdir = os.path.join(base, "parts")
    for k, p in enumerate(cfg):
        d = os.path.join(pdir, safe(p.sys))
        os.makedirs(d, exist_ok=True)
        fn = "%03d_%s" % (k + 1, safe(p.name).replace(" ", "_"))
        cq.exporters.export(cq.Workplane("XY").add(p.shape), os.path.join(d, fn + ".step"))
        write_stl(p.shape, os.path.join(d, fn + ".stl"))
    # --- option library
    odir = os.path.join(base, "options")
    for slot, ops in SLOTS.items():
        for opt in ops:
            ps = [p for p in parts if p.slot == slot and p.opt == opt]
            if not ps:
                continue
            d = os.path.join(odir, slot, opt)
            os.makedirs(d, exist_ok=True)
            to_step_assembly(ps, "%s_%s" % (slot, opt), os.path.join(d, "%s_%s.step" % (slot, opt)))
    # --- assembly
    to_step_assembly(cfg, "TEF-" + code, os.path.join(base, "TEF-%s_assembly.step" % code))
    scene = trimesh.Scene()
    allV, allF, off = [], [], 0
    used = {}
    for p in cfg:
        V, T = tess(p.shape, 4.0, 0.3)
        nm = safe(p.name)
        used[nm] = used.get(nm, 0) + 1
        if used[nm] > 1:
            nm = "%s %d" % (nm, used[nm])
        col = (np.array(COLORS.get(p.key, (0.6, 0.6, 0.6))) * 255).astype(np.uint8)
        tm = trimesh.Trimesh(vertices=V, faces=T, process=False)
        tm.visual.face_colors = np.tile(np.r_[col, 255], (len(T), 1))
        scene.add_geometry(tm, node_name=nm, geom_name=nm)
        allV.append(V * 1e3)
        allF.append(T + off)
        off += len(V)
    scene.export(os.path.join(base, "TEF-%s_assembly.glb" % code))
    trimesh.Trimesh(vertices=np.vstack(allV), faces=np.vstack(allF), process=False).export(os.path.join(base, "TEF-%s_assembly.stl" % code))
    # --- full-body outer mould line (single fused solid)
    try:
        keys = [k for k in lib.oml if not k.startswith(("radome_", "canopy_"))]
        keys += ["radome_" + opts["radome"], "canopy_" + opts["canopy"]]
        shapes = []
        for k in keys:
            s = lib.oml[k]
            shapes.append(s)
            if k in ("nac_inlet", "nac_mid", "nac_aft", "wing", "htail", "fin", "canard"):
                shapes.append(s.mirror((0, 1, 0)))
        body = shapes[0]
        for s in shapes[1:]:
            body = body.fuse(s)
        body = body.clean()
        cq.exporters.export(cq.Workplane("XY").add(body), os.path.join(base, "TEF-%s_full_body_OML.step" % code))
        write_stl(body, os.path.join(base, "TEF-%s_full_body_OML.stl" % code))
        summary["oml_volume_m3"] = body.Volume() * 1e-9
        summary["oml_valid"] = bool(body.isValid())
        log("%s: fused full-body OML valid=%s volume=%.1f m3" % (code, summary["oml_valid"], summary["oml_volume_m3"]))
    except Exception as e:  # keep going; the assembly files are still complete
        log("%s: fused OML failed (%s); writing compound instead" % (code, e))
        comp = cq.Compound.makeCompound(shapes)
        cq.exporters.export(cq.Workplane("XY").add(comp), os.path.join(base, "TEF-%s_full_body_OML.step" % code))
        summary["oml_valid"] = False
    return summary, cfg, infos


def web_payload(code, lib, v, infos):
    parts = lib.parts
    allV = {}
    meshes = {}
    for k, p in enumerate(parts):
        meshes[k] = tess(p.shape)
    lo = np.min([m[0].min(axis=0) for m in meshes.values() if len(m[0])], axis=0) - 0.01
    hi = np.max([m[0].max(axis=0) for m in meshes.values() if len(m[0])], axis=0) + 0.01
    size = hi - lo
    inf_list = [infos[id(p)] for p in parts]
    ex = spread(parts, inf_list, v["length"])
    out = []
    for k, p in enumerate(parts):
        i = infos[id(p)]
        V, T = meshes[k]
        out.append(dict(id=k, name=p.name, sys=p.sys, stage=p.stage, key=p.key, slot=p.slot, opt=p.opt, mat=p.mat, desc=p.desc,
                        mass=round(i["mass"], 2), vol=round(i["vol"] * 1e6, 1), cen=[round(c, 3) for c in i["cen"]],
                        bbox=[round(c, 3) for c in i["bbox"]], ex=[round(e, 3) for e in ex[k]], mesh=pack(V, T, lo, size)))
    return dict(code=code, name=v["name"], role=v["role"], length=v["length"], lo=lo.tolist(), size=size.tolist(),
                slots={s: dict(title=P.SLOT_TITLES[s], options=[dict(id=o, title=P.OPT_TITLES[o]) for o in ops]) for s, ops in SLOTS.items()},
                defaults=DEFAULTS[code], stages=P.STAGES, colors={k: list(c) for k, c in COLORS.items()}, parts=out)
