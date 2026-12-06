"""Uygulama ikonunu çizer: trend.png (pencere) ve trend.ico (masaüstü kısayolu).

Ek kütüphane yok: pikselleri hesaplayıp PNG'yi elle (zlib + struct) yazıyoruz.
Çalıştırma: python ikon_ciz.py
"""
import math
import struct
import zlib
from pathlib import Path

N = 256
MOR = (124, 92, 255)
TURKUAZ = (34, 211, 238)


def karistir(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def yuvarlak_kare_icinde(x, y, r=56, kenar=8):
    """(x, y) yuvarlak köşeli karenin içinde mi? Kenarı yumuşatmak için 0..1 döner."""
    lo, hi = kenar, N - 1 - kenar
    cx = min(max(x, lo + r), hi - r)
    cy = min(max(y, lo + r), hi - r)
    d = math.hypot(x - cx, y - cy)
    return max(0.0, min(1.0, r - d + 0.5))


def cizgiye_uzaklik(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    t = max(0, min(1, ((px - ax) * abx + (py - ay) * aby) / (abx * abx + aby * aby)))
    return math.hypot(px - (ax + t * abx), py - (ay + t * aby))


CUBUKLAR = [(58, 160, 96), (112, 125, 150), (166, 90, 204)]   # (sol x, üst y, sağ x)
OK = [(52, 150), (110, 110), (150, 128), (200, 69)]           # yükselen çizgi


def ok_ucu():
    """Son çizgi parçasının yönünde bir üçgen: uç + iki taban köşesi."""
    (ax, ay), (bx, by) = OK[-2], OK[-1]
    uz = math.hypot(bx - ax, by - ay)
    dx, dy = (bx - ax) / uz, (by - ay) / uz       # yön
    px, py = -dy, dx                              # dik yön
    uc = (bx + dx * 22, by + dy * 22)
    taban = (bx - dx * 10, by - dy * 10)
    return uc, (taban[0] + px * 24, taban[1] + py * 24), (taban[0] - px * 24, taban[1] - py * 24)


def ucgen_icinde(x, y, a, b, c):
    def isaret(p, q, r):
        return (p[0] - r[0]) * (q[1] - r[1]) - (q[0] - r[0]) * (p[1] - r[1])
    d1, d2, d3 = isaret((x, y), a, b), isaret((x, y), b, c), isaret((x, y), c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


OK_UCU = ok_ucu()


def piksel(x, y):
    kapsama = yuvarlak_kare_icinde(x, y)
    if kapsama == 0:
        return (0, 0, 0, 0)
    renk = karistir(MOR, TURKUAZ, (x + y) / (2 * N))           # çapraz geçiş
    beyaz = 0.0
    for sol, ust, sag in CUBUKLAR:                              # yarı saydam çubuklar
        if sol <= x <= sag - 16 and ust <= y <= 206:
            beyaz = max(beyaz, 0.35)
    for (ax, ay), (bx, by) in zip(OK, OK[1:]):                  # kalın beyaz çizgi
        d = cizgiye_uzaklik(x, y, ax, ay, bx, by)
        beyaz = max(beyaz, max(0.0, min(1.0, 9 - d)))
    if ucgen_icinde(x, y, *OK_UCU):                              # ok ucu
        beyaz = 1.0
    renk = karistir(renk, (255, 255, 255), beyaz)
    return (*renk, int(255 * kapsama))


def png_yaz(yol):
    satirlar = b""
    for y in range(N):
        satirlar += b"\x00" + b"".join(bytes(piksel(x, y)) for x in range(N))

    def parca(tur, veri):
        return struct.pack(">I", len(veri)) + tur + veri + struct.pack(">I", zlib.crc32(tur + veri))

    png = (b"\x89PNG\r\n\x1a\n"
           + parca(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0))
           + parca(b"IDAT", zlib.compress(satirlar, 9))
           + parca(b"IEND", b""))
    Path(yol).write_bytes(png)
    return png


def ico_yaz(yol, png):
    """ICO = küçük başlık + içine gömülü PNG (Windows Vista ve sonrası destekler)."""
    baslik = struct.pack("<HHH", 0, 1, 1)
    kayit = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 6 + 16)
    Path(yol).write_bytes(baslik + kayit + png)


if __name__ == "__main__":
    klasor = Path(__file__).parent
    png = png_yaz(klasor / "trend.png")
    ico_yaz(klasor / "trend.ico", png)
    print("trend.png ve trend.ico hazır")
