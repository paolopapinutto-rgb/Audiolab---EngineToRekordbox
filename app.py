import sys

from engine2rb import engine, rekordbox


def main():
    # uso senza finestra, per le prove automatiche
    if len(sys.argv) == 4 and sys.argv[1] == "--converti":
        rekordbox.salva(engine.leggi(sys.argv[2]), sys.argv[3])
        return
    if sys.argv[1:] == ["--prova-aggiornamenti"]:
        from urllib.error import HTTPError

        from engine2rb import aggiornamenti
        try:
            aggiornamenti.cerca()
        except RuntimeError as e:       # se GitHub risponde «troppe richieste» la rete funziona
            if not isinstance(e.__cause__, HTTPError):
                raise
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--prova-finestra":
        prova_finestra(sys.argv[2])
        return
    from engine2rb.finestra import Finestra
    Finestra().mainloop()


def prova_finestra(cartella):
    """Apre la finestra, rende compatibile la chiavetta indicata e controlla l'esito."""
    from engine2rb import finestra
    errori, messaggi = [], []
    finestra.messagebox.showerror = lambda t, m, **k: errori.append(m)
    finestra.messagebox.showinfo = lambda t, m, **k: messaggi.append(m)
    finestra.messagebox.askyesno = lambda t, m, **k: True
    f = finestra.Finestra()
    f.report_callback_exception = lambda *e: errori.append(repr(e))

    def aspetta(pronto, poi, giri=600):
        if errori or not giri:
            f.destroy()
        elif pronto():
            poi()
        else:
            f.after(100, aspetta, pronto, poi, giri - 1)
    f.after(1000, aspetta, lambda: not f.occupato, lambda: (
        f.apri(cartella), aspetta(lambda: f.libreria and not f.occupato, lambda: (
            errori.extend([] if f.albero.exists("tutti") else ["manca l'elenco dei brani"]),
            f._prepara_menu(),
            errori.extend([] if finestra.risorsa("Istruzioni.pdf").is_file() else ["mancano le istruzioni"]),
            errori.extend([] if f.menu.entrycget(0, "state") == "normal" else ["menu"]),
            f.b_rendi.invoke(), aspetta(lambda: messaggi, f.destroy)))))
    f.mainloop()
    if errori or not messaggi:
        sys.exit(f"Prova non riuscita: {errori}")


if __name__ == "__main__":
    main()
