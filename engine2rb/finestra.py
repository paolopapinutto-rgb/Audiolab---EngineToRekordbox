import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import NOME, __version__, aggiornamenti, chiavetta, engine, rekordbox, tema


def risorsa(nome):
    """File incluso nell'app, sia compilata sia avviata dai sorgenti."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent.parent)) / "risorse" / nome


class Finestra(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{NOME} {__version__}")
        self.icona = tk.PhotoImage(file=risorsa("icona.png"))
        if sys.platform != "darwin":        # sul Mac l'icona è già quella dell'app
            self.iconphoto(True, self.icona)
        self.geometry("740x640")
        self.minsize(600, 460)
        self.immagini, f = tema.applica(self, risorsa("tema"))
        self.libreria = None
        self.coda = queue.Queue()
        self.progresso = None
        self.occupato = False
        self.mp3 = 0                # correzione degli MP3 in millisecondi
        self.ferma = threading.Event()
        self.protocol("WM_DELETE_WINDOW", self.chiudi)

        testa = ttk.Frame(self, padding=(18, 16, 18, 10))
        testa.pack(fill="x")
        ttk.Label(testa, image=self.immagini["icona"]).pack(side="left")
        nome = ttk.Frame(testa, padding=(12, 0))
        nome.pack(side="left")
        riga = ttk.Frame(nome)
        riga.pack(anchor="w")
        for parola, colore in (("Engine", tema.VERDE), ("To", tema.TESTO), ("Rekordbox", tema.BLU)):
            tk.Label(riga, text=parola, bg=tema.NERO, fg=colore, font=f(16, "bold"), bd=0, padx=0,
                     highlightthickness=0).pack(side="left")
        ttk.Label(nome, text="Una chiavetta, due librerie", style="Grigio.TLabel", font=f(9)).pack(anchor="w")
        self.b_altro = ttk.Menubutton(testa, text="Altro  ▾")
        self.menu = tk.Menu(self.b_altro, tearoff=False, postcommand=self._prepara_menu)
        tema.menu(self.menu, f)
        self.menu.add_command(label="Esporta solo XML…", command=self.esporta_xml)
        self.menu.add_command(label="Correzione MP3…", command=self.correggi_mp3)
        self.menu.add_separator()
        self.menu.add_command(label="Istruzioni", command=self.istruzioni)
        self.menu.add_command(label="Aggiornamenti", command=self.cerca_versione)
        self.b_altro["menu"] = self.menu
        self.b_altro.pack(side="right")

        alto = ttk.Frame(self, padding=(18, 2, 18, 10))
        alto.pack(fill="x")
        self.b_sfoglia = ttk.Button(alto, text="Scegli…", command=self.sfoglia)
        self.b_sfoglia.pack(side="right", padx=(8, 0))
        self.b_aggiorna = ttk.Button(alto, text="Rileggi", command=self.aggiorna)
        self.b_aggiorna.pack(side="right", padx=(8, 0))
        self.spia = ttk.Label(alto, text="●", style="Grigio.TLabel")     # verde se la chiavetta è letta
        self.spia.pack(side="left", padx=(0, 6))
        self.scelta = ttk.Combobox(alto, state="readonly", font=f(10))
        self.scelta.pack(side="left", fill="x", expand=True)
        self.scelta.bind("<<ComboboxSelected>>", lambda e: self.apri(self.scelta.get()))

        # il basso va messo prima del centro: resta visibile anche a finestra piccola
        basso = ttk.Frame(self, padding=(18, 8, 18, 18))
        basso.pack(side="bottom", fill="x")
        self.b_rendi = ttk.Button(basso, text="Rendi compatibile", command=self.rendi,
                                  state="disabled", style="Primo.TButton")
        self.b_rendi.pack(side="right")
        self.stato = ttk.Label(basso, style="Grigio.TLabel", justify="left")
        self.stato.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self.stato.bind("<Configure>", lambda e: self.stato.configure(wraplength=max(e.width - 4, 100)))

        scelte = ttk.Frame(self, padding=(18, 10, 18, 4))
        scelte.pack(side="bottom", fill="x")
        self.barra = tema.Avanzamento(scelte)
        self.barra.pack(side="bottom", fill="x", pady=(8, 0))
        self.onde = tk.BooleanVar(value=True)
        ttk.Checkbutton(scelte, text="Crea anche le forme d'onda (la prima volta ci mette di più)",
                        variable=self.onde).pack(side="top", anchor="w")

        centro = ttk.Frame(self, padding=(18, 0))
        centro.pack(fill="both", expand=True)
        self.albero = ttk.Treeview(centro, columns=("n",), selectmode="browse", height=5)
        self.albero.heading("#0", text="BRANI E PLAYLIST", anchor="w")
        self.albero.heading("n", text="BRANI", anchor="e")
        self.albero.column("n", width=90, anchor="e", stretch=False)
        self.albero.tag_configure("tutti", foreground=tema.VERDE)
        self.albero.tag_configure("playlist", foreground=tema.PLAYLIST)
        self.albero.bind("<<TreeviewOpen>>", lambda e: self._riempi())
        barra = ttk.Scrollbar(centro, command=self.albero.yview)
        self.albero.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.albero.pack(side="left", fill="both", expand=True)
        tema.barra_titolo_scura(self)

        self.after(100, self._controlla)
        self.after(150, self.aggiorna)

    def _in_sottofondo(self, lavoro, dopo, messaggio):
        if self.occupato:
            return
        self.occupato = True
        self.progresso = None
        self.stato["text"] = messaggio
        for b in (self.b_aggiorna, self.b_sfoglia, self.b_rendi, self.b_altro):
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
            self.barra.imposta(0)
            self.b_rendi.configure(text="Rendi compatibile", style="Primo.TButton")
            self.occupato = False
            self.b_aggiorna["state"] = self.b_sfoglia["state"] = self.b_altro["state"] = "normal"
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
            if not self.occupato:       # altrimenti è «Annulla» e resta attivo
                self.b_rendi["state"] = pronta
        if self.progresso and self.occupato:
            fatti, totale = self.progresso
            self.barra.imposta(fatti, totale)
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
        self.spia["foreground"] = tema.VERDE if lib else tema.SPENTO
        self.albero.delete(*self.albero.get_children())
        if lib is None:
            return

        def aggiungi(padre, nodi):
            for n in nodi:
                i = self.albero.insert(padre, "end", text=n.nome, values=(len(n.brani),), open=True, tags="playlist")
                aggiungi(i, n.figli)
        self.albero.insert("", "end", iid="tutti", text="Tutti i brani", values=(len(lib.brani),), tags="tutti")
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

    def _prepara_menu(self):
        self.menu.entryconfigure(0, state="normal" if self.libreria else "disabled")
        self.menu.entryconfigure(1, label=f"Correzione MP3 ({self.mp3:+d} ms)…" if self.mp3
                                 else "Correzione MP3…")

    def correggi_mp3(self):
        n = simpledialog.askinteger(NOME, (
            "Solo per gli MP3: di quanti millisecondi spostare griglie e cue?\n\n"
            "0 = nessuna correzione\n"
            "numero negativo = le anticipa, positivo = le ritarda"),
            parent=self, initialvalue=self.mp3, minvalue=-100, maxvalue=100)
        if n is not None:
            self.mp3 = n

    def istruzioni(self):
        try:
            # copia fuori dall'app: quella interna sparisce quando si chiude il programma
            f = Path(tempfile.gettempdir()) / f"{NOME}_Istruzioni.pdf"
            shutil.copyfile(risorsa("Istruzioni.pdf"), f)
            if sys.platform == "win32":
                os.startfile(f)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(f)])
        except OSError as e:
            messagebox.showerror(NOME, f"Non riesco ad aprire le istruzioni:\n{e}", parent=self)

    def cerca_versione(self):
        prima = self.stato["text"]

        def dopo(nuova):
            self.stato["text"] = prima
            if nuova is None:
                messagebox.showinfo(NOME, f"Hai già l'ultima versione ({__version__}).", parent=self)
            elif messagebox.askyesno(NOME, (
                    f"C'è la versione {nuova[0]} (tu hai la {__version__}).\n\nVuoi scaricarla? "
                    "Poi chiudi il programma e apri il file scaricato per installarla."), parent=self):
                webbrowser.open(nuova[1])
        self._in_sottofondo(aggiornamenti.cerca, dopo, "Cerco aggiornamenti…")

    def rendi(self, sostituisci=False):
        if self.occupato:           # durante la scrittura il pulsante diventa «Annulla»
            self.ferma.set()
            self.b_rendi["state"] = "disabled"
            return
        lib = self.libreria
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
            lib, sostituisci, self.mp3, avanza, self.ferma, con_onde), dopo, "Scrivo la parte Pioneer…")
        self.b_rendi.configure(text="Annulla", state="normal", style="Annulla.TButton")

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
