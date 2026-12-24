"""Menggambar ulang 8 foto kain (kain.jpg, detail.jpg) menjadi ilustrasi tenun.

Kain Puta Dino ini kain bergaris dengan motif sulam yang jarang. Digambar ulang dua lapis:
1. lajur: warna median tiap baris (per bidang ke samping) -> lajur bersih tanpa bayangan kerutan
2. sulam: satu contoh tiap jenis motif dipilih (kotak di CFG), dibersihkan, lalu semua kemunculannya
   dicari dengan pencocokan pola (korelasi ternormalisasi) dan ditempel ulang di posisinya.
Toadore (gambar pola) digambar ulang sebagai pola beberapa warna.

Jalankan: python3 tools/recreate_photos.py <folder salinan foto asli> <folder public/cerita>
"""
import os, sys
import numpy as np
from scipy import ndimage
from PIL import Image, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(11)
W = 600  # lebar kerja

# segs: bidang ke samping; stamps: (x0,y0,x1,y1 relatif, ambang korelasi, maks kemunculan)
CFG = {
    'mahkota': dict(segs=1, stamps=[((.165, .035, .22, .072), .55, 40), ((.37, .91, .615, .96), .9, 1)]),
    'sakura': dict(segs=1, stamps=[((.40, .25, .485, .295), .55, 20), ((.27, .21, .31, .24), .6, 40)]),
    'jou-kota': dict(segs=2, stamps=[((.11, .175, .32, .305), .5, 4), ((.335, .38, .40, .41), .55, 30)]),
    'gamode-mabunga': dict(segs=1, stamps=[((.62, .45, .735, .505), .55, 10), ((.345, .465, .415, .49), .6, 30)]),
    'pedang-tidore': dict(segs=1, stamps=[((.055, .05, .205, .09), .5, 30), ((.185, .105, .225, .155), .55, 40)]),
    'peta-indonesia': dict(segs=1, stamps=[((.265, .048, .31, .08), .55, 60), ((.21, .275, .69, .335), .9, 1)]),
    'bunga-nenek-jaenab': dict(segs=1, stamps=[((.245, .47, .355, .525), .5, 20), ((.275, .64, .345, .685), .55, 40), ((.07, .10, .2, .125), .6, 10)]),
}


def kmeans(px, k, it=25):
    lum = px.mean(1); c = np.array([px[np.argsort(lum)[int(q * (len(px) - 1))]] for q in np.linspace(0, 1, k)], float)
    for _ in range(it):
        lab = ((px[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        for j in range(k):
            if (lab == j).any(): c[j] = px[lab == j].mean(0)
    return c


def weave(a):
    hh, ww = a.shape[:2]; yy, xx = np.mgrid[0:hh, 0:ww]
    a = a + (np.where(((xx // 2) + (yy // 2)) % 2 == 0, 6, -6) + rng.normal(0, 3.5, (hh, ww))
             + np.repeat(rng.normal(0, 3, (hh, 1)), ww, 1))[:, :, None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def stripes(a, segs):
    H, W_ = a.shape[:2]; bg = np.zeros_like(a); edges = np.linspace(0, W_, segs + 1).astype(int)
    for s0, s1 in zip(edges[:-1], edges[1:]):
        m = np.median(a[:, s0 + (s1 - s0) // 10:s1 - (s1 - s0) // 10], axis=1)
        m = ndimage.median_filter(m, size=(3, 1))
        bg[:, s0:s1] = m[:, None]
    return bg


def ncc(img, tpl):
    """korelasi ternormalisasi lewat FFT; nilai di (y, x) = kecocokan template berpojok kiri-atas di sana"""
    th, tw = tpl.shape; H, W_ = img.shape; S = (H + th, W_ + tw)
    t = (tpl - tpl.mean()) / (tpl.std() + 1e-6)
    conv = lambda x, k: np.fft.irfft2(np.fft.rfft2(x, s=S) * np.fft.rfft2(k, s=S), s=S)
    num = conv(img, t[::-1, ::-1])[th - 1:th - 1 + H, tw - 1:tw - 1 + W_]
    ones = np.ones_like(tpl)
    s1 = conv(img, ones)[th - 1:th - 1 + H, tw - 1:tw - 1 + W_]; s2 = conv(img ** 2, ones)[th - 1:th - 1 + H, tw - 1:tw - 1 + W_]
    sd = np.sqrt(np.maximum(s2 - s1 ** 2 / (th * tw), 1e-6))
    return num / sd


# posisi tiap motif sulam (piksel pada pratinjau setinggi 900 px, lebar GW) dan jari-jari jendelanya
POS = {
    'mahkota': (588, [((x, y), (16, 12)) for x, y in [(113, 50), (457, 40), (117, 207), (452, 200), (122, 350), (458, 347), (120, 503), (460, 502), (120, 640), (456, 640), (40, 788), (205, 793), (372, 793), (552, 802), (42, 875), (205, 880), (372, 880), (552, 888)]]
               + [((247, 843), (32, 22)), ((333, 843), (32, 22))]),
    'sakura': (590, [((x, y), (24, 16)) for x, y in [(260, 245), (258, 363), (262, 497), (260, 558), (158, 682), (372, 688), (268, 778), (270, 872), (128, 90), (262, 92), (426, 88)]]
               + [((x, y), (10, 8)) for x, y in [(90, 203), (172, 205), (260, 207), (362, 206), (462, 204), (520, 203), (62, 270), (135, 270), (260, 273), (392, 274), (490, 274), (546, 278), (78, 325), (163, 347), (337, 350), (480, 330), (102, 410), (170, 413), (258, 415), (355, 418), (452, 422), (102, 467), (170, 470), (358, 474), (450, 478), (102, 540), (178, 542), (358, 548), (452, 550)]]),
    'jou-kota': (453, [((x, y), (62, 66)) for x, y in [(95, 215), (335, 205), (95, 610), (355, 610)]]
                 + [((x, y), (12, 8)) for x, y in [(165, 355), (265, 355), (410, 355), (165, 440), (265, 445), (410, 440), (160, 65), (260, 65), (415, 65)]]),
    'gamode-mabunga': (435, [((x, y), (30, 18)) for x, y in [(222, 7), (295, 430), (160, 553), (340, 672)]]
                       + [((x, y), (16, 9)) for x, y in [(100, 193), (222, 197), (345, 192), (345, 118), (168, 362), (303, 360), (165, 428), (83, 551), (312, 551), (160, 667), (162, 727), (352, 730)]]),
    'pedang-tidore': (449, [((x, y), (40, 15)) for x, y in [(155, 22), (355, 15), (55, 65), (260, 65), (150, 185), (360, 183), (52, 230), (260, 237), (150, 283), (360, 282), (45, 405), (260, 407), (145, 458), (358, 462), (40, 500), (260, 510), (145, 645), (355, 652), (30, 690), (250, 705), (148, 755), (358, 768)]]),
    'peta-indonesia': (504, [((x, y), (12, 9)) for x, y in [(18, 58), (145, 58), (252, 58), (358, 55), (472, 50), (88, 195), (198, 197), (302, 195), (412, 193), (28, 350), (145, 355), (252, 353), (358, 350), (475, 348), (88, 478), (202, 480), (302, 478), (412, 476), (32, 605), (148, 610), (252, 612), (358, 610), (475, 608), (90, 760), (200, 762), (302, 762), (415, 760), (35, 872), (135, 880), (252, 880), (358, 880), (467, 878)]]
                       + [((230, 272), (122, 26))]),
    'bunga-nenek-jaenab': (520, [((x, y), (26, 20)) for x, y in [(155, 447), (257, 450), (358, 452), (155, 525), (257, 528), (357, 535), (97, 768), (205, 776), (302, 776), (410, 785)]]
                           + [((x, y), (14, 13)) for x, y in [(210, 483), (310, 487), (160, 595), (353, 602), (35, 688), (255, 692), (460, 708), (150, 730), (355, 740), (148, 858), (255, 862), (355, 868), (92, 72), (193, 72), (292, 65), (395, 72), (95, 125), (193, 123), (292, 118), (400, 115), (98, 177), (295, 172), (402, 168), (98, 278), (200, 278), (410, 278), (98, 390), (202, 390), (410, 395)]]),
}


def redraw(slug, c):
    """lajur bersih + tiap motif disalin dari jendelanya sendiri; di luar jendela hanya lajur (kerutan hilang)"""
    im = Image.open(os.path.join(SRC, slug, 'kain.jpg')).convert('RGB'); H = int(W * im.height / im.width)
    a = np.asarray(im.resize((W, H), Image.LANCZOS)).astype(float)
    out = stripes(a, c['segs']); row = out.copy()
    GW, pos = POS[slug]; k = W / GW * (900 / 900) ; ky = H / 900
    # bayangan lipatan diratakan dulu (cahaya disamakan per baris)
    light = ndimage.gaussian_filter(a.mean(-1), (1.5, W / 14)); lrow = ndimage.gaussian_filter(row.mean(-1), (1.5, W / 14))
    flat = ndimage.median_filter(a * (lrow / np.maximum(light, 1))[:, :, None], size=(3, 3, 1))
    wmask = np.zeros((H, W))
    for (x, y), (rx, ry) in pos:
        X, Y, RX, RY = x * W / GW, y * ky, rx * W / GW * 1.0 + 2, ry * ky * 1.0 + 2
        yy, xx = np.ogrid[0:H, 0:W]
        e = ((xx - X) / RX) ** 2 + ((yy - Y) / RY) ** 2
        wmask = np.maximum(wmask, np.clip((1.15 - e) / .3, 0, 1))       # jendela elips bertepi halus
    # di dalam jendela: warna motif dari foto yang diratakan, latarnya ditarik ke warna lajur
    # beda dari latar sekitarnya (bukan dari lajur): bayangan lebar tidak terhitung, sulam yang tajam terhitung
    bgl = ndimage.median_filter(flat, size=(25, 25, 1))
    dl = np.abs(flat.mean(-1) - bgl.mean(-1))
    ch = np.sqrt((((flat / (flat.mean(-1, keepdims=True) + 1)) - (bgl / (bgl.mean(-1, keepdims=True) + 1))) ** 2).sum(-1)) * 160
    d = np.maximum(dl, ch); ink = np.clip((d - c.get('thr', 9)) / 8, 0, 1)
    ink = ink * (ndimage.maximum_filter(ink, 3) > .6)
    motif = row + (flat - bgl) * ink[:, :, None] * 1.3 + (bgl - row) * 0
    out = row * (1 - wmask[:, :, None]) + motif * wmask[:, :, None]
    S = 2
    big = Image.fromarray(out.clip(0, 255).astype(np.uint8)).resize((W * S, H * S), Image.NEAREST).filter(ImageFilter.GaussianBlur(1))
    img = weave(np.asarray(big).astype(float))
    img.resize((int(W * .8), int(H * .8)), Image.LANCZOS).save(os.path.join(OUT, slug, 'kain.jpg'), quality=88)
    img.save(os.path.join(OUT, slug, 'detail.jpg'), quality=88)


def redraw_pattern(src, dst, Wp, k):
    im = Image.open(src).convert('RGB'); H = int(Wp * im.height / im.width)
    a = np.asarray(im.resize((Wp, H), Image.LANCZOS)).astype(float)
    cols = kmeans(a.reshape(-1, 3)[::5], k)
    lab = ((a[:, :, None, :] - cols[None, None]) ** 2).sum(-1).argmin(-1).astype(np.uint8)
    lab = np.asarray(Image.fromarray(lab).filter(ImageFilter.ModeFilter(3)))
    j = (cols.max(1) - cols.min(1)).argmax(); cols = cols.copy(); cols[j] = cols[j] + (cols[j] - cols[j].mean()) * .4
    big = Image.fromarray(cols[lab].clip(0, 255).astype(np.uint8)).resize((Wp * 2, H * 2), Image.NEAREST).filter(ImageFilter.GaussianBlur(.8))
    weave(np.asarray(big).astype(float)).save(dst, quality=88)


for f, Wp in (('kain.jpg', 450), ('detail.jpg', 620)):
    redraw_pattern(os.path.join(SRC, 'toadore', f), os.path.join(OUT, 'toadore', f), Wp, 4)
for slug, c in CFG.items():
    redraw(slug, c)
