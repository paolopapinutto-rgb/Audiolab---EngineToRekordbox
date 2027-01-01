"""Lettura della libreria Engine DJ, che non viene mai modificata:
il database viene copiato in una cartella temporanea e letto da lì."""
import os
import shutil
import sqlite3
import string
import struct
import sys
import tempfile
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import prestazioni

TONALITA = ["C", "Am", "G", "Em", "D", "Bm", "A", "F#m", "E", "Dbm", "B", "Abm",
            "F#", "Ebm", "Db", "Bbm", "Ab", "Fm", "Eb", "Cm", "Bb", "Gm", "F", "Dm"]


class ErroreEngine(Exception):
    """Errore con un messaggio da mostrare all'utente."""


@dataclass
class Brano:
    id: int
    percorso: Path
    esiste: bool
    titolo: str = ""
    artista: str = ""
    album: str = ""
    genere: str = ""
    commento: str = ""
    etichetta: str = ""
    compositore: str = ""
    remixer: str = ""
    tonalita: str = ""
    anno: int = 0
    durata: int = 0
    bpm: float = 0.0
    bitrate: int = 0
    byte: int = 0
    stelle: int = 0
    aggiunto: str = ""
    frequenza: int = 44100
    sul_usb: str = ""           # percorso dalla radice della chiavetta
    anlz: str = ""              # file di analisi Pioneer
    griglia: list = field(default_factory=list)     # (battito 1-4, bpm, ms)
    cue: list = field(default_factory=list)         # prestazioni.Cue
    onda: bytes = b""                               # onda ridotta di Engine


@dataclass
class Playlist:
    id: int
    nome: str
    brani: list = field(default_factory=list)   # id dei brani, in ordine
    figli: list = field(default_factory=list)   # altre Playlist


@dataclass
class Libreria:
    cartella: Path
    versione: str
    brani: dict
    playlist: list
    streaming: int = 0          # brani in streaming, senza file
    voci_perse: int = 0         # voci di playlist senza brano corrispondente
    illeggibili: int = 0        # brani con griglia o cue rovinati

    @property
    def mancanti(self):
        return [b for b in self.brani.values() if not b.esiste]

    def tutte(self):
        def giro(nodi):
            for n in nodi:
                yield n
                yield from giro(n.figli)
        return giro(self.playlist)


def trova_libreria(scelta):
    """Accetta la chiavetta, la cartella Engine Library, Database2 o m.db."""
    p = Path(scelta)
    if p.is_file():
        p = p.parent
    for lib in (p / "Engine Library", p, p.parent):
        if (lib / "Database2" / "m.db").is_file():
            return lib
    for lib in (p / "Engine Library", p):
        if (lib / "m.db").is_file():
            raise ErroreEngine(
                "Questa chiavetta ha il vecchio formato di Engine Prime (1.x).\n"
                "Aprila con una versione recente di Engine DJ, che la aggiorna, poi riprova.")
    raise ErroreEngine("Qui non c'è una libreria Engine DJ.\n"
                       "Scegli la chiavetta che contiene la cartella «Engine Library».")


def chiavette():
    """Dischi collegati che contengono una libreria Engine."""
    if sys.platform == "win32":
        radici = [Path(f"{c}:\\") for c in string.ascii_uppercase[2:]]
    elif sys.platform == "darwin":
        try:
            radici = sorted(Path("/Volumes").iterdir())
        except OSError:
            radici = []
    else:
        radici = []
    trovate = []
    for r in radici:
        try:
            if (r / "Engine Library" / "Database2" / "m.db").is_file():
                trovate.append(r)
        except OSError:
            pass
    return trovate


def _testo(v):
    if v is None:
        return ""
    if isinstance(v, bytes):
        v = v.decode("utf-8", "replace")
    return str(v).strip()


def _numero(v, tipo=int):
    try:
        return max(tipo(v), 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def _data(v):
    """Engine salva le date come secondi dal 1970."""
    try:
        return datetime.fromtimestamp(int(v), timezone.utc).date().isoformat() if int(v) > 0 else ""
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _percorso(lib, relativo):
    """I percorsi di Engine sono relativi a «Engine Library»."""
    rel = relativo.replace("\\", "/")
    for base in (lib, lib / "Database2", lib.parent):
        p = Path(os.path.normpath(base / rel))
        try:
            if p.is_file():
                return p, True
        except (OSError, ValueError):
            pass
    return Path(os.path.normpath(lib / rel)), False


def _in_ordine(righe):
    """righe = [(id, successivo, dato)]: lista concatenata, l'ultimo ha successivo 0.
    Se la catena è rotta, aggiunge in fondo ciò che manca senza perdere niente."""
    per_id = {r[0]: r for r in righe}
    puntati = {r[1] for r in righe}
    inizi = [r[0] for r in righe if r[0] not in puntati]
    visti, uscita = set(), []
    for inizio in inizi + [r[0] for r in righe]:
        i = inizio
        while i in per_id and i not in visti:
            visti.add(i)
            uscita.append(per_id[i][2])
            i = per_id[i][1]
    return uscita


def leggi(scelta):
    lib = trova_libreria(scelta).absolute()
    with tempfile.TemporaryDirectory(prefix="engine2rb_", ignore_cleanup_errors=True) as tmp:
        try:
            for nome in ("m.db", "m.db-journal", "m.db-wal"):
                f = lib / "Database2" / nome
                if f.is_file():
                    shutil.copyfile(f, Path(tmp) / nome)
        except OSError as e:
            raise ErroreEngine(f"Non riesco a leggere la chiavetta:\n{e}") from e
        db = None
        try:
            db = sqlite3.connect(Path(tmp) / "m.db")
            db.row_factory = sqlite3.Row
            return _leggi_db(db, lib)
        except sqlite3.Error as e:
            raise ErroreEngine(f"Il database di Engine non è leggibile:\n{e}") from e
        finally:
            if db is not None:
                db.close()


def _leggi_db(db, lib):
    info = db.execute("SELECT * FROM Information ORDER BY id LIMIT 1").fetchone()
    uuid = _testo(info["uuid"]) if info else ""
    versione = ".".join(str(info[f"schemaVersion{x}"]) for x in
                        ("Major", "Minor", "Patch")) if info else "?"

    brani, origine, streaming = {}, {}, 0
    for riga in db.execute("SELECT * FROM Track ORDER BY id"):
        r = dict(riga)
        rel = _testo(r.get("path"))
        if not rel or _testo(r.get("streamingSource")):
            streaming += 1
            continue
        percorso, esiste = _percorso(lib, rel)
        k = r.get("key")
        bpm = _numero(r.get("bpmAnalyzed"), float) or _numero(r.get("bpm"), float)
        brani[r["id"]] = Brano(
            id=r["id"], percorso=percorso, esiste=esiste,
            titolo=_testo(r.get("title")) or percorso.stem,
            artista=_testo(r.get("artist")), album=_testo(r.get("album")),
            genere=_testo(r.get("genre")), commento=_testo(r.get("comment")),
            etichetta=_testo(r.get("label")), compositore=_testo(r.get("composer")),
            remixer=_testo(r.get("remixer")),
            tonalita=TONALITA[k] if isinstance(k, int) and 0 <= k < 24 else "",
            anno=_numero(r.get("year")), durata=_numero(r.get("length")), bpm=bpm,
            bitrate=_numero(r.get("bitrate")), byte=_numero(r.get("fileBytes")),
            stelle=min(5, round(_numero(r.get("rating")) / 20)),
            aggiunto=_data(r.get("dateAdded")))
        origine[(_testo(r.get("originDatabaseUuid")), r.get("originTrackId"))] = r["id"]

    illeggibili = _leggi_prestazioni(db, brani)

    # voci delle playlist
    voci, perse = {}, 0
    for r in db.execute("SELECT * FROM PlaylistEntity ORDER BY id"):
        u = _testo(r["databaseUuid"])
        t = r["trackId"] if u in ("", uuid) else origine.get((u, r["trackId"]))
        voci.setdefault(r["listId"], []).append((r["id"], r["nextEntityId"], t))

    livelli = {}
    for r in db.execute("SELECT * FROM Playlist ORDER BY id"):
        pl = Playlist(r["id"], _testo(r["title"]) or "Senza nome")
        for t in _in_ordine(voci.get(r["id"], [])):
            if t in brani:
                pl.brani.append(t)
            else:
                perse += 1
        livelli.setdefault(r["parentListId"] or 0, []).append((r["id"], r["nextListId"], pl))

    fatti = set()

    def albero(padre):
        nodi = _in_ordine(livelli.get(padre, []))
        for n in nodi:
            fatti.add(n.id)
            n.figli = [] if padre == n.id else albero(n.id)
        return nodi

    radice = albero(0)
    # playlist con una cartella madre che non esiste più
    esistenti = {riga[0] for gruppo in livelli.values() for riga in gruppo}
    for padre in list(livelli):
        if padre and padre not in esistenti:
            radice += albero(padre)
    return Libreria(lib, versione, brani, radice, streaming, perse, illeggibili)


def _leggi_prestazioni(db, brani):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='PerformanceData'").fetchone():
        return 0
    guasti = 0
    for riga in db.execute("SELECT * FROM PerformanceData"):
        r = dict(riga)
        b = brani.get(r.get("trackId", r.get("id")))
        if b is None:
            continue
        b.onda = r.get("overviewWaveFormData") or b""
        try:
            freq, b.griglia = prestazioni.griglia(r.get("beatData"), b.durata)
            b.frequenza = freq or b.frequenza
            # il BPM salvato da Engine può non seguire le correzioni fatte alla griglia
            b.bpm = prestazioni.bpm_principale(b.griglia) or b.bpm
            b.cue = (prestazioni.cue(r.get("quickCues"), b.frequenza)
                     + prestazioni.loop(r.get("loops"), b.frequenza, b.griglia))
        except (ValueError, IndexError, struct.error, zlib.error):
            guasti += 1
    return guasti
