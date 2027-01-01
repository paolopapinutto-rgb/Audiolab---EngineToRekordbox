import hashlib
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

import pytest

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import finta
from engine2rb import engine, rekordbox


@pytest.fixture
def chiavetta(tmp_path):
    finta.crea(tmp_path / "usb")
    return tmp_path / "usb"


def impronta(d):
    return {str(f): hashlib.md5(f.read_bytes()).hexdigest() for f in d.rglob("*") if f.is_file()}


def test_lettura(chiavetta):
    lib = engine.leggi(chiavetta)
    assert list(lib.brani) == [1, 2, 3]
    assert lib.streaming == 1 and lib.voci_perse == 1
    assert [b.id for b in lib.mancanti] == [3]
    assert [p.nome for p in lib.playlist] == ["Prima & <test>", "Seconda"]
    prima, seconda = lib.playlist
    assert prima.brani == [2, 1] and seconda.brani == [3, 1]
    assert prima.figli[0].brani == [1]      # brano arrivato da un altro database
    assert lib.brani[1].stelle == 4 and lib.brani[1].tonalita == "Am"


@pytest.mark.parametrize("sotto", ["", "Engine Library", "Engine Library/Database2",
                                   "Engine Library/Database2/m.db"])
def test_scelta_cartella(chiavetta, sotto):
    assert len(engine.leggi(chiavetta / sotto).brani) == 3


def test_xml(chiavetta, tmp_path):
    prima = impronta(chiavetta)
    f = tmp_path / "out.xml"
    rekordbox.salva(engine.leggi(chiavetta), f)
    assert impronta(chiavetta) == prima     # la chiavetta non viene toccata
    x = ET.parse(f).getroot()
    t = {e.get("TrackID"): e for e in x.find("COLLECTION")}
    assert t["1"].get("AverageBpm") == "127.98" and t["1"].get("Rating") == "204"
    assert t["1"].get("Comments") == "ab"
    loc = t["2"].get("Location")
    assert loc.startswith("file://localhost/") and "#" not in loc and "&" not in loc
    vero = unquote(loc[len("file://localhost/"):])
    assert Path(vero if sys.platform == "win32" else "/" + vero).is_file()
    cartella, seconda = x.find("PLAYLISTS/NODE")
    assert cartella.get("Type") == "0" and cartella.get("Count") == "2"
    assert [n.get("Name") for n in cartella] == ["Prima & <test>", "Dentro"]
    assert [k.get("Key") for k in cartella[0]] == ["2", "1"]
    assert [k.get("Key") for k in seconda] == ["3", "1"]


def test_posizioni():
    assert rekordbox.posizione("/Volumes/USB 1/a b.mp3") == "file://localhost/Volumes/USB%201/a%20b.mp3"
    assert rekordbox.posizione("E:\\Musica\\a.mp3") == "file://localhost/E:/Musica/a.mp3"


def test_catena_rotta():
    assert engine._in_ordine([(1, 2, "a"), (2, 1, "b"), (3, 9, "c")]) == ["c", "a", "b"]


def test_errori(tmp_path):
    with pytest.raises(engine.ErroreEngine):
        engine.leggi(tmp_path)
    (tmp_path / "Engine Library").mkdir()
    (tmp_path / "Engine Library" / "m.db").write_bytes(b"")
    with pytest.raises(engine.ErroreEngine, match="vecchio"):
        engine.leggi(tmp_path)
    (tmp_path / "Engine Library" / "Database2").mkdir()
    (tmp_path / "Engine Library" / "Database2" / "m.db").write_bytes(b"non sqlite" * 200)
    with pytest.raises(engine.ErroreEngine, match="leggibile"):
        engine.leggi(tmp_path)
