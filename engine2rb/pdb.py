"""Scrittura di export.pdb, il database che rekordbox e i lettori Pioneer leggono
dalla chiavetta. Formato documentato da Deep Symmetry (crate-digger) e confrontato
con esportazioni vere di rekordbox. Numeri little-endian, pagine da 4096 byte."""
import struct
import zlib
from datetime import date

PAGINA = 4096
TESTA = 0x28
N_TABELLE = 20
(BRANI, GENERI, ARTISTI, ALBUM, ETICHETTE, TONALITA, COLORI, PLAYLIST, VOCI) = range(9)
COLONNE, MENU1, MENU2, CRONOLOGIA = 16, 17, 18, 19
TIPI_FILE = {".mp3": 1, ".m4a": 4, ".mp4": 4, ".aac": 4, ".flac": 5, ".wav": 0x0b,
             ".aif": 0x0c, ".aiff": 0x0c}
NOMI_COLORI = ("Pink", "Red", "Orange", "Yellow", "Green", "Aqua", "Blue", "Purple")

# Menu dei lettori: valori uguali in tutte le esportazioni di rekordbox
_COLONNE = ((0x80, "GENRE"), (0x81, "ARTIST"), (0x82, "ALBUM"), (0x83, "TRACK"), (0x85, "BPM"),
            (0x86, "RATING"), (0x87, "YEAR"), (0x88, "REMIXER"), (0x89, "LABEL"),
            (0x8a, "ORIGINAL ARTIST"), (0x8b, "KEY"), (0x8d, "CUE"), (0x8e, "COLOR"),
            (0x92, "TIME"), (0x93, "BITRATE"), (0x94, "FILE NAME"), (0x84, "PLAYLIST"),
            (0x98, "HOT CUE BANK"), (0x95, "HISTORY"), (0x91, "SEARCH"), (0x96, "COMMENTS"),
            (0x8c, "DATE ADDED"), (0x97, "DJ PLAY COUNT"), (0x90, "FOLDER"), (0xa1, "DEFAULT"),
            (0xa2, "ALPHABET"), (0xaa, "MATCHING"))
_MENU1 = ("1 1 163 0,5 6 105 0,6 7 163 0,7 8 163 0,8 9 163 0,9 a 163 0,a b 163 0,d f 163 0,"
          "e 13 104 0,f 14 106 0,10 15 163 0,12 17 163 0,2 2 2 1,3 3 3 2,4 4 1 3,b c 63 4,"
          "11 5 63 5,13 16 63 6,14 12 63 7,1b 1a 263 8,18 11 63 9,16 1b 63 a")
_MENU2 = ("1 6 1 0,15 7 1 0,e 8 1 0,8 9 1 0,9 a 1 0,a b 1 0,f d 1 0,d f 1 0,17 10 1 0,16 11 1 0,"
          "19 0 100 0,1a 1 200 0,2 2 300 0,3 3 400 0,5 4 500 0,6 5 600 0,b c 700 0")


def stringa(s, massimo=255):
    """Stringa DeviceSQL: corta ASCII, lunga ASCII oppure UTF-16."""
    s = "".join(c for c in s if ord(c) >= 32 and not 0xd800 <= ord(c) < 0xe000)[:massimo]
    if s.isascii():
        b = s.encode("ascii")
        if len(b) <= 126:
            return bytes([(len(b) + 1) * 2 + 1]) + b
        return struct.pack("<BHB", 0x40, len(b) + 4, 0) + b
    b = s.encode("utf-16-le")
    return struct.pack("<BHB", 0x90, len(b) + 4, 0) + b


def _indice(n):
    """Byte occupati dall'indice delle righe in fondo alla pagina."""
    pieni, resto = divmod(n, 16)
    return pieni * 36 + (4 + 2 * resto if resto else 0)


def _pagine(righe):
    """Divide le righe in pagine."""
    gruppi, usati = [], 0
    for r in righe:
        r += bytes(-len(r) % 4)
        if not gruppi or TESTA + usati + len(r) + _indice(len(gruppi[-1]) + 1) > PAGINA:
            gruppi.append([])
            usati = 0
            if TESTA + len(r) + _indice(1) > PAGINA:
                raise ValueError("riga troppo lunga")
        gruppi[-1].append(r)
        usati += len(r)
    return gruppi


def _pagina_dati(righe, numero, tipo, prossima, seq):
    p = bytearray(PAGINA)
    o, n = TESTA, len(righe)
    for i, r in enumerate(righe):
        p[o:o + len(r)] = r
        struct.pack_into("<H", p, PAGINA - 36 * (i // 16) - 6 - 2 * (i % 16), o - TESTA)
        o += len(r)
    for g in range((n + 15) // 16):
        presenti = (1 << min(16, n - g * 16)) - 1
        struct.pack_into("<HH", p, PAGINA - 36 * g - 4, presenti, presenti)
    usati = o - TESTA
    struct.pack_into("<5I", p, 4, numero, tipo, prossima, seq, 0)
    p[0x18:0x1b] = (n | n << 13).to_bytes(3, "little")
    p[0x1b] = 0x24
    struct.pack_into("<6H", p, 0x1c, PAGINA - TESTA - usati - _indice(n), usati, n, 0, 0, 0)
    return p


def _pagina_indice(numero, tipo, prossima, piena):
    p = bytearray(PAGINA)
    struct.pack_into("<5I", p, 4, numero, tipo, prossima, 1, 0)
    p[0x1b] = 0x64
    struct.pack_into("<4H", p, 0x20, 0x1fff, 0x1fff, 1004, 0)
    struct.pack_into("<4I2H", p, TESTA, numero, prossima if piena else 0x03ffffff,
                     0x03ffffff, 0, 0, 0x1fff)
    for o in range(TESTA + 20, TESTA + 20 + 1004 * 4, 4):
        struct.pack_into("<I", p, o, 0x1ffffff8)
    return p


def componi(tabelle):
    """tabelle = {tipo: [righe]} -> byte del file."""
    gruppi = {t: _pagine(tabelle.get(t, [])) for t in range(N_TABELLE)}
    # come rekordbox: ogni tabella ha due pagine fisse, il resto va in fondo
    libera = 1 + 2 * N_TABELLE
    numeri = {}
    for t, g in gruppi.items():
        numeri[t] = [2 * t + 2][:len(g)] + list(range(libera, libera + max(0, len(g) - 1)))
        libera += max(0, len(g) - 1)
    fine, seq = libera, 2
    pagine = {}
    testa = bytearray(PAGINA)
    for t, g in gruppi.items():
        primo = 2 * t + 1
        if g:
            vuota, libera = libera, libera + 1     # la prossima pagina da usare
            for i, righe in enumerate(g):
                prossima = numeri[t][i + 1] if i + 1 < len(g) else vuota
                pagine[numeri[t][i]] = _pagina_dati(righe, numeri[t][i], t, prossima, seq)
                seq += 1
        else:
            vuota = primo + 1
        pagine[primo] = _pagina_indice(primo, t, primo + 1, bool(g))
        struct.pack_into("<4I", testa, 28 + 16 * t, t, vuota, primo, (numeri[t] or [primo])[-1])
    struct.pack_into("<7I", testa, 0, 0, PAGINA, N_TABELLE, libera, 5, seq, 0)
    return bytes(testa) + b"".join(bytes(pagine.get(n, bytes(PAGINA))) for n in range(1, fine))


def _con_nome(tipo, corpo, scarto, nome):
    """Artisti e album: riga con il nome subito dopo."""
    s = stringa(nome)
    if len(s) < 200:
        return (struct.pack("<HH", tipo, scarto) + corpo
                + bytes([3, 6 + len(corpo)]) + s)
    return struct.pack("<HH", tipo | 4, scarto) + corpo + struct.pack("<HH", 3, 8 + len(corpo)) + s


class _Nomi:
    """Assegna un numero a ogni nome diverso (0 = nessuno)."""
    def __init__(self):
        self.id = {}

    def __call__(self, chiave):
        nome = chiave[1] if isinstance(chiave, tuple) else chiave
        return self.id.setdefault(chiave, len(self.id) + 1) if nome else 0


def _brano(b, ident, scarto, ids, oggi):
    percorso = b.sul_usb
    testi = [""] * 21
    testi[2], testi[3] = "2", "2"
    testi[7] = "ON"
    testi[10] = b.aggiunto or oggi
    testi[14] = b.anlz
    testi[15] = oggi if b.anlz else ""
    testi[16], testi[17] = b.commento, b.titolo
    testi[19], testi[20] = percorso.rsplit("/", 1)[-1], percorso
    r = struct.pack(
        "<HHIIIIIHH", 0x24, scarto, 0x0c0700, b.frequenza, ids["compositore"], min(b.byte, 0xffffffff),
        zlib.crc32(percorso.encode("utf-8", "replace")) >> 4 or 1, 0xfa80, 0x05e7)
    r += struct.pack(
        "<12I", 0, ids["tonalita"], 0, ids["etichetta"], ids["remixer"], b.bitrate, 0,
        round(b.bpm * 100), ids["genere"], ids["album"], ids["artista"], ident)
    r += struct.pack(
        "<6HBBHH", 0, 0, min(b.anno, 0xffff), 16, min(b.durata, 0xffff), 0x29, 0, b.stelle,
        TIPI_FILE.get(b.percorso.suffix.lower(), 0), 3)
    dove, corpo = [], b""
    for i, t in enumerate(testi):
        dove.append(len(r) + 42 + len(corpo))
        corpo += stringa(t, 1000 if i == 20 else 255)
    return r + struct.pack("<21H", *dove) + corpo


def crea(brani, playlist, oggi=None):
    """brani: elenco di Brano con «sul_usb» e «anlz»; playlist: albero di Playlist."""
    oggi = oggi or date.today().isoformat()
    artisti, album, generi, etichette, tonalita = (_Nomi() for _ in range(5))
    numero = {b.id: i for i, b in enumerate(brani, 1)}
    tab = {BRANI: []}
    for b in brani:
        a = artisti(b.artista)
        ids = {"artista": a, "album": album((a, b.album)), "genere": generi(b.genere),
               "etichetta": etichette(b.etichetta), "tonalita": tonalita(b.tonalita),
               "remixer": artisti(b.remixer), "compositore": artisti(b.compositore)}
        tab[BRANI].append(_brano(b, numero[b.id], (numero[b.id] - 1) * 0x20 & 0xffff, ids, oggi))

    def scarto(i):
        return (i - 1) * 0x20 & 0xffff
    tab[ARTISTI] = [_con_nome(0x60, struct.pack("<I", i), scarto(i), n) for n, i in artisti.id.items()]
    tab[ALBUM] = [_con_nome(0x80, struct.pack("<4I", 0, a, i, 0), scarto(i), n)
                  for (a, n), i in album.id.items()]
    tab[GENERI] = [struct.pack("<I", i) + stringa(n) for n, i in generi.id.items()]
    tab[ETICHETTE] = [struct.pack("<I", i) + stringa(n) for n, i in etichette.id.items()]
    tab[TONALITA] = [struct.pack("<II", i, i) + stringa(n) for n, i in tonalita.id.items()]
    tab[COLORI] = [struct.pack("<IBHB", 0, i, i, 0) + stringa(n) for i, n in enumerate(NOMI_COLORI, 1)]
    tab[COLONNE] = [struct.pack("<HH", i, c) + stringa(f"\ufffa{n}\ufffb")
                    for i, (c, n) in enumerate(_COLONNE, 1)]
    for t, righe in ((MENU1, _MENU1), (MENU2, _MENU2)):
        tab[t] = [struct.pack("<4H", *(int(v, 16) for v in r.split())) for r in righe.split(",")]
    tab[CRONOLOGIA] = [struct.pack("<HHII", 0x280, 0, len(brani), 0) + stringa(oggi)
                       + b"\x19\x1e" + stringa("1000") + b"\x03" + bytes(8)]

    tab[PLAYLIST], tab[VOCI] = [], []

    def nodo(nome, padre, ordine, cartella):
        i = len(tab[PLAYLIST]) + 1
        tab[PLAYLIST].append(struct.pack("<5I", padre, 0, ordine, i, int(cartella)) + stringa(nome))
        return i

    def lista(pl, padre, ordine):
        i = nodo(pl.nome, padre, ordine, False)
        tab[VOCI].extend(struct.pack("<3I", n, t, i) for n, t in enumerate(
            (numero[t] for t in pl.brani if t in numero), 1))

    def albero(elenco, padre, primo=0):
        for ordine, pl in enumerate(elenco, primo):
            if not pl.figli:
                lista(pl, padre, ordine)
                continue
            # cartella con anche dei brani: vanno in una playlist con lo stesso nome
            c = nodo(pl.nome, padre, ordine, True)
            if pl.brani:
                lista(pl, c, 0)
            albero(pl.figli, c, int(bool(pl.brani)))
    albero(playlist, 0)
    return componi(tab)
