"""Cerita tiap motif, diambil dari PDF motif Puta Dino Kayangan (tujuan QR tiap kain).

Mengisi window.STORY.caps dan window.STORY.scenes di public/cerita/<slug>/index.html.
Jalankan: python3 tools/stories.py <folder public/cerita>
"""
import json, os, re, sys

OUT = sys.argv[1]
TID = [127.4, .68]


def sc(id, kit, label, h, t, **o):
    return {'id': id, 'kit': kit, 'label': label, 'cap': [h, t], 'o': o}


S = {
'toadore': dict(
    island=['Tidore, Maluku Utara', 'Nama <em>Toadore</em> berakar dari sejarah para leluhur yang mencari tanah tumpuan darah dan membangun Kesultanan Tidore.'],
    scenes=[
        sc('s1', 'sea', 'Pelayaran', 'Bab 1 · Perjalanan Panjang', 'Penjelajahan dan pelayaran panjang, sampai daratan itu akhirnya tampak di cakrawala.',
           arrive=True, island=True, boats=[{'x0': -1.5, 'x1': .3, 'z': -1, 'z1': -9, 's': .8}]),
        sc('s2', 'symbol', 'Toadore', 'Bab 2 · Aku Telah Sampai', '<em>Toadore</em> berarti "aku telah sampai": rasa syukur dan lega karena tiba dengan selamat, atau kembali ke tanah asal.',
           items=[{'shape': 'arrive', 's': 1, 'y': .4, 'w': .06, 'at': [.02, .45]}], rays=False,
           text=['Toadore', ['aku telah sampai', .75, '400 italic #px Fraunces, serif']], textY=-1.9, textAt=.45, textH=.55),
    ],
    motif=['Bab 3 · Motif', 'Motif <em>Toadore</em> merepresentasikan pencapaian perjalanan panjang: secara fisik, spiritual, maupun sosial.'],
    harmony=['Bab 4 · Di Pola', 'Simbol kebanggaan masyarakat Tidore atas ketangguhan dan jati dirinya.'],
    weave=['Bab 5 · Menenun', 'Ikatan batin dengan tanah leluhur, <em>Ma Diko</em>, dan alam sekitarnya, dirajut baris demi baris.'],
    end=['Kain ini milikmu', 'Ke mana pun kamu berlayar, <em>Toadore</em> mengingatkan jalan pulang ke tanah asal.']),
'mahkota': dict(
    island=['Tidore, 1521', 'Tidore kala itu bukan sekadar tempat singgah, melainkan pusat perdagangan rempah dunia yang dihormati.'],
    scenes=[
        sc('s1', 'globe', 'Bumi Itu Bulat', 'Bab 1 · Bumi Itu Bulat', 'Armada Ferdinand Magellan, yang diselesaikan Juan Sebastián Elcano, membuktikan bahwa bumi itu bulat. Pelayarannya tiba di Tidore pada 1521.',
           text=['1519 – 1522']),
        sc('s2', 'symbol', 'Mahkota', 'Bab 2 · Mahkota dan Rempah', 'Mahkota Spanyol Carlos V dikelilingi cengkih dan pala: pelayaran besar itu bermuara di tanah rempah Tidore.',
           items=[{'shape': 'crown', 'y': .1, 's': 1.1, 'at': [.02, .35]}, {'shape': 'crownDots', 'y': .1, 's': 1.1, 'at': [.3, .4]},
                  {'shape': 'clove', 'x': -1.7, 'y': -.6, 's': .7, 'r': .5, 'at': [.35, .55]}, {'shape': 'clove', 'x': 1.7, 'y': -.6, 's': .7, 'r': -.5, 'at': [.35, .55]},
                  {'shape': 'nutmeg', 'x': -.9, 'y': -1.5, 's': .45, 'at': [.4, .6]}, {'shape': 'nutmeg', 'x': .9, 'y': -1.5, 's': .45, 'at': [.4, .6]}],
           rays=True, text=['"Pelayaran menemukan ujungnya', 'di tanah rempah-rempah"'], textH=.3, textY=-2.6, textAt=.6),
    ],
    motif=['Bab 3 · Motif', 'Dalam motif ini, mahkota bukan simbol penjajahan, melainkan simbol perjumpaan dua peradaban.'],
    harmony=['Bab 4 · Di Kain', 'Mahkota yang disandingkan dengan rempah: pengakuan Eropa bahwa pusat ekonomi dunia saat itu ada di Maluku.'],
    weave=['Bab 5 · Menenun', 'Garis lintang dan bujur digayakan menjadi jalur benang yang menyambung tanpa putus.'],
    end=['Kain ini milikmu', 'Sejarah maritim, sains, dan identitas Tidore, dalam selembar kain.']),
'sakura': dict(
    island=['Morotai, Maluku Utara', 'Perang Dunia II meninggalkan jejaknya di perairan Maluku Utara.'],
    scenes=[
        sc('s1', 'sea', 'Mengenang', 'Bab 1 · Mengenang Sejarah', 'Motif ini mengabadikan kisah Perang Dunia II dan kapal-kapal yang tenggelam di perairan Morotai.',
           sunken=True, sky=['#1a2030', '#8a6a6a'], boats=[{'kind': 'eu', 'x0': -2, 'x1': 2, 'z': -4, 's': .8}]),
        sc('s2', 'petals', 'Persahabatan', 'Bab 2 · Persahabatan', 'Sakura menghormati hubungan persahabatan antara masyarakat Maluku Utara dan Jepang yang terus terjalin.',
           text=['Persahabatan']),
    ],
    motif=['Bab 3 · Motif', 'Motif <em>Sakura</em> juga merepresentasikan ikatan kekerabatan dari perkawinan warga lokal dan tentara Jepang di masa lampau.'],
    harmony=['Bab 4 · Di Kain', 'Kuntum-kuntum kecil di atas kain: memori kolektif yang dirajut kembali.'],
    weave=['Bab 5 · Menenun', 'Tenun ini bukan sekadar busana, tetapi juga medium diplomasi budaya.'],
    end=['Kain ini milikmu', 'Sebuah jembatan sejarah lintas generasi, kini di tanganmu.']),
'pedang-tidore': dict(
    island=['Tidore, Maluku Utara', 'Tidore, pusat peradaban maritim di kepulauan rempah.'],
    scenes=[
        sc('s1', 'symbol', 'Dua Pedang', 'Bab 1 · Dua Pedang Bersilang', 'Dua bilah pedang yang bersilang melambangkan <em>Kolano</em>: kepemimpinan yang adil dan melindungi.',
           color='#ff6a7a', items=[{'shape': 'sword', 's': 1.3, 'r': .72, 'at': [.02, .35]}, {'shape': 'sword', 's': 1.3, 'r': -.72, 'at': [.1, .43]}],
           text=['Kolano'], textAt=.45),
        sc('s2', 'symbol', 'Empat Penjuru', 'Bab 2 · Empat Penjuru', 'Titik silangnya adalah temu empat penjuru mata angin: Tidore terbuka kepada dunia, namun kokoh menjaga kedaulatannya.',
           items=[{'shape': 'compass', 's': 1.6, 'at': [.02, .45]}], rays=True,
           text=[['U', .8]], textY=2.3, textAt=.4),
    ],
    motif=['Bab 3 · Motif', 'Sinergi antara kekuatan fisik dan ketajaman akal budi, disulam dengan benang merah.'],
    harmony=['Bab 4 · Di Kain', 'Motif ini mengandung filosofi keteguhan, kepemimpinan, dan keseimbangan hidup.'],
    weave=['Bab 5 · Menenun', 'Benang merah menyeberang berulang kali, seperti persatuan rakyat yang dijaga dari segala ancaman.'],
    end=['Kain ini milikmu', 'Keteguhan dan keseimbangan, dibawa ke mana pun kamu pergi.']),
'peta-indonesia': dict(
    island=['Tidore, Maluku Utara', 'Tidore punya andil besar dalam sejarah bersatunya wilayah timur dengan Republik Indonesia.'],
    scenes=[
        sc('s1', 'map', 'Nusantara', 'Bab 1 · Nusantara', 'Gugusan pulau dari Sabang sampai Merauke: satu kesatuan geopolitik, sosial, dan budaya yang tak terpisahkan.',
           arcs=[[100, 12], [140, 12]], labels=[['Tidore', 127.4, 1.8]]),
        sc('s2', 'map', 'Wilayah Tidore', 'Bab 2 · Wilayah Tidore', 'Pada masa jayanya, Kesultanan Tidore meliputi Halmahera, pesisir barat Papua, Kepulauan Seram, hingga sebagian Kepulauan Kei.',
           sweep=False, highlight=['tidore', 'halmahera', 'papua', 'seram', 'kei', 'rajaampat'], arcs=[[127.9, 1.2], [133, -2], [129.5, -3.2], [132.7, -5.7]],
           zoom=[131, -2.5, 4.4], labels=[['Halmahera', 128.2, 2.9], ['Papua', 136, -1.2], ['Seram', 129.4, -4.6], ['Kei', 132.7, -7]]),
        sc('s3', 'map', 'Irian Barat', 'Bab 3 · Irian Barat', 'Sultan Zainal Abidin Syah mendukung kemerdekaan Republik dan menolak Papua dipisahkan. Pepera 1969 mengukuhkan Irian Barat kembali ke Indonesia.',
           sweep=False, highlight=['papua', 'tidore'], arcs=[[136, -4]], zoom=[134, -4, 4.4], text=['1969'], color='#ff5a4a'),
    ],
    motif=['Bab 4 · Motif', 'Motif peta juga mengingatkan jalur rempah: pelaut Maluku yang menghubungkan Tidore dan Ternate dengan dunia sejak abad ke-15.'],
    harmony=['Bab 5 · Di Kain', 'Seluruh kepulauan, disulam di atas selembar kain.'],
    weave=['Bab 6 · Menenun', 'Pulau demi pulau terisi, satu baris benang demi satu baris.'],
    end=['Kain ini milikmu', 'Dari Sabang sampai Merauke, dan Tidore ada di dalamnya.']),
'jou-kota': dict(
    island=['Tidore, abad ke-17', 'Di bawah Sultan Saifuddin, Tidore mencapai puncak kejayaan politik dan perdagangan rempah.'],
    scenes=[
        sc('s1', 'portrait', 'Jou Kota', 'Bab 1 · Jou Kota', 'Sultan Saifuddin, <em>Jou Kota</em>, Sultan ke-11 Tidore. Potret dan busananya tersimpan di arsip Yale University dan museum-museum Eropa.'),
        sc('s2', 'sea', 'Diplomasi', 'Bab 2 · Diplomasi', 'Saat menjamu dan berunding dengan bangsa Eropa, busana bermotif bunga Jou Kota menunjukkan Tidore adalah peradaban yang tinggi.',
           island=True, boats=[{'kind': 'eu', 'x0': 3, 'x1': .8, 'z': -6, 's': .9}, {'kind': 'kora', 'x0': -3, 'x1': -.9, 'z': -5, 's': .8}]),
    ],
    motif=['Bab 3 · Motif', 'Bunga <em>Jou Kota</em>: kelopak simetris berpadu garis geometris, lambang kesuburan tanah rempah dan ketenangan pemimpin yang adil.'],
    harmony=['Bab 4 · Di Kain', 'Kain tenun dengan sulaman emas: standar estetika kelas atas abad ke-17, ikon mode diplomasi Nusantara.'],
    weave=['Bab 5 · Menenun', 'Kini motif ini kembali menjadi inspirasi busana modern di panggung mode dunia.'],
    end=['Kain ini milikmu', 'Warisan gaya Sultan Saifuddin tetap hidup lintas generasi.']),
'gamode-mabunga': dict(
    island=['Tidore, Maluku Utara', 'Di tanah rempah ini, cengkeh pernah menjadi daya tarik dunia.'],
    scenes=[
        sc('s1', 'tree', 'Cengkeh', 'Bab 1 · Cengkeh', 'Cengkeh adalah rempah bernilai tinggi, nadi perekonomian Nusantara. Kuncupnya untuk masakan dan kretek, minyaknya untuk obat dan aromaterapi.',
           fruit='cengkeh', years=3),
        sc('s2', 'tree', 'Penenun Muda', 'Bab 2 · Penenun Muda', 'Seperti kuncup cengkeh yang butuh waktu untuk mekar, penenun muda menempuh proses panjang penuh disiplin. Akarnya tetap kuat pada tradisi.',
           fruit='cengkeh', roots=True, years=2),
    ],
    motif=['Bab 3 · Motif', '<em>Gomode Mabunga</em>, bunga cengkeh: simbol kemakmuran dan kerja keras yang berbuah manis.'],
    harmony=['Bab 4 · Di Kain', 'Bunga cengkeh yang mekar dan kokoh adalah gambaran anak-anak muda penenun.'],
    weave=['Bab 5 · Menenun', 'Energi, kreativitas, dan semangat kaum muda menjaga tenun tetap hidup dari generasi ke generasi.'],
    end=['Kain ini milikmu', 'Harapan dan masa depan tenun Tidore, mekar di kainmu.']),
'bunga-nenek-jaenab': dict(
    island=['Tidore, Maluku Utara', 'Sehelai kain tua warisan leluhur menyimpan satu motif bunga.'],
    scenes=[
        sc('s1', 'symbol', 'Kain Tua', 'Bab 1 · Kain Tua', 'Motif ini ditemukan pada kain tua Nenek Djenab: bukti bahwa tenun Tidore pernah hidup dan berkembang pesat.',
           sky=['#1a1614', '#2e2620'], items=[{'shape': 'flower8', 's': 1.4, 'at': [.05, .55]}], rays=True,
           text=['Nenek Djenab'], textAt=.55),
        sc('s2', 'tree', 'Tumbuh dan Mekar', 'Bab 2 · Selaras dengan Alam', 'Hidup yang ideal selaras dengan alam: tumbuh, mekar memberi manfaat bagi sekitar, dan tetap berakar kuat.',
           fruit='bunga', roots=True),
    ],
    motif=['Bab 3 · Motif', 'Bunga melambangkan budi pekerti dan martabat perempuan Tidore terdahulu yang merawat tenun dengan dedikasi tinggi.'],
    harmony=['Bab 4 · Di Kain', 'Kain ini menjadi saksi kejayaan Kesultanan Tidore di bidang budaya dan tekstil.'],
    weave=['Bab 5 · Menenun', 'Sekalipun zaman berganti, akar budaya tidak akan mati selama generasi penerus merawatnya.'],
    end=['Kain ini milikmu', 'Bunga di kain tua itu kini mekar lagi, di tanganmu.']),
'barakati': dict(
    island=['Tidore, Maluku Utara', 'Salah satu corak utama dan tertua Kesultanan Tidore, kini dihidupkan kembali.'],
    scenes=[
        sc('s1', 'symbol', 'Mahkota', 'Bab 1 · Diberkati', '<em>Barakati</em> berarti diberkati. Mahkota yang menghadap ke atas dan ke bawah melambangkan pemimpin bijaksana yang melindungi rakyatnya.',
           items=[{'shape': 'crown', 'y': .25, 's': 1, 'at': [.02, .35]}, {'shape': 'crown', 'y': -.25, 's': 1, 'fy': -1, 'at': [.1, .43]}],
           rain=True, text=['Barakati'], textAt=.5),
        sc('s2', 'map', 'Wilayah Nuku', 'Bab 2 · Jou Barakati', 'Di bawah Sultan Nuku, <em>Jou Barakati</em>, Tidore menjadi imperium maritim: Maluku, Halmahera, Papua, hingga Seram dan Raja Ampat.',
           highlight=['tidore', 'halmahera', 'papua', 'seram', 'rajaampat', 'buru', 'bacan', 'morotai'], arcs=[[128, 1.3], [131, -.8], [129.5, -3.2], [135, -2.5]],
           zoom=[130.5, -2, 5]),
    ],
    motif=['Bab 3 · Motif', 'Empat penjuru mata angin melambangkan perlindungan Sultan bagi rakyat di seluruh penjuru. Titik-titiknya adalah curahan berkah.'],
    harmony=['Bab 4 · Di Kain', 'Motif ini merefleksikan kecerdasan diplomasi dan keteguhan hati Sultan Nuku menyatukan rakyat Maluku Kie Raha.'],
    weave=['Bab 5 · Menenun', 'Berkah, rahmat, dan kesejahteraan bagi negeri Tidore, ditenun baris demi baris.'],
    end=['Kain ini milikmu', 'Semoga <em>Barakati</em> membawa berkah ke mana pun kamu melangkah.']),
'tobaru': dict(
    island=['Halmahera Barat, Maluku Utara', 'Suku Tobaru mendiami Halmahera Barat, tetapi akar sejarahnya terhubung dengan Kesultanan Tidore.'],
    scenes=[
        sc('s1', 'crowd', 'Asal-usul', 'Bab 1 · Asal-usul', 'Menurut tradisi lisan, nenek moyang Tobaru berpindah dari wilayah Kesultanan Tidore menuju pedalaman Halmahera.',
           mode='walk', span=9, hills=[[-5.5, 1.6, 1.8, 'Tidore'], [5.5, 3.2, 1.2, 'Halmahera']]),
        sc('s2', 'chain', 'Rantai', 'Bab 2 · Rantai', 'Rantai menggambarkan hubungan yang tak terputus antara Tobaru, Tidore, dan suku-suku lain di Moloku Kie Raha.'),
    ],
    motif=['Bab 3 · Motif', 'Tiap mata rantai yang saling mengait: individu dan kelompok dipersatukan oleh darah, sejarah, adat, dan sumpah setia.'],
    harmony=['Bab 4 · Di Kain', 'Motif ini menjaga memori kolektif tentang perjalanan dan akar sejarah leluhur Tobaru.'],
    weave=['Bab 5 · Menenun', 'Seperti rantai yang sulit diputus ketika ditarik bersama, masyarakat Tobaru menjaga keutuhan tradisinya.'],
    end=['Kain ini milikmu', 'Bawa <em>Tobaru</em> sebagai pengingat: kita kuat karena saling terikat.']),
'marasante': dict(
    island=['Laut Maluku Utara', 'Lautan luas Maluku Utara adalah medan juang armada kora-kora Kesultanan Tidore.'],
    scenes=[
        sc('s1', 'sea', 'Gelombang', 'Bab 1 · Gelombang Besar', 'Gelombang besar melambangkan badai dan ancaman kekuatan asing. Sebesar apa pun, rakyat Tidore tak pernah gentar mengarunginya.',
           storm=True, sky=['#0e1420', '#3a4a5a'], water='#0c1824',
           boats=[{'x0': -3, 'x1': 1.5, 'z': -3, 's': .9}, {'x0': -5, 'x1': -.5, 'z': -7, 's': .9}]),
        sc('s2', 'fire', 'Api', 'Bab 2 · Jilatan Api', 'Jilatan api adalah semangat juang yang menyala-nyala dan tidak mudah padam, tekad untuk melawan ketidakadilan.'),
    ],
    motif=['Bab 3 · Motif', '<em>Marasante</em> berarti keberanian: ketangguhan mental, keteguhan hati, dan luasnya kedaulatan Tidore hingga Papua.'],
    harmony=['Bab 4 · Di Kain', 'Sultan Nuku menang lewat siasat dan diplomasi, merangkul Inggris untuk melemahkan Belanda, tanpa mengorbankan banyak nyawa rakyatnya.'],
    weave=['Bab 5 · Menenun', 'Keberanian bukan sekadar berperang, tetapi berani mengambil keputusan dan menolak tunduk pada tekanan VOC.'],
    end=['Kain ini milikmu', 'Kenakan <em>Marasante</em> dengan berani dan bermartabat.']),
'borero': dict(
    island=['Tidore, Maluku Utara', 'Berabad-abad, pesan leluhur Tidore hidup lewat nasihat, syair adat, dan cerita rakyat.'],
    scenes=[
        sc('s1', 'crowd', 'Tradisi Lisan', 'Bab 1 · Dari Mulut ke Mulut', 'Pesan leluhur (<em>rorano</em>) diwariskan dari mulut ke mulut. Ketika rantai tutur terputus, banyak pesan hilang dan terlupakan.',
           mode='whisper', n=6, breakAt=3, sky=['#2a2440', '#c98a68']),
        sc('s2', 'symbol', 'Huruf Tua', 'Bab 2 · Huruf Tua', 'Karena itu motif ini memuat huruf tua: seruan untuk menulis, agar ilmu dan pesan leluhur tidak lenyap ditelan zaman.',
           items=[{'shape': 'glyphs', 's': .7, 'at': [.02, .6]}], text=['Tulislah, agar tidak hilang'], textH=.32, textY=-1.5, textAt=.6),
    ],
    motif=['Bab 3 · Motif', '<em>Borero</em>: jaga hubungan dengan Tuhan, dengan alam, dan dengan sesama manusia.'],
    harmony=['Bab 4 · Di Kain', 'Bersyukur kepada Tuhan, merawat alam yang menghidupi kita, saling menghormati dan tolong-menolong.'],
    weave=['Bab 5 · Menenun', 'Tulisan adalah jembatan antargenerasi, agar makna tidak berubah ketika diwariskan.'],
    end=['Kain ini milikmu', 'Bawa <em>Borero</em> sebagai pesan leluhur untuk generasi berikutnya.']),
'burung-bidadari': dict(
    island=['Halmahera dan Bacan', 'Di Maluku Utara hidup seekor burung yang tak ditemukan di tempat lain di dunia.'],
    scenes=[
        sc('s1', 'map', 'Habitat', 'Bab 1 · Endemik', 'Burung bidadari halmahera hanya ditemukan di Maluku Utara, termasuk Pulau Halmahera dan Bacan.',
           highlight=['halmahera', 'bacan', 'tidore'], color='#7ee0a0', zoom=[128, .6, 3.2], labels=[['Halmahera', 128.6, 2.8], ['Bacan', 127.2, -1.4]]),
        sc('s2', 'bird', 'Wallace', 'Bab 2 · Wallace, 1858', 'Alfred Russel Wallace memperkenalkannya ke dunia pada 1858. Namanya dari kecantikannya: dua pasang bulu putih panjang dan mahkota hijau-ungu.'),
    ],
    motif=['Bab 3 · Motif', 'Di atas kain, burung bidadari digayakan dengan garis geometris: keanggunan dan kebebasan.'],
    harmony=['Bab 4 · Di Kain', 'Kain ini menjadi "pustaka visual": Maluku Utara pernah berperan dalam sejarah sains dunia.'],
    weave=['Bab 5 · Menenun', 'Lewat tenunan, pesan untuk menjaga satwa langka ini terus disuarakan kepada generasi muda.'],
    end=['Kain ini milikmu', 'Jaga burung bidadari dan alam Maluku Utara.']),
'marimoi': dict(
    island=['Maluku Utara', 'Ada satu semboyan yang menjadi landasan hidup masyarakat Tidore dan sekitarnya.'],
    scenes=[
        sc('s1', 'symbol', 'Semboyan', 'Bab 1 · Marimoi Goni Futuru', '<em>Marimoi</em>: bersatu. <em>Goni</em>: kampung, negeri. <em>Futuru</em>: menuju masa depan.',
           items=[], text=['Marimoi', 'Goni', 'Futuru'], textY=.3, textAt=.05, textH=.62),
        sc('s2', 'crowd', 'Bersatu', 'Bab 2 · Bersatu Kita Teguh', 'Bersatu kita teguh, bercerai kita runtuh: kebersamaan untuk membangun masa depan bersama.',
           mode='join', n=6),
    ],
    motif=['Bab 3 · Motif', 'Motif <em>Marimoi</em> adalah semangat kebersamaan dan persatuan yang kuat.'],
    harmony=['Bab 4 · Di Kain', 'Landasan moral dan sosial untuk merawat kerukunan dan gotong royong.'],
    weave=['Bab 5 · Menenun', 'Menghadapi tantangan zaman bersama-sama, demi kesejahteraan negeri.'],
    end=['Kain ini milikmu', 'Kenakan <em>Marimoi</em> dan bawa semangat persatuan menuju masa depan.']),
'pala': dict(
    island=['Tanah vulkanik Tidore', 'Pala tumbuh subur di tanah vulkanik Maluku Utara yang kaya nutrisi.'],
    scenes=[
        sc('s1', 'map', 'Jalur Rempah', 'Bab 1 · Emas Hijau', 'Pala adalah "emas hijau" yang menarik bangsa-bangsa dunia ke Nusantara. Tidore menjadi pusat maritim dan perdagangan rempah.',
           arcs=[[96, 6], [105, 12], [140, 10], [116, -10]], labels=[['Tidore', 127.4, 1.8]], text=['Jalur Rempah']),
        sc('s2', 'tree', 'Pohon Pala', 'Bab 2 · Tekun dan Sabar', 'Pohon pala butuh bertahun-tahun untuk berbuah. Di dalam buahnya: fuli merah yang membalut biji.',
           fruit='pala', years=5),
    ],
    motif=['Bab 3 · Motif', 'Buah, fuli, dan biji pala dalam tenun: keterikatan manusia dengan tanah leluhur, Bumi Kie Raha.'],
    harmony=['Bab 4 · Di Kain', 'Motif ini mengajarkan menjaga keseimbangan alam dan menghormatinya sebagai sumber penghidupan.'],
    weave=['Bab 5 · Menenun', 'Setiap helai benang menyimbolkan kehidupan yang penuh ketekunan, kesabaran, dan ketahanan.'],
    end=['Kain ini milikmu', '<em>Pala</em>: arsip sejarah dan jembatan antargenerasi, kini kamu kenakan.']),
}

for slug, d in S.items():
    f = os.path.join(OUT, slug, 'index.html'); h = open(f).read()
    m = re.search(r'window\.STORY = (.*?);\n</script>', h, re.S); st = json.loads(m.group(1))
    caps = {'island': d['island']}
    for s in d['scenes']: caps[s['id']] = s.pop('cap')
    for k in ('motif', 'harmony', 'weave', 'end'): caps[k] = d[k]
    st['caps'] = caps; st['scenes'] = d['scenes']
    if st.get('sub', '').startswith('Tenun Tidore'): pass
    h = h[:m.start(1)] + json.dumps(st, ensure_ascii=False, separators=(',', ':')) + h[m.end(1):]
    h = h.replace('story.js?v=5', 'story.js?v=6')
    open(f, 'w').write(h); print(slug, [s['kit'] for s in d['scenes']])
