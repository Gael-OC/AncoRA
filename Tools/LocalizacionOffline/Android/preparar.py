"""Crea un proyecto Unity aislado del paseo offline y audita el APK obtenido."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ASSET = ROOT / "Assets"
PASEO = Path("AncoRA/Scripts/Paseo")
COMMON = (
    "PaseoActivityLine", "PaseoBoxStore", "PaseoCard", "PaseoConfig", "PaseoDebug",
    "PaseoEpoch", "PaseoEpochFilter", "PaseoFacadeLight", "PaseoFacadeShadow", "PaseoFondeo", "PaseoHaptics", "PaseoMapContent", "PaseoOcclusion",
    "PaseoPeriodMesh", "PaseoPeriodBuilding", "PaseoPeriodBuilding.Campus", "PaseoPeriodBuilding.Relief", "PaseoPeriodRenderer", "PaseoStreetTrack",
    "PaseoStableHash", "PaseoStatusText", "PaseoSteamMesh", "PaseoTrainEvent", "PaseoTrainModel",
    "PaseoTrainPass", "PaseoTrainSound", "Ui/PaseoAnchorGauge", "Ui/PaseoBuildingInfoView", "Ui/PaseoCameraView",
    "Ui/PaseoLabelsView", "Ui/PaseoHangingAnchor", "Ui/PaseoScrim", "Ui/PaseoSeaDraw", "Ui/PaseoWater",
    "Ui/PaseoFinder", "Ui/PaseoGlyph", "Ui/PaseoHelpView", "Ui/PaseoOrientation",
    "Ui/PaseoLogo", "Ui/PaseoLogoShape", "Ui/PaseoUiKit", "Ui/PaseoWelcomeView",
)
TRAIN_SHADERS = ("PaseoSteamMetal.shader", "PaseoTrainSmoke.shader")
SECTORS = {"CienciasBasicas", "EIC", "Teologia", "X1"}
DROP_COMPONENTS = {"PaseoSessionLog", "PaseoTour", "PaseoPoseProcessor", "PaseoUi"}
XR_SPACE = "7e870a96aef1a4fb0b543d281fcb163e"
DEPENDENCIES = {
    "opencv.aar": ("org.opencv:opencv:4.12.0", "f71846a313388d9da667a59be1e921669fcf792d1ba264b3898253ca789bc3f0"),
    "onnxruntime-android.aar": ("com.microsoft.onnxruntime:onnxruntime-android:1.22.0",
                                "04a4617a9c797cf49225595e45b5546081cb34c86ac817581141577d3b7dbfe2"),
}


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def map_checksums(index):
    files = {"xfeat.onnx": index["onnx_sha256"]}
    files.update((f"{sector['id']}.bin", sector["sha256"]) for sector in index["sectors"])
    if (lateral := index.get("teologia_lateral")) is not None:
        files["TeologiaLateral.bin"] = lateral["sha256"]
    return files


def filter_scene(source):
    # Unity text serialization stores each object in a document keyed by file ID.
    header = re.compile(r"^--- !u!(\d+) &(-?\d+).*\n", re.M)
    matches = list(header.finditer(source))
    docs = [(m[1], m[2], source[m.start():matches[i+1].start() if i+1 < len(matches) else len(source)])
            for i, m in enumerate(matches)]
    removed = set()
    dropped_objects = set()
    for cls, file_id, doc in docs:
        name = re.search(r"^  m_Name: (.+)$", doc, re.M)
        if cls == "1" and name and (name[1].startswith("XR Map ") or
                                    name[1] in {"ImmersalSDK", "ImmersalSession", "PaseoLocalization"}):
            dropped_objects.add(file_id)
            removed.add(file_id)
    transforms = {}
    for cls, file_id, doc in docs:
        if cls in {"4", "224"}:
            owner = re.search(r"^  m_GameObject: \{fileID: (-?\d+)\}", doc, re.M)
            parent = re.search(r"^  m_Father: \{fileID: (-?\d+)\}", doc, re.M)
            if owner and parent:
                transforms[file_id] = (owner[1], parent[1])
    removed_transforms = {t for t, (g, _) in transforms.items() if g in dropped_objects}
    while True:
        children = {t for t, (_, p) in transforms.items() if p in removed_transforms} - removed_transforms
        if not children:
            break
        removed_transforms.update(children)
    dropped_objects.update(transforms[t][0] for t in removed_transforms)
    removed.update(dropped_objects)
    output = []
    for cls, file_id, doc in docs:
        owner = re.search(r"^  m_GameObject: \{fileID: (-?\d+)\}", doc, re.M)
        cs = re.search(r"^  m_EditorClassIdentifier: Assembly-CSharp::AncorRA\.AR\.(\w+)", doc, re.M)
        if owner and owner[1] in dropped_objects or cs and cs[1] in DROP_COMPONENTS or XR_SPACE in doc:
            removed.add(file_id)
        elif file_id not in removed:
            output.append(doc)
    result = source[:matches[0].start()] + "".join(output)
    result = re.sub(r"^  - (?:component: )?\{fileID: (-?\d+)\}\n",
                    lambda m: "" if m[1] in removed else m[0], result, flags=re.M)
    references = set(re.findall(r"\{fileID: (-?\d+)\}", result))
    if references & removed or re.search(r"immersal|^  m_Name: XR Map ", result, re.I | re.M):
        raise ValueError(f"Referencias antiguas en la escena: {references & removed}.")
    return result


def copy_opencv(source, target):
    # Unity's NDK also supplies libc++_shared. Keep the single runtime chosen by Unity for its player ABI.
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(target, "w") as staged:
        for entry in original.infolist():
            if not re.fullmatch(r"jni/[^/]+/libc\+\+_shared\.so", entry.filename):
                staged.writestr(entry, original.read(entry))



def stage(args):
    if args.project.exists():
        raise ValueError("Elige un directorio nuevo para la copia de compilación.")
    usable_map = args.map is not None
    if usable_map:
        meta = json.loads((args.map / "indice.json").read_text())
        ids = {s["id"] for s in meta["sectors"]}
        if ids != SECTORS:
            raise ValueError(f"El APK completo requiere los cuatro sectores; contiene {ids}.")
        files = map_checksums(meta)
        for name, expected in files.items():
            if sha(args.map / name) != expected:
                raise ValueError(f"Archivo de mapa alterado: {name}.")
    for name, (_, digest) in DEPENDENCIES.items():
        if sha(args.deps / name) != digest:
            raise ValueError(f"SHA-256 inesperado para {name}.")

    project = args.project
    project.mkdir(parents=True)
    assets = project / "Assets"
    for folder in ("AncoRA/Paseo", "AncoRA/Scripts/CampusOffline", "Scenes", "Settings", "XR"):
        shutil.copytree(ASSET / folder, assets / folder,
                        ignore=shutil.ignore_patterns("*.bytes", "*.bytes.meta", "*.ply", "*.ply.meta",
                                                     "OpenXR*", "_FuentesModelos*"))
    for path in [Path("AncoRA/Scripts/EdificioFacadeFrame.cs"), Path("DefaultVolumeProfile.asset"),
                 *(Path("AncoRA/Resources") / shader for shader in TRAIN_SHADERS),
                 *(PASEO / (script + ".cs") for script in COMMON)]:
        (assets / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ASSET / path, assets / path)
        shutil.copy2(ASSET / (str(path) + ".meta"), assets / (str(path) + ".meta"))
    scene = assets / "Scenes/PaseoIngenieria.unity"
    scene.write_text(filter_scene(scene.read_text()))
    shutil.copytree(ROOT / "ProjectSettings", project / "ProjectSettings")
    connect = project / "ProjectSettings/UnityConnectSettings.asset"
    if connect.exists():
        config = connect.read_text().replace("m_EngineDiagnosticsEnabled: 1", "m_EngineDiagnosticsEnabled: 0")
        connect.write_text(config.replace("m_Enabled: 1", "m_Enabled: 0").replace("m_InitializeOnStartup: 1", "m_InitializeOnStartup: 0"))
    settings = project / "ProjectSettings/EditorBuildSettings.asset"
    settings.write_text(re.sub(r"^.*com\.unity\.xr\.openxr.*\n", "", settings.read_text(), flags=re.M))
    (project / "Packages").mkdir()
    dependencies = json.loads((ROOT / "Packages/manifest.json").read_text())["dependencies"]
    dependencies.pop("com.immersal.core", None)
    dependencies["com.unity.ugui"] = "2.6.0"
    (project / "Packages/manifest.json").write_text(json.dumps({"dependencies": dependencies}, indent=2))
    lock = json.loads((ROOT / "Packages/packages-lock.json").read_text())
    lock["dependencies"] = {k: v for k, v in lock["dependencies"].items()
                            if not k.startswith(("com.immersal", "com.unity.xr.openxr"))}
    (project / "Packages/packages-lock.json").write_text(json.dumps(lock, indent=2))
    editor = assets / "Editor"
    editor.mkdir()
    shutil.copy2(HERE / "CampusOfflineBuild.cs", editor)
    for name in ("PaseoIcon.cs", "PaseoMarcaImport.cs", "PaseoFacadeBuild.cs"):
        shutil.copy2(ASSET / "AncoRA/Editor/Paseo" / name, editor)
    tests = HERE / "CampusOfflineTests.cs"
    if tests.exists():
        shutil.copy2(tests, editor)
    for name in ("PaseoTrainPassTests.cs", "PaseoCardTests.cs"):
        shutil.copy2(ASSET / "AncoRA/Editor/Tests" / name, editor)
    plugins = assets / "Plugins/Android"
    plugins.mkdir(parents=True)
    for name in ("MobileLocalizer.java", "CampusCalibrationFileProvider.java"):
        shutil.copy2(HERE / name, plugins)
    copy_opencv(args.deps / "opencv.aar", plugins / "opencv.aar")
    shutil.copy2(args.deps / "onnxruntime-android.aar", plugins)
    data = assets / "CampusData"
    data.mkdir()
    alignment = args.map / "registro.json" if usable_map else args.alignment
    register = json.loads(alignment.read_text())
    # Same ENU origin used by SIFT incremental and the existing campus georeferencing.
    geo = json.loads((ROOT / "Escenas/Campus/Campus-georef.json").read_text())
    register.update(latitude=geo["lat0"], longitude=geo["lon0"])
    (data / "registro.json").write_text(json.dumps(register))
    if args.boxes:
        shutil.copy2(args.boxes, data / "cajas.json")
    if args.replay:
        fields = {"accepted", "candidate", "reason", "source", "T_camera_map_row_major", "confidence",
                  "inliers", "pairs", "reprojection_px", "extract_ms", "retrieval_ms", "load_ms",
                  "match_ms", "pose_ms", "total_ms"}
        replay = json.loads(args.replay.read_text())
        frames = [{k: v for k, v in f.items() if k in fields} for f in replay["frames"]]
        (data / "replay.json").write_text(json.dumps({"frames": frames}))
    streaming = assets / "StreamingAssets/CampusOffline"
    streaming.mkdir(parents=True)
    shutil.copy2(HERE / "TERCEROS.txt", streaming)
    shutil.copy2(ASSET / "AncoRA/Paseo/_Ui/Fuentes/Inter-LICENSE.txt", streaming)
    for license in args.deps.glob("*LICENSE*.txt"):
        shutil.copy2(license, streaming)
    if usable_map:
        for name in ("indice.json", *files):
            shutil.copy2(args.map / name, streaming)
    print(f"Proyecto aislado en {project}")


def audit(args):
    with zipfile.ZipFile(args.apk) as archive:
        names = archive.namelist()
        required = {"lib/arm64-v8a/" + lib + ".so" for lib in
                    ("libarcore_sdk_c", "libUnityARCore", "libopencv_java4", "libonnxruntime", "libonnxruntime4j_jni")}
        required.update("assets/CampusOffline/" + name for name in
                        ("indice.json", "xfeat.onnx", *(f"{s}.bin" for s in SECTORS)))
        if required - set(names):
            raise ValueError(f"Contenido requerido ausente: {required - set(names)}.")
        forbidden = [n for n in names if n.lower().endswith(".bytes") or "immersal" in n.lower()]
        if forbidden:
            raise ValueError(f"Archivos prohibidos: {forbidden}.")
        markers = [b"com.immersal", b"com/immersal", b"immersal.core", b"immersalsdk", b"immersal.com"]
        implemented = False
        for entry in archive.infolist():
            if entry.filename.endswith((".dex", ".dat", ".so")) or re.search(r"/(data\.unity3d|resources\.assets)$", entry.filename):
                payload = archive.read(entry)
                if entry.filename.endswith(".dex"):
                    implemented |= b"Lcl/ancora/campus/MobileLocalizer;" in payload
                if any(marker in payload.lower() for marker in markers):
                    raise ValueError(f"Referencia a SDK/servicio anterior en {entry.filename}.")
        if not implemented:
            raise ValueError("No se encontró el puente Java en DEX.")
        if "android.permission.INTERNET".encode("utf-16le") in archive.read("AndroidManifest.xml"):
            raise ValueError("El manifiesto binario aún contiene el permiso INTERNET. Verificar con aapt.")
        idx = json.loads(archive.read("assets/CampusOffline/indice.json"))
        for asset, expected in map_checksums(idx).items():
            if hashlib.sha256(archive.read("assets/CampusOffline/" + asset)).hexdigest() != expected:
                raise ValueError(f"SHA de APK inválido: {asset}.")
    print("APK verificado: cuatro sectores, XFeat, ONNX Runtime, OpenCV y ARCore. Sin firmas de Immersal ni archivos .bytes.")
    print(sha(args.apk), args.apk)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(required=True)
    p = sub.add_parser("proyecto")
    args = p.add_mutually_exclusive_group(required=True)
    args.add_argument("--map", type=Path)
    args.add_argument("--alignment", type=Path, help="Solo preparación de escena/reproducción; sin motor en vivo.")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--deps", type=Path, required=True)
    p.add_argument("--replay", type=Path)
    p.add_argument("--boxes", type=Path, default=HERE / "cajas-calibradas.json",
                   help="Cajas calibradas en coordenadas de la escena del campus.")
    p.set_defaults(operation=stage)
    p = sub.add_parser("auditar")
    p.add_argument("apk", type=Path)
    p.set_defaults(operation=audit)
    options = cli.parse_args()
    options.operation(options)


if __name__ == "__main__":
    main()
