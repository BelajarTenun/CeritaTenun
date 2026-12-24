"""Menggambar ulang kain tenun ikat dari foto aslinya (folder Drive "Tenun Ikat" Puta Dino Kayangan).

Foto tidak dipakai langsung: pola motif disalin (dipisah jadi 2-3 warna), dibersihkan,
lalu digambar ulang dengan warna rata + tekstur anyaman + tepi ikat yang sedikit bergeser.
Hasil: kain.jpg (kain utuh), detail.jpg (dekat), dan petak motif (cells) untuk STORY.motif.

Jalankan: python3 tools/recreate_cloth.py <folder foto per motif> <folder public/cerita>
"""
import glob, json, os, random, sys
import numpy as np
from PIL import Image, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(5)

# crop dalam koordinat thumbnail 900px (sisi terpanjang): kain utuh, satu ulangan motif, lebar petak motif
CFG = {
    'barakati': dict(i=5, cloth=(103, 37, 808, 665), rep=(205, 300, 380, 475), cols=30, k=2),
    'tobaru': dict(i=5, cloth=(105, 30, 790, 712), rep=(105, 160, 450, 400), cols=40, k=2),
    'marasante': dict(i=0, quad=((10, 130), (160, 805), (535, 805), (655, 130)), mw=560, cloth=None, rep=(250, 400, 430, 560), cols=28, k=2),
    'pala': dict(i=1, cloth=(40, 10, 640, 890), rep=(40, 110, 640, 740), cols=44, k=2),
    'jodati': dict(i=2, quad=((32, 112), (62, 822), (602, 832), (660, 130)), mw=560, cloth=None, rep=(195, 295, 335, 425), cols=26, k=2),
}


def kmeans(px, k, it=20):
    c = px[rng.choice(len(px), k, replace=False)].astype(float)
    for _ in range(it):
        lab = ((px[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        for j in range(k):
            if (lab == j).any(): c[j] = px[lab == j].mean(0)
    return c, lab


def load(slug):
    f = sorted(glob.glob(os.path.join(SRC, slug, '*.jpg')))[CFG[slug]['i']]
    im = Image.open(f).convert('RGB'); s = 900 / max(im.size)
    return im, s


def crop(im, s, box):
    return im.crop(tuple(int(v / s) for v in box))


def palette(cl, k):
    a = np.asarray(cl.resize((200, int(200 * cl.height / cl.width)))).reshape(-1, 3)
    c, lab = kmeans(a, k)
    order = np.argsort([-(lab == j).sum() for j in range(k)])  # 0 = warna dasar (terbanyak)
    return c[order]


def mask_of(img, cols, W):
    """label warna per piksel pada lebar W, dibersihkan dengan median"""
    h = int(W * img.height / img.width)
    a = np.asarray(img.resize((W, h), Image.LANCZOS).filter(ImageFilter.MedianFilter(3))).astype(float)
    lab = ((a[:, :, None, :] - cols[None, None]) ** 2).sum(-1).argmin(-1)
    return lab


def render(lab, cols, W, H, jitter=True):
    """gambar ulang: label -> warna rata, tepi ikat bergeser per baris, tekstur benang"""
    big = Image.fromarray(lab.astype(np.uint8)).resize((W, H), Image.NEAREST)
    L = np.asarray(big).copy()
    if jitter:  # khas ikat: tepi motif sedikit bergeser per kelompok baris
        for y in range(0, H, 3):
            L[y:y + 3] = np.roll(L[y:y + 3], int(rng.integers(-2, 3)), axis=1)
    out = np.zeros((H, W, 3))
    for j, c in enumerate(cols): out[L == j] = c
    img = Image.fromarray(out.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1))
    a = np.asarray(img).astype(float)
    yy, xx = np.mgrid[0:H, 0:W]
    weave = np.where(((xx // 2) + (yy // 2)) % 2 == 0, 7, -7) + rng.normal(0, 4, (H, W))
    weave += np.repeat(rng.normal(0, 4, (H, 1)), W, 1) + np.repeat(rng.normal(0, 3, (1, W)), H, 0)
    a += weave[:, :, None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def cells_of(lab, cols_n):
    h, w = lab.shape
    cells = [[x, y, int(lab[y, x]) - 1] for y in range(h) for x in range(w) if lab[y, x] > 0]
    return {'w': w, 'h': h, 'cells': cells}


def grid_from_chart(im, s, box, n_cols):
    """grafik tenun: ambil warna tiap petak tepat di tengahnya"""
    cl = crop(im, s, box); a = np.asarray(cl).astype(float)
    cw = cl.width / n_cols; n_rows = round(cl.height / cw); ch = cl.height / n_rows
    # median warna di tengah petak: garis grid & retakan kertas yang tipis terabaikan
    g = np.array([[np.median(a[int((r + .2) * ch):int((r + .8) * ch), int((c + .2) * cw):int((c + .8) * cw)].reshape(-1, 3), 0)
                   for c in range(n_cols)] for r in range(n_rows)])
    return g


def hexc(c): return '#%02x%02x%02x' % tuple(int(v) for v in c)


res = {}
for slug, c in CFG.items():
    im, s = load(slug)
    if c.get('quad'):
        q = [v / s for pt in c['quad'] for v in pt]
        cloth = im.transform((int(640 / s * .9), int(980 / s * .9)), Image.QUAD, q, Image.BICUBIC)
    else:
        cloth = crop(im, s, c['cloth'])
    cols = palette(cloth, c['k'])
    # kain utuh, digambar ulang
    W = 640; H = int(W * cloth.height / cloth.width)
    lab = mask_of(cloth, cols, c.get('mw', 320))
    render(lab, cols, W, H).save(os.path.join(OUT, slug, 'kain.jpg') if slug != 'jodati' else os.path.join(OUT, 'jodati', 'img', 'kain-gambar.jpg'), quality=88)
    # dekat: satu ulangan motif
    rep = crop(im, s, c['rep'])
    lab2 = mask_of(rep, cols, 220)
    render(lab2, cols, 1440, int(1440 * rep.height / rep.width)).save(os.path.join(OUT, slug, 'detail.jpg') if slug != 'jodati' else '/dev/null', quality=88, format='JPEG')
    # petak motif untuk bab Motif & Menenun
    lab3 = mask_of(rep, cols, c['cols'])
    res[slug] = {'cols': [hexc(v) for v in cols], 'motif': cells_of(lab3, c['k'])}
    print(slug, res[slug]['cols'], lab3.shape)

# Marimoi: grafik petak tenun -> petak persis
im = Image.open(sorted(glob.glob(os.path.join(SRC, 'marimoi', '*.jpg')))[0]).convert('RGB'); s = 900 / max(im.size)
box = (62, 101, 860, 445)
a = np.asarray(crop(im, s, box)).astype(float)
# cari ukuran petak dari garis grid gelap: autokorelasi profil kolom
prof = a.mean(axis=(0, 2)); prof = prof - prof.mean()
ac = np.correlate(prof, prof, 'full')[len(prof) - 1:]
per = int(np.argmax(ac[6:60]) + 6)
n_cols = round(a.shape[1] / per)
g = grid_from_chart(im, s, box, n_cols)
cols = palette(crop(im, s, box), 3)
lab = ((g[:, :, None, :] - cols[None, None]) ** 2).sum(-1).argmin(-1)
# pola berulang 2x ke samping: bila petak berbeda dengan salinannya, pilih yang lebih cocok dengan tetangganya
Hh, Ww = lab.shape; Pp = Ww // 2
def fit(L, y, x, v): return int((L[max(0, y - 1):y + 2, max(0, x - 1):x + 2] == v).sum())
L = lab.copy()
for y in range(Hh):
    for x in range(Ww):
        x2 = (x + Pp) % Ww
        if lab[y, x] != lab[y, x2]:
            a1, a2 = lab[y, x], lab[y, x2]
            L[y, x] = a1 if fit(lab, y, x, a1) + fit(lab, y, x2, a1) >= fit(lab, y, x, a2) + fit(lab, y, x2, a2) else a2
lab = L
res['marimoi'] = {'cols': [hexc(v) for v in cols], 'motif': cells_of(lab, 3)}
H, W = lab.shape
render(lab, cols, 1440, int(1440 * H / W), jitter=False).save(os.path.join(OUT, 'marimoi', 'detail.jpg'), quality=88)
tile = np.tile(lab, (4, 1))[:, :]
kain = render(tile, cols, 640, int(640 * tile.shape[0] / tile.shape[1]), jitter=False)
kain.save(os.path.join(OUT, 'marimoi', 'kain.jpg'), quality=88)
print('marimoi', res['marimoi']['cols'], lab.shape, 'petak', per)
json.dump(res, open(os.path.join(OUT, '.motif-asli.json'), 'w'))
