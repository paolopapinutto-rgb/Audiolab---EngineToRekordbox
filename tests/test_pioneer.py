import os
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import finta
import lettore
from engine2rb import chiavetta, engine, pdb
from test_conversione import impronta


@pytest.fixture
def usb(tmp_path):
    finta.crea(tmp_path / "usb")
    return tmp_path / "usb"


def contenuto(usb):
    return lettore.leggi_pdb((usb / "PIONEER/rekordbox/export.pdb").read_bytes())


def test_chiavetta(usb):
    prima = impronta(usb)
    assert chiavetta.rendi_compatibile(engine.leggi(usb)) == 2
    dopo = impronta(usb)
    assert {k: v for k, v in dopo.items() if "PIONEER" not in Path(k).parts} == prima
    c = contenuto(usb)
    for b in c["brani"].values():
        assert (usb / b["percorso"].lstrip("/")).is_file()
    uno, due = c["brani"][1], c["brani"][2]
    assert uno["bpm"] == 127.98 and uno["stelle"] == 4 and c["artisti"][uno["artista"]] == "Tizio"
    assert c["tonalita"][uno["tonalita"]] == "Am"
    assert due["titolo"] == "due è & #2" and due["tipo"] == 0x0b
    assert [(p["nome"], p["padre"], p["ordine"], p["cartella"], p["brani"]) for p in c["playlist"].values()] == [
        ("Prima & <test>", 0, 0, True, []), ("Prima & <test>", 1, 0, False, [2, 1]),
        ("Dentro", 1, 1, False, [1]), ("Seconda", 0, 1, False, [1])]


def test_ripetere(usb):
    lib = engine.leggi(usb)
    chiavetta.rendi_compatibile(lib)
    chiavetta.rendi_compatibile(lib)
    f = usb / "PIONEER/rekordbox/export.pdb"
    f.write_bytes(f.read_bytes() + b"x")            # un lettore ha aggiunto la cronologia
    with pytest.raises(chiavetta.DaConfermare):
        chiavetta.rendi_compatibile(lib)
    chiavetta.rendi_compatibile(lib, sostituisci=True)
    assert (usb / "PIONEER/rekordbox_vecchio_1/export.pdb").is_file()
    assert len(contenuto(usb)["brani"]) == 2


def test_non_tocca_rekordbox(usb):
    f = usb / "PIONEER/rekordbox/export.pdb"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"di rekordbox")
    with pytest.raises(engine.ErroreEngine, match="rekordbox"):
        chiavetta.rendi_compatibile(engine.leggi(usb), sostituisci=True)
    assert f.read_bytes() == b"di rekordbox" and len(list((usb / "PIONEER").rglob("*"))) == 2


def brano(i, **k):
    b = engine.Brano(i, Path(f"/x/{i}.mp3"), True, **k)
    b.sul_usb = f"/Engine Library/Music/{i}.mp3"
    return b


def test_libreria_grande():
    brani = [brano(i, titolo=f"Brano {i}" + "è" * (i % 90), artista=f"Artista {i % 700}",
                   album="L" * (i % 255), genere=f"g{i % 30}", commento="c" * (i % 260)) for i in range(10, 4010)]
    pl = [engine.Playlist(n, f"Lista {n}", [b.id for b in brani[n::3]]) for n in range(3)]
    c = lettore.leggi_pdb(pdb.crea(brani, pl))
    assert len(c["brani"]) == 4000 and len(c["artisti"]) == 700
    for i, b in enumerate(brani, 1):
        r = c["brani"][i]
        assert (r["titolo"], r["commento"], r["percorso"]) == (b.titolo, b.commento[:255], b.sul_usb)
        assert c["artisti"][r["artista"]] == b.artista and c["album"].get(r["album"], "") == b.album
    assert [len(p["brani"]) for p in c["playlist"].values()] == [1334, 1333, 1333]


def test_riga_massima():
    b = brano(1, titolo="è" * 400, commento="è" * 400, artista="è" * 400)
    b.sul_usb = "/" + "è" * 249 + "/" + "ù" * 251
    assert lettore.leggi_pdb(pdb.crea([b], []))["brani"][1]["percorso"] == b.sul_usb


@pytest.mark.skipif("PDB_VUOTO" not in os.environ, reason="manca l'esportazione vera di confronto")
def test_uguale_a_rekordbox():
    """Un'esportazione senza brani deve coincidere con quella vera di rekordbox."""
    vero = Path(os.environ["PDB_VUOTO"]).read_bytes()
    nostro = pdb.crea([], [], "2022-02-02")
    assert len(vero) == len(nostro)
    for p in range(1, 41):                  # a parte pagina libera e progressivo
        a, b = (bytearray(x[p * 4096:(p + 1) * 4096]) for x in (vero, nostro))
        a[0x0c:0x14] = b[0x0c:0x14] = bytes(8)
        assert a == b, p
