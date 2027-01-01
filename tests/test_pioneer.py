import os
import struct
import sys
import threading
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import finta
import lettore
from engine2rb import anlz, chiavetta, engine, onde, pdb, prestazioni
from test_conversione import impronta


@pytest.fixture
def usb(tmp_path):
    finta.crea(tmp_path / "usb")
    return tmp_path / "usb"


def contenuto(usb):
    return lettore.leggi_pdb((usb / "PIONEER/rekordbox/export.pdb").read_bytes())


def test_chiavetta(usb):
    prima = impronta(usb)
    assert chiavetta.rendi_compatibile(engine.leggi(usb)).brani == 2
    dopo = impronta(usb)
    assert {k: v for k, v in dopo.items() if "PIONEER" not in Path(k).parts} == prima
    c = contenuto(usb)
    for b in c["brani"].values():
        assert (usb / b["percorso"].lstrip("/")).is_file()
    uno, due = c["brani"][1], c["brani"][2]
    assert uno["bpm"] == 60 and uno["stelle"] == 4 and c["artisti"][uno["artista"]] == "Tizio"
    assert c["tonalita"][uno["tonalita"]] == "Am"
    assert due["titolo"] == "due è & #2" and due["tipo"] == 0x0b
    assert [(p["nome"], p["padre"], p["ordine"], p["cartella"], p["brani"]) for p in c["playlist"].values()] == [
        ("Prima & <test>", 0, 0, True, []), ("Prima & <test>", 1, 0, False, [2, 1]),
        ("Dentro", 1, 1, False, [1]), ("Seconda", 0, 1, False, [1])]


def analisi(usb, n, est):
    f = usb / contenuto(usb)["brani"][n]["anlz"].lstrip("/")
    return anlz.dividi(f.with_suffix("." + est).read_bytes())


def voci(sez):
    o, uscita = struct.unpack_from(">I", sez, 4)[0], []
    while o < len(sez):
        n = struct.unpack_from(">I", sez, o + 8)[0]
        uscita.append(sez[o:o + n])
        o += n
    return uscita


def test_cartella_analisi():
    """Percorsi e cartelle presi da esportazioni vere di rekordbox."""
    assert anlz.cartella("/Contents/Loopmasters/UnknownAlbum/Demo Track 1.mp3") == "/PIONEER/USBANLZ/P016/0000875E"
    assert anlz.cartella("/Contents/Loopmasters/UnknownAlbum/Demo Track 2.mp3") == "/PIONEER/USBANLZ/P053/0001D21F"
    assert anlz.cartella("/Contents/UnknownArtist/UnknownAlbum/NOISE.wav") == "/PIONEER/USBANLZ/P019/00020AA9"


def test_griglia_e_cue(usb):
    lib = engine.leggi(usb)
    assert lib.illeggibili == 1
    chiavetta.rendi_compatibile(lib)
    dat, ext = analisi(usb, 1, "DAT"), analisi(usb, 1, "EXT")
    assert dat[b"PPTH"][0][16:].decode("utf-16-be") == "/Engine Library/Music/uno.mp3\0"
    g = dat[b"PQTZ"][0]
    battiti = [struct.unpack_from(">HHI", g, o) for o in range(24, len(g), 8)]
    assert struct.unpack_from(">I", g, 20)[0] == len(battiti)
    assert battiti[:3] == [(1, 12000, 100), (2, 12000, 600), (3, 12000, 1100)]
    assert battiti[199:202] == [(4, 12000, 99600), (1, 6000, 100100), (2, 6000, 101100)]
    assert battiti[-1][2] <= 301000
    hot, mem = dat[b"PCOB"]
    (a,), (m1, m2) = voci(hot), voci(mem)
    assert struct.unpack_from(">I", a, 12)[0] == 1 and a[28] == 1
    assert struct.unpack_from(">II", a, 32) == (100, 0xffffffff)
    assert (m1[28], struct.unpack_from(">II", m1, 32)) == (2, (1000, 3000))     # loop di 4 battute
    assert (m2[28], struct.unpack_from(">I", m2, 32)[0]) == (1, 200)            # cue principale
    assert [len(voci(x)) for x in ext[b"PCOB"]] == [1, 0]                       # hot cue E
    e, a = voci(ext[b"PCO2"][0])
    n = struct.unpack_from(">I", e, 40)[0]
    assert e[44:44 + n].decode("utf-16-be") == "Dròp\0" and e[44 + n:48 + n] == bytes([1, 0, 0, 255])
    assert struct.unpack_from(">HH", voci(ext[b"PCO2"][1])[0], 36) == (4, 1)


def test_bpm_dalla_griglia():
    assert prestazioni.bpm_principale([(1, 133.0, 0), (2, 119.92, 500), (3, 119.92, 1000)]) == 119.92
    assert prestazioni.bpm_principale([]) == 0


def test_correzione_mp3(usb):
    chiavetta.rendi_compatibile(engine.leggi(usb), sposta_mp3=-26)
    dat = analisi(usb, 1, "DAT")
    assert struct.unpack_from(">HHI", dat[b"PQTZ"][0], 24) == (1, 12000, 74)
    assert struct.unpack_from(">I", voci(dat[b"PCOB"][0])[0], 32)[0] == 74


def test_analisi_con_altro_lettore(usb):
    lettura = pytest.importorskip("pyrekordbox.anlz")
    chiavetta.rendi_compatibile(engine.leggi(usb))
    for n in (1, 2):
        f = usb / contenuto(usb)["brani"][n]["anlz"].lstrip("/")
        a = lettura.AnlzFile.parse_file(f)
        assert a.get("PPTH").endswith(f.suffix and contenuto(usb)["brani"][n]["file"])
        lettura.AnlzFile.parse_file(f.with_suffix(".EXT"))


def test_onde(usb):
    e = chiavetta.rendi_compatibile(engine.leggi(usb))
    assert (e.onde_ridotte, e.senza_onda) == (1, 0)     # uno.mp3 è rotto: onda di Engine
    for n, secondi in ((1, 300), (2, 4)):
        d = {x: analisi(usb, n, x) for x in ("DAT", "EXT", "2EX")}
        for x, nome, testa, voce, quante in (
                ("DAT", b"PWAV", 20, 1, 400), ("DAT", b"PWV2", 20, 1, 100), ("EXT", b"PWV4", 24, 6, 1200),
                ("2EX", b"PWV6", 20, 3, 1200), ("EXT", b"PWV3", 24, 1, secondi * 150),
                ("EXT", b"PWV5", 24, 2, secondi * 150), ("2EX", b"PWV7", 24, 3, secondi * 150)):
            s = d[x][nome][0]
            assert struct.unpack_from(">I", s, 4)[0] == testa and len(s) == testa + voce * quante
    s = d["EXT"][b"PWV5"][0][24:]
    forte, muto = struct.unpack_from(">H", s, 200)[0], struct.unpack_from(">H", s, 1000)[0]
    assert forte >> 13 == 7 and forte >> 10 & 7 <= 1 and not forte >> 7 & 7 and forte >> 2 & 31 > 25 and muto == 0


def test_onde_non_rifatte(usb, monkeypatch):
    chiavetta.rendi_compatibile(engine.leggi(usb))
    prima, fatti = analisi(usb, 2, "EXT"), []
    monkeypatch.setattr(onde, "decodifica", lambda p, f=None: fatti.append(p.name) or [])
    chiavetta.rendi_compatibile(engine.leggi(usb))
    assert fatti == ["uno.mp3"] and analisi(usb, 2, "EXT") == prima
    lib = engine.leggi(usb)
    chiavetta.rendi_compatibile(lib, con_onde=False, sposta_mp3=5)
    assert analisi(usb, 2, "EXT") == prima
    vecchio = usb / contenuto(usb)["brani"][2]["anlz"].lstrip("/")
    (usb / "Engine Library/Music/due è & #2.wav").unlink()      # brano tolto: via la sua analisi
    assert chiavetta.rendi_compatibile(engine.leggi(usb)).brani == 1 and not vecchio.exists()


def test_annulla(usb):
    ferma = threading.Event()
    with pytest.raises(chiavetta.Annullato):
        chiavetta.rendi_compatibile(engine.leggi(usb), ferma=ferma, avanza=lambda i, n: ferma.set())
    assert not (usb / "PIONEER/rekordbox").exists()
    assert chiavetta.rendi_compatibile(engine.leggi(usb)).brani == 2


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
