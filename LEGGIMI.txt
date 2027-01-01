EngineToRekordbox
=================
Rende una chiavetta Engine DJ leggibile anche da rekordbox e dai lettori Pioneer.
I brani non vengono copiati né cambiati: le due librerie usano gli stessi file.

VERSIONE DI PROVA
Scrive brani, playlist, griglie, hot cue, cue principale, loop e forme d'onda.
Provala su una copia della chiavetta, non in serata.

USO
1. Collega la chiavetta e apri il programma.
2. Controlla le playlist e premi "Rendi compatibile".
3. Espelli la chiavetta prima di scollegarla.
Dopo ogni modifica fatta con Engine, ripeti il passo 2.

CUE E LOOP
Le hot cue 1-8 di Engine diventano A-H. I loop diventano loop in memoria, così non
occupano i posti delle hot cue. La cue principale diventa un punto in memoria.

FORME D'ONDA
Il programma ascolta ogni brano per disegnarle: la prima volta conta circa un secondo
a brano, di più con una chiavetta lenta. Le volte dopo fa solo i brani nuovi.
Le copertine non vengono copiate.

MP3 FUORI TEMPO
Se sugli MP3 griglie e cue risultano tutte spostate dello stesso poco, scrivi la
correzione in millisecondi in Altro > Correzione MP3 e premi di nuovo "Rendi compatibile".
Con WAV, AIFF e FLAC non serve.

CHIAVETTA SENZA PLAYLIST
Si converte lo stesso: in rekordbox trovi i brani in "Tutti i brani".

AGGIORNAMENTI
Altro > Aggiornamenti controlla se c'è una versione nuova e la scarica dal
browser. "Rileggi" invece legge di nuovo la chiavetta.

COSA SCRIVE
Solo la cartella PIONEER sulla chiavetta. La libreria Engine e i brani non si
toccano. Se c'è già una cartella PIONEER fatta da rekordbox, il programma si ferma.

ATTENZIONE
Non eliminare brani della chiavetta da rekordbox (Dispositivi): i file audio sono gli
stessi di Engine e potresti perderli da tutte e due le parti.

LETTORI
- Fino al CDJ-3000: la chiavetta si usa così com'è.
- CDJ-3000X, CDJ-1500X, XDJ-AZ, Opus Quad, Omnis Duo: prima collegala a rekordbox
  7.3 o successivo, che aggiunge da solo il formato nuovo (OneLibrary).
- Formatta la chiavetta in FAT32: i lettori meno recenti non leggono exFAT.

SOLO XML
Altro > Esporta solo XML crea un file da importare nel programma rekordbox, senza
scrivere sulla chiavetta.

INSTALLAZIONE
Windows: apri EngineToRekordbox_Setup.exe. Se compare SmartScreen, Ulteriori
informazioni > Esegui comunque.
Mac: apri il file .dmg (Intel da Catalina in poi, oppure AppleSilicon) e trascina
l'app in Applicazioni. La prima volta clic destro > Apri. Se resta bloccata:
Impostazioni di Sistema > Privacy e sicurezza > Apri comunque.
Le istruzioni complete sono in Altro > Istruzioni.

Il programma usa ffmpeg (ffmpeg.org) per decodificare l'audio.
