"""Disegna l'icona e la salva in tutti i formati: python risorse/disegna_icona.py (serve rsvg-convert)."""
import io
import subprocess
from pathlib import Path

from PIL import Image

QUI = Path(__file__).parent
VERDE, BLU = "#35d67c", "#2f86ff"


def svg(piccola=False):
    # sotto i 48 pixel: chiavetta più grande e poche barre spesse
    alte = [200, 360, 360, 200] if piccola else [60, 120, 210, 110, 250, 160, 300, 360, 300, 160, 250, 110, 210, 120, 60]
    passo, largo = (88, 50) if piccola else (57, 32)
    x0 = 512 - passo * (len(alte) - 1) / 2
    barre = {"fuori": "", "dentro": ""}
    for i, h in enumerate(alte):
        x = x0 + i * passo
        r = (f'<rect x="{x - largo / 2}" y="{600 - h / 2}" width="{largo}" height="{h}" rx="{largo / 2}" ')
        barre["fuori"] += r + f'fill="url(#due)"/>'
        barre["dentro"] += r + 'fill="#fff"/>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">
<defs>
<linearGradient id="fondo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a2e37"/><stop offset="1" stop-color="#0d0f13"/></linearGradient>
<linearGradient id="due" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1024" y2="0"><stop offset=".5" stop-color="{VERDE}"/><stop offset=".5" stop-color="{BLU}"/></linearGradient>
<clipPath id="corpo"><rect x="312" y="356" width="400" height="530" rx="76"/></clipPath>
</defs>
<rect x="32" y="32" width="960" height="960" rx="216" fill="url(#fondo)"/>
<g transform="{'translate(512 512) scale(1.2) translate(-512 -520)' if piccola else 'scale(1)'}">
<path d="M392 380V190a28 28 0 0 1 28-28h184a28 28 0 0 1 28 28v190z" fill="#dfe4ec"/>
<rect x="446" y="228" width="44" height="60" rx="8" fill="#2a2e37"/><rect x="534" y="228" width="44" height="60" rx="8" fill="#2a2e37"/>
{barre["fuori"]}
<g clip-path="url(#corpo)"><rect x="312" y="356" width="200" height="530" fill="{VERDE}"/><rect x="512" y="356" width="200" height="530" fill="{BLU}"/>{barre["dentro"]}</g>
</g></svg>'''


def png(lato):
    p = subprocess.run(["rsvg-convert", "-w", str(lato), "-h", str(lato)], input=svg(lato < 48).encode(),
                       stdout=subprocess.PIPE, check=True)
    return Image.open(io.BytesIO(p.stdout)).convert("RGBA")


if __name__ == "__main__":
    (QUI / "icona.svg").write_text(svg(), "utf-8")
    grande = png(1024)
    grande.save(QUI / "icona.icns", append_images=[png(n) for n in (16, 32, 64, 128, 256, 512)])
    png(256).save(QUI / "icona.png")
    lati = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    png(256).save(QUI / "icona.ico", sizes=[(n, n) for n in lati], append_images=[png(n) for n in lati[:-1]])
