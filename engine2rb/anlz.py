"""Scrittura dei file di analisi Pioneer (ANLZ0000.DAT / .EXT / .2EX).
Formato documentato da Deep Symmetry. Numeri big-endian."""
import struct

NIENTE = 0xffffffff
# Codici colore di rekordbox per le hot cue (rilevati da esportazioni vere)
TAVOLOZZA = {1: 0x0000ff, 8: 0x00c4ff, 9: 0x00e0ff, 18: 0x00ff47, 19: 0x00ff30, 23: 0x33ff00,
             26: 0x80ff00, 30: 0xe6ff00, 32: 0xffe800, 38: 0xff5e00, 42: 0xff0000, 43: 0xff0017,
             49: 0xff00a1, 56: 0xb300ff, 60: 0x4d00ff, 62: 0x1a00ff}


def cartella(percorso):
    """Cartella in cui i lettori cercano l'analisi, calcolata dal percorso del brano."""
    h = 0
    u = percorso.encode("utf-16-le", "surrogatepass")
    for (c,) in struct.iter_unpack("<H", u):
        h = (h * 0x5bc9 + c) & NIENTE
        h = (h * 0x93b5 + c) & NIENTE
    h %= 200003
    p = sum((h >> da & 1) << a for a, da in enumerate((0, 2, 6, 7, 9, 13, 16)))
    return f"/PIONEER/USBANLZ/P{p:03X}/{h:08X}"


def sezione(nome, testa, corpo=b""):
    return nome + struct.pack(">II", 12 + len(testa), 12 + len(testa) + len(corpo)) + testa + corpo


def documento(sezioni):
    corpo = b"".join(sezioni)
    return b"PMAI" + struct.pack(">6I", 28, 28 + len(corpo), 1, 0x10000, 0x10000, 0) + corpo


def dividi(dati):
    """{nome: [sezioni intere]} di un file già scritto."""
    if dati[:4] != b"PMAI":
        raise ValueError("file di analisi non valido")
    o, uscita = struct.unpack_from(">I", dati, 4)[0], {}
    while o + 12 <= len(dati):
        n = struct.unpack_from(">I", dati, o + 8)[0]
        if n < 12 or o + n > len(dati):
            raise ValueError("file di analisi incompleto")
        uscita.setdefault(dati[o:o + 4], []).append(dati[o:o + n])
        o += n
    return uscita


def sezione_percorso(p):
    b = p.encode("utf-16-be", "surrogatepass") + b"\0\0"
    return sezione(b"PPTH", struct.pack(">I", len(b)), b)


def _griglia(battiti):
    return sezione(b"PQTZ", struct.pack(">III", 0, 0x80000, len(battiti)), b"".join(
        struct.pack(">HHI", n, min(round(bpm * 100), 0xffff), round(ms)) for n, bpm, ms in battiti))


def _salto(campioni):
    return sezione(b"PVBR", bytes(4), bytes(1600) + struct.pack(">I", campioni & NIENTE))


def _ordine(cue):
    return sorted(cue, key=lambda c: (-c.ms, c.tasto))


def _lista(tipo, cue):
    """PCOB: lista per tutti i lettori."""
    cue, corpo = _ordine(cue), b""
    ultimo = len(cue) - 1
    for i, c in enumerate(cue):
        prima = NIENTE & 0xffff if tipo or i == 0 else i - 1
        dopo = 0xffff if tipo or i == ultimo else i + 1
        corpo += sezione(b"PCPT", struct.pack(">IIIHH", c.tasto, 0, 0x10000, prima, dopo),
                         struct.pack(">BBHII", 2 if c.fine else 1, 0, 1000, c.ms, c.fine or NIENTE)
                         + bytes(16))
    return sezione(b"PCOB", struct.pack(">IHHi", tipo, 0, len(cue), -1 if tipo else ultimo), corpo)


def _colore(rgb):
    if not rgb or not any(rgb):
        return bytes(4)
    def distanza(v):
        return sum((a - b) ** 2 for a, b in zip(rgb, (v >> 16, v >> 8 & 255, v & 255)))
    codice = min(TAVOLOZZA, key=lambda k: distanza(TAVOLOZZA[k]))
    return struct.pack(">I", codice << 24 | TAVOLOZZA[codice])


def _lista2(tipo, cue):
    """PCO2: lista con nomi e colori, dal CDJ-2000NXS2 in poi."""
    corpo = b""
    for c in _ordine(cue):
        nome = c.nome[:60].encode("utf-16-be", "replace") + b"\0\0" if c.nome else b""
        d = struct.pack(">BBHIIBB6xHHI", 2 if c.fine else 1, 0, 1000, c.ms, c.fine or NIENTE, 0, 1,
                        c.battute, 1 if c.battute else 0, len(nome)) + nome
        d += (_colore(c.colore) if c.tasto else bytes(4)) + bytes(40)
        corpo += sezione(b"PCP2", struct.pack(">I", c.tasto), d)
    return sezione(b"PCO2", struct.pack(">IHH", tipo, len(cue), 0), corpo)


def crea(brano, onde=None):
    """-> {estensione: byte} per un Brano con «sul_usb», «griglia» e «cue».
    onde = {estensione: {nome: sezione}}, come le dà onde.sezioni()."""
    hot = [c for c in brano.cue if c.tasto]
    memoria = [c for c in brano.cue if not c.tasto]
    testa = sezione_percorso(brano.sul_usb)
    onde = onde or {}

    def o(est, *nomi):
        return [onde[est][n] for n in nomi if n in onde.get(est, {})]
    uscita = {
        "DAT": documento([testa, _salto(brano.durata * brano.frequenza), _griglia(brano.griglia),
                          *o("DAT", b"PWAV", b"PWV2"),
                          _lista(1, [c for c in hot if c.tasto <= 3]), _lista(0, memoria)]),
        "EXT": documento([testa, *o("EXT", b"PWV3"),
                          _lista(1, [c for c in hot if c.tasto > 3]), _lista(0, []),
                          _lista2(1, hot), _lista2(0, memoria), *o("EXT", b"PWV5", b"PWV4")])}
    if "2EX" in onde:
        uscita["2EX"] = documento([testa, *o("2EX", b"PWV7", b"PWV6", b"PWVC")])
    return uscita
