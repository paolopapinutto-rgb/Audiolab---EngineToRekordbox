"""Disegna pulsanti e spunte dell'interfaccia nera: python risorse/disegna_tema.py"""
from pathlib import Path

from PIL import Image, ImageDraw

QUI = Path(__file__).parent / "tema"
NERO = "#0b0d11"


def rettangolo(nome, fondo, bordo=None, largo=30, alto=34, raggio=8):
    k = 4
    i = Image.new("RGB", (largo * k, alto * k), NERO)
    ImageDraw.Draw(i).rounded_rectangle((0, 0, largo * k - 1, alto * k - 1), raggio * k, fondo, bordo, k if bordo else 0)
    i.resize((largo, alto), Image.LANCZOS).save(QUI / f"{nome}.png")


def spunta(nome, attiva):
    k = 4
    i = Image.new("RGB", (26 * k, 18 * k), NERO)
    d = ImageDraw.Draw(i)
    d.rounded_rectangle((0, 0, 18 * k - 1, 18 * k - 1), 5 * k, "#35d67c" if attiva else "#12151a",
                        "#35d67c" if attiva else "#4a5566", k)
    if attiva:
        d.line([(4.5 * k, 9.5 * k), (7.8 * k, 12.8 * k), (13.5 * k, 5.8 * k)], NERO, int(2.3 * k), "curve")
    i.resize((26, 18), Image.LANCZOS).save(QUI / f"{nome}.png")


rettangolo("normale", "#1a1f27", "#2c3440")
rettangolo("normale_sopra", "#262e3a", "#4a5566")
rettangolo("normale_spento", "#12151a", "#1f252e")
rettangolo("primo", "#2f86ff", alto=40, raggio=9)
rettangolo("primo_sopra", "#56a0ff", alto=40, raggio=9)
rettangolo("primo_spento", "#1b2f4d", alto=40, raggio=9)
rettangolo("annulla", "#1a1f27", "#35d67c", alto=40, raggio=9)
rettangolo("annulla_sopra", "#1d3a2b", "#35d67c", alto=40, raggio=9)
spunta("spunta_si", True)
spunta("spunta_no", False)
Image.open(QUI.parent / "icona.png").resize((46, 46), Image.LANCZOS).save(QUI / "icona.png")
