"""Forme d'onda Pioneer. L'audio viene decodificato con ffmpeg e diviso in bassi, medi e
alti; filtri e scale sono tarati sull'analisi che rekordbox fa di uno sweep di frequenza."""
import struct
import subprocess
import sys

import numpy as np

from .anlz import sezione

VERSIONE = 1                # da aumentare se cambia il calcolo: le onde vengono rifatte
FREQ, COLONNA = 44100, 294  # 150 colonne al secondo
_FILTRO = (
    "[0:a:0]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=mono,asplit=4[a][b][c][d];"
    "[b]lowpass=f=300[l];[c]highpass=f=250,lowpass=f=1180[m];[d]highpass=f=3000,lowpass=f=9500[h];"
    "[a][l][m][h]join=inputs=4:channel_layout=4.0:map=0.0-FL|1.0-FR|2.0-FC|3.0-BC[o]")


class Fermato(Exception):
    pass


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decodifica(percorso, ferma=None):
    """-> matrice colonne x 4 (picco totale, bassi, medi, alti) tra 0 e 1."""
    p = subprocess.Popen(
        [ffmpeg(), "-v", "error", "-nostdin", "-i", str(percorso), "-filter_complex", _FILTRO,
         "-map", "[o]", "-f", "s16le", "-"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=0x08000000 if sys.platform == "win32" else 0)
    pezzi, blocco = [], COLONNA * 8
    try:
        while True:
            d = p.stdout.read(blocco * 3000)
            if ferma and ferma.is_set():
                raise Fermato
            if not d:
                break
            d += bytes(-len(d) % blocco)
            a = np.frombuffer(d, "<i2").reshape(-1, COLONNA, 4).astype(np.float32)
            pezzi.append(np.abs(a).max(axis=1) / 32768)
    finally:
        p.kill()
        p.stdout.close()
        p.wait()
    return np.concatenate(pezzi) if pezzi else np.zeros((0, 4), np.float32)


def da_engine(blob, durata):
    """Riserva per i file che non si riescono a decodificare: l'onda ridotta di Engine."""
    from .prestazioni import _apri
    d = _apri(blob)
    n = struct.unpack_from(">q", d)[0] if len(d) >= 27 else 0
    if not 0 < n <= (len(d) - 24) // 3 or not durata:
        return None
    b = np.frombuffer(d, np.uint8, n * 3, 24).reshape(-1, 3) / 255
    x = np.arange(durata * 150) * n / (durata * 150)
    bande = np.stack([np.interp(x, np.arange(n), b[:, i]) for i in range(3)], axis=1)
    return np.column_stack([bande.max(axis=1), bande]).astype(np.float32)


def _riduci(a, quante):
    """(massimi, medie) di «quante» fette."""
    inizi = np.arange(quante) * len(a) // quante
    quanti = np.maximum(np.diff(np.append(inizi, len(a))), 1)
    return (np.maximum.reduceat(a, inizi),
            np.add.reduceat(a, inizi) / quanti.reshape((-1,) + (1,) * (a.ndim - 1)))


def _intero(a, massimo):
    return np.clip(np.rint(a), 0, massimo).astype(np.uint8)


def _detta(nome, byte, quante, coda, dati):
    return sezione(nome, struct.pack(">III", byte, quante, coda), dati)


def sezioni(a):
    """Dalla matrice di decodifica a {estensione: {nome: sezione}}."""
    n = len(a)
    picco = a[:, 0]
    bassi, medi, alti = a[:, 1], a[:, 2], a[:, 3]
    # per i colori gli alti contano di più, come in rekordbox
    forza = np.column_stack([bassi * .85, medi, np.minimum(alti * 2.5, 1)])
    massimo = np.maximum(forza.max(axis=1, keepdims=True), 1e-6)
    rgb = forza / massimo
    rgb[:, 0] **= 3
    suona = picco > 0.002
    altezza = _intero(31 * np.minimum(1.6 * picco ** 2.14, 1), 31)
    colore = _intero(rgb * 7, 7) * suona[:, None]
    chiaro = _intero(7 * (1 - rgb[:, 0]), 7)

    pwv3 = (chiaro << 5 | altezza).astype(np.uint8)
    c = colore.astype(np.uint16)
    pwv5 = (c[:, 0] << 13 | c[:, 1] << 10 | c[:, 2] << 7 | altezza.astype(np.uint16) << 2).astype(">u2")

    # CDJ-3000: tre bande che calano piano dopo ogni colpo
    tre = np.column_stack([bassi * 100, medi * 113, 214 * alti ** 1.7])
    passo = np.arange(n)[:, None] * 0.036
    tre = np.exp(np.maximum.accumulate(np.log(np.maximum(tre, 1e-3)) + passo, axis=0) - passo)
    pwv7 = _intero(tre, 127)
    pwv6 = _intero(_riduci(tre, 1200)[1] * (.5, .8, 1), 127)

    mas, med = _riduci(np.column_stack([picco, bassi, medi, alti]), 1200)
    _, peso = _riduci(rgb, 1200)
    p4 = np.column_stack([med[:, 0] * 127, 255 - med[:, 0] * 127, mas[:, 1] * 127,
                          mas[:, 1] * 127 * peso[:, 0], mas[:, 2] * 102 * np.maximum(peso[:, 1], .3),
                          mas[:, 3] * 75])
    pwv4 = _intero(p4, 255)
    vivo = mas[:, 0] > 0.002
    pwv4[~vivo] = 0

    _, m400 = _riduci(picco, 400)
    _, m100 = _riduci(picco, 100)
    pwav = (5 << 5 | _intero(m400 * 25, 31)).astype(np.uint8)
    return {
        "DAT": {b"PWAV": sezione(b"PWAV", struct.pack(">II", 400, 0x10000), pwav.tobytes()),
                b"PWV2": sezione(b"PWV2", struct.pack(">II", 100, 0x10000), _intero(m100 * 15, 15).tobytes())},
        "EXT": {b"PWV3": _detta(b"PWV3", 1, n, 0x960000, pwv3.tobytes()),
                b"PWV5": _detta(b"PWV5", 2, n, 0x960305, pwv5.tobytes()),
                b"PWV4": _detta(b"PWV4", 6, 1200, 0, pwv4.tobytes())},
        "2EX": {b"PWV7": _detta(b"PWV7", 3, n, 0x960000, pwv7.tobytes()),
                b"PWV6": sezione(b"PWV6", struct.pack(">II", 3, 1200), pwv6.tobytes()),
                b"PWVC": sezione(b"PWVC", bytes(2), struct.pack(">3H", 100, 113, 214))}}


def di_un_brano(brano, ferma=None):
    """-> (sezioni o None, True se si è dovuta usare l'onda ridotta di Engine)"""
    try:
        a = decodifica(brano.percorso, ferma)
    except OSError:
        a = []
    if len(a) >= max(1, min(brano.durata, 7200) * 75):      # almeno metà del brano
        return sezioni(a), False
    a = da_engine(brano.onda, brano.durata)
    return (sezioni(a) if a is not None else None), True
