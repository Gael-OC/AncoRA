"""Fine-tune XFeat's descriptors and reliability on the campus, using dense geometry as ground truth.

Usage: afinar.py OUT_DIR [--iters N]

Pairs are (November photo with depth, any reference photo). A pixel is followed into the other photo through
3D, so the positive pairs do not depend on how different the light is. The keypoint head is a separate branch
of XFeat and stays frozen: the phone detects the same points, and runs a model of exactly the same size.
Held-out photos and app frames are never used. Everything lives on the GPU.
"""
import argparse
import copy
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

import comun as c

sys.path.insert(0, str(c.WORK / "XFeat"))
from modules.model import XFeatModel  # noqa: E402

W, H = 640, 480
SOURCE_SIDE = 1000
DEVICE = "cuda"


class Store:
    """Every training photo and its depth (at half size) as GPU tensors."""

    def __init__(self, items):
        points = None
        self.images, self.depths, meta = [], [], []
        with ThreadPoolExecutor(12) as pool:
            for number, (item, image, K, depth) in enumerate(pool.map(self.read, items), 1):
                self.images.append(torch.from_numpy(image).to(DEVICE))
                if depth is None:
                    if points is None:
                        points = torch.from_numpy(c.cloud()).to(DEVICE)
                    depth = self.render(points, item["R"], item["t"], K, image.shape)
                else:
                    depth = torch.from_numpy(depth.copy()).to(DEVICE)
                self.depths.append(depth.half())
                meta.append((K, item["R"], item["t"], item["source"], image.shape))
                if number % 500 == 0:
                    print("cargadas", number, "/", len(items), flush=True)
        stack = lambda values: torch.from_numpy(np.array(values, "f4")).to(DEVICE)
        self.K = stack([m[0] for m in meta])
        self.R = stack([m[1] for m in meta])
        self.t = stack([m[2] for m in meta])
        self.dec = torch.tensor([m[3] == "dec" for m in meta], device=DEVICE)
        self.size = stack([(m[4][1], m[4][0]) for m in meta])

    @staticmethod
    def read(item):
        cv2.setNumThreads(1)
        if item["source"] == "nov":
            image = cv2.imread(str(c.MVS / "images" / item["name"]), cv2.IMREAD_GRAYSCALE)
            K = item["K"]
            depth = c.read_depth(item["name"])[::2, ::2]
            return item, image, K, depth
        image, K = c.load_query(item)
        scale = min(1.0, SOURCE_SIDE / max(image.shape))
        if scale < 1:
            size = (round(image.shape[1] * scale), round(image.shape[0] * scale))
            image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
            K = K.copy()
            K[:2] *= scale
            K[:2, 2] += .5 * (scale - 1)
        return item, image, K, None

    @staticmethod
    def render(points, R, t, K, shape):
        height, width = shape[0] // 2, shape[1] // 2
        R, t, K = (torch.from_numpy(np.asarray(v, "f4")).to(DEVICE) for v in (R, t, K))
        cam = points @ R.T + t
        cam = cam[cam[:, 2] > .5]
        uv = cam @ K.T
        u = torch.floor((uv[:, 0] / uv[:, 2] + .5) / 2).long()
        v = torch.floor((uv[:, 1] / uv[:, 2] + .5) / 2).long()
        inside = (u >= 0) & (u < width) & (v >= 0) & (v < height)
        buffer = torch.full((height * width,), 1e9, device=DEVICE)
        buffer.scatter_reduce_(0, v[inside] * width + u[inside], cam[inside, 2], "amin")
        buffer = -F.max_pool2d(-buffer.view(1, 1, height, width), 3, 1, 1)[0, 0]
        return torch.where(buffer > 500, torch.zeros_like(buffer), buffer)


def lookup(depth, pixels):
    """Nearest depth for source pixels; the map is half the image size."""
    h, w = depth.shape
    u = torch.floor((pixels[:, 0] + .5) / 2).long().clamp(0, w - 1)
    v = torch.floor((pixels[:, 1] + .5) / 2).long().clamp(0, h - 1)
    return depth[v, u].float()


def pair_lists(store):
    """For every November photo with depth, the photos that look at the same place."""
    n = len(store.images)
    centers = -(store.R.transpose(1, 2) @ store.t[..., None])[..., 0]
    forward = store.R[:, 2]
    anchors, lists = [], []
    for a in torch.nonzero(~store.dec).flatten().tolist():
        near = torch.nonzero((torch.linalg.norm(centers - centers[a], dim=1) < 18) &
                             (forward @ forward[a] > math.cos(math.radians(55)))).flatten()
        near = near[near != a]
        if not len(near):
            continue
        depth = store.depths[a]
        valid = torch.nonzero(depth > 0)
        if len(valid) < 500:
            continue
        chosen = valid[torch.randint(len(valid), (300,), device=DEVICE)]
        pixels = torch.stack([chosen[:, 1] * 2 + .5, chosen[:, 0] * 2 + .5], 1).float()
        z = depth[chosen[:, 0], chosen[:, 1]].float()
        K = store.K[a]
        cam = torch.stack([(pixels[:, 0] - K[0, 2]) / K[0, 0] * z, (pixels[:, 1] - K[1, 2]) / K[1, 1] * z, z], 1)
        world = (cam - store.t[a]) @ store.R[a]
        other = torch.einsum("mij,nj->mni", store.R[near], world) + store.t[near][:, None]
        uv = torch.einsum("mij,mnj->mni", store.K[near], other)
        uv = uv[..., :2] / uv[..., 2:].clamp(min=1e-3)
        inside = (other[..., 2] > .5) & (uv >= 0).all(-1) & (uv < store.size[near][:, None]).all(-1)
        seen = torch.zeros(inside.shape, dtype=torch.bool, device=DEVICE)
        for row, b in enumerate(near.tolist()):
            d = lookup(store.depths[b], uv[row])
            seen[row] = inside[row] & (d > 0) & (torch.abs(other[row, :, 2] - d) < .05 * d + .1)
        good = near[seen.float().mean(1) > .15]
        if len(good):
            anchors.append(a)
            lists.append(good.cpu().numpy())
    print(len(anchors), "fotos ancla,", sum(map(len, lists)), "pares, de", n, "fotos", flush=True)
    return anchors, lists


def random_frame(store, index, rng):
    """A 640x480 view like the ones the app sends: fitted, filled or zoomed, slightly rotated."""
    w, h = store.size[index].tolist()
    fit, fill = min(W / w, H / h), max(W / w, H / h)
    scale = math.exp(rng.uniform(math.log(fit), math.log(fill * 1.45)))
    angle = math.radians(rng.uniform(-6, 6))
    def place(extent, frame):
        free = frame - extent
        return rng.uniform(min(0, free), max(0, free))
    A = np.eye(3, dtype="f4")
    A[:2, :2] = scale * np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
    middle = np.array([place(w * scale, W) + w * scale / 2, place(h * scale, H) + h * scale / 2])
    A[:2, 2] = middle - A[:2, :2] @ np.array([w / 2, h / 2])
    return torch.from_numpy(A).to(DEVICE)


_grid = None


def warp(store, index, A):
    global _grid
    if _grid is None:
        y, x = torch.meshgrid(torch.arange(H, device=DEVICE).float(), torch.arange(W, device=DEVICE).float(),
                              indexing="ij")
        _grid = torch.stack([x, y, torch.ones_like(x)], -1)
    source = (_grid @ torch.linalg.inv(A).T)[..., :2]
    w, h = store.size[index]
    normal = torch.stack([(source[..., 0] + .5) / w * 2 - 1, (source[..., 1] + .5) / h * 2 - 1], -1)
    image = store.images[index][None, None].float() / 255
    sampled = F.grid_sample(image, normal[None], mode="bilinear", align_corners=False)[0, 0]
    outside = (normal.abs() > 1).any(-1)
    return torch.where(outside, torch.full_like(sampled, 114 / 255), sampled)


def correspondences(store, a, b, Aa, Ab, count):
    frame = torch.rand(6000, 2, device=DEVICE) * torch.tensor([W - 9, H - 9], device=DEVICE) + 4
    inverse = torch.linalg.inv(Aa)
    pixels = frame @ inverse[:2, :2].T + inverse[:2, 2]
    z = lookup(store.depths[a], pixels)
    ok = (z > 0) & (pixels >= 0).all(1) & (pixels < store.size[a]).all(1)
    frame, pixels, z = frame[ok], pixels[ok], z[ok]
    K = store.K[a]
    cam = torch.stack([(pixels[:, 0] - K[0, 2]) / K[0, 0] * z, (pixels[:, 1] - K[1, 2]) / K[1, 1] * z, z], 1)
    world = (cam - store.t[a]) @ store.R[a]
    other = world @ store.R[b].T + store.t[b]
    uv = other @ store.K[b].T
    uv = uv[:, :2] / uv[:, 2:].clamp(min=1e-3)
    d = lookup(store.depths[b], uv)
    target = uv @ Ab[:2, :2].T + Ab[:2, 2]
    ok = ((other[:, 2] > .5) & (uv >= 0).all(1) & (uv < store.size[b]).all(1) & (d > 0) &
          (torch.abs(other[:, 2] - d) < .04 * d + .08) & (target > 4).all(1) &
          (target < torch.tensor([W - 5, H - 5], device=DEVICE)).all(1))
    frame, target, world = frame[ok], target[ok], world[ok]
    if len(frame) < 32:
        return None
    # One correspondence per 8x8 cell of the second view, so the negatives are never the same cell.
    cell = (target[:, 1] // 8).long() * (W // 8) + (target[:, 0] // 8).long()
    order = torch.randperm(len(cell), device=DEVICE)
    first = torch.full((W * H // 64,), len(cell), device=DEVICE, dtype=torch.long)
    first.scatter_reduce_(0, cell[order], torch.arange(len(cell), device=DEVICE), "amin")
    chosen = order[first[first < len(cell)]]
    chosen = chosen[torch.randperm(len(chosen), device=DEVICE)[:count]]
    return frame[chosen], target[chosen], world[chosen]


def augment(images, rng_torch):
    """Light the two views differently: exposure, gamma, hard shadows, glare, noise and blur."""
    n = len(images)
    rand = lambda low, high, shape=(n, 1, 1, 1): torch.empty(shape, device=DEVICE).uniform_(low, high, generator=rng_torch)
    y, x = torch.meshgrid(torch.linspace(-1, 1, H, device=DEVICE), torch.linspace(-1.33, 1.33, W, device=DEVICE),
                          indexing="ij")
    x, y = x[None, None], y[None, None]
    for chance in (.55, .3):
        angle = rand(0, 2 * math.pi)
        edge = torch.sigmoid((torch.cos(angle) * x + torch.sin(angle) * y - rand(-.9, .9)) / rand(.01, .12))
        strength = rand(.3, .8)
        use = (rand(0, 1) < chance).float()
        images = images * (1 - use * edge * (1 - strength))
    blob = torch.exp(-((x - rand(-1.3, 1.3)) ** 2 + (y - rand(-1, 1)) ** 2) / rand(.05, .5))
    images = images + blob * rand(.15, .6) * (rand(0, 1) < .25)
    images = images.clamp(0, 1) ** torch.exp(rand(-.7, .7))
    mean = images.mean((2, 3), keepdim=True)
    images = (images - mean) * torch.exp(rand(-.5, .4)) + mean + rand(-.18, .18)
    soft = F.avg_pool2d(images, 3, 1, 1)
    images = torch.where(rand(0, 1) < .25, soft, images)
    images = images + torch.randn(images.shape, device=DEVICE, generator=rng_torch) * rand(0, .03)
    return images.clamp(0, 1)


def sample(maps, points):
    """Bilinear sampling of a feature map at frame pixels, as MobileLocalizer does."""
    grid = torch.stack([(points[:, 0] + .5) / W * 2 - 1, (points[:, 1] + .5) / H * 2 - 1], -1)
    return F.grid_sample(maps[None], grid[None, None], mode="bilinear", padding_mode="border",
                         align_corners=False)[0, :, 0].T


class Sun:
    """Relight a view with a sun at any hour, casting the shadows the campus geometry would cast."""

    CELL = .25

    def __init__(self, store):
        import evaluar_gpu
        up = torch.from_numpy(np.asarray(evaluar_gpu.boxes()[1], "f4")).to(DEVICE)
        self.up = up / torch.linalg.norm(up)
        side = torch.linalg.cross(self.up, torch.tensor([1., 0, 0], device=DEVICE))
        self.east = side / torch.linalg.norm(side)
        self.north = torch.linalg.cross(self.up, self.east)
        centers = -(store.R.transpose(1, 2) @ store.t[..., None])[..., 0]
        self.low = centers.amin(0) - 40
        high = centers.amax(0) + 40
        points = torch.from_numpy(c.cloud()).to(DEVICE)
        points = points[((points > self.low) & (points < high)).all(1)]
        self.size = ((high - self.low) / self.CELL).ceil().long()
        self.grid = torch.zeros(int(self.size.prod()), dtype=torch.bool, device=DEVICE)
        self.grid[self.flat(((points - self.low) / self.CELL).long())] = True
        self.steps = torch.logspace(math.log10(.6), math.log10(45), 72, device=DEVICE)
        print("rejilla de sombras", self.size.tolist(), flush=True)

    def flat(self, cell):
        return (cell[..., 0] * self.size[1] + cell[..., 1]) * self.size[2] + cell[..., 2]

    def shade(self, store, index, A):
        """Brightness factor (H x W) for the framed view of one photo."""
        y, x = torch.meshgrid(torch.arange(1.5, H, 4, device=DEVICE), torch.arange(1.5, W, 4, device=DEVICE),
                              indexing="ij")
        inverse = torch.linalg.inv(A)
        pixels = torch.stack([x, y], -1) @ inverse[:2, :2].T + inverse[:2, 2]
        z = lookup(store.depths[index], pixels.reshape(-1, 2)).reshape(x.shape)
        inside = (z > 0) & (pixels >= 0).all(-1) & (pixels < store.size[index]).all(-1)
        K, R, t = store.K[index], store.R[index], store.t[index]
        cam = torch.stack([(pixels[..., 0] - K[0, 2]) / K[0, 0] * z, (pixels[..., 1] - K[1, 2]) / K[1, 1] * z, z], -1)
        world = (cam - t) @ R
        du = torch.gradient(world, dim=1)[0]
        dv = torch.gradient(world, dim=0)[0]
        normal = F.normalize(torch.linalg.cross(du, dv), dim=-1)
        towards = -(t @ R) - world
        normal = torch.where((normal * towards).sum(-1, keepdim=True) < 0, -normal, normal)

        azimuth = torch.rand((), device=DEVICE) * 2 * math.pi
        height = math.radians(8) + torch.rand((), device=DEVICE) * math.radians(62)
        sun = (torch.cos(height) * (torch.cos(azimuth) * self.east + torch.sin(azimuth) * self.north) +
               torch.sin(height) * self.up)
        rays = (world + .45 * normal)[..., None, :] + self.steps[:, None] * sun
        cell = ((rays - self.low) / self.CELL).long()
        within = ((cell >= 0) & (cell < self.size)).all(-1)
        cell = torch.where(within[..., None], cell, torch.zeros_like(cell))
        lit = ~(self.grid[self.flat(cell)] & within).any(-1)

        ambient = .25 + torch.rand((), device=DEVICE) * .45
        direct = (normal @ sun).clamp(0, 1) ** .7 * lit
        factor = torch.where(inside, ambient + (1 - ambient) * 1.35 * direct, torch.ones_like(z))
        factor = F.avg_pool2d(factor[None, None], 3, 1, 1)
        return F.interpolate(factor, (H, W), mode="bilinear", align_corners=False)[0, 0]


def batch_of(store, anchors, lists, size, rng, per_pair=384, sun=None):
    images_a, images_b, matches = [], [], []
    while len(matches) < size:
        k = rng.integers(len(anchors))
        a, others = anchors[k], lists[k]
        dec = store.dec_cpu[others]
        if dec.any() and (rng.random() < .65 or dec.all()):
            b = int(rng.choice(others[dec]))
        else:
            b = int(rng.choice(others[~dec]))
        Aa, Ab = random_frame(store, a, rng), random_frame(store, b, rng)
        found = correspondences(store, a, b, Aa, Ab, per_pair)
        if found is None:
            continue
        views = []
        for index, A in ((a, Aa), (b, Ab)):
            view = warp(store, index, A)
            # December photos already carry their own hard light: relight them less often.
            if sun is not None and rng.random() < (.3 if store.dec_cpu[index] else .65):
                view = (view * sun.shade(store, index, A)).clamp(0, 1)
            views.append(view)
        images_a.append(views[0])
        images_b.append(views[1])
        matches.append(found)
    return torch.stack(images_a)[:, None], torch.stack(images_b)[:, None], matches


def forward(net, images):
    features, _, reliability = net(images)
    return F.normalize(features, dim=1), reliability


def gather(features, reliability, matches, side):
    desc = [F.normalize(sample(features[i], m[side]), dim=1) for i, m in enumerate(matches)]
    rel = [sample(reliability[i], m[side])[:, 0] for i, m in enumerate(matches)]
    return torch.cat(desc), torch.cat(rel)


def contrast(d1, d2, world, temperature=.07):
    logits = d1 @ d2.T / temperature
    # Another sample of the same spot (from another pair of the batch) is not a negative.
    same = torch.cdist(world, world) < .25
    same.fill_diagonal_(False)
    logits = logits.masked_fill(same, -1e4)
    target = torch.arange(len(d1), device=DEVICE)
    loss = F.cross_entropy(logits, target) + F.cross_entropy(logits.T, target)
    with torch.no_grad():
        confidence = (logits.softmax(1).diagonal() * logits.softmax(0).diagonal())
    return loss / 2, confidence


@torch.inference_mode()
def validate(net, batches):
    """Share of correspondences that pass the phone's ratio test and point to the right place."""
    total, good = 0, 0
    net.eval()
    for images_a, images_b, matches in batches:
        fa, ra = forward(net, images_a)
        fb, rb = forward(net, images_b)
        d1, _ = gather(fa, ra, matches, 0)
        d2, _ = gather(fb, rb, matches, 1)
        world = torch.cat([m[2] for m in matches])
        distance = torch.sqrt(torch.clamp(2 - 2 * (d1 @ d2.T), min=0))
        values, index = torch.topk(distance, 8, dim=1, largest=False)
        apart = torch.cdist(world, world)[index[:, :1].expand(-1, 8), index] > .15
        apart[:, -1] = True
        second = values.gather(1, apart.float().argmax(1, keepdim=True))[:, 0]
        passed = (values[:, 0] < .83 * second) & (values[:, 0] < .91)
        right = torch.linalg.norm(world[index[:, 0]] - world, dim=1) < .25
        good += int((passed & right).sum())
        total += len(d1)
    return good / total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--iters", type=int, default=40000)
    parser.add_argument("--batch", type=int, default=12)
    parser.add_argument("--sombras", action="store_true", help="relight with cast shadows from the campus geometry")
    parser.add_argument("--muestra", type=int, default=1, help="use every Nth photo (quick test)")
    parser.add_argument("--sin", nargs="*", default=[], help="December groups never seen, to measure an unseen day")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(20261225)
    rng = np.random.default_rng(20261225)
    torch.backends.cudnn.benchmark = True

    nov = [dict(v, source="nov") for v in c.nov_views() if not v["name"].startswith("dron")]
    queries = c.queries()
    stores = {}
    for name, split in (("entrenar", "mapa"), ("validar", "validacion")):
        dec = [dict(q, source="dec") for q in queries if q["split"] == split and q["group"] not in args.sin]
        # Validation anchors: a fifth of November is enough to pair with the held-out December photos.
        items = ((nov if name == "entrenar" else nov[::3]) + dec)[::args.muestra]
        print(name, len(items), "fotos,", len(dec), "de diciembre", flush=True)
        store = Store(items)
        store.dec_cpu = store.dec.cpu().numpy()
        stores[name] = (store, *pair_lists(store))

    validation_rng = np.random.default_rng(7)
    store, anchors, lists = stores["validar"]
    cross = [(a, l[store.dec_cpu[l]]) for a, l in zip(anchors, lists) if store.dec_cpu[l].any()]
    fixed = [batch_of(store, [a for a, _ in cross], [l for _, l in cross], 8, validation_rng) for _ in range(40)]
    fixed = [(a, b, m) for a, b, m in fixed]

    net = XFeatModel()
    net.load_state_dict(torch.load(c.WORK / "XFeat/weights/xfeat.pt", map_location="cpu"))
    net.to(DEVICE)
    teacher = copy.deepcopy(net).eval().requires_grad_(False)
    for module in (net.keypoint_head, net.fine_matcher):
        module.requires_grad_(False)
    head = [p for n, p in net.named_parameters() if p.requires_grad and n.startswith(("block_fusion", "heatmap"))]
    body = [p for n, p in net.named_parameters() if p.requires_grad and not n.startswith(("block_fusion", "heatmap"))]
    optimizer = torch.optim.AdamW([dict(params=body, lr=8e-5), dict(params=head, lr=3e-4)], weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda i: min(1, (i + 1) / 500) * (.05 + .95 * .5 * (1 + math.cos(math.pi * i / args.iters))))

    rng_torch = torch.Generator(DEVICE).manual_seed(20261225)
    store, anchors, lists = stores["entrenar"]
    sun = Sun(store) if args.sombras else None
    best = base = validate(net, fixed)
    print(f"validación con el XFeat original: {100 * base:.2f}%", flush=True)
    started, running = time.time(), 0.0
    for step in range(1, args.iters + 1):
        net.train()
        for module in net.modules():
            if isinstance(module, torch.nn.BatchNorm2d):
                module.eval()
        images_a, images_b, matches = batch_of(store, anchors, lists, args.batch, rng, sun=sun)
        images = augment(torch.cat([images_a, images_b]), rng_torch)
        features, reliability = forward(net, images)
        n = len(matches)
        d1, r1 = gather(features[:n], reliability[:n], matches, 0)
        d2, r2 = gather(features[n:], reliability[n:], matches, 1)
        world = torch.cat([m[2] for m in matches])
        loss, confidence = contrast(d1, d2, world)
        loss = loss + F.l1_loss(r1, confidence) + F.l1_loss(r2, confidence)
        with torch.no_grad():
            tf, _ = forward(teacher, images)
            old, _ = gather(tf[:n], reliability[:n], matches, 0)
        loss = loss + .15 * (1 - (d1 * old).sum(1)).mean()
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(body + head, 2.0)
        optimizer.step()
        schedule.step()
        running += loss.item()
        if step % 500 == 0:
            print(f"paso {step}/{args.iters} pérdida {running / 500:.3f} "
                  f"{step / (time.time() - started):.1f} pasos/s", flush=True)
            running = 0.0
        if step % 2000 == 0 or step == args.iters:
            score = validate(net, fixed)
            print(f"paso {step} validación {100 * score:.2f}% (original {100 * base:.2f}%)", flush=True)
            torch.save(net.state_dict(), args.out / "ultimo.pt")
            if score > best:
                best = score
                torch.save(net.state_dict(), args.out / "mejor.pt")

    import exportar_onnx
    exportar_onnx.XFEAT_DIR = c.WORK / "XFeat"
    for name in ("mejor", "ultimo"):
        if (args.out / f"{name}.pt").exists():
            exportar_onnx.WEIGHTS = args.out / f"{name}.pt"
            report = exportar_onnx.exportar(W, H, args.out / f"xfeat-{name}.onnx", 17)
            print(name, "exportado:", report["diferencias"], flush=True)


if __name__ == "__main__":
    main()
