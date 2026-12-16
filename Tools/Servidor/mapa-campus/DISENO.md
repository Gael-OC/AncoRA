# Mapa del campus — script grande para el servidor (diseño, 13-nov-2026)

Implementa el «Paso 2» de `Docs/PLAN-2026-11-09.md` §7 con lo decidido el 13-nov: el profesor lo corre de noche **con la GPU entera
libre** (RTX 6000 Ada, 48 GB) y sin límite de tiempo; **calidad máxima**, métodos complejos, más puntos por foto, todo revisado con
las marcas medidas. Se entrega como paquete autónomo (`correr.sh` único, entorno fijado con hashes, retoma si se corta, siempre
devuelve un zip). Licencias: solo lo vendible (plan §11).

## Datos de entrada (todo junto)

| Cámara (carpeta `fotos/<camara>/`) | Qué | Fotos | Resolución |
|---|---|---|---|
| `15t` | Xiaomi 15T, Open Camera, 11-nov | 1 009 | 4096×3072 |
| `s25` | Galaxy S25, Open Camera, 11-nov | 699 | 4080×3060 |
| `johan` | Xiaomi 25098RA98G, primeros planos de marcas (sin las 13 sin EXIF) | 156 | 4000×3000 |
| `dron1111` | DJI Mini 5 Pro (FC9313) 11-nov: dron en la mano + vuelo bajo; sin las de `notas`, la cara y las oscuras | ~855 | 4096×2304 |
| `dron1028` | mismo dron, 28-oct: vuelos oblicuo y grilla/órbitas (en 4:3, **otra cámara lógica** que `dron1111`) | 234 | 4096×3072 |

Total ≈ 2 950 fotos. Fuente: `~/Downloads/Capturas 11 de noviembre/ordenado/` (+ `clasificacion.csv`) y
`~/Downloads/ancora-prueba-dron-2026-10-28/fotos/`. Las fotos de teléfono **no traen GPS**; las del dron sí. Cada cámara = una cámara
COLMAP (`--ImageReader.single_camera_per_folder 1`), así que las carpetas se **aplanan** (nada anidado dentro de `fotos/<camara>/`) y
los nombres llevan `<edificio>__<clase>__<original>.jpg` (solo ASCII).

`catalogo.csv` (un archivo, lo arma el paquete; el script lo valida): columnas
`imagen` (ruta relativa a `fotos/`), `camara`, `edificio` (EIC/X1/TEO/CB/ENL/NA), `clase`
(cerca/intermedio/lejos/enlace/marcas-baranda/detalle-marcas/mano/vuelo-bajo/aereo-oblicuo/aereo-grilla-orbita), `sesion` (id de pasada),
`orden` (posición dentro de la sesión, por hora), `t` (segundos desde 2026-11-11 00:00 en hora local del EXIF; sirve para vecinos
en el tiempo), `lat`, `lon`, `alt` (vacíos en teléfonos), `ancho`, `alto`, `sha256`, `origen`, `revisar`.

## Marcas (ArUco 4×4_50, lado negro 160 mm, ids 0–11; `control/marcas.json`)

Ya detectadas en una pasada de prueba: las 12 aparecen (40–200 veces cada una, lado ≥ 40 px). Ninguna en las fotos del 28-oct.
Están **en edificios y barandas, ninguna en el piso**. Distancias entre centros de marca (tomadas como nominales):

- 3,000 m: EIC 0↔1, X1 2↔3, TEO 4↔5, CB 6↔7.
- Línea de 27 m: 8, 9, 10, 11 separadas 9,000 m (caminando de un edificio a otro).
- **Ajuste** (fija la escala): TEO 4↔5, CB 6↔7 y 8↔11 (27 m). **Comprobación** (nunca entra al ajuste; mide el error): EIC 0↔1,
  X1 2↔3, 8↔10 y 9↔11 (18 m). Los tramos de 9 m (8↔9, 9↔10, 10↔11) se informan sin usarse.
- Tolerancias nominales: ±3 mm a 3 m, ±10 mm a 9–27 m. Además cada marca mide 0,160 m de lado (control local de escala).
- Id ≥ 12 en detecciones = falso positivo (el 17 aparece ~80 veces): se ignoran.

## Etapas (en este orden: lo más valioso primero; cada una es un `paso` que retoma y deja zip parcial)

| # | Paso | Qué hace |
|---|---|---|
| 0 | `preflight` | GPU, VRAM libre (por defecto ≥ 30 GB), disco, hashes de fotos y de pesos; para en minutos con mensaje claro |
| 1 | `entorno` | micromamba + lock conda (COLMAP 4.2.1 CUDA, torch CUDA, opencv, scipy, h5py, kornia) + pesos con sha256 |
| 2 | `marcas-detectar` | ArUco a resolución completa en todas las fotos → `marcas/detecciones.json` |
| 3 | `sift-extraer`, `sift-emparejar` | SIFT en GPU, 16 384 rasgos a 3 200 px, emparejado **exhaustivo** |
| 4 | `sift-global` | `global_mapper` (GLOMAP) → métrica (escala por marcas, GPS, pseudo-consultas) → **zip parcial A** |
| 5 | `retrieval` | descriptores globales DINOv2-small → pares: 100 vecinos + ±30 por hora en la misma sesión + vecinos GPS del dron + pares dron↔teléfono + pares que ven la misma marca |
| 6 | `aliked-*` | ALIKED (8 192 pts a 2 400 px) + LightGlue sobre esos pares → base COLMAP → `global_mapper` → métrica → **zip parcial B** |
| 7 | `disk-*` | igual con DISK |
| 8 | `*-incremental` | `mapper` incremental de cada base (más lento, mejor a veces) + métrica |
| 9 | `roma` | RoMa v1 denso sobre pares dron↔teléfono y enlaces débiles de la mejor corrida; se suman correspondencias y se repite el mapeo (solo si falla algo no pierde lo anterior) |
| 10 | `elegir` | tabla de corridas; la mejor se exporta a `final/` (modelo en metros ENU, `.ply`, marcas 3D, cámaras) |
| 11 | `densa` | `patch_match_stereo` + `stereo_fusion` (tope de fotos y de tamaño por `config/campus.json`) → `fused-reducida.ply` |
| 12 | `informe` | `informe.md`, `metricas.json`, tablas, log, `nvidia-smi`, versiones → `resultados-*.zip` (siempre, aunque falle algo) |

Cada corrida `<extractor>-<mapeador>` (p. ej. `aliked-global`) deja en `corridas/<id>/`: `modelo/` (COLMAP binario, sub-modelo mayor),
`modelo-metrico/` (en metros y georreferenciado), `metricas.json`, `marcas3d.json`.

### Métrica de una corrida (lo que decide cuál es «muy buena»)

1. Fotos registradas **en un solo componente** (% del total y por cámara; lo ideal: dron y teléfonos en el mismo).
2. Error de reproyección, puntos 3D, largo de track, observaciones por foto.
3. **Marcas**: se triangulan los 4 vértices de cada marca con todas las fotos que la ven (RANSAC, vistas ≥ 3); error de reproyección,
   lado medio (debe dar 0,160 m tras la escala) y planitud; **escala** = ajuste ponderado con los pares de *ajuste*; error de
   cada par de *comprobación* (en mm y en %), también de los tramos de 9 m y de la línea completa (curvatura: razón 9/18/27 m).
4. **GPS del dron**: con la escala fija, rotación + traslación robustas contra el GPS (ENU, origen de `Escenas/Campus/Campus-georef.json`);
   residuo por vuelo (sesgo de cada vuelo, ~4 m esperados) y por cámara.
5. **Pseudo-consultas**: se reservan ~5 % de las fotos de teléfono (al azar + dos pasadas completas); se borran del modelo, se re-triangula con
   el resto y se registran con las correspondencias de la base (`image_registrator`): % ubicadas y error de posición/ángulo contra su pose del
   modelo completo.
6. Tiempo de cada paso.

## Estructura del paquete (`ancora-mapa-campus-2026-11-13.zip`)

```
LEEME.txt  correr.sh  entorno-linux-64.lock  pesos.lock  requisitos-pip.txt
config/campus.json            parámetros de cada etapa (todos los números de arriba)
control/marcas.json           pares, distancias, tolerancias, ajuste/comprobación
catalogo.csv
codigo/mapa.py + codigo/ancora_mapa/*.py     (Python; un solo punto de entrada: mapa.py <comando>)
fotos/<camara>/*.jpg
```

Sobre el servidor: `bash correr.sh` (retoma si se corta; `nohup bash correr.sh > consola.txt 2>&1 &` para dejarlo toda la noche).

## Módulos (dueño → archivo)

- **Marcas y métrica**: `ancora_mapa/colmap_io.py`, `marcas.py`, `metrica.py`, `georef.py`.
- **Catálogo y paquete**: `Tools/Servidor/mapa-campus/armar_paquete.sh` + `ancora_mapa/catalogo.py`.
- **Aprendidos**: `retrieval.py`, `extraer.py`, `emparejar.py`, `colmap_base.py` (importa a una base COLMAP), `roma.py`.
- **Evaluación**: `pseudo.py`, `elegir.py`, `informe.py`.
- **Orquestación y entorno**: `correr.sh`, `config/campus.json`, `entorno-linux-64.lock`, `pesos.lock`, `requisitos-pip.txt`.

## Reglas para todos los módulos

- Python 3.12 del entorno del paquete; `numpy`, `scipy`, `h5py`, `opencv` (con `cv2.aruco`), `torch`, `kornia`, `Pillow`, solo biblioteca estándar
  para lo demás. Nada de `hloc` ni `pycolmap` (se usa el CLI de COLMAP 4.2.1 para todo lo que toca bases y modelos).
- Comentarios del código en inglés; mensajes y logs en español. Cada comando escribe un archivo `listo` o un JSON de estado, y se puede relanzar.
- Cada pieza tiene pruebas chicas con `pytest` que corren en el Mac **sin GPU y sin las fotos completas** (datos sintéticos o 6–10 fotos reales).
- COLMAP de pruebas en el Mac: `/private/tmp/claude-501/-Users-gael-Documents-GitHub-AncoRA/c4169bf7-9ba3-4d38-8a09-3d9d1b7b766e/scratchpad/colmap-mac/bin/colmap`
  (4.2.1, CPU: usar `--FeatureExtraction.use_gpu 0 --FeatureMatching.use_gpu 0`). Python de pruebas:
  `/private/tmp/claude-501/-Users-gael--claude-spares-spare-uNZMhb/b59f7575-27d5-4b88-81cb-1d5409ebb8fc/scratchpad/venv/bin/python` (numpy, scipy,
  opencv-contrib, h5py, torch CPU, kornia, pytest, Pillow).
- Nunca poner claves, tokens ni fotos en Git (repo público). Las fotos nunca se copian al repo.

## Contratos entre módulos (no cambiar sin avisar)

Punto de entrada: `python codigo/mapa.py <modulo> <comando> [opciones]` → `ancora_mapa.<modulo>.main(argv) -> int` (argparse con subcomandos).
`$OUT` = carpeta de resultados, `$TRAB` = `$OUT/trabajo`. Todos los comandos aceptan `--config config/campus.json` y leen su sección (con
valores por defecto en el código si falta). Rutas de fotos: `fotos/<camara>/<nombre>.jpg`; en COLMAP el nombre de imagen es `<camara>/<nombre>.jpg`
(igual a la columna `imagen` del catálogo).

| Comando | Qué hace | Salida |
|---|---|---|
| `catalogo construir` | (Mac) arma `fotos/` con enlaces simbólicos + `catalogo.csv` desde `ordenado/` y las fotos del 28-oct | `catalogo.csv`, carpeta `fotos/` |
| `catalogo validar --catalogo --fotos [--hashes]` | (servidor) existen, tamaños por cámara, sha256, solo ASCII | código de salida ≠ 0 si algo falla |
| `marcas detectar --catalogo --fotos --salida X.json --procesos N` | ArUco a resolución completa; reanudable | `detecciones.json` |
| `retrieval pares --catalogo --fotos --detecciones --salida $TRAB/pares.txt` | descriptores DINOv2 (`$TRAB/globales.h5`) + pares (una línea `a b`) | `pares.txt` |
| `extraer correr --extractor aliked\|disk --catalogo --fotos --salida $TRAB/<run>/features.h5` | puntos + descriptores por foto (coordenadas en píxeles de la foto original) | h5 |
| `emparejar correr --extractor X --features F --pares P --salida $TRAB/<run>/matches.h5` | LightGlue sobre los pares (GPU) | h5 |
| `colmap_base importar --run <id> --features F --matches M --catalogo --fotos --db $TRAB/<run>/database.db` | crea la base COLMAP con cámaras por carpeta y GPS, importa puntos y correspondencias y hace la verificación geométrica | `database.db` lista para `global_mapper`/`mapper` |
| `metrica evaluar --modelo DIR --detecciones J --control control/marcas.json --catalogo C --salida corridas/<id>` | métrica de una corrida (ver abajo) | `metricas.json`, `marcas3d.json`, `modelo-metrico/` (BIN) |
| `pseudo evaluar --modelo DIR --db DB --catalogo C --salida corridas/<id>` | pseudo-consultas | `pseudo.json` |
| `roma anadir --base-run <id> --catalogo --fotos --salida $TRAB/roma` | suma correspondencias densas a una copia de la base del mejor aprendido | `$TRAB/roma/database.db` |
| `elegir correr --corridas $OUT/corridas --salida $OUT/final` | tabla y mejor corrida; exporta `final/` | `ranking.json`, `final/` |
| `informe correr --salida $OUT` | `informe.md` + `metricas.json` globales | |

Los mapeadores (`global_mapper`, `mapper`), la extracción y el emparejado SIFT y la densa los llama `correr.sh` directamente con el CLI de COLMAP.
`metrica` recibe el sub-modelo mayor (carpeta con `cameras|images|points3D`.bin o .txt).

### Esquema de `metricas.json` (lo escribe `metrica`, lo leen `elegir` e `informe`; se pueden agregar claves, no renombrar)

```json
{"corrida": "aliked-global", "estado": "ok",
 "fotos_catalogo": 2953,
 "registradas": {"mayor": 2800, "total": 2900, "pct_mayor": 94.8, "submodelos": {"0": 2800, "1": 100},
                  "por_camara": {"15t": {"catalogo": 1009, "registradas": 990}}},
 "reproyeccion_px": 0.62, "puntos3d": 900000, "track_medio": 6.1, "obs_por_imagen": 2500,
 "escala": {"factor": 1.043, "n_pares_ajuste": 3, "residuo_rel_pct": 0.2, "lado_marca_m": {"mediana": 0.1601, "min": 0.157, "max": 0.164}},
 "marcas": {"4": {"vistas": 31, "reproyeccion_px": 0.8, "lado_m": 0.160, "planitud_m": 0.003}},
 "pares": [{"a": 4, "b": 5, "nominal_m": 3.0, "medida_m": 3.004, "error_mm": 4.0, "error_pct": 0.13, "rol": "ajuste"}],
 "linea27": {"tramos_m": [9.01, 9.00, 8.99], "razon_27_vs_suma": 1.0004},
 "georef": {"n_imagenes_gps": 855, "residuo_h_mediana_m": 1.8, "por_vuelo": {"dron1111": {"n": 855, "sesgo_h_m": [1.0, -0.5], "residuo_mediano_m": 1.2}},
            "similitud": {"escala": 1.0, "R": [[1,0,0],[0,1,0],[0,0,1]], "t": [0,0,0]}}}
```
`pseudo.json`: `{"n_reservadas": 90, "n_ubicadas": 85, "pct_ubicadas": 94.4, "error_pos_m": {"mediana": 0.02, "p90": 0.1, "max": 0.5}, "error_ang_grados": {"mediana": 0.1, "p90": 0.5, "max": 2.0}, "por_camara": {...}}`.

### Secciones de `config/campus.json`

`sift` (max_features 16384, max_image_size 3200), `aliked` y `disk` (max_keypoints 8192, resize 2400), `lightglue` (filter_threshold 0.1),
`retrieval` (modelo dinov2_vits14, vecinos 100, ventana_tiempo 30, vecinos_gps_dron_m 60, vecinos_gps_tel_dron_m 50, pares_dron_telefono 30, pares_por_marca 40, resize 448),
`roma` (habilitado, max_pares), `pseudo` (fraccion 0.05, pasadas_enteras 2, semilla 13), `densa` (habilitado, max_imagenes 600, max_size 2000),
`elegir` (pesos del ranking), `gpu` (vram_min_mb 30000), `origen_enu` (lat0, lon0 de `Escenas/Campus/Campus-georef.json`), `ensayo` (subconjunto chico para probar en el Mac).
