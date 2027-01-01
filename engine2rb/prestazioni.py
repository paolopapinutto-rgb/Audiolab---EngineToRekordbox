"""Lettura di griglia, cue e loop dal database di Engine (tabella PerformanceData).
Formato documentato da libdjinterop. Le posizioni sono in campioni."""
import struct
import zlib
from dataclasses import dataclass


@dataclass
class Cue:
    ms: int
    fine: int = 0           # fine del loop in ms, 0 se non è un loop
    tasto: int = 0          # 1-8 = hot cue A-H, 0 = memoria
    nome: str = ""
    colore: tuple = ()      # (r, g, b)
    battute: int = 0        # lunghezza del loop in battiti interi, 0 se non è esatta


def _apri(blob):
    return zlib.decompress(blob[4:]) if blob and len(blob) > 4 else b""


def _marcatori(d, o):
    n = struct.unpack_from(">q", d, o)[0]
    if not 0 <= n <= (len(d) - o - 8) // 24:
        raise ValueError("griglia non valida")
    return [struct.unpack_from("<dq", d, o + 8 + 24 * i) for i in range(n)], o + 8 + 24 * n


def griglia(blob, durata):
    """-> (frequenza, [(posizione nella battuta 1-4, bpm, ms)])"""
    d = _apri(blob)
    if len(d) < 33:
        return 0, []
    freq = struct.unpack_from(">d", d)[0]
    base, o = _marcatori(d, 17)
    corretta, _ = _marcatori(d, o)
    m = sorted(corretta or base, key=lambda x: x[1])
    if not 8000 <= freq <= 400000:
        return 0, []
    battiti = []
    for (s0, b0), (s1, b1) in zip(m, m[1:]):
        if b1 <= b0 or s1 <= s0:
            continue
        passo = (s1 - s0) / (b1 - b0)
        bpm = 60 * freq / passo
        if not 20 <= bpm <= 600:
            continue
        # il primo battito utile, senza scorrere quelli prima dell'inizio
        da = max(b0, b0 + int(-s0 / passo) - 1) if s0 < 0 else b0
        for b in range(da, b1):
            ms = (s0 + (b - b0) * passo) * 1000 / freq
            if ms > durata * 1000 + 1000 or len(battiti) >= 65000:
                break
            if ms >= 0:
                battiti.append((b % 4 + 1, bpm, ms))
    return round(freq), battiti


def _testo(b):
    return b.decode("utf-8", "replace").strip("\0 ")


def cue(blob, freq):
    """Hot cue e cue principale."""
    d = _apri(blob)
    if len(d) < 25 or not freq:
        return []
    uscita, o = [], 8
    for i in range(min(max(struct.unpack_from(">q", d)[0], 0), 64)):
        n = d[o]
        pos, _, r, g, b = struct.unpack_from(">d4B", d, o + 1 + n)
        if pos >= 0 and i < 8:
            uscita.append(Cue(round(pos * 1000 / freq), 0, i + 1, _testo(d[o + 1:o + 1 + n]), (r, g, b)))
        o += 13 + n
    principale = struct.unpack_from(">d", d, o)[0]
    if principale > 0:
        uscita.append(Cue(round(principale * 1000 / freq)))
    return uscita


def bpm_principale(battiti):
    """Il BPM che dura di più nella griglia."""
    durate = {}
    for _, bpm, _ in battiti:
        durate[round(bpm, 2)] = durate.get(round(bpm, 2), 0) + 60 / bpm
    return max(durate, key=durate.get) if durate else 0


def loop(blob, freq, battiti=()):
    """I loop di Engine diventano loop in memoria: le hot cue restano al loro posto."""
    if not blob or len(blob) < 8 or not freq:
        return []
    uscita, o = [], 8
    for _ in range(min(max(struct.unpack_from("<q", blob)[0], 0), 64)):
        n = blob[o]
        inizio, fine, si, sf, _, r, g, b = struct.unpack_from("<dd6B", blob, o + 1 + n)
        if si and sf and 0 <= inizio < fine:
            ms = inizio * 1000 / freq
            bpm = next((v for _, v, t in reversed(battiti) if t <= ms + 1), battiti[0][1] if battiti else 0)
            lungo = (fine - inizio) / freq * bpm / 60
            intera = round(lungo)
            esatta = intera if intera in (1, 2, 4, 8, 16, 32, 64) and abs(lungo - intera) < .05 else 0
            uscita.append(Cue(round(inizio * 1000 / freq), max(round(fine * 1000 / freq), 1), 0,
                              _testo(blob[o + 1:o + 1 + n]), (r, g, b), esatta))
        o += 23 + n
    return uscita
