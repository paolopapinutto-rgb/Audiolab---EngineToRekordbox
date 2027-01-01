"""Schermate per le istruzioni, con una libreria inventata: xvfb-run python risorse/schermate.py"""
import subprocess
import sys
import types
from pathlib import Path

QUI = Path(__file__).parent
sys.path.insert(0, str(QUI.parent))
try:
    import numpy  # noqa: F401
except ImportError:
    sys.modules["engine2rb.onde"] = types.ModuleType("engine2rb.onde")
from engine2rb import engine, finestra

TITOLI = [("Nora Vale", "Notte al porto"), ("Delta Nove", "Linea gialla"), ("I Cursori", "Cassa dritta"),
          ("Marea", "Sale e vento"), ("Otto Bit", "Gettone"), ("Nora Vale", "Ultimo tram"),
          ("Lido Sud", "Estate lunga"), ("Delta Nove", "Fuori orario")]
brani = {i: engine.Brano(i, Path(f"/F/{i}.wav"), True, t, a) for i, (a, t) in enumerate(TITOLI, 1)}
serata = engine.Playlist(1, "Serata", [], [engine.Playlist(2, "Apertura", [1, 2, 4]), engine.Playlist(3, "Chiusura", [6, 7])])
lib = engine.Libreria(Path("F:/Engine Library"), "3.0.2", brani, [serata, engine.Playlist(4, "Nuovi", [3, 5, 8])])
engine.chiavette = lambda: []
f = finestra.Finestra()
finestra.ttk.Style(f).theme_use("clam")
f.geometry("680x500+20+20")


def scatta(nome, menu=False):
    f.update()
    w, h, x, y = f.winfo_width(), f.winfo_height(), f.winfo_rootx(), f.winfo_rooty()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage", str(QUI / nome)], check=True)


def pronta():
    f.scelta["values"] = ["F:\\"]
    f.scelta.set("F:\\")
    f._mostra(lib)
    f.albero.item("tutti", open=True)
    f._riempi()
    f.b_rendi["state"] = "normal"
    scatta("schermata_pronta.png")
    f._prepara_menu()
    f.after(300, lambda: (scatta("schermata_menu.png"), f.menu.unpost(), fine()))
    f.menu.post(f.b_altro.winfo_rootx(), f.b_altro.winfo_rooty() - f.menu.winfo_reqheight())


def fine():
    f.albero.item("tutti", open=False)
    f.barra.configure(maximum=8, value=5)
    f.stato["text"] = "Fatti 5 brani di 8…"
    f.b_rendi["text"] = "Annulla"
    f.destroy()


f.after(900, pronta)
f.mainloop()
