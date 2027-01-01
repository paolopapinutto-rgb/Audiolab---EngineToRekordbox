import sys

from engine2rb import engine, rekordbox


def main():
    # uso senza finestra, per le prove automatiche: --converti CHIAVETTA FILE.xml
    if len(sys.argv) == 4 and sys.argv[1] == "--converti":
        rekordbox.salva(engine.leggi(sys.argv[2]), sys.argv[3])
        return
    from engine2rb.finestra import Finestra
    f = Finestra()
    if "--prova-finestra" in sys.argv:
        f.after(1500, f.destroy)
    f.mainloop()


if __name__ == "__main__":
    main()
