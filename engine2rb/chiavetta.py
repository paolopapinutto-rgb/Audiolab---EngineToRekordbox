"""Aggiunge a una chiavetta Engine la parte Pioneer, usando gli stessi file audio.
Scrive solo dentro la cartella PIONEER; brani e libreria Engine non si toccano."""
import hashlib
import json
import os

from . import NOME, __version__, pdb
from .engine import ErroreEngine

REGISTRO = "engine2rb.json"


class DaConfermare(ErroreEngine):
    """La parte Pioneer è stata cambiata da altri: serve la conferma."""


class Annullato(ErroreEngine):
    pass


def _scrivi(percorso, dati):
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(percorso.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(dati)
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
        if not b.byte:
            b.byte = b.percorso.stat().st_size
        buoni.append(b)
    return buoni


def rendi_compatibile(libreria, sostituisci=False):
    """Ritorna quanti brani sono stati scritti."""
    brani = brani_adatti(libreria)
    if not brani:
        raise ErroreEngine("Sulla chiavetta non ho trovato nessun file audio della libreria.")
    pioneer = libreria.cartella.parent / "PIONEER"
    try:
        registro = controlla(pioneer, sostituisci)
        registro["versione"] = __version__
        dati = pdb.crea(brani, libreria.playlist)
        # il registro va scritto prima: se qualcosa si interrompe si può ripetere
        registro["pdb"] = hashlib.md5(dati).hexdigest()
        _salva_registro(pioneer, registro)
        _scrivi(pioneer / "rekordbox" / "export.pdb", dati)
    except OSError as e:
        raise ErroreEngine(f"Non riesco a scrivere sulla chiavetta:\n{e}") from e
    return len(brani)
