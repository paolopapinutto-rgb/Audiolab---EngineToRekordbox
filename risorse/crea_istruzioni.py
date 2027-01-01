"""Crea Istruzioni.pdf: python risorse/crea_istruzioni.py (serve reportlab)."""
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether, ListFlowable,
                                ListItem, PageTemplate, Paragraph, Spacer, Table, TableStyle)

QUI = Path(__file__).parent
sys.path.insert(0, str(QUI.parent))
from engine2rb import __version__

F = "/usr/share/fonts/truetype/liberation/LiberationSans-"
for nome, f in (("T", "Regular"), ("TB", "Bold"), ("TI", "Italic"), ("TBI", "BoldItalic")):
    pdfmetrics.registerFont(TTFont(nome, F + f + ".ttf"))
pdfmetrics.registerFontFamily("T", "T", "TB", "TI", "TBI")
SCURO, VERDE, BLU, GRIGIO = (HexColor(c) for c in ("#171a20", "#1c9a52", "#1f6fe0", "#5b6472"))
LARGO = A4[0] - 44 * mm

testo = ParagraphStyle("t", fontName="T", fontSize=11, leading=15.5, textColor=SCURO, spaceAfter=6)
h1 = ParagraphStyle("h1", testo, fontName="TB", fontSize=16, leading=20, textColor=BLU, spaceBefore=14, spaceAfter=6)
h2 = ParagraphStyle("h2", testo, fontName="TB", fontSize=12, leading=16, spaceBefore=6, spaceAfter=3)
nota = ParagraphStyle("n", testo, fontSize=10, leading=13, textColor=GRIGIO)
cella = ParagraphStyle("c", testo, fontSize=10.5, leading=14, spaceAfter=0)
testa = ParagraphStyle("ct", cella, fontName="TB", textColor=white)
S = []


def P(t, stile=testo):
    S.append(Paragraph(t, stile))


def titolo(t):
    S.append(CondPageBreak(45 * mm))
    P(t, h1)


def elenco(voci, numeri=True):
    S.append(ListFlowable([ListItem(Paragraph(v, testo), leftIndent=18) for v in voci],
                          bulletType="1" if numeri else "bullet", bulletFontName="TB", bulletFontSize=11,
                          bulletColor=BLU, leftIndent=18, start=None if numeri else "•"))
    S.append(Spacer(1, 4))


def riquadro(t, colore=VERDE):
    S.append(Table([[Paragraph(t, ParagraphStyle("r", testo, spaceAfter=0))]], colWidths=[LARGO], style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HexColor("#f2f5f9")), ("LINEBEFORE", (0, 0), (0, -1), 4, colore),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9)])))
    S.append(Spacer(1, 9))


def immagine(nome, largo, didascalia):
    from PIL import Image as I
    w, h = I.open(QUI / nome).size
    S.append(KeepTogether([Image(str(QUI / nome), largo, largo * h / w), Spacer(1, 3), Paragraph(didascalia, nota)]))


def tabella(righe, larghe):
    S.append(Table([[Paragraph(c, testa if i == 0 else cella) for c in r] for i, r in enumerate(righe)],
                   colWidths=[LARGO * x for x in larghe], repeatRows=1, style=TableStyle([
                       ("BACKGROUND", (0, 0), (-1, 0), SCURO), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ("LINEBELOW", (0, 1), (-1, -1), .5, HexColor("#d5dae2")),
                       ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)])))
    S.append(Spacer(1, 8))


S.append(Table([[Image(str(QUI / "icona.png"), 27 * mm, 27 * mm),
                 [Paragraph("EngineToRekordbox", ParagraphStyle("tt", testo, fontName="TB", fontSize=25, leading=30)),
                  Paragraph(f"Istruzioni · versione {__version__}", ParagraphStyle("st", testo, fontSize=12, textColor=GRIGIO))]]],
               colWidths=[34 * mm, LARGO - 34 * mm], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 0)])))
S.append(Spacer(1, 10))
P("Prende una chiavetta preparata con <b>Engine DJ</b> e la rende leggibile <b>anche da rekordbox</b>. "
  "Le due librerie usano gli stessi file audio: i brani non vengono copiati né modificati.")
riquadro("<b>In breve:</b> collega la chiavetta, apri il programma, premi <b>Rendi compatibile</b>, espelli. "
         "Non c'è niente da importare in rekordbox.")
riquadro("<b>Versione di prova.</b> rekordbox legge la chiavetta, ma il programma non è ancora stato verificato su "
         "lettori Pioneer veri. Lavora su una copia e prova tutto prima di usarla in serata.", HexColor("#e08a00"))

titolo("1. Installazione")
P("Windows 10 e 11", h2)
elenco(["Apri <b>EngineToRekordbox_Setup.exe</b> e segui i passaggi.",
        "Se compare l'avviso di Windows, scegli <b>Ulteriori informazioni</b> e poi <b>Esegui comunque</b>.",
        "Trovi il programma nel menu Start. Per toglierlo: Impostazioni → App."])
P("Mac", h2)
elenco(["Scegli il file giusto: <b>Mac_Intel.dmg</b> per i Mac Intel (da Catalina in poi), <b>Mac_AppleSilicon.dmg</b> per M1 e successivi.",
        "Aprilo e trascina l'app su <b>Applicazioni</b>.",
        "La prima volta fai clic destro sull'app → <b>Apri</b>. Se resta bloccata: Impostazioni di Sistema → Privacy e sicurezza → <b>Apri comunque</b>."])
P("Gli avvisi compaiono perché il programma non ha una firma a pagamento.", nota)

titolo("2. Preparare la chiavetta")
elenco(["In Engine DJ esporta brani e playlist sulla chiavetta, come fai di solito.",
        "Collega la chiavetta e apri EngineToRekordbox. La trova da solo; altrimenti premi <b>Scegli…</b>",
        "Controlla brani e playlist nell'elenco.",
        "Premi <b>Rendi compatibile</b> e aspetta la conferma. La prima volta conta circa un secondo a brano, di più se la chiavetta è lenta.",
        "Espelli la chiavetta prima di scollegarla."])
immagine("schermata_pronta.png", 118 * mm, "La finestra con una chiavetta di esempio. L'aspetto cambia un po' tra Windows e Mac.")

titolo("3. Cosa fare in rekordbox")
P("Collegare la chiavetta a rekordbox serve a controllarla e, per i lettori più nuovi, ad aggiungere il formato OneLibrary.")
elenco(["Collega la chiavetta. Se compare <b>Conversione a OneLibrary</b>, premi <b>OK</b> e aspetta la fine senza scollegarla.",
        "Nella colonna a sinistra apri <b>Dispositivi</b> → la tua chiavetta → <b>Playlist</b> o <b>Tutti i brani</b>.",
        "Carica un brano da lì e controlla griglia, cue e forma d'onda."])
riquadro("<b>Non eliminare brani dalla chiavetta in rekordbox.</b> I file audio sono gli stessi di Engine: "
         "potresti perderli da tutte e due le parti. Per togliere un brano usa Engine DJ.", HexColor("#d33a3a"))
P("Non importare i brani nella Collezione e non aprirli da Explorer: lì rekordbox li vede come file nuovi e li analizza da capo.")

titolo("4. Dopo ogni modifica in Engine")
elenco(["Aggiorna la chiavetta da Engine DJ.", "In EngineToRekordbox premi <b>Rileggi</b> e poi <b>Rendi compatibile</b>. Le forme d'onda si fanno solo per i brani nuovi.",
        "Se il programma avvisa che la parte Pioneer è stata modificata, è normale: rekordbox o un lettore ci hanno scritto. Rispondi <b>Sì</b>; la versione precedente resta nella cartella PIONEER.",
        "Se usi un lettore che vuole OneLibrary, ricollega la chiavetta a rekordbox e ripeti la conversione."])

titolo("5. Cosa passa")
tabella([["In Engine", "In rekordbox"], ["Brani, playlist e cartelle", "Uguali. Una playlist che contiene altre playlist diventa una cartella."],
         ["Griglia e BPM", "Passano, anche a tempo variabile. Il BPM viene preso dalla griglia."],
         ["Hot cue 1-8", "Hot cue A-H, con nome e colore (il più vicino tra quelli di rekordbox)."],
         ["Cue principale", "Punto in memoria."], ["Loop", "Loop in memoria: non occupano i posti delle hot cue."],
         ["Forme d'onda", "Ricreate dal programma, in blu, a colori e a tre bande."],
         ["Copertine, brani in streaming", "<b>Non passano.</b>"]], (.34, .66))

titolo("6. Lettori")
tabella([["Lettore", "Cosa serve"], ["Denon DJ con Engine", "Niente: la parte Engine non viene toccata."],
         ["Pioneer fino al CDJ-3000", "La chiavetta così com'è. Meglio se formattata in FAT32."],
         ["CDJ-3000X, CDJ-1500X, XDJ-AZ, Opus Quad, Omnis Duo", "Prima la conversione a OneLibrary con rekordbox 7.3 o successivo (punto 3)."]], (.42, .58))
P("I file a 96 kHz non suonano su molti lettori meno recenti, che arrivano a 48 kHz.")

titolo("7. Il menu Altro")
immagine("schermata_menu.png", 104 * mm, "Il menu si apre accanto a «Rendi compatibile».")
elenco(["<b>Esporta solo XML:</b> crea un file da importare nel programma rekordbox, senza griglie né forme d'onda. Per la chiavetta non serve. Salvalo sul computer, non sulla chiavetta.",
        "<b>Correzione MP3:</b> sposta griglie e cue dei soli MP3, se in rekordbox risultano tutte fuori dello stesso poco. Numero negativo se la riga della griglia cade dopo la cassa, positivo se cade prima.",
        "<b>Istruzioni:</b> apre questo documento.", "<b>Aggiornamenti:</b> controlla se c'è una versione nuova e la scarica dal browser."], False)

titolo("8. Problemi comuni")
for d, r in (("L'elenco mostra i brani ma nessuna playlist", "Sulla chiavetta non ce ne sono. In Engine DJ esporta le playlist, poi premi Rileggi."),
             ("rekordbox apre «Analysis Setting»", "Sta per analizzare brani importati nella Collezione o aperti da Explorer. Usa Dispositivi. Se compare caricando un brano da Dispositivi, segnalalo."),
             ("«Impossibile leggere correttamente il file xml»", "rekordbox non trova l'XML indicato nelle Preferenze, per esempio perché era su una chiavetta scollegata. Per la chiavetta l'XML non serve: in Preferenze → Visualizza → Layout togli la spunta a «rekordbox xml»."),
             ("«C'è già una cartella PIONEER»", "L'ha creata rekordbox o un lettore e il programma non la tocca. Se non ti serve, spostala sul computer e riprova."),
             ("«Vecchio formato di Engine Prime»", "Apri la chiavetta con una versione recente di Engine DJ, che la aggiorna, poi riprova."),
             ("File non trovati", "Il database di Engine li elenca ma non sono sulla chiavetta. Esportali di nuovo da Engine DJ.")):
    S.append(KeepTogether([Paragraph(d, h2), Paragraph(r, testo)]))


def piede(c, doc):
    c.setFillColor(VERDE); c.rect(0, A4[1] - 3 * mm, A4[0] / 2, 3 * mm, 0, 1)
    c.setFillColor(BLU); c.rect(A4[0] / 2, A4[1] - 3 * mm, A4[0] / 2, 3 * mm, 0, 1)
    c.setFont("T", 9); c.setFillColor(GRIGIO)
    c.drawString(22 * mm, 11 * mm, "EngineToRekordbox non è collegato a Engine DJ, Denon DJ, rekordbox, Pioneer DJ o AlphaTheta.")
    c.drawRightString(A4[0] - 22 * mm, 11 * mm, str(doc.page))


d = BaseDocTemplate(str(QUI / "Istruzioni.pdf"), pagesize=A4, title="EngineToRekordbox - Istruzioni", author="AudioLab", lang="it-IT")
d.addPageTemplates(PageTemplate(frames=[Frame(22 * mm, 18 * mm, LARGO, A4[1] - 32 * mm, 0, 0, 0, 0)], onPage=piede))
d.build(S)
