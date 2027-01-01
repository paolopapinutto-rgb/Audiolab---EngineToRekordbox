"""Crea una chiavetta Engine finta, con le tabelle dello schema 3.0."""
import math
import sqlite3
import struct
import sys
import wave
import zlib
from pathlib import Path


def blob(d):
    return struct.pack(">I", len(d)) + zlib.compress(d)


def griglia(freq, marcatori):
    g = struct.pack(">q", len(marcatori)) + b"".join(struct.pack("<dqii", s, b, 0, 0) for s, b in marcatori)
    return blob(struct.pack(">ddB", freq, 300 * freq, 1) + g + g)


def cue(punti, principale):
    d = struct.pack(">q", 8)
    for i in range(8):
        nome, pos, rgb = punti.get(i, ("", -1.0, (0, 0, 0)))
        n = nome.encode()
        d += bytes([len(n)]) + n + struct.pack(">d4B", pos, 255, *rgb)
    return blob(d + struct.pack(">dBd", principale, 1, principale))


def loop(punti):
    d = struct.pack("<q", 8)
    for i in range(8):
        nome, a, b = punti.get(i, ("", -1.0, -1.0))
        d += bytes([len(nome)]) + nome.encode() + struct.pack("<dd6B", a, b, a >= 0, b >= 0, 255, 0, 0, 255)
    return d


def crea(radice):
    lib = Path(radice) / "Engine Library"
    (lib / "Database2").mkdir(parents=True)
    (lib / "Music").mkdir()
    (lib / "Music" / "uno.mp3").write_bytes(b"x")       # non decodificabile
    with wave.open(str(lib / "Music" / "due è & #2.wav"), "wb") as w:
        w.setparams((2, 2, 44100, 0, "NONE", ""))      # 2 s di basso a 60 Hz, poi 2 s di silenzio
        w.writeframes(b"".join(struct.pack("<hh", *[round(26000 * math.sin(i * 60 * 2 * math.pi / 44100))] * 2)
                               for i in range(88200)) + bytes(88200 * 4))
    db = sqlite3.connect(lib / "Database2" / "m.db")
    db.executescript("""
    CREATE TABLE Information (id INTEGER PRIMARY KEY, uuid TEXT, schemaVersionMajor INTEGER,
      schemaVersionMinor INTEGER, schemaVersionPatch INTEGER);
    CREATE TABLE Track (id INTEGER PRIMARY KEY, length INTEGER, bpm INTEGER, year INTEGER,
      path TEXT, filename TEXT, bitrate INTEGER, bpmAnalyzed REAL, fileBytes INTEGER, title TEXT,
      artist TEXT, album TEXT, genre TEXT, comment TEXT, label TEXT, composer TEXT, remixer TEXT,
      key INTEGER, rating INTEGER, streamingSource TEXT, originDatabaseUuid TEXT,
      originTrackId INTEGER);
    CREATE TABLE Playlist (id INTEGER PRIMARY KEY, title TEXT, parentListId INTEGER,
      nextListId INTEGER);
    CREATE TABLE PlaylistEntity (id INTEGER PRIMARY KEY, listId INTEGER, trackId INTEGER,
      databaseUuid TEXT, nextEntityId INTEGER);
    CREATE TABLE PerformanceData (trackId INTEGER PRIMARY KEY, trackData BLOB,
      overviewWaveFormData BLOB, beatData BLOB, quickCues BLOB, loops BLOB);
    INSERT INTO Information VALUES (1,'U1',3,0,0);
    INSERT INTO Playlist VALUES (1,'Seconda',0,0),(2,'Prima & <test>',0,1),(3,'Dentro',2,0);
    INSERT INTO PlaylistEntity VALUES
      (1,2,1,'U1',0),(2,2,2,'U1',1),(3,3,77,'ALTRO',0),(4,1,3,'U1',5),(5,1,1,'U1',6),
      (6,1,99,'U1',0);
    """)
    riga = ("INSERT INTO Track (id,path,title,artist,bpm,bpmAnalyzed,key,rating,length,year,"
            "comment,streamingSource,originDatabaseUuid,originTrackId) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
    db.executemany(riga, [
        (1, "Music/uno.mp3", "Uno", "Tizio", 128, 127.98, 1, 80, 300, 2020, "a\x01b", None, "ALTRO", 77),
        (2, "Music/due è & #2.wav", None, "Caio & C", 120, None, 7, 0, 4, None, None, None, "ALTRO", 78),
        (3, "../Contents/manca.flac", "Manca", None, None, None, None, None, None, None, None, None, "ALTRO", 79),
        (4, None, "Streaming", None, None, None, None, None, None, None, None, "TIDAL", "ALTRO", 80)])
    # brano 1: 120 bpm a 44100 Hz, primo battere a 0,1 s; poi 60 bpm dal battito 200
    passo = 44100 * 60 / 120
    db.execute("INSERT INTO PerformanceData VALUES (1, NULL, ?, ?, ?, ?)", (
        blob(struct.pack(">qqd", 1024, 1024, 300 * 44100 / 1024) + bytes([200, 100, 50]) * 1025),
        griglia(44100.0, [(4410 - 4 * passo, -4), (4410 + 200 * passo, 200), (4410 + 1000 * passo, 600)]),
        cue({0: ("Intro", 4410.0, (255, 0, 0)), 4: ("Dròp", 441000.0, (0, 0, 250))}, 8820.0),
        loop({0: ("Giro", 44100.0, 44100.0 + 4 * 44100 * 60 / 127.98)})))
    db.execute("INSERT INTO PerformanceData VALUES (2, NULL, NULL, ?, NULL, NULL)", (b"rovinato!",))
    db.commit()
    db.close()


if __name__ == "__main__":
    crea(sys.argv[1])
