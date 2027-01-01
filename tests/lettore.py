"""Lettore indipendente di export.pdb e dei file ANLZ, per controllare ciò che scriviamo."""
import struct


def testo(d, o):
    k = d[o]
    if k & 1:
        return d[o + 1:o + (k >> 1)].decode("ascii")
    n = struct.unpack_from("<H", d, o + 1)[0]
    return d[o + 4:o + n].decode("ascii" if k == 0x40 else "utf-16-le")


def tabelle(d):
    _, lp, nt, libera, _, seq = struct.unpack_from("<6I", d)
    assert lp == 4096 and nt == 20 and len(d) % 4096 == 0
    uscita, viste, vuote = {}, set(), set()
    for i in range(nt):
        tipo, vuota, prima, ultima = struct.unpack_from("<4I", d, 28 + 16 * i)
        assert vuota not in vuote and vuota < libera
        vuote.add(vuota)
        righe, p = [], prima
        while True:
            assert p not in viste
            viste.add(p)
            b = p * 4096
            idx, t, succ, s = struct.unpack_from("<4I", d, b + 4)
            assert idx == p and t == tipo and s < seq
            if not d[b + 0x1b] & 0x40:
                rc = int.from_bytes(d[b + 0x18:b + 0x1b], "little")
                n, m = rc & 0x1fff, rc >> 13
                libero, usato = struct.unpack_from("<HH", d, b + 0x1c)
                indice = (n // 16) * 36 + (4 + 2 * (n % 16) if n % 16 else 0)
                assert n == m > 0 and libero + usato + indice + 0x28 == 4096
                for r in range(n):
                    g = b + 4096 - 36 * (r // 16)
                    assert struct.unpack_from("<H", d, g - 4)[0] >> (r % 16) & 1
                    righe.append(b + 0x28 + struct.unpack_from("<H", d, g - 6 - 2 * (r % 16))[0])
            if p == ultima:
                assert succ == vuota
                break
            p = succ
        uscita[tipo] = righe
    return uscita


def leggi_pdb(d):
    t = tabelle(d)
    u4 = lambda o: struct.unpack_from("<I", d, o)[0]
    nomi = lambda tipo, salto: {u4(o): testo(d, o + salto) for o in t[tipo]}

    def con_nome(o, inizio):
        lungo = d[o] & 4
        return testo(d, o + (struct.unpack_from("<H", d, o + inizio + 2)[0] if lungo else d[o + inizio + 1]))
    brani = {}
    for o in t[0]:
        s = [testo(d, o + x) for x in struct.unpack_from("<21H", d, o + 0x5e)]
        brani[u4(o + 0x48)] = dict(titolo=s[17], commento=s[16], file=s[19], percorso=s[20], anlz=s[14],
                                   bpm=u4(o + 0x38) / 100, artista=u4(o + 0x44), album=u4(o + 0x40),
                                   tonalita=u4(o + 0x20), genere=u4(o + 0x3c), stelle=d[o + 0x59],
                                   durata=struct.unpack_from("<H", d, o + 0x54)[0], tipo=d[o + 0x5a])
    pl = {u4(o + 12): dict(padre=u4(o), ordine=u4(o + 8), cartella=bool(u4(o + 16)),
                           nome=testo(d, o + 20), brani=[]) for o in t[7]}
    for n, b, p in sorted(struct.unpack_from("<3I", d, o) for o in t[8]):
        pl[p]["brani"].append(b)
        assert len(pl[p]["brani"]) == n and b in brani and not pl[p]["cartella"]
    return dict(brani=brani, playlist=pl, artisti={u4(o + 4): con_nome(o, 8) for o in t[2]},
                album={u4(o + 12): con_nome(o, 20) for o in t[3]}, generi=nomi(1, 4), tonalita=nomi(5, 8))
