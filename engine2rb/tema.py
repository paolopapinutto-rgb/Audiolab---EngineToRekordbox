"""Interfaccia nera con verde (Engine) e blu (rekordbox)."""
import sys
import tkinter as tk
from tkinter import font, ttk

NERO, PANNELLO, TESTO, GRIGIO, VERDE, BLU = "#0b0d11", "#12151a", "#e9edf3", "#8b96a5", "#35d67c", "#2f86ff"
BORDO, SPENTO, SCELTO, PLAYLIST = "#2c3440", "#596474", "#163a6b", "#6fabff"
# sul Mac i punti sono più piccoli
PIU = 3 if sys.platform == "darwin" else 0


def applica(finestra, cartella):
    """Imposta lo stile; ritorna le immagini, da tenere in vita, e il nome del carattere."""
    im = {f.stem: tk.PhotoImage(master=finestra, file=f) for f in cartella.glob("*.png")}
    nome = font.nametofont("TkDefaultFont", root=finestra).actual("family")

    def f(punti, *stile):
        return (nome, punti + PIU, *stile)
    finestra.configure(bg=NERO)
    s = ttk.Style(finestra)
    s.theme_use("clam")
    s.configure(".", background=NERO, foreground=TESTO, font=f(10), borderwidth=0, focuscolor=BLU)
    s.configure("Grigio.TLabel", foreground=GRIGIO)

    def pulsante(stile, img, colore, spazio, peso, classe="Button"):
        fondo = f"{stile}.fondo"
        s.element_create(fondo, "image", im[img], ("disabled", im.get(f"{img}_spento", im[img])),
                         ("active", im[f"{img}_sopra"]), ("focus", im[f"{img}_sopra"]), border=10, sticky="nsew")
        s.layout(stile, [(fondo, {"sticky": "nsew", "children": [(f"{classe}.padding", {
            "sticky": "nsew", "children": [(f"{classe}.label", {"sticky": "nsew"})]})]})])
        s.configure(stile, foreground=colore, background=NERO, padding=(14, spazio), font=f(10, *peso), anchor="center")
        s.map(stile, background=[("active", NERO)], foreground=[("disabled", SPENTO)])
    pulsante("TButton", "normale", TESTO, 2, ())
    pulsante("TMenubutton", "normale", TESTO, 2, (), "Menubutton")
    pulsante("Primo.TButton", "primo", "#ffffff", 5, ("bold",))
    pulsante("Annulla.TButton", "annulla", VERDE, 5, ("bold",))

    s.element_create("Spunta.segno", "image", im["spunta_no"], ("selected", im["spunta_si"]), sticky="w")
    s.layout("TCheckbutton", [("Spunta.segno", {"side": "left"}), ("Checkbutton.label", {"side": "left"})])
    s.map("TCheckbutton", background=[("active", NERO)])

    s.configure("Treeview", background=PANNELLO, fieldbackground=PANNELLO, foreground="#c3cad4",
                rowheight=font.Font(finestra, f(10)).metrics("linespace") + 9,
                bordercolor="#232a33", lightcolor=PANNELLO, darkcolor=PANNELLO)
    s.map("Treeview", background=[("selected", SCELTO)], foreground=[("selected", "#ffffff")])
    s.configure("Treeview.Heading", background="#181c23", foreground=GRIGIO, font=f(9), relief="flat", padding=(8, 6))
    s.map("Treeview.Heading", background=[("active", "#181c23")])

    s.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    s.configure("Vertical.TScrollbar", background=BORDO, troughcolor=PANNELLO, bordercolor=PANNELLO,
                lightcolor=BORDO, darkcolor=BORDO, gripcount=0, width=11)
    s.map("Vertical.TScrollbar", background=[("disabled", PANNELLO), ("active", "#4a5566")],
          lightcolor=[("disabled", PANNELLO)], darkcolor=[("disabled", PANNELLO)])

    s.configure("TCombobox", fieldbackground=PANNELLO, background=PANNELLO, foreground=TESTO, arrowcolor=GRIGIO,
                bordercolor=BORDO, lightcolor=PANNELLO, darkcolor=PANNELLO, arrowsize=14, padding=(8, 6))
    s.map("TCombobox", fieldbackground=[("readonly", PANNELLO), ("disabled", PANNELLO)],
          foreground=[("disabled", SPENTO)], background=[("active", "#232a33")], bordercolor=[("focus", BLU)],
          selectbackground=[("!disabled", PANNELLO), ("disabled", PANNELLO)],
          selectforeground=[("disabled", SPENTO), ("!disabled", TESTO)])
    for voce, v in (("background", PANNELLO), ("foreground", TESTO), ("selectBackground", SCELTO),
                    ("selectForeground", "#ffffff"), ("borderWidth", 0)):
        finestra.option_add(f"*TCombobox*Listbox.{voce}", v)
    return im, f


def menu(m, f):
    if sys.platform != "darwin":        # sul Mac il menu è quello del sistema
        m.configure(bg="#181c23", fg=TESTO, activebackground=SCELTO, activeforeground="#ffffff",
                    disabledforeground=SPENTO, bd=1, relief="flat", activeborderwidth=4, font=f(10))


def barra_titolo_scura(finestra):
    if sys.platform != "win32":
        return
    try:
        import ctypes
        finestra.update_idletasks()
        h = ctypes.windll.user32.GetParent(finestra.winfo_id())
        si = ctypes.c_int(1)
        for attributo in (20, 19):      # 19 sulle prime versioni di Windows 10
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(h, attributo, ctypes.byref(si), 4) == 0:
                break
    except (OSError, AttributeError):
        pass


class Avanzamento(tk.Canvas):
    """Barra sottile che passa dal verde al blu."""
    def __init__(self, padre):
        super().__init__(padre, height=6, bg="#1a1f27", highlightthickness=0, bd=0)
        self.parte = 0
        self.bind("<Configure>", lambda e: self._disegna())

    def imposta(self, fatti, totale=1):
        self.parte = min(fatti / max(totale, 1), 1)
        self._disegna()

    def _disegna(self):
        self.delete("all")
        w = self.winfo_width()
        fine = round(w * self.parte)
        estremi = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (VERDE, BLU)]
        for x in range(0, fine, 4):
            p = min(1, max(0, (x / w - .3) / .4))
            colore = "#%02x%02x%02x" % tuple(round(a + (b - a) * p) for a, b in zip(*estremi))
            self.create_rectangle(x, 0, min(x + 4, fine), 6, fill=colore, width=0)
