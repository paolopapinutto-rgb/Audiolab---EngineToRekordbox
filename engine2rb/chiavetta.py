"""Aggiunge a una chiavetta Engine la parte Pioneer, usando gli stessi file audio.
Scrive solo dentro la cartella PIONEER; brani e libreria Engine non si toccano."""
import hashlib
import json
import os
import re
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace

from . import NOME, __version__, anlz, onde, pdb
from .engine import ErroreEngine

REGISTRO = "engine2rb.json"


class DaConfermare(ErroreEngine):
    """La parte Pioneer è stata cambiata da altri: serve la conferma."""


class Annullato(ErroreEngine):
    pass


def _scrivi(percorso, dati, sicuro=True):
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(percorso.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(dati)
            if sicuro:          # lento sulle chiavette: solo per i file importanti
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp, percorso)
    finally:
        tmp.unlink(missing_ok=True)


def _leggi_registro(pioneer):
    try:
        r = json.loads((pioneer / REGISTRO).read_text("utf-8"))
        return r if isinstance(r, dict) and r.get("programma") == NOME else None
    except (OSError, ValueError):
        return None


def _salva_registro(pioneer, registro):
    _scrivi(pioneer / REGISTRO, json.dumps(registro, ensure_ascii=False).encode("utf-8"))


def _md5(percorso):
    try:
        return hashlib.md5(percorso.read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def controlla(pioneer, sostituisci):
    """Ritorna il registro delle volte precedenti, o si ferma se la cartella non è nostra."""
    registro = _leggi_registro(pioneer)
    if registro is None:
        if pioneer.exists() and any(f.is_file() and not f.name.startswith(".")
                                    for f in pioneer.rglob("*")):
            raise ErroreEngine(
                "Sulla chiavetta c'è già una cartella PIONEER fatta da rekordbox o da un lettore.\n"
                "Non la tocco. Se non ti serve, spostala sul computer e riprova.")
        return {"programma": NOME, "pdb": None, "brani": {}}
    cartella = pioneer / "rekordbox"
    if cartella.exists():
        cambiata = (_md5(cartella / "export.pdb") != registro.get("pdb")
                    or (cartella / "exportLibrary.db").exists())
        if cambiata and not sostituisci:
            raise DaConfermare(
                "Dopo l'ultima conversione la parte Pioneer è stata modificata, da rekordbox o "
                "da un lettore (per esempio con la cronologia).\n\n"
                "Vuoi rifarla da Engine? Quella attuale resta sulla chiavetta, in una cartella "
                "«rekordbox_vecchio» dentro PIONEER.")
        if cambiata:
            n = 1
            while (pioneer / f"rekordbox_vecchio_{n}").exists():
                n += 1
            os.replace(cartella, pioneer / f"rekordbox_vecchio_{n}")
    return registro


def brani_adatti(libreria):
    """Brani che stanno davvero sulla chiavetta."""
    radice = libreria.cartella.parent
    buoni = []
    for b in libreria.brani.values():
        if not b.esiste:
            continue
        try:
            b.sul_usb = "/" + b.percorso.relative_to(radice).as_posix()
        except ValueError:
            continue
        b.byte = b.percorso.stat().st_size
        buoni.append(b)
    return buoni


def assegna_analisi(brani):
    """Dà a ogni brano il suo file di analisi; se due cadono nella stessa cartella cambia il numero."""
    usati = {}
    for b in brani:
        c = anlz.cartella(b.sul_usb)
        n = usati[c] = usati.get(c, -1) + 1
        b.anlz = f"{c}/ANLZ{n:04d}.DAT"


def sposta(brano, ms):
    """Copia del brano con griglia e cue spostate di «ms» millisecondi."""
    if not ms:
        return brano
    return replace(
        brano, griglia=[(n, v, t + ms) for n, v, t in brano.griglia if t + ms >= 0],
        cue=[replace(c, ms=max(0, c.ms + ms), fine=c.fine and max(1, c.fine + ms)) for c in brano.cue])


@dataclass
class Esito:
    brani: int
    onde_ridotte: int = 0       # file non decodificati: onda presa da Engine
    senza_onda: int = 0


def _onde_salvate(radice, brano, vecchio):
    """Forme d'onda già fatte per lo stesso file, per non rifarle."""
    if not vecchio or vecchio.get("onde") != onde.VERSIONE or vecchio.get("byte") != brano.byte:
        return None
    trovate = {}
    try:
        for est, nomi in (("DAT", (b"PWAV", b"PWV2")), ("EXT", (b"PWV3", b"PWV5", b"PWV4")),
                          ("2EX", (b"PWV7", b"PWV6", b"PWVC"))):
            sez = anlz.dividi((radice / vecchio["anlz"].lstrip("/")).with_suffix("." + est).read_bytes())
            if sez[b"PPTH"][0] != anlz.sezione_percorso(brano.sul_usb):
                return None
            trovate[est] = {n: sez[n][0] for n in nomi}
    except (OSError, ValueError, KeyError):
        return None
    return trovate


def rendi_compatibile(libreria, sostituisci=False, sposta_mp3=0, avanza=None, ferma=None,
                      con_onde=True):
    """avanza(fatti, totale) viene chiamata a ogni brano; ferma è un threading.Event."""
    brani = brani_adatti(libreria)
    if not brani:
        raise ErroreEngine("Sulla chiavetta non ho trovato nessun file audio della libreria.")
    radice = libreria.cartella.parent
    pioneer = radice / "PIONEER"
    assegna_analisi(brani)
    esito = Esito(len(brani))
    # circa 1 KB al secondo di musica per le forme d'onda, più griglie e arrotondamenti
    serve = sum(b.durata * 1100 + 200_000 for b in brani) if con_onde else len(brani) * 50_000
    try:
        registro = controlla(pioneer, sostituisci)
        vecchi = registro["brani"]
        if not vecchi and shutil.disk_usage(radice).free < serve:
            raise ErroreEngine(f"Sulla chiavetta servono circa {serve // 1_000_000 + 1} MB liberi.")
        registro["versione"] = __version__
        # il registro va scritto per primo: se qualcosa si interrompe si può ripetere
        _salva_registro(pioneer, registro)
        nuovi = {}

        def scrivi(b, sez, ridotta=False):
            spostato = sposta(b, sposta_mp3 if b.percorso.suffix.lower() == ".mp3" else 0)
            base = radice / b.anlz.lstrip("/")
            for est, dati in anlz.crea(spostato, sez).items():
                _scrivi(base.with_suffix("." + est), dati, sicuro=False)
            # le onde ridotte si riprovano la volta dopo
            nuovi[b.sul_usb] = {"anlz": b.anlz, "byte": b.byte,
                                "onde": onde.VERSIONE if sez and not ridotta else 0}
            if avanza:
                avanza(len(nuovi), len(brani))

        def controlla_stop():
            if ferma and ferma.is_set():
                raise Annullato("Interrotto: premi di nuovo «Rendi compatibile» per finire.")

        da_fare = []
        try:
            for b in brani:
                controlla_stop()
                gia_fatte = _onde_salvate(radice, b, vecchi.get(b.sul_usb))
                if gia_fatte or not con_onde:
                    scrivi(b, gia_fatte)
                else:
                    da_fare.append(b)
            with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as gruppo:
                for k in range(0, len(da_fare), 16):        # pochi alla volta: occupano memoria
                    lavori = {gruppo.submit(onde.di_un_brano, b, ferma): b for b in da_fare[k:k + 16]}
                    try:
                        for lavoro in as_completed(lavori):
                            controlla_stop()
                            sez, ridotta = lavoro.result()
                            esito.onde_ridotte += ridotta and sez is not None
                            esito.senza_onda += sez is None
                            scrivi(lavori[lavoro], sez, ridotta)
                    except BaseException:
                        gruppo.shutdown(wait=False, cancel_futures=True)
                        raise
        finally:
            # anche se ci si ferma a metà, le onde già fatte non si rifanno
            registro["brani"] = {**vecchi, **nuovi}
            _salva_registro(pioneer, registro)
        dati = pdb.crea(brani, libreria.playlist)
        registro["brani"] = nuovi
        registro["pdb"] = hashlib.md5(dati).hexdigest()
        _salva_registro(pioneer, registro)
        _scrivi(pioneer / "rekordbox" / "export.pdb", dati)
        _pulisci(radice, vecchi, nuovi)
    except onde.Fermato as e:
        raise Annullato("Interrotto: premi di nuovo «Rendi compatibile» per finire.") from e
    except OSError as e:
        raise ErroreEngine(f"Non riesco a scrivere sulla chiavetta:\n{e}") from e
    return esito


def _pulisci(radice, vecchi, nuovi):
    """Toglie le analisi, fatte da questo programma, dei brani che non ci sono più."""
    usati = {v["anlz"] for v in nuovi.values()}
    for v in vecchi.values():
        a = v.get("anlz", "")
        if a in usati or not re.fullmatch(r"/PIONEER/USBANLZ/P[0-9A-F]{3}/[0-9A-F]{8}/ANLZ\d{4}\.DAT", a):
            continue
        f = radice / a.lstrip("/")
        for est in ("DAT", "EXT", "2EX"):
            f.with_suffix("." + est).unlink(missing_ok=True)
