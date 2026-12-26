"""Dibujos 2D de las cosas de la biblioteca: cada una se reconoce por su forma, sin letrero con su nombre.
Se dibujan en un cuadro de 320 x 320 (al doble de tamaño para que los bordes salgan lisos)."""
import functools, math
from PIL import Image, ImageDraw

S = 3
L = 320


class _Lapiz:
    """Dibuja con medidas de 320 y contorno de tinta, igual que el resto del motor 2D."""

    def __init__(self, tinta, fuente):
        self.im = Image.new("RGBA", (L * S, L * S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.tinta, self.fuente = tinta, fuente

    def caja(self, x0, y0, x1, y1, color, r=10, w=6, borde=None):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=r * S, fill=color, outline=(borde or self.tinta) if w else None, width=w * S)

    def bola(self, x0, y0, x1, y1, color=None, w=6, borde=None):
        self.d.ellipse([x0 * S, y0 * S, x1 * S, y1 * S], fill=color, outline=(borde or self.tinta) if w else None, width=w * S)

    def forma(self, pts, color, w=6):
        p = [(x * S, y * S) for x, y in pts]
        self.d.polygon(p, fill=color)
        if w:
            self.d.line(p + p[:2], fill=self.tinta, width=w * S, joint="curve")

    def raya(self, pts, color=None, w=5):
        self.d.line([(x * S, y * S) for x, y in pts], fill=color or self.tinta, width=w * S, joint="curve")

    def arco(self, x0, y0, x1, y1, a, b, color=None, w=6):
        self.d.arc([x0 * S, y0 * S, x1 * S, y1 * S], a, b, fill=color or self.tinta, width=w * S)

    def letra(self, x, y, t, tam, color=None, ancho=None):
        f = self.fuente(tam * S)
        while ancho and self.d.textlength(t, font=f) > ancho * S and f.size > 24:
            f = self.fuente(f.size - 4)
        self.d.text((x * S, y * S), t, font=f, fill=color or self.tinta, anchor="mm")


def _billete(p, x, y, w=170, h=84, color=(120, 190, 110)):
    verde = (30, 80, 40)
    p.caja(x, y, x + w, y + h, color, 10, 5, verde)
    p.bola(x + w / 2 - h * 0.32, y + h * 0.18, x + w / 2 + h * 0.32, y + h * 0.82, (205, 236, 195), 3, verde)
    p.letra(x + w / 2, y + h / 2, "$", int(h * 0.5), verde)


def billetes(p, texto):
    for k in range(5):
        _billete(p, 48 + (k % 2) * 6, 176 - k * 22, 220, 108, (120 + k * 4, 190 + k * 5, 110 + k * 4))
    p.caja(138, 84, 176, 290, (235, 195, 90), 4, 5)              # la faja del fajo


def monedas(p, texto):
    for x, y in ((40, 200), (150, 214), (96, 150), (190, 140), (120, 70)):
        p.bola(x, y, x + 96, y + 96, (250, 200, 50), 6, (130, 90, 10))
        p.bola(x + 13, y + 13, x + 83, y + 83, (255, 218, 90), 3, (190, 140, 20))
        p.letra(x + 48, y + 48, "$", 46, (130, 90, 10))


def recibo(p, texto):
    pts = [(62, 24), (258, 24), (258, 290)] + [(258 - 19.6 * k, 272 if k % 2 else 296) for k in range(1, 10)] + [(62, 290)]
    p.forma(pts, (255, 253, 245))
    p.letra(160, 58, "PAGARÉ", 34)
    for k, w in enumerate((150, 120, 140)):
        p.raya([(84, 96 + k * 26), (84 + w, 96 + k * 26)], (170, 170, 180), 6)
    p.raya([(84, 178), (236, 178)], None, 4)
    p.letra(160, 208, texto or "¿TOTAL?", 46, (210, 30, 30), 180)
    p.raya([(92, 256), (112, 238), (122, 260), (140, 236), (152, 258), (186, 246), (214, 250)], (40, 70, 170), 5)     # la firma


def tarjeta(p, texto):
    p.caja(18, 70, 302, 252, (40, 80, 170), 22)
    p.d.pieslice([170 * S, 74 * S, 420 * S, 330 * S], 170, 262, fill=(66, 112, 210))
    p.caja(18, 70, 302, 252, None, 22)
    p.caja(46, 122, 100, 164, (240, 205, 100), 8, 4)
    p.raya([(46, 143), (100, 143)], None, 3)
    p.raya([(73, 122), (73, 164)], None, 3)
    for g in range(4):
        for k in range(4):
            p.bola(46 + g * 60 + k * 11, 186, 54 + g * 60 + k * 11, 194, (255, 255, 255), 0)
    p.raya([(46, 220), (156, 220)], (190, 206, 240), 9)


def laptop(p, texto):
    p.caja(52, 46, 268, 214, (70, 74, 86), 14)
    p.caja(68, 62, 252, 200, (235, 244, 255), 4, 3)
    p.caja(68, 62, 252, 88, (240, 90, 60), 4, 0)
    p.letra(160, 76, "TIENDA", 20, (255, 255, 255))
    for k in range(3):
        p.caja(80 + k * 56, 100, 126 + k * 56, 146, ((250, 200, 60), (120, 190, 110), (120, 170, 240))[k], 6, 3)
        p.raya([(82 + k * 56, 160), (122 + k * 56, 160)], (150, 155, 165), 5)
    p.caja(112, 172, 208, 194, (60, 170, 90), 8, 3)
    p.forma([(52, 214), (268, 214), (306, 262), (14, 262)], (178, 182, 192))
    p.forma([(76, 224), (244, 224), (256, 242), (64, 242)], (95, 100, 112), 0)


def celular(p, texto):
    p.caja(84, 14, 236, 306, (28, 30, 38), 28)
    p.caja(98, 40, 222, 280, (120, 175, 245), 10, 0)
    p.caja(92, 88, 228, 168, (255, 255, 255), 14, 4)
    p.bola(102, 108, 140, 146, (235, 60, 50), 0)
    p.letra(121, 127, "!", 32, (255, 255, 255))
    p.raya([(150, 116), (214, 116)], (110, 115, 125), 6)
    p.raya([(150, 138), (198, 138)], (170, 175, 185), 6)
    if texto:
        p.letra(160, 214, texto, 40, (255, 255, 255), 112)
    p.bola(200, 24, 262, 86, (235, 60, 50), 6)                  # avisos pendientes
    p.letra(231, 54, "3", 40, (255, 255, 255))


def sobre(p, texto):
    p.caja(24, 74, 296, 256, (240, 224, 186), 10)
    p.raya([(28, 252), (128, 162)], None, 5)
    p.raya([(292, 252), (192, 162)], None, 5)
    p.forma([(28, 78), (292, 78), (160, 186)], (250, 238, 208))
    p.bola(134, 150, 186, 202, (200, 40, 40), 5)
    p.letra(160, 175, "$", 32, (255, 230, 220))


def llave(p, texto):
    oro, claro = (238, 188, 50), (255, 226, 130)
    p.caja(150, 142, 296, 172, oro, 6)
    for x, h in ((232, 40), (264, 52)):
        p.caja(x, 160, x + 22, 160 + h, oro, 4)
        p.caja(x + 5, 156, x + 17, 170, oro, 0, 0)
    p.bola(20, 86, 162, 228, oro)
    p.bola(58, 124, 124, 190, (0, 0, 0, 0), 6)
    p.arco(34, 100, 148, 214, 180, 260, claro, 9)
    p.raya([(168, 151), (286, 151)], claro, 5)


def candado(p, texto):
    p.arco(82, 14, 238, 190, 180, 360, None, 42)
    p.arco(88, 20, 232, 184, 180, 360, (190, 196, 208), 30)
    for x in (82, 196):
        p.caja(x, 100, x + 42, 160, (190, 196, 208), 0)
        p.caja(x + 6, 92, x + 36, 110, (190, 196, 208), 0, 0)
    p.caja(52, 136, 268, 300, (238, 180, 50), 22)
    p.raya([(74, 158), (246, 158)], (255, 222, 130), 8)
    p.bola(138, 184, 182, 228, (50, 40, 35), 0)
    p.forma([(152, 214), (168, 214), (178, 266), (142, 266)], (50, 40, 35), 0)


def etiqueta(p, texto):
    p.forma([(30, 160), (104, 74), (300, 74), (300, 246), (104, 246)], (255, 214, 70))
    p.bola(66, 142, 102, 178, (255, 255, 255), 5)
    if any(ch.isdigit() for ch in texto):
        p.letra(206, 114, "PRECIO", 34)
        p.letra(206, 178, texto, 62, (210, 30, 30), 180)
    else:
        p.letra(206, 160, texto or "OFERTA", 62, (210, 30, 30), 180)


def calendario(p, texto):
    """Con número: el que cuenta. Sin número: el mes con días tachados."""
    p.caja(40, 40, 280, 296, (255, 253, 245), 16)
    p.caja(40, 40, 280, 106, (210, 50, 50), 16)
    p.caja(43, 84, 277, 104, (210, 50, 50), 0, 0)
    for x in (92, 212):
        p.caja(x, 20, x + 16, 62, (190, 196, 208), 8, 4)
    n = "".join(ch for ch in texto if ch.isdigit())
    if n:
        p.letra(160, 82, texto.strip("0123456789 ").upper() or "SEMANA", 32, (255, 255, 255), 200)
        p.letra(160, 200, n, 140, (200, 40, 40), 210)
        return
    for f in range(4):
        for c in range(5):
            x, y = 58 + c * 42, 120 + f * 42
            p.caja(x, y, x + 34, y + 34, (236, 232, 220), 4, 2)
            if f * 5 + c < 13:
                p.raya([(x + 7, y + 7), (x + 27, y + 27)], (210, 30, 30), 5)
                p.raya([(x + 27, y + 7), (x + 7, y + 27)], (210, 30, 30), 5)


def calculadora(p, texto):
    p.caja(62, 14, 258, 306, (70, 80, 100), 22)
    p.caja(82, 34, 238, 96, (205, 236, 205), 8, 4)
    p.letra(160, 66, texto or "0", 46, None, 142)
    for f in range(4):
        for c in range(3):
            x, y = 84 + c * 54, 110 + f * 46
            p.caja(x, y, x + 44, y + 36, (240, 120, 60) if (f, c) == (3, 2) else (235, 235, 240), 8, 3)


def refrigerador(p, texto):
    p.caja(92, 288, 112, 306, (60, 64, 74), 2, 0)
    p.caja(208, 288, 228, 306, (60, 64, 74), 2, 0)
    p.caja(76, 12, 244, 294, (226, 233, 240), 18)
    p.raya([(80, 112), (240, 112)], None, 6)
    p.caja(90, 24, 104, 280, (247, 250, 253), 6, 0)
    p.caja(204, 56, 218, 100, (120, 128, 142), 6, 4)
    p.caja(204, 128, 218, 204, (120, 128, 142), 6, 4)
    p.caja(124, 142, 176, 192, (255, 226, 90), 2, 3)              # papelito con imán
    p.bola(144, 134, 156, 146, (220, 50, 50), 0)
    p.raya([(134, 160), (166, 160)], (150, 120, 40), 3)
    p.raya([(134, 174), (158, 174)], (150, 120, 40), 3)


def lavadora(p, texto):
    for x in (74, 226):
        p.caja(x, 288, x + 20, 304, (60, 64, 74), 2, 0)
    p.caja(52, 24, 268, 294, (232, 237, 243), 16)
    p.raya([(56, 84), (264, 84)], None, 5)
    p.caja(70, 40, 132, 70, (190, 210, 235), 4, 4)               # cajón del jabón
    p.bola(196, 36, 232, 72, (120, 128, 142), 4)
    p.raya([(214, 54), (224, 44)], (255, 255, 255), 4)
    p.bola(160, 48, 172, 60, (240, 80, 60), 0)
    p.bola(84, 104, 236, 256, (150, 158, 172))
    p.bola(102, 122, 218, 238, (110, 185, 235), 5)
    p.d.chord([105 * S, 125 * S, 215 * S, 235 * S], 5, 175, fill=(60, 130, 205))
    p.caja(126, 164, 162, 200, (225, 80, 90), 10, 3)              # ropa dando vueltas
    p.caja(158, 182, 194, 212, (250, 205, 80), 10, 3)
    for x, y, r in ((124, 146, 8), (150, 138, 6), (186, 156, 9)):
        p.bola(x - r, y - r, x + r, y + r, (235, 248, 255), 2)


def estufa(p, texto):
    for x in (74, 226):
        p.caja(x, 288, x + 20, 304, (60, 64, 74), 2, 0)
    p.caja(56, 20, 264, 70, (226, 233, 240), 8)                  # respaldo
    for x0, x1 in ((72, 142), (178, 248)):                       # parrillas y sus llamas
        for x in (x0 + 14, x0 + 34, x0 + 54):
            p.forma([(x - 8, 74), (x, 48), (x + 8, 74)], (70, 150, 240), 2)
        p.caja(x0, 70, x1, 80, (60, 64, 74), 2, 0)
    p.caja(46, 78, 274, 294, (232, 237, 243), 14)
    p.raya([(50, 126), (270, 126)], None, 5)
    for x in (72, 112, 152, 192, 232):                           # perillas
        p.bola(x - 5, 90, x + 21, 116, (60, 64, 74), 3)
        p.raya([(x + 8, 103), (x + 8, 94)], (255, 255, 255), 3)
    p.caja(78, 140, 242, 152, (120, 128, 142), 6, 4)             # jaladera del horno
    p.caja(76, 168, 244, 264, (70, 60, 66), 12, 5)
    p.caja(92, 184, 228, 250, (250, 165, 70), 8, 0)              # horno prendido
    p.raya([(92, 222), (228, 222)], (110, 70, 50), 4)


def colchon(p, texto):
    p.forma([(60, 112), (306, 112), (266, 206), (14, 206)], (250, 250, 255))
    p.caja(14, 200, 268, 270, (214, 222, 246), 14)
    p.forma([(266, 206), (306, 116), (306, 178), (266, 262)], (184, 196, 230))
    for y in (216, 252):
        p.raya([(22, y), (262, y)], (90, 120, 200), 5)
    for f, (y, x0, x1) in enumerate(((132, 78, 276), (156, 62, 266), (182, 46, 254))):       # botones del acolchado
        for k in range(5):
            x = x0 + (x1 - x0) * k / 4
            p.bola(x - 5, y - 4, x + 5, y + 4, (150, 164, 210), 0)
    p.caja(62, 82, 178, 138, (255, 232, 170), 26)                                             # almohada
    p.arco(76, 92, 164, 128, 200, 340, (226, 190, 110), 4)
    if texto:
        p.letra(140, 236, texto, 36, (210, 30, 30), 220)


def moto(p, texto):
    for x in (18, 206):
        p.bola(x, 184, x + 98, 282, (48, 50, 58), 6)
        p.bola(x + 24, 208, x + 74, 258, (200, 206, 216), 5)
        p.bola(x + 42, 226, x + 56, 240, (90, 94, 104), 0)
    p.raya([(255, 232), (222, 98), (196, 84)], None, 16)
    p.raya([(255, 232), (222, 98)], (190, 196, 208), 7)
    p.raya([(67, 232), (150, 236), (206, 160)], None, 18)
    p.caja(118, 182, 184, 242, (120, 126, 138), 10)
    for y in (196, 210, 224):
        p.raya([(128, y), (174, y)], (70, 74, 84), 4)
    p.forma([(128, 128), (214, 118), (228, 156), (186, 184), (128, 176)], (214, 44, 44))
    p.raya([(146, 140), (204, 132)], (250, 140, 130), 6)
    p.forma([(40, 138), (136, 132), (134, 164), (64, 168)], (45, 42, 48))
    p.forma([(30, 160), (66, 150), (112, 176), (100, 190), (52, 186)], (214, 44, 44))
    p.bola(218, 102, 262, 146, (255, 238, 150), 6)
    p.raya([(172, 88), (212, 92)], (40, 42, 50), 14)


def puerta(p, texto):
    p.caja(66, 10, 254, 306, (110, 70, 44), 6)
    p.caja(82, 26, 238, 306, (252, 226, 160), 0, 4)              # luz del otro lado
    p.forma([(82, 26), (200, 48), (200, 304), (82, 304)], (182, 116, 70))
    p.forma([(98, 54), (184, 68), (184, 154), (98, 152)], (156, 94, 54), 4)
    p.forma([(98, 176), (184, 178), (184, 282), (98, 284)], (156, 94, 54), 4)
    p.bola(174, 156, 194, 176, (245, 205, 80), 4)


def monton_recibos(p, texto):
    for k in range(11):
        dx = 12 * math.sin(k * 1.9)
        y = 276 - k * 21
        p.forma([(48 + dx, y), (92 + dx, y - 20), (284 + dx, y - 20), (244 + dx, y)], ((255, 253, 245), (246, 240, 224), (255, 246, 200))[k % 3], 4)
    y = 276 - 10 * 21
    dx = 12 * math.sin(19)
    p.raya([(104 + dx, y - 12), (196 + dx, y - 12)], (170, 170, 180), 4)
    p.raya([(94 + dx, y - 5), (160 + dx, y - 5)], (210, 30, 30), 4)


def monton_monedas(p, texto):
    for x, n in ((18, 6), (118, 11), (218, 8)):
        for k in range(n):
            y = 268 - k * 21
            p.bola(x, y, x + 86, y + 36, (232, 176, 36), 5, (130, 90, 10))
        p.bola(x, 268 - n * 21 + 13, x + 86, 268 - n * 21 + 49, (255, 214, 80), 5, (130, 90, 10))
        p.letra(x + 43, 268 - n * 21 + 31, "$", 24, (130, 90, 10))


def monton_cajas(p, texto):
    for x, y in ((14, 200), (112, 204), (208, 200), (62, 106), (160, 110), (112, 14)):
        p.caja(x, y, x + 96, y + 92, (204, 156, 102), 4)
        p.caja(x + 38, y + 3, x + 58, y + 89, (236, 204, 150), 0, 0)
        p.raya([(x + 10, y + 74), (x + 28, y + 74)], (120, 80, 45), 4)


def pezuna(p, texto):
    _billete(p, 112, 60, 196, 100)
    p.raya([(8, 268), (96, 176)], None, 64)
    p.raya([(8, 268), (96, 176)], (226, 122, 84), 52)
    p.bola(74, 100, 166, 196, (226, 122, 84), 6)
    p.forma([(118, 104), (164, 122), (160, 166), (112, 160)], (110, 58, 40), 5)       # la pezuña aprieta el billete
    p.raya([(140, 114), (136, 160)], None, 4)


def _liso(pts, vueltas=3):
    """Redondea las esquinas de una forma cerrada."""
    for _ in range(vueltas):
        pts = [(a[0] * u + b[0] * (1 - u), a[1] * u + b[1] * (1 - u)) for a, b in zip(pts, pts[1:] + pts[:1]) for u in (0.75, 0.25)]
    return pts


def chancla(p, texto):
    p.forma(_liso([(110, 40), (150, 18), (196, 26), (222, 66), (222, 130), (208, 190), (212, 250), (190, 292), (150, 300), (118, 280), (108, 226), (114, 170), (98, 100)]), (214, 60, 120), 7)
    p.forma(_liso([(122, 52), (152, 34), (188, 40), (206, 72), (206, 128), (194, 188), (196, 246), (180, 276), (152, 284), (130, 268), (124, 226), (130, 170), (114, 102)]), (250, 130, 180), 0)
    if texto:                                         # gastada: hoyos y un parche
        p.bola(134, 204, 172, 240, (120, 60, 80), 4)
        p.bola(158, 118, 184, 144, (120, 60, 80), 4)
        p.caja(142, 250, 190, 272, (250, 236, 190), 4, 4)
    p.raya([(160, 66), (102, 150)], None, 26)
    p.raya([(160, 66), (218, 150)], None, 26)
    p.raya([(160, 66), (102, 150)], (70, 150, 230), 15)
    p.raya([(160, 66), (218, 150)], (70, 150, 230), 15)
    p.bola(146, 52, 174, 80, (255, 226, 90), 4)


DIBUJOS = {f.__name__: f for f in (chancla, billetes, calculadora, calendario, monedas, recibo, tarjeta, laptop, celular, sobre, llave, candado, etiqueta, refrigerador, lavadora, estufa,
                                   colchon, moto, puerta, monton_recibos, monton_monedas, monton_cajas, pezuna)}


def _sello(texto, fuente):
    im = Image.new("RGBA", (L * S, L * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f, c = fuente(56 * S), (30, 130, 60)
    w = d.textlength(texto, font=f) / 2 + 14 * S
    d.rounded_rectangle([L * S / 2 - w, 116 * S, L * S / 2 + w, 190 * S], radius=10 * S, fill=(255, 253, 245, 235), outline=c, width=7 * S)
    d.text((L * S / 2, 154 * S), texto, font=f, fill=c, anchor="mm")
    return im.rotate(14, resample=Image.BICUBIC)


@functools.lru_cache(maxsize=80)
def dibujar(cosa, texto, tam, tinta, fuente, sello=""):
    p = _Lapiz(tinta, fuente)
    DIBUJOS[cosa](p, texto)
    if sello:                                        # sello de goma, ladeado
        p.im.alpha_composite(_sello(sello, fuente))
    return p.im.resize((tam, tam), Image.LANCZOS)
