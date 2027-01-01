import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import NOME, __version__, aggiornamenti, chiavetta, engine, rekordbox


class Finestra(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{NOME} {__version__}")
        self.geometry("680x560")
        self.minsize(520, 400)
        self.libreria = None
        self.coda = queue.Queue()
        self.progresso = None
        self.occupato = False
        self.ferma = threading.Event()
        self.protocol("WM_DELETE_WINDOW", self.chiudi)

        alto = ttk.Frame(self, padding=(14, 14, 14, 6))
        alto.pack(fill="x")
        ttk.Label(alto, text="Chiavetta Engine:").pack(side="left")
        self.scelta = ttk.Combobox(alto, state="readonly")
        self.scelta.pack(side="left", fill="x", expand=True, padx=8)
        self.scelta.bind("<<ComboboxSelected>>", lambda e: self.apri(self.scelta.get()))
        self.b_aggiorna = ttk.Button(alto, text="Rileggi", command=self.aggiorna)
        self.b_aggiorna.pack(side="left")
        self.b_sfoglia = ttk.Button(alto, text="Scegli…", command=self.sfoglia)
        self.b_sfoglia.pack(side="left", padx=(6, 0))

        # il basso va messo prima del centro: resta visibile anche a finestra piccola
        basso = ttk.Frame(self, padding=(14, 6, 14, 14))
        basso.pack(side="bottom", fill="x")
        self.b_rendi = ttk.Button(basso, text="Rendi compatibile", command=self.rendi,
                                  state="disabled")
        self.b_rendi.pack(side="right", anchor="s")
        self.b_nuova = ttk.Button(basso, text="Aggiornamenti", command=self.cerca_versione)
        self.b_nuova.pack(side="right", anchor="s")
        self.b_xml = ttk.Button(basso, text="Solo XML…", command=self.esporta_xml,
                                state="disabled")
        self.b_xml.pack(side="right", anchor="s", padx=6)
        self.stato = ttk.Label(basso, wraplength=300, justify="left")
        self.stato.pack(side="left", fill="x", expand=True)

        scelte = ttk.Frame(self, padding=(14, 0))
        scelte.pack(side="bottom", fill="x")
        self.barra = ttk.Progressbar(scelte)
        self.barra.pack(side="bottom", fill="x", pady=(6, 0))
        self.onde = tk.BooleanVar(value=True)
        ttk.Checkbutton(scelte, text="Crea anche le forme d'onda (la prima volta ci mette di più)",
                        variable=self.onde).pack(side="top", anchor="w", pady=(0, 4))
        ttk.Label(scelte, text="Sposta griglie e cue degli MP3 di").pack(side="left")
        self.mp3 = ttk.Spinbox(scelte, from_=-100, to=100, width=5, justify="right")
        self.mp3.set("0")
        self.mp3.pack(side="left", padx=4)
        ttk.Label(scelte, text="ms (0 se sono già giusti)").pack(side="left")

        centro = ttk.Frame(self, padding=(14, 4))
        centro.pack(fill="both", expand=True)
        self.albero = ttk.Treeview(centro, columns=("n",), selectmode="browse")
        self.albero.heading("#0", text="Brani e playlist", anchor="w")
        self.albero.heading("n", text="Brani")
        self.albero.column("n", width=80, anchor="e", stretch=False)
        self.albero.bind("<<TreeviewOpen>>", lambda e: self._riempi())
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
        self.progresso = None
        self.stato["text"] = messaggio
        for b in (self.b_aggiorna, self.b_sfoglia, self.b_rendi, self.b_xml, self.b_nuova):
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
            self.barra["value"] = 0
            self.b_rendi["text"] = "Rendi compatibile"
            self.occupato = False
            self.b_aggiorna["state"] = self.b_sfoglia["state"] = self.b_nuova["state"] = "normal"
            self.scelta["state"] = "readonly"
            if isinstance(errore, chiavetta.DaConfermare):
                self.stato["text"] = riassunto(self.libreria)
                if messagebox.askyesno(NOME, str(errore), parent=self):
                    self.rendi(sostituisci=True)
            elif isinstance(errore, chiavetta.Annullato):
                self.stato["text"] = str(errore)
            elif errore:
                self.stato["text"] = "Operazione non riuscita."
                messagebox.showerror(NOME, str(errore), parent=self)
            else:
                dopo(esito)
            pronta = "normal" if self.libreria and not self.occupato else "disabled"
            self.b_xml["state"] = pronta
            if not self.occupato:       # altrimenti è «Annulla» e resta attivo
                self.b_rendi["state"] = pronta
        if self.progresso and self.occupato:
            fatti, totale = self.progresso
            self.barra.configure(maximum=totale, value=fatti)
            self.stato["text"] = f"Fatti {fatti} brani di {totale}…"
        self.after(100, self._controlla)

    def chiudi(self):
        """Non chiude mentre si sta scrivendo: prima si interrompe."""
        if self.occupato and self.progresso:
            self.ferma.set()
            self.after(200, self.chiudi)
        else:
            self.destroy()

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
                                      "Rileggi, oppure premi Scegli…")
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
        self.albero.insert("", "end", iid="tutti", text="Tutti i brani", values=(len(lib.brani),))
        self.albero.insert("tutti", "end", iid="attesa")
        aggiungi("", lib.playlist)
        if not lib.playlist:
            self.albero.item("tutti", open=True)
            self._riempi()
        self.stato["text"] = riassunto(lib)

    def _riempi(self):
        """I titoli si mettono solo quando si apre «Tutti i brani»: possono essere migliaia."""
        if not self.albero.exists("attesa") or not self.albero.item("tutti", "open"):
            return
        self.albero.delete("attesa")
        for b in sorted(self.libreria.brani.values(), key=lambda b: (b.artista.lower(), b.titolo.lower())):
            nome = f"{b.artista} - {b.titolo}" if b.artista else b.titolo
            self.albero.insert("tutti", "end", text=nome + ("" if b.esiste else "  (file non trovato)"))

    def cerca_versione(self):
        prima = self.stato["text"]

        def dopo(nuova):
            self.stato["text"] = prima
            if nuova is None:
                messagebox.showinfo(NOME, f"Hai già l'ultima versione ({__version__}).", parent=self)
            elif messagebox.askyesno(NOME, (
                    f"C'è la versione {nuova[0]} (tu hai la {__version__}).\n\nVuoi scaricarla? "
                    "Poi chiudi il programma e sostituiscilo con quello nuovo."), parent=self):
                webbrowser.open(nuova[1])
        self._in_sottofondo(aggiornamenti.cerca, dopo, "Cerco aggiornamenti…")

    def rendi(self, sostituisci=False):
        if self.occupato:           # durante la scrittura il pulsante diventa «Annulla»
            self.ferma.set()
            self.b_rendi["state"] = "disabled"
            return
        lib = self.libreria
        try:
            mp3 = int(self.mp3.get() or 0)
        except ValueError:
            messagebox.showerror(NOME, "La correzione degli MP3 deve essere un numero intero.",
                                 parent=self)
            return
        con_onde = self.onde.get()
        self.ferma.clear()

        def avanza(fatti, totale):
            self.progresso = fatti, totale

        def dopo(esito):
            quanti, note = esito.brani, ""
            if esito.onde_ridotte:
                note += (f"{esito.onde_ridotte} brani non si riescono a decodificare: hanno la "
                         "forma d'onda ridotta di Engine.\n\n")
            if esito.senza_onda:
                note += f"{esito.senza_onda} brani sono rimasti senza forma d'onda.\n\n"
            self.stato["text"] = f"Chiavetta pronta: {quanti} brani. " + riassunto(lib)
            messagebox.showinfo(NOME, (
                f"Fatto: {quanti} brani ora si vedono anche da rekordbox.\n\n" + note +
                "Espelli la chiavetta prima di scollegarla.\n\n"
                "Versione di prova: controllala bene prima di usarla in serata."), parent=self)
        self._in_sottofondo(lambda: chiavetta.rendi_compatibile(
            lib, sostituisci, mp3, avanza, self.ferma, con_onde), dopo, "Scrivo la parte Pioneer…")
        self.b_rendi.configure(text="Annulla", state="normal")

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
    if not lib.playlist:
        righe[0] = (f"{len(lib.brani)} brani. Su questa chiavetta non ci sono playlist: "
                    "in rekordbox li trovi in Tutti i brani.")
    if lib.mancanti:
        righe.append(f"Attenzione: {len(lib.mancanti)} file non trovati sulla chiavetta.")
    if lib.streaming:
        righe.append(f"{lib.streaming} brani in streaming esclusi.")
    if lib.voci_perse:
        righe.append(f"{lib.voci_perse} voci di playlist senza brano, saltate.")
    if lib.illeggibili:
        righe.append(f"{lib.illeggibili} brani con griglia o cue illeggibili.")
    return " ".join(righe)
