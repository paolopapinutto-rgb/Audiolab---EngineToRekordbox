"""Crea una chiavetta Engine finta, con le tabelle dello schema 3.0."""
import sqlite3
import sys
from pathlib import Path


def crea(radice):
    lib = Path(radice) / "Engine Library"
    (lib / "Database2").mkdir(parents=True)
    (lib / "Music").mkdir()
    for n in ("uno.mp3", "due è & #2.wav"):
        (lib / "Music" / n).write_bytes(b"x")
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
        (2, "Music/due è & #2.wav", None, "Caio & C", 120, None, 7, 0, 200, None, None, None, "ALTRO", 78),
        (3, "../Contents/manca.flac", "Manca", None, None, None, None, None, None, None, None, None, "ALTRO", 79),
        (4, None, "Streaming", None, None, None, None, None, None, None, None, "TIDAL", "ALTRO", 80)])
    db.commit()
    db.close()


if __name__ == "__main__":
    crea(sys.argv[1])
