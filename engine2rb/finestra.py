import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import NOME, __version__, chiavetta, engine, rekordbox


class Finestra(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{NOME} {__version__}")
        self.geometry("680x560")
        self.minsize(520, 400)
        self.libreria = None
        self.coda = queue.Queue()
        self.occupato = False

        alto = ttk.Frame(self, padding=(14, 14, 14, 6))
        alto.pack(fill="x")
        ttk.Label(alto, text="Chiavetta Engine:").pack(side="left")
        self.scelta = ttk.Combobox(alto, state="readonly")
        self.scelta.pack(side="left", fill="x", expand=True, padx=8)
        self.scelta.bind("<<ComboboxSelected>>", lambda e: self.apri(self.scelta.get()))
        self.b_aggiorna = ttk.Button(alto, text="Aggiorna", command=self.aggiorna)
        self.b_aggiorna.pack(side="left")
        self.b_sfoglia = ttk.Button(alto, text="Scegli…", command=self.sfoglia)
        self.b_sfoglia.pack(side="left", padx=(6, 0))

        # il basso va messo prima del centro: resta visibile anche a finestra piccola
        basso = ttk.Frame(self, padding=(14, 6, 14, 14))
        basso.pack(side="bottom", fill="x")
        self.b_rendi = ttk.Button(basso, text="Rendi compatibile", command=self.rendi,
                                  state="disabled")
        self.b_rendi.pack(side="right", anchor="s")
        self.b_xml = ttk.Button(basso, text="Solo XML…", command=self.esporta_xml,
                                state="disabled")
        self.b_xml.pack(side="right", anchor="s", padx=6)
        self.stato = ttk.Label(basso, wraplength=380, justify="left")
        self.stato.pack(side="left", fill="x", expand=True)

        centro = ttk.Frame(self, padding=(14, 4))
        centro.pack(fill="both", expand=True)
        self.albero = ttk.Treeview(centro, columns=("n",), selectmode="browse")
        self.albero.heading("#0", text="Playlist", anchor="w")
        self.albero.heading("n", text="Brani")
        self.albero.column("n", width=80, anchor="e", stretch=False)
        barra = ttk.Scrollbar(centro, command=self.albero.yview)
        self.albero.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.albero.pack(side="left", fill="both", expand=True)

        self.after(100, self._controlla)
        self.after(150, self.aggiorna)

    def _in_sottofondo(self, lavoro, dopo, messaggio):
        if self.occupato:
            return
        self.occupato = True
        self.stato["text"] = messaggio
        for b in (self.b_aggiorna, self.b_sfoglia, self.b_rendi, self.b_xml):
            b["state"] = "disabled"
        self.scelta["state"] = "disabled"

        def giro():
            try:
                self.coda.put((dopo, lavoro(), None))
            except Exception as e:
                self.coda.put((dopo, None, e))
        threading.Thread(target=giro, daemon=True).start()

    def _controlla(self):
        try:
            dopo, esito, errore = self.coda.get_nowait()
        except queue.Empty:
            pass
        else:
            self.occupato = False
            self.b_aggiorna["state"] = self.b_sfoglia["state"] = "normal"
            self.scelta["state"] = "readonly"
            if isinstance(errore, chiavetta.DaConfermare):
                self.stato["text"] = riassunto(self.libreria)
                if messagebox.askyesno(NOME, str(errore), parent=self):
                    self.rendi(sostituisci=True)
            elif errore:
                self.stato["text"] = "Operazione non riuscita."
                messagebox.showerror(NOME, str(errore), parent=self)
            else:
                dopo(esito)
            pronta = "normal" if self.libreria and not self.occupato else "disabled"
            self.b_rendi["state"] = self.b_xml["state"] = pronta
        self.after(100, self._controlla)

    def aggiorna(self):
        def dopo(trovate):
            self.scelta["values"] = [str(t) for t in trovate]
            if trovate:
                self.scelta.set(str(trovate[0]))
                self.apri(str(trovate[0]))
            else:
                self.scelta.set("")
                self._mostra(None)
                self.stato["text"] = ("Nessuna chiavetta Engine trovata. Collegala e premi "
                                      "Aggiorna, oppure premi Scegli…")
        self._in_sottofondo(engine.chiavette, dopo, "Cerco le chiavette…")

    def sfoglia(self):
        d = filedialog.askdirectory(parent=self, title="Scegli la chiavetta Engine")
        if d:
            self.scelta.set(d)
            self.apri(d)

    def apri(self, percorso):
        self._mostra(None)
        self._in_sottofondo(lambda: engine.leggi(percorso), self._mostra, "Leggo la chiavetta…")

    def _mostra(self, lib):
        self.libreria = lib
        self.albero.delete(*self.albero.get_children())
        if lib is None:
            return

        def aggiungi(padre, nodi):
            for n in nodi:
                i = self.albero.insert(padre, "end", text=n.nome, values=(len(n.brani),), open=True)
                aggiungi(i, n.figli)
        aggiungi("", lib.playlist)
        self.stato["text"] = riassunto(lib)

    def rendi(self, sostituisci=False):
        lib = self.libreria

        def dopo(quanti):
            self.stato["text"] = f"Chiavetta pronta: {quanti} brani. " + riassunto(lib)
            messagebox.showinfo(NOME, (
                f"Fatto: {quanti} brani ora si vedono anche da rekordbox.\n\n"
                "Espelli la chiavetta prima di scollegarla.\n\n"
                "Versione di prova: controllala bene prima di usarla in serata."), parent=self)
        self._in_sottofondo(lambda: chiavetta.rendi_compatibile(lib, sostituisci), dopo,
                            "Scrivo la parte Pioneer…")

    def esporta_xml(self):
        lib = self.libreria
        f = filedialog.asksaveasfilename(
            parent=self, title="Salva l'XML per rekordbox", defaultextension=".xml",
            initialfile="rekordbox_da_engine.xml", filetypes=[("XML di rekordbox", "*.xml")])
        if not f:
            return

        def dopo(_):
            self.stato["text"] = f"Creato {Path(f).name}. " + riassunto(lib)
            messagebox.showinfo(NOME, (
                f"XML creato:\n{f}\n\nOra in rekordbox:\n"
                "1. Preferenze → Avanzate → Database → rekordbox xml: scegli questo file\n"
                "2. Preferenze → Visualizza → Layout: attiva «rekordbox xml»\n"
                "3. Nella colonna a sinistra apri «rekordbox xml», clic destro sulle "
                "playlist → Importa playlist\n\n"
                "Lascia collegata la chiavetta: i brani vengono letti da lì."), parent=self)
        self._in_sottofondo(lambda: rekordbox.salva(lib, f), dopo, "Scrivo l'XML…")


def riassunto(lib):
    righe = [f"{len(lib.brani)} brani, {len(list(lib.tutte()))} playlist."]
    if lib.mancanti:
        righe.append(f"Attenzione: {len(lib.mancanti)} file non trovati sulla chiavetta.")
    if lib.streaming:
        righe.append(f"{lib.streaming} brani in streaming esclusi.")
    if lib.voci_perse:
        righe.append(f"{lib.voci_perse} voci di playlist senza brano, saltate.")
    return " ".join(righe)
