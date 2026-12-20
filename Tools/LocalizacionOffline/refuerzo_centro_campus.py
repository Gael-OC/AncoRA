"""Separa estaciones del corredor central y exporta un mapa experimental para ese tramo."""
import argparse
from collections import Counter, defaultdict
import json
from itertools import product
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from campus_offline import Localizer, associate, gray, pick_points, write_json
from colmap_campus import OBSERVATION, cameras, image_records, point_records, pose, walk_catalog
from comparar_nubes_campus import section_frames
from exportar_refuerzo_observado import PACK, output_variant
from proyectar_cajas_campus import base_offsets, draw, rgb, shaped_vertices

PRIORITY = ("X1", "Teologia", "CienciasBasicas")


def center_region(center, triangle, footprints, margin):
    if not -1 <= center[1] <= 5.5:
        return False
    edges = np.roll(triangle,-1,axis=0)-triangle
    offsets = center[[0,2]]-triangle
    signs = (edges[:,0]*offsets[:,1]-edges[:,1]*offsets[:,0])/np.linalg.norm(edges,axis=1)
    if np.min(signs) < -margin:
        return False
    return all(np.any(np.abs(((center-origin)@basis)[[0,2]]) > half[[0,2]]) for origin,basis,half in footprints)


def controls(held, ground, cams, photos):
    query, used = [], set()
    by_name = {tuple(Path(v["path"]).parts[-2:]):v for v in held}
    for name,R,t,camera,c,sector in ground:
        original = by_name.get(tuple(Path(name).parts[-2:]))
        if original is None:
            continue
        absolute = str((photos/name).resolve())
        size = gray(Path(absolute)).shape[::-1]
        K,D = cams[camera].calibration(*size)
        query.append(dict(original,path=absolute,K=K.tolist(),distortion=D.tolist(),
                          camera_campus_m=c.tolist(),sector=sector))
        used.add(name)
    return query, used


def closest_station(ground, triangle, footprints):
    result = []
    stationary = np.array([r[4] for r in ground])
    by_sector = {key:np.array([i for i,r in enumerate(ground) if r[5]==key],dtype=int) for key in PRIORITY}
    if any(not len(ids) for ids in by_sector.values()):
        raise ValueError("Faltan estaciones de algún edificio prioritario.")
    middle = triangle.mean(axis=0)
    inside = [p for p in stationary if center_region(p,triangle,footprints,0.)]
    for center in inside:
        d = np.linalg.norm((stationary-center)[:,[0,2]],axis=1)
        picks = [ids[np.argmin(d[ids])] for ids in by_sector.values()]
        radius = float(np.max(d[picks]))
        score = radius+.25*np.linalg.norm(center[[0,2]]-middle)
        result.append((score,radius,center,picks))
    _,radius,center,picks = min(result,key=lambda row:row[0])
    return radius,center,[ground[i] for i in picks]


def plot_station(out, ground, triangle, footprints, center, picks, preset, M, offset, cams, photos):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = dict(CienciasBasicas="#459ab1",X1="#73944a",Teologia="#daaa48")
    fig,ax = plt.subplots(figsize=(10,8),layout="constrained")
    border = np.vstack((triangle,triangle[0]))
    ax.plot(border[:,0],border[:,1],"--",color="#666a70",lw=1,label="Sector del análisis")
    for key, (origin,axes,half) in zip(PRIORITY,footprints):
        pts = (np.array([[-1,0,-1],[1,0,-1],[1,0,1],[-1,0,1],[-1,0,-1]])*half) @ axes.T+origin
        ax.fill(pts[:,0],pts[:,2],color=colors[key],alpha=.24)
        ax.text(origin[0],origin[2],key.replace("CienciasBasicas","Ciencias Básicas"),ha="center",va="center")
        cloud = np.array([r[4] for r in ground if r[5]==key])
        ax.scatter(cloud[:,0],cloud[:,2],c=colors[key],s=5,alpha=.5)
    ax.scatter(*center[[0,2]],color="#202129",s=26,label="Punto central estimado")
    for _,R,_,_,c,key in picks:
        forward = (M @ R[2])[[0,2]]
        ax.annotate("",xy=c[[0,2]]+4*forward,xytext=c[[0,2]],
            arrowprops=dict(arrowstyle="-|>",color=colors[key],lw=2))
    ax.set(xlabel="Este local (m)",ylabel="Norte local (m)",aspect="equal",
        title="Cruce entre Ciencias Básicas, Teología y X1 · cámaras a pie")
    ax.legend(loc="lower right")
    fig.savefig(out/"plano-centro.png",dpi=140)
    plt.close(fig)
    offset_y = base_offsets(preset)
    sign = np.array(list(product([-1,1],repeat=3)))
    boxes = {key:(shaped_vertices(sign*half,half,offset_y.get(key)) @ axes.T+center-offset) @ M
        for key,center,axes,half in section_frames(preset) if key.rsplit("-",1)[0] in PRIORITY}
    panel = Image.new("RGB",(1440,390),"#1a242f")
    caption = ImageDraw.Draw(panel)
    for i,(name,R,t,cam,c,sector) in enumerate(picks):
        im = rgb(photos/name,(720,540))
        K,D = cams[cam].calibration(*im.size)
        T = np.eye(4)
        T[:3,:3],T[:3,3] = R,t
        drawn = {k:v for k,v in boxes.items() if k.startswith(sector+"-")}
        draw(im,"Mismo tramo · cámara COLMAP · aristas visibles",T,K,D,drawn,front_only=True)
        im.thumbnail((476,355))
        caption.text((i*480+6,7),sector+f" · pose a {np.linalg.norm((c-center)[[0,2]]):.1f} m del punto",fill="white")
        panel.paste(im,(i*480+2,27))
    panel.save(out/"giro-en-el-centro.jpg",quality=90)


def pack_region(base, output, model, photos, cams, selection, limit):
    lookup = {r[0]:(r[1],r[2],r[3],r[5]) for r in selection}
    records = list(image_records(model/"images.bin",lookup))
    counts = Counter(i for _,_,raw in records for i in np.frombuffer(raw,OBSERVATION)["id"] if i >= 0)
    points = {i:p for i,p,e in point_records(model/"points3D.bin",{i for i,n in counts.items() if n >= 2})
              if e <= 3.5 and np.isfinite(p).all()}
    engine = Localizer(base,2)
    sector_observations = {id_:defaultdict(list) for id_ in PRIORITY}
    for name,_,raw in records:
        R,t,camera,sector = lookup[name]
        xy,desc = engine.extract(gray(photos/name))
        matches,_ = associate(cams[camera],R,t,np.frombuffer(raw,OBSERVATION),points,xy)
        for id_,i in matches:
            sector_observations[sector][id_].append(desc[i].copy())
    packs = {}
    for sector in engine.sectors:
        original = np.fromfile(base/(sector+".bin"),dtype=PACK)
        if sector not in PRIORITY:
            packs[sector] = original
            continue
        result = pick_points(sector_observations[sector],points,limit)
        if not result:
            raise ValueError(f"Sin puntos corroborados en el centro para {sector}.")
        pack = np.empty(len(result),dtype=PACK)
        pack["xyz"] = [r[3] for r in result]
        pack["desc"] = np.rint(np.array([r[4] for r in result])*127).astype("i1")
        packs[sector] = pack
    output_variant(base,output,[],packs)
    return {s:len(v) for s,v in packs.items()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("map","model","catalog","photos","boxes","holdout","output"):
        cli.add_argument("--"+name,required=True,type=Path)
    cli.add_argument("--margin",default=2.,type=float)
    cli.add_argument("--limit",default=10000,type=int)
    cli.add_argument("--views-only",action="store_true",help="Regenera las láminas sin volver a exportar el mapa.")
    args = cli.parse_args()
    out = args.output
    out.mkdir(parents=True,exist_ok=True)
    cv2.setNumThreads(2)
    preset = json.loads(args.boxes.read_text())["cajas"]
    boxes = {b["id"]:b for b in preset}
    triangle = np.array([boxes[i]["posicion"][::2] for i in PRIORITY])
    settings = [dict(boxes[s],secciones=None) for s in PRIORITY]
    footprints = [f[1:] for f in section_frames(settings)]
    reg = json.loads((args.map/"registro.json").read_text())
    M = np.array(reg["map_to_campus_rotation"]).reshape(3,3)
    offset = np.array(reg["map_to_campus_translation"])
    cams = cameras(args.model/"cameras.bin")
    data = walk_catalog(args.catalog,PRIORITY)
    ground = []
    for name,header,_ in image_records(args.model/"images.bin",data,observations=False):
        R,t,camera = pose(header)
        center = M @ (-R.T@t) + offset
        if center_region(center,triangle,footprints,args.margin):
            ground.append((name,R,t,camera,center,data[name]["sector"]))
    held = json.loads(args.holdout.read_text())
    query, used = controls(held,ground,cams,args.photos)
    held_keys = {tuple(Path(r["path"]).parts[-2:]) for r in held}
    held_sha = {data[n]["sha256"] for n in data if tuple(Path(n).parts[-2:]) in held_keys and data[n]["sha256"]}
    train = [r for r in ground if r[0] not in used and data[r[0]]["sha256"] not in held_sha]
    radius,center,picks = closest_station(ground,triangle,footprints)
    write_json(out/"consultas-centro.json",query)
    plot_station(out,ground,triangle,footprints,center,picks,preset,M,offset,cams,args.photos)
    info = dict(region=triangle.tolist(),margin_m=args.margin,station=center.tolist(),radius_m=radius,
        photos={v[5]:v[0] for v in picks}, matched_holdout=dict(Counter(q["sector"] for q in query)),
        training=dict(Counter(g[5] for g in train)))
    print(info,flush=True)
    if not args.views_only:
        info["packs"] = pack_region(args.map,out/"mapa-centro",args.model,args.photos,cams,train,args.limit)
    elif (out/"centro.json").is_file():
        info["packs"] = json.loads((out/"centro.json").read_text()).get("packs",{})
    write_json(out/"centro.json",info)


if __name__=="__main__":
    main()
