"""Scrittura dell'XML di rekordbox (formato DJ_PLAYLISTS 1.0.0)."""
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

from . import NOME, __version__

_VIETATI = re.compile("[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
_TIPI = {".mp3": "MP3 File", ".wav": "WAV File", ".aif": "AIFF File", ".aiff": "AIFF File",
         ".flac": "FLAC File", ".m4a": "M4A File", ".aac": "AAC File", ".mp4": "M4A File"}


def _p(s):
    return _VIETATI.sub("", str(s))


def posizione(percorso):
    """Indirizzo del file come lo scrive rekordbox."""
    s = str(percorso).replace("\\", "/")
    return "file://localhost/" + quote(s.lstrip("/"), safe="/:")


def crea(libreria):
    radice = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(radice, "PRODUCT", Name=NOME, Version=__version__, Company="")
    coll = ET.SubElement(radice, "COLLECTION", Entries=str(len(libreria.brani)))
    for b in libreria.brani.values():
        a = {"TrackID": str(b.id), "Name": _p(b.titolo), "Artist": _p(b.artista),
             "Composer": _p(b.compositore), "Album": _p(b.album), "Genre": _p(b.genere),
             "Kind": _TIPI.get(b.percorso.suffix.lower(), ""), "Comments": _p(b.commento),
             "Remixer": _p(b.remixer), "Label": _p(b.etichetta), "Tonality": b.tonalita,
             "Rating": str(b.stelle * 51), "Location": posizione(b.percorso)}
        for nome, v in (("Size", b.byte), ("TotalTime", b.durata), ("Year", b.anno),
                        ("BitRate", b.bitrate)):
            if v:
                a[nome] = str(v)
        if b.bpm:
            a["AverageBpm"] = f"{b.bpm:.2f}"
        ET.SubElement(coll, "TRACK", a)

    def lista(padre, pl):
        n = ET.SubElement(padre, "NODE", Name=_p(pl.nome), Type="1", KeyType="0",
                          Entries=str(len(pl.brani)))
        for t in pl.brani:
            ET.SubElement(n, "TRACK", Key=str(t))

    def nodi(padre, elenco):
        for pl in elenco:
            if not pl.figli:
                lista(padre, pl)
                continue
            # in Engine una playlist può contenere brani e altre playlist,
            # in rekordbox no: i brani vanno in una playlist dentro la cartella
            quanti = len(pl.figli) + bool(pl.brani)
            c = ET.SubElement(padre, "NODE", Name=_p(pl.nome), Type="0", Count=str(quanti))
            if pl.brani:
                lista(c, pl)
            nodi(c, pl.figli)

    base = ET.SubElement(radice, "PLAYLISTS")
    root = ET.SubElement(base, "NODE", Type="0", Name="ROOT", Count=str(len(libreria.playlist)))
    nodi(root, libreria.playlist)
    return radice


def salva(libreria, destinazione):
    destinazione = Path(destinazione)
    dati = ET.tostring(crea(libreria), encoding="UTF-8", xml_declaration=True)
    provvisorio = destinazione.with_name(destinazione.name + ".tmp")
    try:
        provvisorio.write_bytes(dati)
        os.replace(provvisorio, destinazione)
    finally:
        provvisorio.unlink(missing_ok=True)
