"""Membuat halaman cerita untuk 7 motif yang belum punya foto kain.

Untuk tiap motif: pola petak (dari deskripsi PDF Puta Dino Kayangan), gambar kain
sementara (kain.jpg, detail.jpg) bergaya kain Puta Dino, dan index.html memakai
template bersama public/cerita/shared/story.js.

Jalankan: python3 tools/gen_motifs.py <folder public/cerita>
"""
import json, math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1]
random.seed(3)


def grid_from(rows, key={'#': 0, 'r': 1, 'o': 2}):
    w = max(len(r) for r in rows)
    cells = [[x, y, key[ch]] for y, r in enumerate(rows) for x, ch in enumerate(r) if ch in key]
    return {'w': w, 'h': len(rows), 'cells': cells}


def canvas(w, h):
    return [['.'] * w for _ in range(h)]


# ---------------------------------------------------------------- pola
def barakati():
    # mahkota menghadap ke atas dan ke bawah, empat penjuru mata angin, titik-titik berkah
    return grid_from([
        "......r......",
        "..#...#...#..",
        "..##.###.##..",
        "..#########..",
        "...#######...",
        ".............",
        "r....r.r....r",
        ".............",
        "...#######...",
        "..#########..",
        "..##.###.##..",
        "..#...#...#..",
        "......r......",
    ])


def tobaru():
    # tiga mata rantai yang saling mengait
    c = canvas(20, 7)
    for i, (ox, col) in enumerate([(0, '#'), (6, 'r'), (12, '#')]):
        for x in range(ox, ox + 8):
            for y in (0, 6):
                if x not in (ox, ox + 7): c[y][x] = col
        for y in range(1, 6):
            c[y][ox] = col; c[y][ox + 7] = col
    # kaitan: tiap mata rantai menimpa tetangganya di satu sisi
    for y in (2, 3, 4):
        c[y][6] = 'r'; c[y][13] = 'r'
    return grid_from([''.join(r) for r in c])


def marasante():
    # jilatan api di atas gelombang besar
    top = [
        ".......r.......",
        "......rrr......",
        ".....rr.rr.....",
        "....rr.r.rr....",
        "...rr.rrr.rr...",
        "..rr.rrrrr.rr..",
        ".rrrrrrrrrrrrr.",
        "...............",
    ]
    c = canvas(15, 5)
    for x in range(15):
        y = round(2 + 1.6 * math.sin(x * 2 * math.pi / 7.5))
        c[min(4, max(0, y))][x] = '#'
        if y + 1 <= 4: c[y + 1][x] = '#'
    return grid_from(top + [''.join(r) for r in c])


def borero():
    # deret huruf tua: pesan leluhur yang ditulis agar tidak hilang
    glyphs = [
        ["#.#.#", "#####", "..#..", ".###.", "..#..", ".#.#.", "#...#"],
        ["###..", "#..#.", "####.", "#..#.", "#...#", "#..#.", "###.."],
        ["..#..", ".#.#.", "#...#", "#####", "#...#", ".#.#.", "..#.."],
    ]
    rows = []
    for y in range(7):
        rows.append('..'.join(g[y] for g in glyphs))
    rows.append('.' * len(rows[0]))
    rows.append('r' * len(rows[0]))
    return grid_from(rows)


def bidadari():
    # burung bidadari halmahera: mahkota, sayap terbuka, dua pasang bulu putih panjang
    return grid_from([
        "........r........",
        ".......rrr.......",
        "........#........",
        ".......###.......",
        "o.....#####.....o",
        ".o...#######...o.",
        "..o.#########.o..",
        "...###########...",
        "....#########....",
        ".....#######.....",
        "......#####......",
        ".....#.#.#.#.....",
        "....#..#.#..#....",
        "...#...#.#...#...",
    ])


def marimoi():
    # tiga sosok bergandengan: bersatu menuju masa depan
    c = canvas(19, 9)
    fig = ["..#..", ".###.", "#####", "..#..", "..#..", ".#.#.", "#...#"]
    for ox in (1, 7, 13):
        for y, r in enumerate(fig):
            for x, ch in enumerate(r):
                if ch == '#': c[y + 1][ox + x] = '#'
    for x in range(19): c[3][x] = 'r' if c[3][x] == '.' else c[3][x]
    for x in range(19): c[8][x] = 'r' if x % 2 == 0 else '.'
    return grid_from([''.join(r) for r in c])


def pala():
    # buah pala terbelah: kulit buah, fuli merah yang membalut biji, daun di tangkai
    w, h = 13, 16
    c = canvas(w, h)
    c[0][6] = '#'; c[1][6] = '#'; c[1][7] = '#'; c[1][8] = '#'; c[0][8] = '#'; c[0][9] = '#'
    cx, cy = 6, 9
    for y in range(2, h):
        for x in range(w):
            e = ((x - cx) / 5.6) ** 2 + ((y - cy) / 6.4) ** 2
            if .78 < e <= 1.05: c[y][x] = '#'
            elif ((x - cx) / 2.4) ** 2 + ((y - cy) / 2.9) ** 2 <= 1: c[y][x] = 'o'
            elif e < .62 and (x == cx or abs(x - cx) == abs(y - cy) - 1): c[y][x] = 'r'
    return grid_from([''.join(r) for r in c])


M = {
    'barakati': dict(name='BARAKATI', pat=barakati(),
        bg='#5b4637', ink=['#ead8a4', '#c2402e'], stripes=[(.06, .05, '#3c2e24'), (.16, .012, '#d8b56a'), (.78, .012, '#d8b56a'), (.86, .07, '#3c2e24')],
        theme={'mode': 'quad', 'bg': '#5b4637', 'ink': ['#ead8a4', '#c2402e'], 'accent': '#f0c868', 'dust': 0xf0c868,
               'stripes': [[.06, .05, '#3c2e24'], [.16, .012, '#d8b56a'], [.78, .012, '#d8b56a'], [.86, .07, '#3c2e24']],
               'repeat': [[1.2, 0], [-1.2, 0], [0, 1.2], [0, -1.2]], 'out': 2.0},
        caps={'island': ['Tidore, Maluku Utara', 'Di negeri Kesultanan Tidore, satu motif dihidupkan kembali sebagai doa: <em>Barakati</em>.'],
              'motif': ['Bab 1 · Motif', '<em>Barakati</em> berarti diberkati. Mahkota menghadap ke atas dan ke bawah: pemimpin yang melindungi rakyatnya.'],
              'harmony': ['Bab 2 · Di Kain', 'Empat penjuru mata angin dan titik-titik berkah: perlindungan Sultan yang menjangkau seluruh negeri.'],
              'weave': ['Bab 3 · Menenun', 'Motif ini lekat dengan Sultan Nuku, <em>Jou Barakati</em>, yang menyatukan rakyat Maluku Kie Raha.'],
              'end': ['Kain ini milikmu', 'Semoga <em>Barakati</em> membawa berkah, rahmat, dan kesejahteraan ke mana pun kamu melangkah.']}),
    'tobaru': dict(name='TOBARU', pat=tobaru(),
        bg='#3b4a5a', ink=['#efe6d4', '#d4a24c'], stripes=[(.1, .03, '#25303c'), (.2, .01, '#efe6d4'), (.8, .01, '#efe6d4'), (.88, .04, '#25303c')],
        theme={'mode': 'rows', 'bg': '#3b4a5a', 'ink': ['#efe6d4', '#d4a24c'], 'accent': '#e9c27a', 'dust': 0xe9c27a,
               'stripes': [[.1, .03, '#25303c'], [.2, .01, '#efe6d4'], [.8, .01, '#efe6d4'], [.88, .04, '#25303c']],
               'repeat': [[0, 1.6], [0, -1.6], [.5, 3.2], [-.5, -3.2]], 'out': 2.0},
        caps={'island': ['Halmahera Barat, Maluku Utara', 'Leluhur suku Tobaru berjalan dari Tidore ke pedalaman Halmahera, membawa ingatan tentang asal-usulnya.'],
              'motif': ['Bab 1 · Motif', 'Motif <em>Tobaru</em> bergambar rantai: mata demi mata saling mengunci dan tak terputus.'],
              'harmony': ['Bab 2 · Di Kain', 'Rantai itu adalah persaudaraan Tobaru dengan Tidore dan suku-suku lain di Moloku Kie Raha.'],
              'weave': ['Bab 3 · Menenun', 'Satu mata rantai tak bisa berdiri sendiri. Ditarik bersama, rantai sulit diputus.'],
              'end': ['Kain ini milikmu', 'Bawa <em>Tobaru</em> sebagai pengingat: kita kuat karena saling terikat.']}),
    'marasante': dict(name='MARASANTE', pat=marasante(),
        bg='#24344a', ink=['#dfe6ee', '#d9583b'], stripes=[(.05, .06, '#17222f'), (.9, .06, '#17222f'), (.17, .01, '#d9583b'), (.8, .01, '#d9583b')],
        theme={'mode': 'rise', 'bg': '#24344a', 'ink': ['#dfe6ee', '#d9583b'], 'accent': '#ff9a6a', 'dust': 0xff9a6a,
               'stripes': [[.05, .06, '#17222f'], [.9, .06, '#17222f'], [.17, .01, '#d9583b'], [.8, .01, '#d9583b']],
               'repeat': [[1.15, 0], [-1.15, 0], [.57, 1.2], [-.57, 1.2], [.57, -1.2], [-.57, -1.2]], 'out': 2.1},
        caps={'island': ['Laut Maluku Utara', 'Di laut inilah armada kora-kora Tidore berlayar menembus badai.'],
              'motif': ['Bab 1 · Motif', '<em>Marasante</em> berarti keberanian: gelombang besar di bawah, jilatan api di atasnya.'],
              'harmony': ['Bab 2 · Di Kain', 'Gelombang adalah rintangan yang tak membuat gentar. Api adalah semangat yang tak mudah padam.'],
              'weave': ['Bab 3 · Menenun', 'Keberanian Sultan Nuku bukan sekadar berperang, tetapi kecerdikan siasat demi rakyatnya.'],
              'end': ['Kain ini milikmu', 'Kenakan <em>Marasante</em> dengan berani, tenang, dan bermartabat.']}),
    'borero': dict(name='BORERO', pat=borero(),
        bg='#e8e1d3', ink=['#2f3442', '#a24a3a'], stripes=[(.08, .02, '#2f3442'), (.13, .006, '#2f3442'), (.85, .006, '#2f3442'), (.9, .02, '#2f3442')],
        theme={'mode': 'east', 'light': True, 'bg': '#e8e1d3', 'ink': ['#2f3442', '#a24a3a'], 'accent': '#c99a6a', 'dust': 0x7a6a5a,
               'stripes': [[.08, .02, '#2f3442'], [.13, .006, '#2f3442'], [.85, .006, '#2f3442'], [.9, .02, '#2f3442']],
               'repeat': [[0, 1.5], [0, -1.5]], 'out': 1.6},
        caps={'island': ['Tidore, Maluku Utara', 'Berabad-abad, pesan leluhur Tidore hidup dari mulut ke mulut: lewat nasihat, syair, dan cerita.'],
              'motif': ['Bab 1 · Motif', '<em>Borero</em> adalah pesan leluhur: jaga hubungan dengan Tuhan, dengan alam, dan dengan sesama.'],
              'harmony': ['Bab 2 · Di Kain', 'Ketika rantai tutur terputus, pesan bisa hilang. Karena itu motif ini memakai huruf tua.'],
              'weave': ['Bab 3 · Menenun', 'Huruf yang ditenun adalah seruan untuk menulis: agar ilmu dan identitas tidak lenyap ditelan zaman.'],
              'end': ['Kain ini milikmu', 'Bawa <em>Borero</em> sebagai jembatan antara leluhur dan generasi berikutnya.']}),
    'burung-bidadari': dict(name='BURUNG BIDADARI', pat=bidadari(),
        bg='#dde2d6', ink=['#2e4a3a', '#6b3f86', '#fbfaf5'], stripes=[(.07, .03, '#2e4a3a'), (.88, .03, '#2e4a3a'), (.14, .006, '#6b3f86')],
        theme={'mode': 'bloom', 'light': True, 'bg': '#dde2d6', 'ink': ['#2e4a3a', '#6b3f86', '#8f9a8a'], 'accent': '#b6d6a8', 'dust': 0x6b8f5a,
               'stripes': [[.07, .03, '#2e4a3a'], [.88, .03, '#2e4a3a'], [.14, .006, '#6b3f86']],
               'repeat': [[1.1, .9], [-1.1, .9], [1.1, -.9], [-1.1, -.9]], 'out': 2.1},
        caps={'island': ['Halmahera dan Bacan', 'Di hutan Maluku Utara hidup burung yang tidak ada di tempat lain di dunia.'],
              'motif': ['Bab 1 · Motif', 'Burung bidadari, <em>Semioptera wallacii</em>: mahkota hijau-ungu dan dua pasang bulu putih panjang.'],
              'harmony': ['Bab 2 · Di Kain', 'Alfred Russel Wallace memperkenalkannya ke dunia pada 1858, dan menamainya karena keindahannya.'],
              'weave': ['Bab 3 · Menenun', 'Di atas kain, burungnya digayakan dengan garis geometris: keanggunan dan kebebasan.'],
              'end': ['Kain ini milikmu', 'Kain ini membawa pesan: jaga burung bidadari dan alam Maluku Utara.']}),
    'marimoi': dict(name='MARIMOI', pat=marimoi(),
        bg='#e3d6c2', ink=['#4a3a2e', '#b8584a'], stripes=[(.06, .04, '#8a6a4e'), (.12, .008, '#b8584a'), (.84, .008, '#b8584a'), (.9, .04, '#8a6a4e')],
        theme={'mode': 'frame', 'light': True, 'bg': '#e3d6c2', 'ink': ['#4a3a2e', '#b8584a'], 'accent': '#e7b08a', 'dust': 0x8a6a4e,
               'stripes': [[.06, .04, '#8a6a4e'], [.12, .008, '#b8584a'], [.84, .008, '#b8584a'], [.9, .04, '#8a6a4e']],
               'repeat': [[1.1, 0], [-1.1, 0], [.55, 1.3], [-.55, 1.3], [.55, -1.3], [-.55, -1.3]], 'out': 2.2},
        caps={'island': ['Maluku Utara', 'Ada satu semboyan yang dipegang masyarakat Tidore dan sekitarnya: <em>Marimoi goni futuru</em>.'],
              'motif': ['Bab 1 · Motif', '<em>Marimoi</em> berarti bersatu. <em>Goni</em> berarti kampung. <em>Futuru</em> berarti menuju masa depan.'],
              'harmony': ['Bab 2 · Di Kain', 'Bersatu kita teguh, bercerai kita runtuh: sosok-sosok yang saling bergandengan tangan.'],
              'weave': ['Bab 3 · Menenun', 'Kerukunan dan gotong royong dirawat bersama, untuk menghadapi tantangan zaman.'],
              'end': ['Kain ini milikmu', 'Kenakan <em>Marimoi</em> dan bawa semangat persatuan menuju masa depan.']}),
    'pala': dict(name='PALA', pat=pala(),
        bg='#4d5b3c', ink=['#e6d6a8', '#c23a2e', '#5b3a22'], stripes=[(.05, .05, '#323c27'), (.9, .05, '#323c27'), (.15, .01, '#c23a2e'), (.82, .01, '#c23a2e')],
        theme={'mode': 'grow', 'bg': '#4d5b3c', 'ink': ['#e6d6a8', '#c23a2e', '#8a5a32'], 'accent': '#f0c890', 'dust': 0xf0c890,
               'stripes': [[.05, .05, '#323c27'], [.9, .05, '#323c27'], [.15, .01, '#c23a2e'], [.82, .01, '#c23a2e']],
               'repeat': [[1.15, 0], [-1.15, 0], [.57, 1.1], [-.57, 1.1], [.57, -1.1], [-.57, -1.1]], 'out': 2.2},
        caps={'island': ['Tanah vulkanik Tidore', 'Di tanah subur Kie Raha tumbuh "emas hijau" yang pernah membuat dunia berlayar ke Maluku.'],
              'motif': ['Bab 1 · Motif', 'Motif <em>Pala</em>: buah, fuli merah, dan biji. Simbol kejayaan Tidore sebagai pusat rempah dunia.'],
              'harmony': ['Bab 2 · Di Kain', 'Manusia dan tanah leluhur tak terpisahkan: jaga alam yang menghidupi kita.'],
              'weave': ['Bab 3 · Menenun', 'Pohon pala butuh bertahun-tahun untuk berbuah. Begitu juga tenun: tekun, sabar, dan tahan.'],
              'end': ['Kain ini milikmu', '<em>Pala</em> adalah arsip sejarah yang kini kamu kenakan.']}),
}


# ---------------------------------------------------------------- gambar kain
def hexrgb(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def cloth_image(m, W, H, cell, spots, stripes=True):
    """Kain polos bertekstur tenun + garis + motif sulam kecil yang jarang, seperti kain Puta Dino."""
    bg = hexrgb(m['bg']); im = Image.new('RGB', (W, H), bg); d = ImageDraw.Draw(im)
    if stripes:
        for y, h, col in m['stripes']:
            d.rectangle([0, int(y * H), W, int((y + h) * H)], fill=hexrgb(col))
    px = im.load()
    for y in range(H):
        rowv = random.uniform(-7, 7)
        for x in range(0, W):
            k = rowv + (6 if (x // 2 + y // 2) % 2 else -6) + random.uniform(-4, 4)
            r, g, b = px[x, y]; px[x, y] = (max(0, min(255, int(r + k))), max(0, min(255, int(g + k))), max(0, min(255, int(b + k))))
    ink = [hexrgb(c) for c in m['ink']]
    G = m['pat']
    for (ox, oy) in spots:
        for x, y, c in G['cells']:
            X0, Y0 = ox + x * cell, oy + y * cell
            col = ink[c] if c < len(ink) else ink[0]
            for s in range(3):  # tiga helai benang sulam per petak
                yy = Y0 + s * cell / 3
                d.rounded_rectangle([X0 + 1, yy + .5, X0 + cell - 1, yy + cell / 3 - .5], radius=cell / 7,
                                    fill=tuple(max(0, min(255, int(v * (1.08 - .12 * s)))) for v in col))
    im = im.filter(ImageFilter.GaussianBlur(.6))
    # bayangan lipatan dan vinyet
    sh = Image.new('L', (W, H), 0); sd = ImageDraw.Draw(sh)
    for i in range(3):
        x = int(W * (.25 + .25 * i) + random.uniform(-20, 20)); sd.rectangle([x, 0, x + 18, H], fill=22)
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    im = Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), im, sh)
    vg = Image.radial_gradient('L').resize((W, H)).point(lambda v: int(max(0, v - 120) * .5))
    return Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), im, vg)


TPL = open(os.path.join(OUT, 'toadore', 'index.html')).read()
head, tail = TPL.split('window.STORY = ', 1)
tail = tail.split(';\n</script>', 1)[1]

for slug, m in M.items():
    d = os.path.join(OUT, slug); os.makedirs(d, exist_ok=True)
    G = m['pat']
    # kain: motif kecil yang jarang di antara garis
    W, H, cell = 600, 900, 6
    pw, ph = G['w'] * cell, G['h'] * cell
    spots = [(int(W * fx - pw / 2), int(H * fy - ph / 2)) for fx, fy in [(.3, .3), (.7, .3), (.5, .5), (.3, .7), (.7, .7)]]
    cloth_image(m, W, H, cell, spots).save(os.path.join(d, 'kain.jpg'), quality=86)
    # detail: dekat sekali, satu motif di tengah
    W, H = 1440, 1080
    cell = int(min(W * .32 / G['w'], H * .42 / G['h']))
    pw, ph = G['w'] * cell, G['h'] * cell
    spots = [((W - pw) // 2, (H - ph) // 2), ((W - pw) // 2 - int(pw * 1.9), (H - ph) // 2), ((W - pw) // 2 + int(pw * 1.9), (H - ph) // 2)]
    cloth_image(m, W, H, cell, spots, stripes=False).save(os.path.join(d, 'detail.jpg'), quality=86)
    story = {'title': m['name'], 'sub': 'Tenun Tidore · foto kain asli menyusul', 'motif': G, 'caps': m['caps'], 'focus': [.5, .5]}
    html = head.replace('Motif Toadore', 'Motif ' + m['name'].title()) + 'window.STORY = ' + json.dumps(story, ensure_ascii=False, separators=(',', ':')) + ';\n</script>' + tail
    open(os.path.join(d, 'index.html'), 'w').write(html)
    print(slug, G['w'], G['h'], len(G['cells']))

json.dump({k: m['theme'] for k, m in M.items()}, open(os.path.join(OUT, '.themes-baru.json'), 'w'), indent=1)
