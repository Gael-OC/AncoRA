// Genera los PNG del ícono de la app (ancla «5E» en visor de cámara) desde la misma geometría que PaseoLogoShape.cs.
// Uso: node Tools/GenerarIcono.js   (escribe en Assets/AncoRA/Paseo/_Icono/)
// Colores según Docs/DISENO-INTERFAZ.md: logo blanco sobre azul #0062CC.
const fs = require('fs'), path = require('path'), zlib = require('zlib');

const OUT = path.join(__dirname, '..', 'Assets', 'AncoRA', 'Paseo', '_Icono');
const BLUE = [0x00, 0x62, 0xCC], WHITE = [255, 255, 255];
const STROKE = 6; // PaseoLogoShape.StrokeWidth

function arc(cx, cy, r, a0, a1, n) {
  const p = [];
  for (let i = 0; i <= n; i++) { const t = (a0 + (a1 - a0) * i / n) * Math.PI / 180; p.push([cx + r * Math.cos(t), cy + r * Math.sin(t)]); }
  return p;
}
const STROKES = [
  [[12, 26], [12, 12], [26, 12]], [[74, 12], [88, 12], [88, 26]], [[88, 74], [88, 88], [74, 88]], [[26, 88], [12, 88], [12, 74]],
  arc(50, 28, 5, 0, 360, 32), [[50, 33], [50, 74]], [[39, 42], [61, 42]], arc(50, 56, 19, 0, 180, 24),
  [[27, 60], [31, 56], [35, 60]], [[65, 60], [69, 56], [73, 60]]
];

// Coverage mask (0..1) of the logo: logo box of `box` px with its top-left at (ox, oy), on a size x size canvas. 4x4 supersampling.
function logoMask(size, box, ox, oy) {
  const SS = 4, W = size * SS, mask = new Uint8Array(W * W), s = box / 100 * SS, hw = STROKE / 2 * s;
  for (const line of STROKES) for (let i = 0; i + 1 < line.length; i++) {
    const ax = ox * SS + line[i][0] * s, ay = oy * SS + line[i][1] * s, bx = ox * SS + line[i + 1][0] * s, by = oy * SS + line[i + 1][1] * s;
    const x0 = Math.max(0, Math.floor(Math.min(ax, bx) - hw)), x1 = Math.min(W - 1, Math.ceil(Math.max(ax, bx) + hw));
    const y0 = Math.max(0, Math.floor(Math.min(ay, by) - hw)), y1 = Math.min(W - 1, Math.ceil(Math.max(ay, by) + hw));
    const dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy;
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const px = x + 0.5 - ax, py = y + 0.5 - ay;
      let t = len2 ? (px * dx + py * dy) / len2 : 0; t = Math.max(0, Math.min(1, t));
      const ex = px - t * dx, ey = py - t * dy;
      if (ex * ex + ey * ey <= hw * hw) mask[y * W + x] = 1;
    }
  }
  const out = new Float32Array(size * size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    let sum = 0; for (let j = 0; j < SS; j++) for (let i = 0; i < SS; i++) sum += mask[(y * SS + j) * W + x * SS + i];
    out[y * size + x] = sum / (SS * SS);
  }
  return out;
}

// shape(x, y) -> 0..1 coverage of the icon's own silhouette (square, rounded square, circle).
function render(size, { bg, logo, shape }) {
  const rgba = Buffer.alloc(size * size * 4);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const cov = shape ? shape(x + 0.5, y + 0.5) : 1, o = (y * size + x) * 4;
    const l = logo ? logo.mask[y * size + x] : 0;
    let c = bg ? bg : WHITE, a = bg ? 1 : 0;
    if (l > 0) { // logo over background (or over transparent)
      const ca = a * (1 - l) + l;
      c = c.map((v, k) => (v * a * (1 - l) + logo.color[k] * l) / (ca || 1)); a = ca;
    }
    rgba[o] = c[0]; rgba[o + 1] = c[1]; rgba[o + 2] = c[2]; rgba[o + 3] = Math.round(a * cov * 255);
  }
  return rgba;
}

const CRC = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
const crc32 = b => { let c = 0xFFFFFFFF; for (const v of b) c = CRC[(c ^ v) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
function chunk(type, data) { const len = Buffer.alloc(4); len.writeUInt32BE(data.length); const td = Buffer.concat([Buffer.from(type), data]); const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td)); return Buffer.concat([len, td, crc]); }
function png(size, rgba) {
  const raw = Buffer.alloc((size * 4 + 1) * size);
  for (let y = 0; y < size; y++) { raw[y * (size * 4 + 1)] = 0; rgba.copy(raw, y * (size * 4 + 1) + 1, y * size * 4, (y + 1) * size * 4); }
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4); ihdr[8] = 8; ihdr[9] = 6;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}
function write(name, size, opts) { fs.writeFileSync(path.join(OUT, name), png(size, render(size, opts))); console.log('escrito', name, size); }

fs.mkdirSync(OUT, { recursive: true });
const centered = (size, box) => ({ mask: logoMask(size, box, (size - box) / 2, (size - box) / 2), color: WHITE });

// Adaptive (432 px = 108 dp): the launcher shows the central 72 dp, so the whole logo (corner marks reach ~57 units from
// the center) must fit inside a circle of radius ~0.30 * 432. Box 232 px -> 2.32 px/unit.
write('icono-adaptivo-fondo.png', 432, { bg: BLUE });
write('icono-adaptivo-frente.png', 432, { logo: centered(432, 232) });
