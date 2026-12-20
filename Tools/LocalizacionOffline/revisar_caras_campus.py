"""Compara dos versiones de una cara DEV sobre la misma cámara COLMAP y guarda las vistas."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from colmap_campus import SECTORS, cameras, image_records, pose, walk_catalog
from comparar_nubes_campus import section_frames
from proyectar_cajas_campus import base_offsets, rgb, shaped_vertices


def corners(section, face, axes, offset, base=None):
    _, center, basis, half = section
    axis = "xyz".index(face[1])
    other = [j for j in range(3) if j != axis]
    local = np.zeros((4,3))
    local[:,axis] = half[axis]*(1 if face[0] == "+" else -1)
    local[:,other] = np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*half[other]
    return (shaped_vertices(local,half,base) @ basis.T + center-offset) @ axes


def project(xyz, R, t, camera, size):
    K, D = camera.calibration(*size)
    if min(xyz @ R[2] + t[2]) < .10:
        return None
    return cv2.projectPoints(xyz, cv2.Rodrigues(R)[0], t, K, D)[0].reshape(-1,2)


def projected_edge_error(marks, edge, shape, R, t, camera, size):
    a, b = shape[edge]
    samples = np.linspace(a, b, 51)
    px = project(samples, R, t, camera, size)
    directions = np.diff(px, axis=0)
    offsets = marks[:, None, :]-px[None, :-1, :]
    u = np.sum(offsets*directions, axis=2)/np.maximum(np.sum(directions**2, axis=1),1e-12)
    nearest = offsets - np.clip(u, 0, 1)[:, :, None]*directions
    return np.min(np.linalg.norm(nearest, axis=2), axis=1)


def wall_marks_local(marks, face, section, R, t, camera, size, axes, offset):
    _,center,basis,half = section
    K,D = camera.calibration(*size)
    rays = cv2.undistortPoints(marks.astype("f8").reshape(-1,1,2),K,D).reshape(-1,2)
    origin = (axes @ (-R.T @ t) + offset-center) @ basis
    directions = np.column_stack((rays,np.ones(len(rays)))) @ R @ axes.T @ basis
    axis = "xyz".index(face[1])
    distance = ((1 if face[0] == "+" else -1)*half[axis]-origin[axis])/directions[:,axis]
    return (origin + directions*distance[:,None]).tolist()


def draw(out, name, image, old, new, label, marks=()):
    w,h = image.size
    pen = ImageDraw.Draw(image)
    for corners, style in ((old, "#ffd063"), (new, "#61ebee")):
        if corners is None:
            continue
        for i,start in enumerate(corners):
            end = corners[(i+1)%len(corners)]
            valid,p,q = cv2.clipLine((0,0,w,h),tuple(np.rint(start).astype(int)),tuple(np.rint(end).astype(int)))
            if valid:
                pen.line((p,q),fill="#151a20",width=4)
                pen.line((p,q),fill=style,width=2)
    for x,y in marks:
        pen.ellipse((x-4,y-4,x+4,y+4),outline="white",width=2)
    pen.rectangle((0,0,w,21),fill="#171b21")
    pen.text((4,4),label,fill="white")
    image.save(out/name,quality=91)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("model","catalog","photos","boxes","candidate","registration","output"):
        cli.add_argument("--"+name,required=True,type=Path)
    cli.add_argument("--face",action="append",required=True,help="Sección y cara, por ejemplo EIC-2:+z.")
    cli.add_argument("--controls",type=Path)
    cli.add_argument("--cross-sector",action="store_true",help="Incluye vistas que el catálogo asignó a otro edificio.")
    args = cli.parse_args()
    result_path = args.output
    result_path.mkdir(exist_ok=True,parents=True)
    reg = json.loads(args.registration.read_text())
    axes = np.array(reg["map_to_campus_rotation"]).reshape(3,3)
    offset = np.array(reg["map_to_campus_translation"])
    existing = json.loads(args.boxes.read_text())["cajas"]
    candidate = json.loads(args.candidate.read_text())["cajas"]
    old = {x[0]:x for x in section_frames(existing)}
    new = {x[0]:x for x in section_frames(candidate)}
    old_base, new_base = base_offsets(existing), base_offsets(candidate)
    cams = cameras(args.model/"cameras.bin")
    catalog = walk_catalog(args.catalog,SECTORS.values())
    records = list(image_records(args.model/"images.bin", catalog, observations=False))
    controls = {c["reference"]:c for c in json.loads(args.controls.read_text())} if args.controls else {}
    reports = []
    wh = (640,480)
    for focus in args.face:
        section,face = focus.split(":")
        _,c,local_axes,half = old[section]
        building = section.rsplit("-",1)[0]
        shape_a = corners(old[section],face,axes,offset,old_base.get(section))
        shape_b = corners(new[section],face,axes,offset,new_base.get(section))
        outward = "xyz".index(face[1])
        sign = 1 if face[0]=="+" else -1
        stations = []
        for name,header,_ in records:
            if not args.cross_sector and catalog[name]["sector"] != building:
                continue
            R,t,camid = pose(header)
            campus = axes @ (-R.T@t) + offset
            camera_local = local_axes.T @ (campus-c)
            if camera_local[outward]*sign-half[outward] < 1.0:
                continue
            px = project(shape_a,R,t,cams[camid],wh)
            if px is None:
                continue
            count = int(np.sum(np.all((px>8)&(px<np.array(wh)-8),axis=1)))
            polygon = np.float32(px.reshape(-1,1,2))
            area,_ = cv2.intersectConvexConvex(polygon,np.float32([[8,8],[632,8],[632,472],[8,472]]))
            if count < 1 or area < 9000:
                continue
            transverse = camera_local[2-outward]
            facing = camera_local[outward]*sign-half[outward]
            angle = np.degrees(np.arctan2(transverse,facing))
            stations.append(dict(reference=name,R=R,t=t,camera=camid,center=campus,count=count,area=area,angle=angle))
        chosen = []
        # Mix frontal and oblique positions. The camera centres are independent of the proposed adjustment.
        for lower,upper in ((-100,-45),(-45,-20),(-20,0),(0,20),(20,45),(45,100)):
            group = sorted([v for v in stations if lower <= v["angle"] < upper],
                           key=lambda r:(-r["count"],-r["area"]))
            for item in group:
                if any(np.linalg.norm(item["center"]-r["center"]) < 2.5 for r in chosen):
                    continue
                chosen.append(item)
                if sum(lower <= r["angle"] < upper for r in chosen)>=2:
                    break
        canvas = Image.new("RGB",(1260,((len(chosen)+2)//3)*338),"#17202a") if chosen else None
        for i,row in enumerate(chosen,1):
            image = rgb(args.photos/row["reference"])
            R, t, size = row["R"],row["t"],image.size
            before = project(shape_a,R,t,cams[row["camera"]],size)
            after = project(shape_b,R,t,cams[row["camera"]],size)
            target = f'{section}-{face}-{i:02}.jpg'
            record = dict(path=target,reference=row["reference"],camera=row["camera"],angle=float(row["angle"]),
                          visible_corners=row["count"],before=before.tolist(),after=after.tolist())
            control = controls.get(row["reference"])
            marks = control["marks"] if control and control["section"] == section and control["face"] == face else []
            if marks:
                if size != tuple(control["size"]):
                    raise ValueError(f"Tamaño incompatible para control {row['reference']}.")
                args_edge = (R,t,cams[row["camera"]],size)
                clicked, edge = np.array(marks), np.array(control["edge"])
                record.update(control=control["group"],
                    old_error_px=projected_edge_error(clicked,edge,shape_a,*args_edge).tolist(),
                    new_error_px=projected_edge_error(clicked,edge,shape_b,*args_edge).tolist(),
                    marks_on_old_wall=wall_marks_local(clicked,face,old[section],*args_edge,axes,offset))
            draw(result_path,target,image,before,after,
                 f'{target} · {row["angle"]:+.0f}° · amarillo base · cian opción',marks)
            reports.append(dict(section=section,face=face,**record))
            thumb = rgb(result_path/target,(418,313))
            x,y = ((i-1)%3)*420,((i-1)//3)*338
            canvas.paste(thumb,(x,y+20))
            ImageDraw.Draw(canvas).text((x+3,y+3),f'{target} · {row["angle"]:+.0f}°',fill="white")
        if canvas:
            canvas.save(result_path/f'{section}-{face}-comparacion.jpg',quality=90)
    (result_path/"vistas.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
